"""Ingesta y agregación de métricas de tráfico web.

Dos responsabilidades, una sola fuente de verdad para la API REST y GraphQL:

- ``ingest_event``: valida, normaliza y guarda un evento anónimo.
- ``metrics_snapshot``: agrega los eventos de un rango en un diccionario
  camelCase listo para los tipos de GraphQL.

Privacidad: nunca se guarda la IP ni el user-agent. La sesión se reduce a un
hash con ``SECRET_KEY`` y el referrer se recorta al host.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import AnalyticsEvent, Message, Project
from .schemas import AnalyticsEventIn
from .services import analytics_rate_limited

# Rango visible -> (días del rango, granularidad)
RANGES: dict[str, tuple[int, str]] = {
    "last_7_days": (7, "day"),
    "last_30_days": (30, "day"),
    "last_365_days": (365, "month"),
}

MAX_BREAKDOWN = 8
DEVICES = ("desktop", "mobile", "tablet")
DEVICE_LABELS = {"desktop": "Escritorio", "mobile": "Móvil", "tablet": "Tablet"}

SECTION_LABELS = {
    "inicio": "Portada",
    "panel-proyectos": "Proyectos",
    "panel-informacion": "Información",
    "panel-contacto": "Contacto",
}

MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun",
             "jul", "ago", "sep", "oct", "nov", "dic"]

_HOST_RE = re.compile(r"[^a-z0-9.:\-]")
_BOT_RE = re.compile(
    r"(bot|crawler|spider|slurp|headless|phantom|pingdom|uptime|lighthouse)", re.I
)


# ---------------- Normalización ----------------
def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    """SQLite devuelve datetimes sin tz; en la app siempre son UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _clean_text(value: str, limit: int = 120) -> str:
    return " ".join((value or "").split())[:limit]


def clean_host(value: str) -> str:
    """De ``https://www.Google.com/x?y`` a ``google.com``."""
    if not value:
        return ""
    host = (value or "").strip().lower()
    host = host.split("//")[-1]
    host = host.split("/")[0].split("?")[0].split("#")[0]
    host = host.split("@")[-1]
    host = host.split(":")[0]
    host = _HOST_RE.sub("", host).strip(".")
    if host.startswith("www."):
        host = host[4:]
    return host[:120]


def device_from_user_agent(user_agent: str) -> str:
    ua = (user_agent or "").lower()
    if "ipad" in ua or "tablet" in ua or ("android" in ua and "mobile" not in ua):
        return "tablet"
    if "mobi" in ua or "iphone" in ua or "android" in ua:
        return "mobile"
    return "desktop"


def looks_like_bot(user_agent: str) -> bool:
    return bool(_BOT_RE.search(user_agent or ""))


def session_hash(session_id: str) -> str:
    return hashlib.sha256(f"{settings.secret_key}:{session_id}".encode()).hexdigest()[:32]


# ---------------- Ingesta ----------------
def ingest_event(db: Session, data: AnalyticsEventIn, request: Request) -> bool:
    """Guarda el evento. Devuelve ``False`` si era un bot o una ruta ignorada."""

    user_agent = request.headers.get("user-agent", "")
    if looks_like_bot(user_agent):
        return False

    ip = request.client.host if request.client else "unknown"
    if analytics_rate_limited(ip):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados eventos, inténtalo más tarde"
        )

    path = _clean_text(data.path, 200) or "/"
    if not path.startswith("/") or path.startswith("/admin"):
        return False

    db.add(
        AnalyticsEvent(
            event_name=data.event,
            page=data.page,
            path=path,
            section=_clean_text(data.section) if data.event == "section_view" else "",
            project_slug=(
                _clean_text(data.project_slug) if data.event == "project_open" else ""
            ),
            referrer_host=clean_host(data.referrer_host) if data.event == "page_view" else "",
            target=clean_host(data.target) if data.event == "outbound_click" else "",
            device=device_from_user_agent(user_agent),
            session_hash=session_hash(data.session_id),
        )
    )
    db.commit()
    return True


def prune_events(db: Session, retention_days: int | None = None) -> int:
    """Borra eventos más antiguos que la retención configurada (400 días)."""

    days = settings.analytics_retention_days if retention_days is None else retention_days
    if days <= 0:
        return 0
    cutoff = _utc_now() - timedelta(days=days)
    result = db.execute(delete(AnalyticsEvent).where(AnalyticsEvent.created_at < cutoff))
    db.commit()
    return result.rowcount or 0


# ---------------- Agregación ----------------
def _daily_label(value: date) -> str:
    return f"{value.day} {MONTHS_ES[value.month - 1]}"


def _month_label(year: int, month: int) -> str:
    return f"{MONTHS_ES[month - 1]} {year % 100:02d}"


def _range_bounds(
    range_key: str,
) -> tuple[datetime, datetime, str, list[tuple[str, str]], datetime]:
    """Devuelve (desde, hasta, granularidad, buckets, inicio del periodo previo)."""

    days, granularity = RANGES[range_key]
    now = _utc_now()

    if granularity == "month":
        total = now.year * 12 + (now.month - 1)
        buckets: list[tuple[str, str]] = []
        for offset in range(11, -1, -1):
            year, month_index = divmod(total - offset, 12)
            month = month_index + 1
            buckets.append((f"{year:04d}-{month:02d}", _month_label(year, month)))
        start_year, start_month_index = divmod(total - 11, 12)
        start = datetime(start_year, start_month_index + 1, 1, tzinfo=timezone.utc)
        prev_year, prev_month_index = divmod(total - 23, 12)
        previous_start = datetime(prev_year, prev_month_index + 1, 1, tzinfo=timezone.utc)
        return start, now, granularity, buckets, previous_start

    today = now.date()
    start_date = today - timedelta(days=days - 1)
    buckets = [
        (
            (start_date + timedelta(days=offset)).isoformat(),
            _daily_label(start_date + timedelta(days=offset)),
        )
        for offset in range(days)
    ]
    start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
    previous_start = start - timedelta(days=days)
    return start, now, granularity, buckets, previous_start


def _window_totals(
    db: Session, start: datetime, end: datetime | None = None, page: str | None = None
) -> dict:
    """Totales de una ventana temporal, listos para GraphQL."""

    event_filters = [AnalyticsEvent.created_at >= start]
    message_filters = [Message.created_at >= start]
    if end is not None:
        event_filters.append(AnalyticsEvent.created_at < end)
        message_filters.append(Message.created_at < end)
    if page:
        event_filters.append(AnalyticsEvent.page == page)

    rows = db.scalars(select(AnalyticsEvent).where(*event_filters)).all()
    page_views = 0
    project_opens = 0
    sessions: set[str] = set()
    for row in rows:
        if row.event_name == "page_view":
            page_views += 1
            sessions.add(row.session_hash)
        elif row.event_name == "project_open":
            project_opens += 1

    # El formulario de contacto vive solo en la landing.
    contacts = 0
    if page in (None, "landing"):
        contacts = (
            db.scalar(select(func.count()).select_from(Message).where(*message_filters)) or 0
        )
    total_sessions = len(sessions)
    return {
        "pageViews": page_views,
        "sessions": total_sessions,
        "projectOpens": project_opens,
        "contactSubmissions": contacts,
        "conversionRate": (
            round(contacts / total_sessions * 100, 1) if total_sessions else 0.0
        ),
    }


def _monthly_series(db: Session, page: str | None = None) -> list[dict]:
    """Siempre 12 meses, independiente del rango visible."""

    now = _utc_now()
    total = now.year * 12 + (now.month - 1)
    months: list[tuple[str, str]] = []
    for offset in range(11, -1, -1):
        year, month_index = divmod(total - offset, 12)
        month = month_index + 1
        months.append((f"{year:04d}-{month:02d}", _month_label(year, month)))

    start_year, start_month_index = divmod(total - 11, 12)
    start = datetime(start_year, start_month_index + 1, 1, tzinfo=timezone.utc)

    buckets: dict[str, dict] = {
        key: {
            "bucket": key,
            "label": label,
            "pageViews": 0,
            "sessions": set(),
            "projectOpens": 0,
            "contactSubmissions": 0,
        }
        for key, label in months
    }

    event_filters = [AnalyticsEvent.created_at >= start]
    if page:
        event_filters.append(AnalyticsEvent.page == page)
    rows = db.scalars(select(AnalyticsEvent).where(*event_filters)).all()
    for row in rows:
        bucket = buckets.get(_as_utc(row.created_at).strftime("%Y-%m"))
        if bucket is None:
            continue
        if row.event_name == "page_view":
            bucket["pageViews"] += 1
            bucket["sessions"].add(row.session_hash)
        elif row.event_name == "project_open":
            bucket["projectOpens"] += 1

    messages = []
    if page in (None, "landing"):
        messages = db.scalars(select(Message).where(Message.created_at >= start)).all()
    for message in messages:
        bucket = buckets.get(_as_utc(message.created_at).strftime("%Y-%m"))
        if bucket is not None:
            bucket["contactSubmissions"] += 1

    result = []
    for bucket in buckets.values():
        sessions = len(bucket["sessions"])
        contacts = bucket["contactSubmissions"]
        result.append(
            {
                "bucket": bucket["bucket"],
                "label": bucket["label"],
                "pageViews": bucket["pageViews"],
                "sessions": sessions,
                "projectOpens": bucket["projectOpens"],
                "contactSubmissions": contacts,
                "conversionRate": round(contacts / sessions * 100, 1) if sessions else 0.0,
            }
        )
    return result


def _breakdown(values: dict[str, int], labels: dict[str, str] | None = None) -> list[dict]:
    labels = labels or {}
    items = sorted(values.items(), key=lambda item: (-item[1], item[0]))
    return [
        {"key": key, "label": labels.get(key, key), "value": value}
        for key, value in items[:MAX_BREAKDOWN]
        if value > 0
    ]


def metrics_snapshot(
    db: Session, range_key: str = "last_30_days", page: str | None = None
) -> dict:
    """Agrega el rango pedido. Compatible con SQLite y PostgreSQL."""

    if range_key not in RANGES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rango de métricas inválido")
    if page not in (None, "landing", "devblog"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Página de métricas inválida")

    start, end, granularity, buckets, previous_start = _range_bounds(range_key)

    series: dict[str, dict] = {
        key: {
            "bucket": key,
            "label": label,
            "pageViews": 0,
            "sessions": set(),
            "projectOpens": 0,
        }
        for key, label in buckets
    }

    event_filters = [
        AnalyticsEvent.created_at >= start,
        AnalyticsEvent.created_at <= end,
    ]
    if page:
        event_filters.append(AnalyticsEvent.page == page)
    rows = db.scalars(
        select(AnalyticsEvent)
        .where(*event_filters)
        .order_by(AnalyticsEvent.created_at)
    ).all()

    projects: dict[str, int] = {}
    sections: dict[str, int] = {}
    referrers: dict[str, int] = {}
    outbound: dict[str, int] = {}
    devices = {device: 0 for device in DEVICES}
    daily: dict[date, dict] = {}

    for row in rows:
        created = _as_utc(row.created_at)
        key = created.strftime("%Y-%m") if granularity == "month" else created.date().isoformat()
        bucket = series.get(key)
        day = daily.setdefault(created.date(), {"pageViews": 0, "sessions": set()})

        if row.event_name == "page_view":
            if bucket is not None:
                bucket["pageViews"] += 1
                bucket["sessions"].add(row.session_hash)
            day["pageViews"] += 1
            day["sessions"].add(row.session_hash)
            devices[row.device] = devices.get(row.device, 0) + 1
            host = row.referrer_host or "directo"
            referrers[host] = referrers.get(host, 0) + 1
        elif row.event_name == "project_open":
            if bucket is not None:
                bucket["projectOpens"] += 1
            slug = row.project_slug or "sin-slug"
            projects[slug] = projects.get(slug, 0) + 1
        elif row.event_name == "section_view":
            section = row.section or "sin-seccion"
            sections[section] = sections.get(section, 0) + 1
        elif row.event_name == "outbound_click":
            target = row.target or "otro"
            outbound[target] = outbound.get(target, 0) + 1

    project_titles: dict[str, str] = {}
    if projects:
        for project in db.scalars(select(Project).where(Project.slug.in_(projects))).all():
            project_titles[project.slug] = project.title

    best_day = None
    if daily:
        best_date, best_values = max(
            daily.items(), key=lambda item: (item[1]["pageViews"], item[0])
        )
        best_day = {
            "bucket": best_date.isoformat(),
            "label": _daily_label(best_date),
            "pageViews": best_values["pageViews"],
            "sessions": len(best_values["sessions"]),
            "projectOpens": 0,
        }

    days_in_range = RANGES[range_key][0]
    totals = _window_totals(db, start, end, page)
    today_start = datetime(end.year, end.month, end.day, tzinfo=timezone.utc)
    today = _window_totals(db, today_start, end, page)

    return {
        "range": range_key,
        "rangeStart": start.isoformat(),
        "rangeEnd": end.isoformat(),
        "granularity": granularity,
        "totals": totals,
        "previousTotals": _window_totals(db, previous_start, start, page),
        "today": {
            "pageViews": today["pageViews"],
            "sessions": today["sessions"],
            "contactSubmissions": today["contactSubmissions"],
        },
        "avgDaily": round(totals["pageViews"] / days_in_range, 1),
        "bestDay": best_day,
        "series": [
            {
                "bucket": item["bucket"],
                "label": item["label"],
                "pageViews": item["pageViews"],
                "sessions": len(item["sessions"]),
                "projectOpens": item["projectOpens"],
            }
            for item in series.values()
        ],
        "monthly": _monthly_series(db, page),
        "topProjects": _breakdown(projects, project_titles),
        "topSections": _breakdown(sections, SECTION_LABELS),
        "topReferrers": _breakdown(referrers),
        "topOutbound": _breakdown(outbound),
        "devices": _breakdown(devices, DEVICE_LABELS),
    }

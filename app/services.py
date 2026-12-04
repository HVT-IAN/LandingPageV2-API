import smtplib
import time
from email.message import EmailMessage

from .config import settings

# ---- Límite simple en memoria: 3 envíos por hora por IP ----
_hits: dict[str, list[float]] = {}
LIMIT, WINDOW = 3, 3600

# ---- Ingesta de analítica: 120 eventos cada 5 minutos por IP ----
_analytics_hits: dict[str, list[float]] = {}
ANALYTICS_LIMIT, ANALYTICS_WINDOW = 120, 300


def _too_many(hits: dict[str, list[float]], ip: str, limit: int, window: int) -> bool:
    now = time.time()
    recent = [t for t in hits.get(ip, []) if now - t < window]
    if len(recent) >= limit:
        hits[ip] = recent
        return True
    recent.append(now)
    hits[ip] = recent
    return False


def rate_limited(ip: str) -> bool:
    return _too_many(_hits, ip, LIMIT, WINDOW)


def analytics_rate_limited(ip: str) -> bool:
    """Límite propio: la landing manda varios eventos por visita."""
    return _too_many(_analytics_hits, ip, ANALYTICS_LIMIT, ANALYTICS_WINDOW)


def send_contact_email(name: str, email: str, message: str) -> None:
    """Si SMTP no está configurado, no hace nada (el mensaje igual queda en la base)."""
    if not (settings.smtp_host and settings.mail_to):
        return
    msg = EmailMessage()
    msg["Subject"] = f"Nuevo mensaje de {name}"
    msg["From"] = settings.smtp_user or settings.mail_to
    msg["To"] = settings.mail_to
    msg["Reply-To"] = email
    msg.set_content(f"De: {name} <{email}>\n\n{message}")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as s:
            s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except Exception as exc:  # no romper la app por un fallo de correo
        print(f"[mail] error: {exc}")

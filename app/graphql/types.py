"""Tipos de salida del esquema GraphQL.

Los nombres Python van en snake_case y Strawberry los publica en camelCase
(`seo_title` -> `seoTitle`), como pide el contrato de interfaz.
"""

from __future__ import annotations

from enum import Enum

import strawberry

from ..models import About as AboutModel
from ..models import BlogPost as BlogPostModel
from ..models import Message as MessageModel
from ..models import Project as ProjectModel
from ..models import SiteSettings as SiteSettingsModel
from ..schemas import SkillGroupData, SkillsData


@strawberry.type
class Health:
    status: str


@strawberry.type(name="User")
class UserType:
    id: int
    email: str


@strawberry.type
class Photo:
    url: str
    alt: str


# ---------------- Configuración del sitio ----------------
@strawberry.type
class SiteSettings:
    seo_title: str
    meta_description: str
    logo_url: str
    favicon_url: str
    latitude: str
    longitude: str
    frame_text: str
    availability: str
    hero_title: str
    hero_subtitle: str
    hero_hook: str
    cta_primary: str
    cta_secondary: str
    contact_title: str
    contact_text: str
    contact_email: str

    @classmethod
    def from_model(cls, row: SiteSettingsModel) -> "SiteSettings":
        return cls(
            seo_title=row.seo_title,
            meta_description=row.meta_description,
            logo_url=row.logo_url,
            favicon_url=row.favicon_url,
            latitude=row.latitude,
            longitude=row.longitude,
            frame_text=row.frame_text,
            availability=row.availability,
            hero_title=row.hero_title,
            hero_subtitle=row.hero_subtitle,
            hero_hook=row.hero_hook,
            cta_primary=row.cta_primary,
            cta_secondary=row.cta_secondary,
            contact_title=row.contact_title,
            contact_text=row.contact_text,
            contact_email=row.contact_email,
        )

    @classmethod
    def from_payload(cls, data: dict) -> "SiteSettings":
        return cls(
            seo_title=data.get("seoTitle", ""),
            meta_description=data.get("metaDescription", ""),
            logo_url=data.get("logoUrl", ""),
            favicon_url=data.get("faviconUrl", ""),
            latitude=data.get("latitude", ""),
            longitude=data.get("longitude", ""),
            frame_text=data.get("frameText", ""),
            availability=data.get("availability", ""),
            hero_title=data.get("heroTitle", ""),
            hero_subtitle=data.get("heroSubtitle", ""),
            hero_hook=data.get("heroHook", ""),
            cta_primary=data.get("ctaPrimary", ""),
            cta_secondary=data.get("ctaSecondary", ""),
            contact_title=data.get("contactTitle", ""),
            contact_text=data.get("contactText", ""),
            contact_email=data.get("contactEmail", ""),
        )


# ---------------- Sobre mí (admin) ----------------
@strawberry.type
class About:
    paragraphs: list[str]
    content_html: str
    content_columns: int
    content_align: str
    photo_url: str
    photo_alt: str

    @classmethod
    def from_model(cls, row: AboutModel) -> "About":
        return cls(
            paragraphs=list(row.paragraphs or []),
            content_html=row.content_html or "",
            content_columns=row.content_columns or 1,
            content_align=row.content_align or "left",
            photo_url=row.photo_url,
            photo_alt=row.photo_alt,
        )


# ---------------- Proyectos (admin) ----------------
@strawberry.type
class Project:
    id: int
    slug: str
    title: str
    date_label: str
    role: str
    description: str
    description_columns: int
    description_align: str
    image_url: str
    image_alt: str
    repo_url: str
    demo_url: str
    tags: list[str]
    featured: bool
    published: bool
    position: int

    @classmethod
    def from_model(cls, row: ProjectModel) -> "Project":
        return cls(
            id=row.id,
            slug=row.slug,
            title=row.title,
            date_label=row.date_label,
            role=row.role,
            description=row.description,
            description_columns=row.description_columns or 1,
            description_align=row.description_align or "left",
            image_url=row.image_url,
            image_alt=row.image_alt,
            repo_url=row.repo_url,
            demo_url=row.demo_url,
            tags=list(row.tags or []),
            featured=row.featured,
            published=row.published,
            position=row.position,
        )


# ---------------- Tecnologías ----------------
@strawberry.type
class SkillGroup:
    name: str
    skills: list[str]

    @classmethod
    def from_data(cls, data: SkillGroupData) -> "SkillGroup":
        return cls(name=data.name, skills=list(data.skills))


@strawberry.type
class Skills:
    groups: list[SkillGroup]

    @classmethod
    def from_data(cls, data: SkillsData) -> "Skills":
        return cls(groups=[SkillGroup.from_data(g) for g in data.groups])


# ---------------- Redes sociales (admin) ----------------
@strawberry.type
class SocialLink:
    platform: str
    url: str
    visible: bool


# ---------------- Mensajes ----------------
@strawberry.type
class Message:
    id: int
    name: str
    email: str
    message: str
    read: bool
    created_at: str

    @classmethod
    def from_model(cls, row: MessageModel) -> "Message":
        return cls(
            id=row.id,
            name=row.name,
            email=row.email,
            message=row.message,
            read=row.read,
            created_at=row.created_at.isoformat(),
        )


@strawberry.type
class MessagePage:
    items: list[Message]
    total: int
    page: int
    page_size: int


# ---------------- Subida de imágenes ----------------
@strawberry.type
class UploadResult:
    url: str
    width: int
    height: int


# ---------------- Contacto ----------------
@strawberry.type
class ContactResult:
    ok: bool


# ---------------- Landing pública ----------------
@strawberry.type
class LandingAbout:
    paragraphs: list[str]
    content_html: str
    content_columns: int
    content_align: str
    photo: Photo

    @classmethod
    def from_payload(cls, data: dict) -> "LandingAbout":
        return cls(
            paragraphs=list(data.get("paragraphs") or []),
            content_html=data.get("contentHtml", ""),
            content_columns=data.get("contentColumns") or 1,
            content_align=data.get("contentAlign") or "left",
            photo=Photo(
                url=(data.get("photo") or {}).get("url", ""),
                alt=(data.get("photo") or {}).get("alt", ""),
            ),
        )


@strawberry.type
class LandingProject:
    slug: str
    title: str
    date_label: str
    role: str
    description: str
    description_columns: int
    description_align: str
    image: Photo
    repo_url: str
    demo_url: str
    tags: list[str]
    featured: bool

    @classmethod
    def from_payload(cls, data: dict) -> "LandingProject":
        return cls(
            slug=data.get("slug", ""),
            title=data.get("title", ""),
            date_label=data.get("dateLabel", ""),
            role=data.get("role", ""),
            description=data.get("description", ""),
            description_columns=data.get("descriptionColumns") or 1,
            description_align=data.get("descriptionAlign") or "left",
            image=Photo(
                url=(data.get("image") or {}).get("url", ""),
                alt=(data.get("image") or {}).get("alt", ""),
            ),
            repo_url=data.get("repoUrl", ""),
            demo_url=data.get("demoUrl", ""),
            tags=list(data.get("tags") or []),
            featured=bool(data.get("featured")),
        )


@strawberry.type
class LandingSocialLink:
    platform: str
    url: str


@strawberry.type
class Landing:
    settings: SiteSettings | None
    about: LandingAbout
    projects: list[LandingProject]
    skill_groups: list[SkillGroup]
    social_links: list[LandingSocialLink]

    @classmethod
    def from_payload(cls, payload: dict) -> "Landing":
        settings_data = payload.get("settings") or {}
        return cls(
            settings=SiteSettings.from_payload(settings_data) if settings_data else None,
            about=LandingAbout.from_payload(payload.get("about") or {}),
            projects=[LandingProject.from_payload(p) for p in payload.get("projects") or []],
            skill_groups=[
                SkillGroup(name=g.get("name", ""), skills=list(g.get("skills") or []))
                for g in payload.get("skillGroups") or []
            ],
            social_links=[
                LandingSocialLink(platform=l.get("platform", ""), url=l.get("url", ""))
                for l in payload.get("socialLinks") or []
            ],
        )


# ---------------- Blog ----------------
@strawberry.type
class BlogPost:
    id: int
    slug: str
    title: str
    excerpt: str
    content_html: str
    date_label: str
    published: bool
    position: int
    tags: list[str]
    created_at: str

    @classmethod
    def from_model(cls, row: BlogPostModel) -> "BlogPost":
        return cls(
            id=row.id,
            slug=row.slug,
            title=row.title,
            excerpt=row.excerpt or "",
            content_html=row.content_html or "",
            date_label=row.date_label or "",
            published=row.published,
            position=row.position,
            tags=list(row.tags or []),
            created_at=row.created_at.isoformat() if row.created_at else "",
        )


# ---------------- Métricas de tráfico web ----------------
@strawberry.enum(name="MetricsRange")
class MetricsRange(Enum):
    LAST_7_DAYS = "last_7_days"
    LAST_30_DAYS = "last_30_days"
    LAST_365_DAYS = "last_365_days"


@strawberry.enum(name="MetricsPage")
class MetricsPage(Enum):
    LANDING = "landing"
    DEV_BLOG = "devblog"


@strawberry.type
class MetricsTotals:
    page_views: int
    sessions: int
    project_opens: int
    contact_submissions: int
    conversion_rate: float


@strawberry.type
class MetricsPoint:
    bucket: str
    label: str
    page_views: int
    sessions: int
    project_opens: int


@strawberry.type
class MetricsBreakdown:
    key: str
    label: str
    value: int


@strawberry.type
class MetricsToday:
    page_views: int
    sessions: int
    contact_submissions: int


@strawberry.type
class MetricsMonth:
    bucket: str
    label: str
    page_views: int
    sessions: int
    project_opens: int
    contact_submissions: int
    conversion_rate: float


def _breakdown(items: list[dict]) -> list["MetricsBreakdown"]:
    return [MetricsBreakdown(**item) for item in items]


@strawberry.type
class Metrics:
    range: str
    range_start: str
    range_end: str
    granularity: str
    totals: MetricsTotals
    previous_totals: MetricsTotals
    today: MetricsToday
    avg_daily: float
    best_day: MetricsPoint | None
    series: list[MetricsPoint]
    monthly: list[MetricsMonth]
    top_projects: list[MetricsBreakdown]
    top_sections: list[MetricsBreakdown]
    top_referrers: list[MetricsBreakdown]
    top_outbound: list[MetricsBreakdown]
    devices: list[MetricsBreakdown]

    @classmethod
    def from_snapshot(cls, data: dict) -> "Metrics":
        def totals_from(item: dict) -> MetricsTotals:
            return MetricsTotals(
                page_views=item["pageViews"],
                sessions=item["sessions"],
                project_opens=item["projectOpens"],
                contact_submissions=item["contactSubmissions"],
                conversion_rate=item["conversionRate"],
            )

        def point_from(item: dict) -> MetricsPoint:
            return MetricsPoint(
                bucket=item["bucket"],
                label=item["label"],
                page_views=item["pageViews"],
                sessions=item["sessions"],
                project_opens=item["projectOpens"],
            )

        today = data["today"]
        best_day = data.get("bestDay")
        return cls(
            range=data["range"],
            range_start=data["rangeStart"],
            range_end=data["rangeEnd"],
            granularity=data["granularity"],
            totals=totals_from(data["totals"]),
            previous_totals=totals_from(data["previousTotals"]),
            today=MetricsToday(
                page_views=today["pageViews"],
                sessions=today["sessions"],
                contact_submissions=today["contactSubmissions"],
            ),
            avg_daily=data["avgDaily"],
            best_day=point_from(best_day) if best_day else None,
            series=[point_from(point) for point in data["series"]],
            monthly=[
                MetricsMonth(
                    bucket=month["bucket"],
                    label=month["label"],
                    page_views=month["pageViews"],
                    sessions=month["sessions"],
                    project_opens=month["projectOpens"],
                    contact_submissions=month["contactSubmissions"],
                    conversion_rate=month["conversionRate"],
                )
                for month in data["monthly"]
            ],
            top_projects=_breakdown(data["topProjects"]),
            top_sections=_breakdown(data["topSections"]),
            top_referrers=_breakdown(data["topReferrers"]),
            top_outbound=_breakdown(data["topOutbound"]),
            devices=_breakdown(data["devices"]),
        )

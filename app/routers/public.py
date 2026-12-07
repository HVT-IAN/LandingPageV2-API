from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from .. import analytics_service, content_service
from ..database import get_db
from ..schemas import AnalyticsEventIn, ContactIn
from ..services import send_contact_email

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/landing")
def landing(db: Session = Depends(get_db)):
    return content_service.landing_payload(db)


# ---------------- Blog ----------------
@router.get("/blog")
def blog_posts(db: Session = Depends(get_db)):
    return content_service.blog_posts_payload(db)


@router.get("/blog/recent")
def blog_recent(limit: int = Query(default=3, ge=1, le=20), db: Session = Depends(get_db)):
    data = content_service.blog_posts_payload(db)
    return {"posts": data["posts"][:limit]}


@router.get("/blog/tags")
def blog_tags(db: Session = Depends(get_db)):
    return content_service.blog_tags_payload(db)


@router.get("/blog/{slug}")
def blog_post(slug: str, db: Session = Depends(get_db)):
    return content_service.blog_post_by_slug(db, slug)


@router.post("/contact", status_code=status.HTTP_202_ACCEPTED)
def contact(
    data: ContactIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    # Honeypot: si un bot llenó el campo, respondemos OK sin guardar nada
    ip = request.client.host if request.client else "unknown"
    if content_service.create_contact_message(db, ip, data):
        background.add_task(send_contact_email, data.name, data.email, data.message)
    return {"ok": True}


@router.post("/analytics", status_code=status.HTTP_204_NO_CONTENT)
def analytics(data: AnalyticsEventIn, request: Request, db: Session = Depends(get_db)):
    """Ingesta anónima de tráfico. La landing ignora la respuesta."""

    analytics_service.ingest_event(db, data, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

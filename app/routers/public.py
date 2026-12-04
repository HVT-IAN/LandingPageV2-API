from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from sqlalchemy.orm import Session

from .. import analytics_service, content_service
from ..database import get_db
from ..schemas import AnalyticsEventIn, ContactIn
from ..services import send_contact_email

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/landing")
def landing(db: Session = Depends(get_db)):
    return content_service.landing_payload(db)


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

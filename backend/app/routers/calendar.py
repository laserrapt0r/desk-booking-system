"""Eigene Buchungen im Kalenderprogramm: einzeln als Datei oder als Abo über einen geheimen Link."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from .. import security, settings_service
from ..db import get_db
from ..deps import get_current_user
from ..i18n import mail_language, tr, use_language
from ..models import Booking, Desk, Floor, Room, User
from ..services.booking_rules import STATUS_ACTIVE
from ..services.calendar import calendar_text

router = APIRouter(prefix="/api")


def _calendar(text: str, filename: str) -> Response:
    return Response(text, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/bookings/{booking_id}/calendar")
def booking_calendar(booking_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    booking = db.get(Booking, booking_id)
    if booking is None or booking.status != STATUS_ACTIVE or user.id not in (booking.user_id, booking.booked_by_id):
        raise HTTPException(status_code=404, detail=tr("Buchung nicht gefunden."))
    return _calendar(calendar_text([booking], settings_service.app_name(settings_service.get_all(db))), f"booking-{booking_id}.ics")


def _ensure_enabled(db: Session) -> None:
    if not settings_service.get(db, "calendar.feed_enabled"):
        raise HTTPException(status_code=404, detail=tr("Kalender-Abos sind ausgeschaltet."))


@router.get("/me/calendar")
def calendar_state(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"enabled": bool(settings_service.get(db, "calendar.feed_enabled")), "active": user.calendar_token is not None}


@router.post("/me/calendar")
def create_calendar_link(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Neuer Link; ein bisheriger gilt nicht mehr. Gespeichert wird nur der Hash."""
    _ensure_enabled(db)
    token = secrets.token_urlsafe(32)
    user.calendar_token = security.token_hash(token)
    return {"path": f"/api/calendar/{token}.ics"}


@router.delete("/me/calendar")
def delete_calendar_link(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.calendar_token = None
    return {"ok": True}


@router.get("/calendar/{token}.ics")
def calendar_feed(token: str, db: Session = Depends(get_db)):
    """Öffentlich, das Geheimnis steckt im Link: die eigenen Buchungen der Person, nichts über andere."""
    _ensure_enabled(db)
    user = db.scalar(select(User).where(User.calendar_token == security.token_hash(token), User.is_active.is_(True)))
    if user is None:
        raise HTTPException(status_code=404, detail=tr("Dieser Kalenderlink gilt nicht mehr."))
    bookings = db.scalars(select(Booking).where(Booking.user_id == user.id, Booking.status == STATUS_ACTIVE)
                          .order_by(Booking.start_at)
                          # In EINER Abfrage: Sonst kann der Bereich zwischendurch gelöscht werden
                          .options(joinedload(Booking.desk).joinedload(Desk.room).joinedload(Room.floor)
                                   .joinedload(Floor.location))).unique().all()
    with use_language(mail_language(db, user.preferred_language)):
        return _calendar(calendar_text(bookings, settings_service.app_name(settings_service.get_all(db))), "bookings.ics")

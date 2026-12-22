"""Administration: Dashboard-Kennzahlen und Buchungsübersicht."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import config, geometry, security
from ...db import get_db
from ...deps import require_any_admin_perm, require_perms
from ...models import Booking, Desk, Room, User
from ...services.booking_rules import STATUS_ACTIVE

router = APIRouter()


# --- Dashboard --------------------------------------------------------------

@router.get("/stats")
def stats(db: Session = Depends(get_db), _: User = Depends(require_any_admin_perm)):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "users": db.scalar(select(func.count(User.id))),
        "rooms": db.scalar(select(func.count(Room.id)).where(Room.is_active.is_(True))),
        "desks": db.scalar(select(func.count(Desk.id)).where(Desk.is_active.is_(True))),
        "bookings_today": db.scalar(
            select(func.count(Booking.id)).where(
                Booking.status == STATUS_ACTIVE,
                Booking.start_at < today.replace(hour=23, minute=59),
                Booking.end_at > today,
            )
        ),
        "permissions_catalog": security.PERMISSIONS,
    }


# --- Buchungsübersicht ------------------------------------------------------

@router.get("/bookings")
def all_bookings(
    start: date,
    end: date,
    db: Session = Depends(get_db),
    _: User = Depends(require_perms("admin.rooms")),
):
    """Alle Buchungen aller Personen im gewählten Zeitraum. Rückblick höchstens
    BOOKING_RETENTION_DAYS Tage – ältere Buchungen sind endgültig gelöscht."""
    earliest = date.today() - timedelta(days=config.BOOKING_RETENTION_DAYS)
    if start < earliest:
        start = earliest
    if end < start:
        raise HTTPException(status_code=422, detail="Das Ende der Datumsspanne liegt vor dem Beginn.")
    if end == date.max:  # der Folgetag wäre nicht mehr darstellbar
        raise HTTPException(status_code=422, detail="Das Ende der Datumsspanne liegt zu weit in der Zukunft.")
    window_start = datetime.combine(start, time.min)
    window_end = datetime.combine(end, time.min) + timedelta(days=1)
    bookings = db.scalars(
        select(Booking)
        .where(Booking.start_at < window_end, Booking.end_at > window_start)
        .order_by(Booking.start_at, Booking.id)
    ).all()

    def entry(b: Booking) -> dict:
        desk = b.desk
        room = desk.room if desk else None
        return {
            "id": b.id,
            "start": b.start_at.isoformat(),
            "end": b.end_at.isoformat(),
            "is_full_day": b.is_full_day,
            "status": b.status,
            "desk_name": desk.name if desk else "–",
            "area_name": room.name if room else "–",
            "area_number": room.room_number if room else "",
            "zimmer": geometry.zimmer_label_for_desk(desk) if desk else "",
            "booked_for": b.booked_for_label(),
            "booked_by": b.booked_by.display_name if b.booked_by else "–",
        }

    return {
        "earliest": earliest.isoformat(),
        "retention_days": config.BOOKING_RETENTION_DAYS,
        "bookings": [entry(b) for b in bookings],
    }

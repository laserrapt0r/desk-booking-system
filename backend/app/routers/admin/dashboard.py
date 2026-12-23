"""Administration: Dashboard-Kennzahlen und Buchungsübersicht."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased, joinedload

from ... import clock, config, geometry, security
from ...db import get_db
from ...deps import require_any_admin_perm, require_perms
from ...i18n import tr
from ...models import Booking, Desk, Room, User
from ...services.booking_rules import STATUS_ACTIVE

router = APIRouter()


# --- Dashboard --------------------------------------------------------------

@router.get("/stats")
def stats(db: Session = Depends(get_db), _: User = Depends(require_any_admin_perm)):
    return {
        "users": db.scalar(select(func.count(User.id))),
        "rooms": db.scalar(select(func.count(Room.id)).where(Room.is_active.is_(True))),
        "desks": db.scalar(select(func.count(Desk.id)).where(Desk.is_active.is_(True))),
        "bookings_today": db.scalar(
            select(func.count(Booking.id)).where(
                Booking.status == STATUS_ACTIVE,
                Booking.start_at < clock.booking_now(db, lambda now: clock.midnight(now) + timedelta(days=1)),
                Booking.end_at > clock.booking_now(db, clock.midnight),
            )
        ),
        "permissions_catalog": security.permissions_catalog(),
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
    earliest = min(clock.now_in(zone) for zone in clock.zones(db)).date() - timedelta(days=config.BOOKING_RETENTION_DAYS)
    if start < earliest:
        start = earliest
    if end < start:
        raise HTTPException(status_code=422, detail=tr("Das Ende der Datumsspanne liegt vor dem Beginn."))
    if end == date.max:  # der Folgetag wäre nicht mehr darstellbar
        raise HTTPException(status_code=422, detail=tr("Das Ende der Datumsspanne liegt zu weit in der Zukunft."))
    window_start = datetime.combine(start, time.min)
    window_end = datetime.combine(end, time.min) + timedelta(days=1)
    # Nur die benötigten Spalten statt vollständiger Objekte laden und das Zimmer je
    # Tisch einmal bestimmen: Der Zeitraum kann zehntausende Buchungen umfassen
    booked_for, booked_by = aliased(User), aliased(User)
    rows = db.execute(
        select(Booking.id, Booking.start_at, Booking.end_at, Booking.is_full_day, Booking.status,
               Booking.desk_id, Booking.external_name,
               booked_for.display_name.label("user_name"), booked_by.display_name.label("booker_name"))
        .outerjoin(booked_for, Booking.user_id == booked_for.id)
        .outerjoin(booked_by, Booking.booked_by_id == booked_by.id)
        .where(Booking.start_at < window_end, Booking.end_at > window_start)
        .order_by(Booking.start_at, Booking.id)
    ).all()
    desks, now = {}, {}
    for desk in db.scalars(select(Desk).options(joinedload(Desk.room))):
        now[desk.id] = clock.room_now(desk.room)
        desks[desk.id] = {
            "timezone": clock.zone_name(desk.room),
            "desk_name": desk.name,
            "area_name": desk.room.name,
            "area_number": desk.room.room_number,
            "zimmer": geometry.zimmer_label_for_desk(desk),
        }

    def entry(b) -> dict:
        return {
            "id": b.id,
            "start": b.start_at.isoformat(),
            "end": b.end_at.isoformat(),
            "is_full_day": b.is_full_day,
            "status": b.status,
            "can_cancel": b.status == STATUS_ACTIVE and b.end_at > now[b.desk_id],
            **desks[b.desk_id],
            "booked_for": b.external_name or b.user_name or tr("Unbekannt"),
            "booked_by": b.booker_name or "–",
        }

    return {
        "earliest": earliest.isoformat(),
        "retention_days": config.BOOKING_RETENTION_DAYS,
        # Ein zwischen beiden Abfragen gelöschter Tisch hat auch seine Buchungen verloren
        "bookings": [entry(b) for b in rows if b.desk_id in desks],
    }

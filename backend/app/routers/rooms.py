"""Räume und Verfügbarkeiten für die Buchungsoberfläche."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import settings_service
from ..db import get_db
from ..deps import get_current_user
from ..models import Booking, Desk, ParameterValue, Room, User

router = APIRouter(prefix="/api")


def desk_params(db: Session, desk_id: int) -> dict[str, str]:
    values = db.scalars(select(ParameterValue).where(ParameterValue.desk_id == desk_id))
    return {v.definition.name: v.value for v in values if v.definition}


def room_params(db: Session, room_id: int) -> dict[str, str]:
    values = db.scalars(select(ParameterValue).where(ParameterValue.room_id == room_id))
    return {v.definition.name: v.value for v in values if v.definition}


@router.get("/rooms")
def list_rooms(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rooms = db.scalars(select(Room).where(Room.is_active.is_(True)).order_by(Room.room_number)).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "room_number": r.room_number,
            "description": r.description,
            "layout": r.layout or {"width": 1000, "height": 600, "elements": []},
            "params": room_params(db, r.id),
            "desks": [
                {
                    "id": d.id,
                    "name": d.name,
                    "x": d.x, "y": d.y, "w": d.w, "h": d.h,
                    "rotation": d.rotation,
                    "color": d.color,
                    "params": desk_params(db, d.id),
                }
                for d in sorted(r.desks, key=lambda d: d.name)
                if d.is_active
            ],
        }
        for r in rooms
    ]


def validate_date_in_range(db: Session, day: date, *, for_booking: bool) -> None:
    cfg = settings_service.get_all(db)
    today = date.today()
    horizon = today + timedelta(days=int(cfg["booking.horizon_days"]))
    if day > horizon:
        raise HTTPException(
            status_code=422,
            detail=f"Buchungen sind nur bis {horizon.strftime('%d.%m.%Y')} im Voraus möglich.",
        )
    if day < today:
        if for_booking:
            raise HTTPException(status_code=422, detail="Buchungen in der Vergangenheit sind nicht möglich.")
        if not cfg["booking.history_enabled"]:
            raise HTTPException(status_code=422, detail="Die Vergangenheitsansicht ist deaktiviert.")


@router.get("/availability")
def availability(
    day: date = Query(alias="date"),
    room_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Buchungen aller Schreibtische für einen Tag (für Plan- und Listenansicht)."""
    validate_date_in_range(db, day, for_booking=False)
    cfg = settings_service.get_all(db)
    show_booker = bool(cfg["booking.show_booker"])
    is_admin = user.has_any_admin_perm()

    day_start = datetime.combine(day, time.min)
    day_end = day_start + timedelta(days=1)
    q = (
        select(Booking)
        .join(Desk, Booking.desk_id == Desk.id)
        .where(
            Booking.status == "active",
            Booking.start_at < day_end,
            Booking.end_at > day_start,
        )
    )
    if room_id is not None:
        q = q.where(Desk.room_id == room_id)

    result: dict[int, list[dict]] = {}
    for b in db.scalars(q):
        mine = user.id in (b.user_id, b.booked_by_id)
        can_cancel = mine or is_admin
        label = None
        if show_booker or mine or is_admin:
            label = b.booked_for_label()
        result.setdefault(b.desk_id, []).append(
            {
                "id": b.id if can_cancel else None,
                "start": b.start_at.isoformat(),
                "end": b.end_at.isoformat(),
                "is_full_day": b.is_full_day,
                "booked_for": label,
                "mine": mine,
                "can_cancel": can_cancel,
            }
        )
    return {"date": day.isoformat(), "bookings": result}

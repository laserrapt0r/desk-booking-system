"""Räume, Verfügbarkeiten und Freie-Zimmer-Liste für die Buchungsoberfläche."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import roomio, settings_service
from ..db import get_db
from ..deps import get_current_user
from ..models import Booking, Desk, ParameterDefinition, ParameterValue, Room, User

router = APIRouter(prefix="/api")


def desk_params(db: Session, desk_id: int) -> dict[str, str]:
    values = db.scalars(select(ParameterValue).where(ParameterValue.desk_id == desk_id))
    return {v.definition.name: v.value for v in values if v.definition}


def room_params(db: Session, room_id: int) -> dict[str, str]:
    values = db.scalars(select(ParameterValue).where(ParameterValue.room_id == room_id))
    return {v.definition.name: v.value for v in values if v.definition}


def _desk_public(db: Session, d, show_booker: bool, is_admin: bool) -> dict:
    assigned = None
    if d.assigned_user_id:
        if show_booker or is_admin:
            assigned = d.assigned_user.display_name if d.assigned_user else "fest vergeben"
        else:
            assigned = "fest vergeben"
    return {
        "id": d.id,
        "name": d.name,
        "is_active": d.is_active,
        "desk_type": d.desk_type or "desk",
        "x": d.x, "y": d.y, "w": d.w, "h": d.h,
        "rotation": d.rotation,
        "color": d.color,
        "assigned_to": assigned,
        "params": desk_params(db, d.id),
    }


@router.get("/rooms")
def list_rooms(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cfg = settings_service.get_all(db)
    show_booker = bool(cfg["booking.show_booker"])
    is_admin = user.has_any_admin_perm()
    rooms = db.scalars(select(Room).where(Room.is_active.is_(True))).all()
    # Sortierung: Standort → Stockwerk → Reihenfolge im Stockwerk
    rooms.sort(key=lambda r: (
        r.floor.location.sort_order if r.floor and r.floor.location else 999,
        r.floor.location.name if r.floor and r.floor.location else "",
        r.floor.sort_order if r.floor else 999,
        r.floor.name if r.floor else "",
        r.sort_order or 0,
        r.room_number,
    ))
    return [
        {
            "id": r.id,
            "name": r.name,
            "room_number": r.room_number,
            "description": r.description,
            "location": r.floor.location.name if r.floor and r.floor.location else "",
            "floor": r.floor.name if r.floor else "",
            "layout": r.layout or {"width": 1000, "height": 600, "elements": []},
            "params": room_params(db, r.id),
            # Auch deaktivierte ("nicht buchbare") Tische mitliefern: Sie werden
            # im Plan angezeigt, sind aber nicht anwählbar/buchbar
            "desks": [
                _desk_public(db, d, show_booker, is_admin)
                for d in sorted(r.desks, key=lambda d: d.name)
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


@router.get("/parameters")
def list_parameters(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Parameterkatalog für Filter-UI und Anzeige (alle angemeldeten Benutzer)."""
    return [
        {"id": p.id, "name": p.name, "applies_to": p.applies_to, "value_type": p.value_type}
        for p in db.scalars(select(ParameterDefinition).order_by(ParameterDefinition.name))
    ]


def _parse_filters(db: Session, raw_filters: list[str]) -> tuple[list, list]:
    """Zerlegt Filter der Form "Name" oder "Name=Wert" in Desk- und Raum-Filter."""
    defs = {p.name: p for p in db.scalars(select(ParameterDefinition))}
    desk_filters, area_filters = [], []
    for raw in raw_filters:
        name, _, value = raw.partition("=")
        definition = defs.get(name.strip())
        if definition is None:
            raise HTTPException(status_code=422, detail=f"Unbekannter Filter-Parameter: '{name}'")
        value = value.strip()
        if not value:
            value = "true" if definition.value_type == "bool" else "1"
        target = desk_filters if definition.applies_to in ("desk", "both") else area_filters
        target.append((definition, value))
        if definition.applies_to == "both":
            area_filters.append((definition, value))
    return desk_filters, area_filters


def _matches(params: dict[str, str], filters: list) -> bool:
    for definition, value in filters:
        actual = params.get(definition.name, "")
        if definition.value_type == "int":
            try:
                if int(actual or 0) < int(value):
                    return False
            except ValueError:
                return False
        elif definition.value_type == "bool":
            wanted = value.lower() in ("true", "1", "ja")
            if (actual == "true") != wanted:
                return False
        else:
            if actual != value:
                return False
    return True


@router.get("/free-rooms")
def free_rooms(
    day: date = Query(alias="date"),
    start_hour: int | None = Query(default=None, ge=0, le=23),
    end_hour: int | None = Query(default=None, ge=1, le=24),
    filters: list[str] = Query(default=[], alias="filter"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Liste freier Zimmer für einen Tag (optional Stundenfenster), filterbar nach
    Ausstattungsparametern von Schreibtischen und Bereichen (z. B. "Höhenverstellbar",
    "Anzahl Bildschirme=2")."""
    validate_date_in_range(db, day, for_booking=False)
    desk_filters, area_filters = _parse_filters(db, filters)

    if start_hour is not None and end_hour is not None and end_hour > start_hour:
        interval_start = datetime.combine(day, time(hour=start_hour))
        interval_end = datetime.combine(day, time.min) + timedelta(hours=end_hour)
    else:
        interval_start = datetime.combine(day, time.min)
        interval_end = interval_start + timedelta(days=1)

    booked_desk_ids = set(
        db.scalars(
            select(Booking.desk_id).where(
                Booking.status == "active",
                Booking.start_at < interval_end,
                Booking.end_at > interval_start,
            )
        )
    )

    results = []
    for area in db.scalars(select(Room).where(Room.is_active.is_(True)).order_by(Room.room_number)):
        if area_filters and not _matches(room_params(db, area.id), area_filters):
            continue
        active_desks = [d for d in area.desks if d.is_active]
        for zimmer in roomio.room_rects(area.layout or {}):
            desks_in_zimmer = [
                d for d in active_desks
                if roomio.center_in_any_room({"elements": [zimmer]}, d.x, d.y, d.w, d.h)
            ]
            if not desks_in_zimmer:
                continue
            # Fest zugewiesene Plätze sind nicht frei buchbar
            bookable = [d for d in desks_in_zimmer if d.assigned_user_id is None]
            matching = [d for d in bookable if _matches(desk_params(db, d.id), desk_filters)]
            free = [d for d in matching if d.id not in booked_desk_ids]
            if not free:
                continue
            results.append(
                {
                    "area_id": area.id,
                    "area_name": area.name,
                    "area_number": area.room_number,
                    "location": area.floor.location.name if area.floor and area.floor.location else "",
                    "floor": area.floor.name if area.floor else "",
                    "zimmer": zimmer.get("text") or "Zimmer",
                    "room_number": zimmer.get("room_number", ""),
                    "beamer": bool(zimmer.get("beamer")),
                    "desks_total": len(desks_in_zimmer),
                    "desks_free": len(free),
                    "free_desks": [
                        {"id": d.id, "name": d.name, "desk_type": d.desk_type or "desk",
                         "params": desk_params(db, d.id)}
                        for d in sorted(free, key=lambda d: d.name)
                    ],
                }
            )
    return {"date": day.isoformat(), "rooms": results}

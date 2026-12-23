"""Räume, Verfügbarkeiten und Freie-Zimmer-Liste für die Buchungsoberfläche."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import clock, geometry, settings_service
from ..db import get_db
from ..deps import get_current_user
from ..i18n import tr
from ..models import Booking, Desk, Floor, ParameterDefinition, Room, User
from ..services.booking_rules import STATUS_ACTIVE, validate_date_in_range
from ..services.parameters import params_for_desks, params_for_rooms
from ..services.rooms import layout_or_default, location_floor_names, room_sort_key

router = APIRouter(prefix="/api")


def _desk_public(d: Desk, params: dict[str, str], show_booker: bool, is_admin: bool) -> dict:
    name_visible = (show_booker or is_admin) and d.assigned_user
    return {
        "id": d.id,
        "name": d.name,
        "is_active": d.is_active,
        "desk_type": d.desk_type or "desk",
        **geometry.desk_box(d),
        "color": d.color,
        "is_assigned": d.assigned_user_id is not None,
        "assigned_to": d.assigned_user.display_name if name_visible else None,
        "params": params,
    }


@router.get("/rooms")
def list_rooms(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cfg = settings_service.get_all(db)
    show_booker = bool(cfg["booking.show_booker"])
    is_admin = user.has_perm("admin.rooms")  # Buchungsverwaltung
    rooms = sorted(db.scalars(select(Room).where(Room.is_active.is_(True))).all(), key=room_sort_key)
    desk_params = params_for_desks(db, [d.id for r in rooms for d in r.desks])
    area_params = params_for_rooms(db, [r.id for r in rooms])
    result = []
    for r in rooms:
        location, floor = location_floor_names(r)
        result.append({
            "id": r.id,
            "name": r.name,
            "room_number": r.room_number,
            "description": r.description,
            "location": location,
            "floor": floor,
            "location_id": r.floor.location_id if r.floor else None,
            "timezone": clock.zone_name(r),
            "layout": layout_or_default(r),
            "params": area_params[r.id],
            # Auch deaktivierte ("nicht buchbare") Tische mitliefern: Sie werden
            # im Plan angezeigt, sind aber nicht anwählbar/buchbar
            "desks": [
                _desk_public(d, desk_params[d.id], show_booker, is_admin)
                for d in sorted(r.desks, key=lambda d: d.name)
            ],
        })
    return JSONResponse(result)  # hier umwandeln, nicht von FastAPI: Das liefe im Event-Loop und hielte alle auf


@router.get("/availability")
def availability(
    day: date = Query(alias="date"),
    room_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Buchungen aller Schreibtische für einen Tag (für Plan- und Listenansicht)."""
    cfg = settings_service.get_all(db)
    validate_date_in_range(db, day, for_booking=False, room=db.get(Room, room_id) if room_id else None, cfg=cfg)
    show_booker = bool(cfg["booking.show_booker"])
    is_admin = user.has_perm("admin.rooms")  # Buchungsverwaltung

    day_start = datetime.combine(day, time.min)
    day_end = day_start + timedelta(days=1)
    q = (
        select(Booking)
        .join(Desk, Booking.desk_id == Desk.id)
        .where(
            Booking.status == STATUS_ACTIVE,
            Booking.start_at < day_end,
            Booking.end_at > day_start,
        )
        .options(selectinload(Booking.desk).selectinload(Desk.room).selectinload(Room.floor).selectinload(Floor.location))
    )
    if room_id is not None:
        q = q.where(Desk.room_id == room_id)

    result: dict[int, list[dict]] = {}
    for b in db.scalars(q):
        mine = user.id in (b.user_id, b.booked_by_id)
        can_cancel = (mine or is_admin) and b.end_at > clock.room_now(b.desk.room)  # Beendetes bleibt, wie es war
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
        # Namen und Werte dürfen selbst "=" enthalten: der längste bekannte Name gilt
        cuts = [raw, *(raw[:i] for i in range(len(raw) - 1, -1, -1) if raw[i] == "=")]
        name = next((cut for cut in cuts if cut.strip() in defs), cuts[-1])
        value = raw[len(name) + 1:]
        definition = defs.get(name.strip())
        if definition is None:
            raise HTTPException(status_code=422, detail=tr("Unbekannter Filter-Parameter: '{name}'", name=name))
        value = value.strip()
        if not value:
            value = "true" if definition.value_type == "bool" else "1"
        target = desk_filters if definition.applies_to in ("desk", "both") else area_filters
        target.append((definition, value))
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
    cfg = settings_service.get_all(db)
    validate_date_in_range(db, day, for_booking=False, cfg=cfg)
    desk_filters, area_filters = _parse_filters(db, filters)

    if (start_hour, end_hour) != (None, None):
        if start_hour is None or end_hour is None or end_hour <= start_hour:
            raise HTTPException(status_code=422, detail=tr("Das Ende muss nach dem Beginn liegen."))
        interval_start = datetime.combine(day, time(hour=start_hour))
        interval_end = datetime.combine(day, time.min) + timedelta(hours=end_hour)
    else:
        interval_start = datetime.combine(day, time.min)
        interval_end = interval_start + timedelta(days=1)

    booked_desk_ids = set(
        db.scalars(
            select(Booking.desk_id).where(
                Booking.status == STATUS_ACTIVE,
                Booking.start_at < interval_end,
                Booking.end_at > interval_start,
            )
        )
    )

    areas = db.scalars(select(Room).where(Room.is_active.is_(True)).order_by(Room.room_number)).all()
    area_params = params_for_rooms(db, [a.id for a in areas])
    desk_params = params_for_desks(db, [d.id for a in areas for d in a.desks if d.is_active])

    results = []
    for area in areas:
        today = clock.room_now(area).date()  # Standorte haben nicht immer denselben Tag
        if day > today + timedelta(days=cfg["booking.horizon_days"]) or (
                day < today and not cfg["booking.history_enabled"]):
            continue
        if area_filters and not _matches(area_params[area.id], area_filters):
            continue
        active_desks = [d for d in area.desks if d.is_active]
        location, floor = location_floor_names(area)
        for zimmer in geometry.room_rects(area.layout):
            desks_in_zimmer = [
                d for d in active_desks
                if geometry.point_in_zimmer(zimmer, *geometry.center(d.x, d.y, d.w, d.h))
            ]
            if not desks_in_zimmer:
                continue
            # Fest zugewiesene Plätze sind nicht frei buchbar
            bookable = [d for d in desks_in_zimmer if d.assigned_user_id is None]
            # Merkmale mit Geltung „Beides“: Angabe am Tisch, ersatzweise die des Bereichs
            matching = [d for d in bookable if _matches(
                {**area_params[area.id], **{k: v for k, v in desk_params[d.id].items() if v}}, desk_filters)]
            free = [d for d in matching if d.id not in booked_desk_ids]
            if not free:
                continue
            results.append(
                {
                    "area_id": area.id,
                    "area_name": area.name,
                    "area_number": area.room_number,
                    "location": location,
                    "floor": floor,
                    "zimmer": zimmer.get("text") or tr("Zimmer"),
                    "room_number": zimmer.get("room_number", ""),
                    "beamer": bool(zimmer.get("beamer")),
                    "desks_total": len(desks_in_zimmer),
                    "desks_free": len(free),
                    "free_desks": [
                        {"id": d.id, "name": d.name, "desk_type": d.desk_type or "desk",
                         "params": desk_params[d.id]}
                        for d in sorted(free, key=lambda d: d.name)
                    ],
                }
            )
    return {"date": day.isoformat(), "rooms": results}

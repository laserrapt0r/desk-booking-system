"""Auslastung je Bereich: Anteil der buchbaren Tische, die an einem Arbeitstag gebucht sind.
Bewusst nur Anzahlen – keine Personen, auch nicht mittelbar über einzelne Tische."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from .. import settings_service
from ..holidays import holidays_between
from ..models import Booking, Desk, Room
from .booking_rules import STATUS_ACTIVE


def _percent(booked: int, capacity: int) -> float | None:
    return round(100 * booked / capacity, 1) if capacity else None


def occupancy(db: Session, start: date, end: date) -> dict:
    """Arbeitstage sind Montag bis Freitag ohne die Feiertage des Standorts. Es zählt der heutige
    Bestand an Tischen; feste Arbeitsplätze und deaktivierte Tische bleiben außen vor."""
    cfg = settings_service.get_all(db)
    bookable = (Desk.is_active.is_(True), Desk.assigned_user_id.is_(None))
    capacity = dict(db.execute(select(Desk.room_id, func.count()).where(*bookable).group_by(Desk.room_id)).tuples().all())
    day = cast(Booking.start_at, Date)
    booked: dict[tuple[int, date], int] = {(room_id, d): n for room_id, d, n in db.execute(
        select(Desk.room_id, day, func.count(func.distinct(Desk.id)))
        .join(Booking, Booking.desk_id == Desk.id)
        .where(*bookable, Booking.status == STATUS_ACTIVE,
               Booking.start_at >= datetime.combine(start, time.min),
               Booking.start_at < datetime.combine(end, time.min) + timedelta(days=1))
        .group_by(Desk.room_id, day))}

    weekdays = [d for d in (start + timedelta(days=n) for n in range((end - start).days + 1)) if d.weekday() < 5]
    workdays: dict[tuple[str, str], list[date]] = {}
    areas = []
    for room in db.scalars(select(Room).where(Room.is_active.is_(True)).order_by(Room.sort_order, Room.name)):
        desks = capacity.get(room.id, 0)
        if not desks:
            continue
        location = room.floor.location if room.floor else None
        place = (location.country, location.region) if location else ("", "")
        if place not in workdays:
            free = {h["date"] for h in holidays_between(start, end, cfg, *place)}
            workdays[place] = [d for d in weekdays if d.isoformat() not in free]
        days = workdays[place]
        counts = {d: booked.get((room.id, d), 0) for d in days}
        per_weekday: dict[int, list[int]] = defaultdict(list)
        for d, n in counts.items():
            per_weekday[d.weekday()].append(n)
        peak = max(counts, key=lambda d: counts[d], default=None)
        areas.append({
            "location": location.name if location else "",
            "floor": room.floor.name if room.floor else "",
            "name": room.name,
            "number": room.room_number,
            "desks": desks,
            "days": len(days),
            "average": _percent(sum(counts.values()), desks * len(days)),
            "weekdays": [_percent(sum(per_weekday[w]), desks * len(per_weekday[w])) for w in range(5)],
            "peak": {"date": peak.isoformat(), "percent": _percent(counts[peak], desks)} if peak and counts[peak] else None,
        })
    return {"start": start.isoformat(), "end": end.isoformat(), "areas": areas}

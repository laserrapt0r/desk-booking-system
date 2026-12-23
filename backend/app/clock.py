"""Ortszeit: Buchungen stehen als Uhrzeit des Standorts in der Datenbank (8:00 heißt 8:00 vor
Ort). Was dort gerade „jetzt“ und „heute“ ist, bestimmt die Zeitzone des Standorts; ohne
eigene Angabe gilt die der Installation (config.TIMEZONE).

Technische Zeiten (Sitzungen, Sperren, Anlagedatum) bleiben in der Zeit der Installation."""
import logging
from collections.abc import Callable
from datetime import UTC, datetime, time
from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones

from sqlalchemy import ColumnElement, case, select
from sqlalchemy.orm import Session

from . import config
from .holidays import check_region
from .i18n import tr
from .models import Booking, Desk, Floor, Location, Room

log = logging.getLogger(__name__)
_NAMES = available_timezones() - {"localtime", "Factory"}  # Einträge des Systems, keine Orte


def utcnow() -> datetime:
    return datetime.now(UTC)


@lru_cache
def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (KeyError, OSError, ValueError):  # z. B. aus der Zeitzonendatenbank entfernt
        log.error("Unbekannte Zeitzone '%s' – es gilt %s.", name, config.TIMEZONE)
        return ZoneInfo(config.TIMEZONE)


def check_place(country: str, region: str, timezone: str) -> None:
    """ValueError bei unbekanntem Land, unbekannter Region oder Zeitzone."""
    check_region(country, region)
    if timezone and timezone not in _NAMES:
        raise ValueError(tr("Unbekannte Zeitzone: {zone}", zone=timezone))


def now_in(zone: str, instant: datetime | None = None) -> datetime:
    """Uhrzeit in einer Zeitzone (jetzt bzw. zu einem Zeitpunkt), ohne Zonenangabe (wie Booking.start_at)."""
    return (instant or utcnow()).astimezone(_zone(zone or config.TIMEZONE)).replace(tzinfo=None)


def same_time(zone: str, candidates: set[str]) -> str | None:
    """Die Zone aus `candidates`, in der es gerade so spät ist wie in `zone` (Angabe eines Browsers)."""
    if zone not in _NAMES:
        return None
    instant = utcnow()
    here = now_in(zone, instant)
    return next((c for c in sorted(candidates, key=lambda c: c != zone) if now_in(c, instant) == here), None)


def to_utc(local: datetime, zone: str) -> datetime:
    """Zeitpunkt einer Ortszeit ohne Zonenangabe (wie Booking.start_at)."""
    return local.replace(tzinfo=_zone(zone or config.TIMEZONE)).astimezone(UTC)


def midnight(moment: datetime) -> datetime:
    return datetime.combine(moment.date(), time.min)


def zone_name(room: Room | None) -> str:
    location = room.floor.location if room is not None and room.floor else None
    return (location.timezone if location else "") or config.TIMEZONE


def room_now(room: Room | None) -> datetime:
    return now_in(zone_name(room))


def zones(db: Session) -> set[str]:
    """Alle verwendeten Zeitzonen."""
    return {config.TIMEZONE, *db.scalars(select(Location.timezone).where(Location.timezone != "").distinct())}


def booking_now(db: Session, moment: Callable[[datetime], datetime] = lambda now: now) -> datetime | ColumnElement:
    """`moment(jetzt)` am Standort der jeweiligen Buchung, zum Vergleich mit Booking.start_at/end_at
    in Abfragen. Gilt überall dieselbe Zeit, ist es ein einfacher Wert."""
    instant = utcnow()  # für alle Zonen derselbe, sonst wären gleiche Zonen nicht als gleich erkennbar
    default = moment(now_in(config.TIMEZONE, instant))
    others = {zone: moment(now_in(zone, instant)) for zone in zones(db)}
    others = {zone: value for zone, value in others.items() if value != default}
    if not others:
        return default
    return (
        select(case(others, value=Location.timezone, else_=default))
        .select_from(Desk).join(Room, Desk.room_id == Room.id)
        .outerjoin(Floor, Room.floor_id == Floor.id).outerjoin(Location, Floor.location_id == Location.id)
        .where(Desk.id == Booking.desk_id).correlate(Booking).scalar_subquery()
    )

"""Buchungen als Kalender (iCalendar, RFC 5545): Uhrzeiten in UTC, damit jeder Kalender sie ohne
eigene Zeitzonendaten richtig anzeigt; ganztägige Buchungen als reines Datum."""
from collections.abc import Iterable
from datetime import UTC, datetime

from .. import clock, config, geometry
from ..i18n import tr
from ..models import Booking


def _text(value: str) -> str:
    """Freitext maskieren; Steuerzeichen könnten sonst eigene Zeilen einschleusen."""
    value = value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return "".join(c if c.isprintable() else " " for c in value)


def _fold(line: str) -> str:
    """Zeilen auf 75 Bytes umbrechen, ohne ein Zeichen zu zerteilen."""
    parts, size = [""], 0
    for char in line:
        length = len(char.encode())
        if size + length > 75:
            parts.append(" ")
            size = 1
        parts[-1] += char
        size += length
    return "\r\n".join(parts)


def _utc(local: datetime, zone: str) -> str:
    return clock.to_utc(local, zone).strftime("%Y%m%dT%H%M%SZ")


def _event(booking: Booking, now: str) -> list[str]:
    room = booking.desk.room
    zone = clock.zone_name(room)
    zimmer = geometry.zimmer_label_for_desk(booking.desk)
    title = tr("Schreibtisch {desk}", desk=booking.desk.name)
    place = [room.floor.location.name, room.floor.name] if room.floor else []
    if booking.is_full_day:
        times = [f"DTSTART;VALUE=DATE:{booking.start_at:%Y%m%d}", f"DTEND;VALUE=DATE:{booking.end_at:%Y%m%d}"]
    else:
        start, end = _utc(booking.start_at, zone), _utc(booking.end_at, zone)
        # Die bei der Umstellung auf Sommerzeit ausgefallene Stunde hat keine Dauer: ohne Ende (RFC 5545, 3.6.1)
        times = [f"DTSTART:{start}", *([f"DTEND:{end}"] if end > start else [])]
    return [
        "BEGIN:VEVENT",
        f"UID:booking-{booking.id}-{booking.created_at:%Y%m%d%H%M%S}@shared-desk",
        f"DTSTAMP:{now}",
        *times,
        f"SUMMARY:{_text(title)}",
        f"LOCATION:{_text(', '.join([*place, room.name, *([zimmer] if zimmer else [])]))}",
        "TRANSP:TRANSPARENT",  # Platz gebucht heißt nicht: für Termine belegt
        "END:VEVENT",
    ]


# Ein Kalender braucht mindestens einen Bestandteil; ohne Buchungen steht hier nur die Zeitzone
_EMPTY = ["BEGIN:VTIMEZONE", "TZID:UTC", "BEGIN:STANDARD", "DTSTART:19700101T000000",
          "TZOFFSETFROM:+0000", "TZOFFSETTO:+0000", "END:STANDARD", "END:VTIMEZONE"]


def calendar_text(bookings: Iterable[Booking], name: str) -> str:
    now = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//Shared Desk//{config.APP_VERSION}//EN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{_text(name)}", "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        *([line for booking in bookings for line in _event(booking, now)] or _EMPTY),
        "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"

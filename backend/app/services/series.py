"""Serienbuchungen: derselbe Tisch zur selben Zeit an mehreren Tagen. Jeder Termin ist eine
gewöhnliche Buchung mit allen Regeln; nicht buchbare Tage entfallen und werden gemeldet."""
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..holidays import holidays_between
from ..i18n import tr
from ..models import Booking, User
from .booking_rules import STATUS_ACTIVE, cancel_booking, validate_date_in_range
from .bookings import BookingPayload, add_booking, check_request, free_window


class SeriesPayload(BookingPayload):
    """`date` ist der erste mögliche Tag, `until` der letzte."""
    until: date
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)  # 0 = Montag
    every_weeks: Literal[1, 2, 3, 4] = 1
    skip_holidays: bool = True
    preview: bool = False  # nur zeigen, welche Termine möglich sind

    @model_validator(mode="after")
    def check_until(self):
        if self.until < self.date:
            raise ValueError(tr("Das Ende der Serie liegt vor dem Beginn."))
        return self


def _days(payload: SeriesPayload) -> list[date]:
    """Termine; gezählt wird in Kalenderwochen ab der Woche des ersten Tags."""
    monday = payload.date - timedelta(days=payload.date.weekday())
    days = (payload.date + timedelta(days=n) for n in range((payload.until - payload.date).days + 1))
    return [d for d in days if d.weekday() in payload.weekdays and (d - monday).days // 7 % payload.every_weeks == 0]


def create_series(db: Session, payload: SeriesPayload, actor: User) -> dict:
    """Bucht alle möglichen Termine. Rückgabe: je Tag, ob er gebucht wird und warum nicht."""
    req = check_request(db, payload, actor)
    # Vor dem Aufzählen der Tage: begrenzt zugleich deren Anzahl
    validate_date_in_range(db, payload.date, for_booking=True, room=req.desk.room, cfg=req.cfg)
    validate_date_in_range(db, payload.until, for_booking=True, room=req.desk.room, cfg=req.cfg)
    days = _days(payload)
    if not days:
        raise HTTPException(status_code=422, detail=tr("In diesem Zeitraum liegt keiner der gewählten Wochentage."))
    location = req.desk.room.floor.location if req.desk.room.floor else None
    holidays = {h["date"]: h["name"] for h in holidays_between(
        payload.date, payload.until, req.cfg, location.country if location else "", location.region if location else "")}

    result, bookings = [], []
    for day in days:
        holiday = holidays.get(day.isoformat())
        reason = tr("Feiertag") if holiday and payload.skip_holidays else ""
        if not reason:
            single = payload.model_copy(update={"date": day})
            try:
                window = free_window(db, req, single)
                if not payload.preview:
                    bookings.append(add_booking(db, req, single, window))
            except HTTPException as exc:
                reason = exc.detail
        result.append({"date": day.isoformat(), "ok": not reason, "reason": reason, "holiday": holiday})
    if not payload.preview:
        if not bookings:
            raise HTTPException(status_code=409, detail=tr("Keiner der Termine ist buchbar."))
        if len(bookings) > 1:
            for booking in bookings:
                booking.series_id = bookings[0].id
    return {"days": result, "booked": sum(entry["ok"] for entry in result)}


def cancel_series_from(db: Session, first: Booking) -> int:
    """Storniert diesen und alle späteren Termine der Serie. Rückgabe: Anzahl."""
    now = clock.room_now(first.desk.room)
    later = db.scalars(
        select(Booking).where(Booking.series_id == first.series_id, Booking.status == STATUS_ACTIVE,
                              Booking.start_at >= first.start_at, Booking.end_at > now)
        .order_by(Booking.id).with_for_update(of=Booking).execution_options(populate_existing=True)
    ).all()
    for booking in later:
        cancel_booking(db, booking)
    return len(later)

"""Geschäftslogik der Buchung: Zeitfenster, Zielperson, Tageslimits, Konflikte."""
from datetime import date, datetime, time, timedelta
from typing import NamedTuple

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from .. import clock, settings_service
from ..fields import check_single_line
from ..i18n import tr
from ..models import Booking, Desk, User
from .booking_rules import STATUS_ACTIVE, PresenceShown, ensure_presence_consent, validate_date_in_range
from .users import get_or_fetch_user


class BookingPayload(BaseModel):
    desk_id: int
    date: date
    full_day: bool = True
    start_hour: int | None = Field(default=None, ge=0, le=23)
    end_hour: int | None = Field(default=None, ge=1, le=24)
    # Buchung für Dritte:
    for_username: str | None = Field(default=None, max_length=255)   # AD-/lokaler Benutzer
    external_name: str | None = Field(default=None, max_length=255)  # Externe Person
    # Automatische Anwesenheitsanzeige (Privacy by default: AUS)
    auto_presence: bool = False
    auto_presence_hour: int = Field(default=8, ge=0, le=23)
    presence_shown: PresenceShown | None = None  # Personenkreis, den die Seite angezeigt hat

    @model_validator(mode="after")
    def check_hours(self):
        if not self.full_day:
            if self.start_hour is None or self.end_hour is None:
                raise ValueError(tr("Bei stundenweiser Buchung sind Beginn und Ende erforderlich."))
            if self.end_hour <= self.start_hour:
                raise ValueError(tr("Das Ende muss nach dem Beginn liegen."))
        if self.external_name is not None:
            self.external_name = check_single_line(self.external_name.strip())
            if not self.external_name:
                raise ValueError(tr("Der Name der externen Person darf nicht leer sein."))
        if self.for_username and self.external_name:
            raise ValueError(tr("Bitte entweder einen Benutzer oder einen externen Namen angeben."))
        return self


def _require_others_perm(actor: User) -> None:
    if not actor.has_perm("booking.others"):
        raise HTTPException(status_code=403, detail=tr("Keine Berechtigung, für andere zu buchen."))


def resolve_target(db: Session, payload: BookingPayload, actor: User) -> tuple[User | None, str | None]:
    """Ermittelt, für wen gebucht wird: (user, external_name)."""
    if payload.external_name:
        _require_others_perm(actor)
        return None, payload.external_name
    if payload.for_username and payload.for_username.strip().lower() != actor.username:
        _require_others_perm(actor)
        # Unbekannte AD-Benutzer (noch nie angemeldet) werden aus dem AD übernommen
        user = get_or_fetch_user(db, payload.for_username)
        if not user.is_active:
            raise HTTPException(status_code=422, detail=tr("Das Konto '{name}' ist deaktiviert.", name=user.username))
        return user, None
    return actor, None


def _time_window(payload: BookingPayload, cfg: dict) -> tuple[datetime, datetime]:
    if payload.full_day:
        if not cfg["booking.allow_daily"]:
            raise HTTPException(status_code=422, detail=tr("Tagesbuchungen sind deaktiviert."))
        start_at = datetime.combine(payload.date, time.min)
        return start_at, start_at + timedelta(days=1)
    if not cfg["booking.allow_hourly"]:
        raise HTTPException(status_code=422, detail=tr("Stundenbuchungen sind deaktiviert."))
    if payload.start_hour < int(cfg["booking.day_start"]) or payload.end_hour > int(cfg["booking.day_end"]):
        raise HTTPException(
            status_code=422,
            detail=tr("Buchbar von {start}:00 bis {end}:00 Uhr.", start=cfg["booking.day_start"], end=cfg["booking.day_end"]),
        )
    start_at = datetime.combine(payload.date, time(hour=payload.start_hour))
    end_at = datetime.combine(payload.date, time.min) + timedelta(hours=payload.end_hour)
    return start_at, end_at


def _lock_people(db: Session, actor: User, target: User | None) -> None:
    """Sperrt Buchenden und Zielperson und prüft, dass es beide noch gibt: Löschen
    oder Deaktivieren (admin/users.py) wartet so auf diese Buchung bzw. sie auf jenes –
    sonst bliebe eine Buchung ohne Person zurück. Zugleich zählen parallele Anfragen
    desselben Buchenden die Tageslimits nacheinander.
    Feste Reihenfolge (ID) und FOR NO KEY UPDATE (verträgt sich mit den Sperren der
    Fremdschlüssel) – sonst Deadlock, wenn A für B und gleichzeitig B für A bucht."""
    db.flush()
    ids = {actor.id} | ({target.id} if target else set())
    active = dict(db.execute(
        select(User.id, User.is_active).where(User.id.in_(ids)).order_by(User.id)
        .with_for_update(key_share=True)
    ).tuples().all())
    if not active.get(actor.id):
        raise HTTPException(status_code=401, detail=tr("Nicht angemeldet"))
    if target is not None and not active.get(target.id):
        raise HTTPException(status_code=404,
                            detail=tr("Das Konto '{name}' wurde gelöscht oder deaktiviert.", name=target.username))


def _check_daily_limit(db: Session, cfg: dict, actor: User, day: date, for_self: bool) -> None:
    """Tageslimits (0 = unbegrenzt): eigene Buchungen zählen pro Person,
    Buchungen für andere pro Buchendem. Voraussetzung: _lock_people()."""
    day_begin = datetime.combine(day, time.min)
    day_filter = (
        Booking.status == STATUS_ACTIVE,
        Booking.start_at >= day_begin,
        Booking.start_at < day_begin + timedelta(days=1),
    )
    if for_self:
        limit = int(cfg["booking.limit_self_per_day"])
        if limit > 0:
            own = db.scalar(select(func.count()).select_from(Booking).where(
                Booking.user_id == actor.id, *day_filter))
            if own >= limit:
                raise HTTPException(status_code=422, detail=(
                    tr("Tageslimit erreicht: Es ist höchstens 1 eigene Buchung pro Tag möglich.") if limit == 1
                    else tr("Tageslimit erreicht: Es sind höchstens {limit} eigene Buchungen pro Tag möglich.", limit=limit)))
    else:
        limit = int(cfg["booking.limit_others_per_day"])
        if limit > 0:
            others = db.scalar(select(func.count()).select_from(Booking).where(
                Booking.booked_by_id == actor.id,
                or_(Booking.user_id.is_(None), Booking.user_id != actor.id),
                *day_filter))
            if others >= limit:
                raise HTTPException(status_code=422, detail=(
                    tr("Tageslimit erreicht: Es ist höchstens 1 Buchung für andere Personen pro Tag möglich.") if limit == 1
                    else tr("Tageslimit erreicht: Es sind höchstens {limit} Buchungen für andere Personen pro Tag möglich.", limit=limit)))


class BookingRequest(NamedTuple):
    """Geprüfte Angaben, die für jeden Tag einer Buchung oder Serie gleich sind."""
    cfg: dict
    desk: Desk
    actor: User
    target: User | None
    external_name: str | None
    for_self: bool


def _bookable_desk(db: Session, desk_id: int, lock: bool = False) -> Desk:
    """lock: Schreibtisch sperren (verhindert Doppelbuchung bei parallelen Anfragen)."""
    query = select(Desk).where(Desk.id == desk_id)
    if lock:
        # populate_existing: nach dem Warten auf die Sperre den AKTUELLEN Stand lesen
        # (z. B. gerade deaktiviert oder fest vergeben)
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    else:
        # In EINER Abfrage: Sonst kann der Bereich zwischen Tisch und Bereich gelöscht werden
        query = query.options(joinedload(Desk.room))
    desk = db.scalar(query)
    if lock and desk is not None:
        db.refresh(desk.room)  # war schon geladen; kann inzwischen deaktiviert sein
    if desk is None or not desk.is_active or not desk.room.is_active:
        raise HTTPException(status_code=404, detail=tr("Schreibtisch nicht gefunden oder nicht buchbar."))
    if desk.assigned_user_id is not None:
        raise HTTPException(status_code=409, detail=tr("Dieser Schreibtisch ist als fester Arbeitsplatz dauerhaft vergeben."))
    return desk


def check_request(db: Session, payload: BookingPayload, actor: User) -> BookingRequest:
    """Prüft alles, was nicht vom Tag abhängt, und sperrt Tisch und Personen."""
    cfg = settings_service.get_all(db)
    # Nur Art und Uhrzeiten: Der Tag wird in free_window() geprüft (und wäre am 31.12.9999 nicht berechenbar)
    _time_window(payload.model_copy(update={"date": date.min}), cfg)
    # Das Nachschlagen der Person im AD kann dauern: erst danach den Tisch sperren
    _bookable_desk(db, payload.desk_id)
    target_user, external_name = resolve_target(db, payload, actor)
    desk = _bookable_desk(db, payload.desk_id, lock=True)
    for_self = external_name is None and target_user is not None and target_user.id == actor.id
    if payload.auto_presence and for_self and not payload.full_day \
            and payload.auto_presence_hour >= payload.end_hour:
        raise HTTPException(
            status_code=422,
            detail=tr("Die Uhrzeit für die automatische Anwesenheit muss vor dem Ende der Buchung liegen."),
        )
    if payload.auto_presence and for_self:
        ensure_presence_consent(db, payload.presence_shown)
    _lock_people(db, actor, target_user)
    return BookingRequest(cfg, desk, actor, target_user, external_name, for_self)


def free_window(db: Session, req: BookingRequest, payload: BookingPayload) -> tuple[datetime, datetime]:
    """Zeitraum am Tag `payload.date`; HTTPException, wenn er dort nicht buchbar ist."""
    validate_date_in_range(db, payload.date, for_booking=True, room=req.desk.room, cfg=req.cfg)
    start_at, end_at = _time_window(payload, req.cfg)
    if end_at <= clock.room_now(req.desk.room):
        raise HTTPException(status_code=422, detail=tr("Der Buchungszeitraum liegt vollständig in der Vergangenheit."))
    _check_daily_limit(db, req.cfg, req.actor, payload.date, req.for_self)
    conflict = db.scalar(
        select(Booking.id).where(
            Booking.desk_id == req.desk.id,
            Booking.status == STATUS_ACTIVE,
            Booking.start_at < end_at,
            Booking.end_at > start_at,
        ).limit(1)
    )
    if conflict:
        raise HTTPException(status_code=409, detail=tr("Der Schreibtisch ist im gewählten Zeitraum bereits gebucht."))
    return start_at, end_at


def add_booking(db: Session, req: BookingRequest, payload: BookingPayload, window: tuple[datetime, datetime]) -> Booking:
    booking = Booking(
        desk_id=req.desk.id,
        user_id=req.target.id if req.target else None,
        external_name=req.external_name,
        booked_by_id=req.actor.id,
        start_at=window[0],
        end_at=window[1],
        is_full_day=payload.full_day,
        # Anwesenheit darf nur die betroffene Person selbst automatisch setzen
        auto_presence=payload.auto_presence and req.for_self and req.cfg["presence.visibility"] != "off",
        auto_presence_hour=payload.auto_presence_hour,
    )
    db.add(booking)
    db.flush()
    return booking


def create_booking(db: Session, payload: BookingPayload, actor: User) -> Booking:
    """Legt eine Buchung an (HTTPException bei Regelverstößen)."""
    req = check_request(db, payload, actor)
    return add_booking(db, req, payload, free_window(db, req, payload))

"""Buchungen: anlegen (auch für Dritte), eigene Übersicht, stornieren, Nutzersuche."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import ldap_auth, roomio, settings_service
from ..db import get_db
from ..deps import get_current_user, require_perms
from ..models import Booking, Desk, Room, User
from .rooms import validate_date_in_range

router = APIRouter(prefix="/api")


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

    @model_validator(mode="after")
    def check_hours(self):
        if not self.full_day:
            if self.start_hour is None or self.end_hour is None:
                raise ValueError("Bei stundenweiser Buchung sind Beginn und Ende erforderlich.")
            if self.end_hour <= self.start_hour:
                raise ValueError("Das Ende muss nach dem Beginn liegen.")
        if self.for_username and self.external_name:
            raise ValueError("Bitte entweder einen Benutzer oder einen externen Namen angeben.")
        return self


def _resolve_target_user(db: Session, payload: BookingPayload, actor: User) -> tuple[User | None, str | None]:
    """Ermittelt, für wen gebucht wird: (user, external_name)."""
    if payload.external_name:
        if not actor.has_perm("booking.others"):
            raise HTTPException(status_code=403, detail="Keine Berechtigung, für andere zu buchen.")
        return None, payload.external_name.strip()
    if payload.for_username and payload.for_username.lower() != actor.username:
        if not actor.has_perm("booking.others"):
            raise HTTPException(status_code=403, detail="Keine Berechtigung, für andere zu buchen.")
        uname = payload.for_username.strip().lower()
        target = db.scalar(select(User).where(User.username == uname))
        if target is None:
            # AD-Benutzer, der sich noch nie angemeldet hat: Datensatz aus dem AD übernehmen
            info = ldap_auth.fetch_user(db, uname)
            if info is None:
                raise HTTPException(status_code=404, detail=f"Benutzer '{uname}' wurde nicht gefunden.")
            target = ldap_auth.upsert_ldap_user(
                db, info["username"], info["display_name"], info["email"], None,
                first_name=info.get("first_name", ""), last_name=info.get("last_name", ""),
                ldap_uuid=info.get("ldap_uuid", ""), upn=info.get("upn", ""),
            )
        return target, None
    return actor, None


@router.post("/bookings", status_code=201)
def create_booking(
    payload: BookingPayload,
    db: Session = Depends(get_db),
    actor: User = Depends(require_perms("booking.create")),
):
    cfg = settings_service.get_all(db)
    validate_date_in_range(db, payload.date, for_booking=True)

    if payload.full_day:
        if not cfg["booking.allow_daily"]:
            raise HTTPException(status_code=422, detail="Tagesbuchungen sind deaktiviert.")
        start_at = datetime.combine(payload.date, time.min)
        end_at = start_at + timedelta(days=1)
    else:
        if not cfg["booking.allow_hourly"]:
            raise HTTPException(status_code=422, detail="Stundenbuchungen sind deaktiviert.")
        if payload.start_hour < int(cfg["booking.day_start"]) or payload.end_hour > int(cfg["booking.day_end"]):
            raise HTTPException(
                status_code=422,
                detail=f"Buchbar von {cfg['booking.day_start']}:00 bis {cfg['booking.day_end']}:00 Uhr.",
            )
        start_at = datetime.combine(payload.date, time(hour=payload.start_hour))
        end_at = datetime.combine(payload.date, time.min) + timedelta(hours=payload.end_hour)
    if end_at <= datetime.now():
        raise HTTPException(status_code=422, detail="Der Buchungszeitraum liegt vollständig in der Vergangenheit.")

    # Schreibtisch sperren (verhindert Doppelbuchung bei parallelen Anfragen)
    desk = db.execute(
        select(Desk).where(Desk.id == payload.desk_id).with_for_update()
    ).scalar_one_or_none()
    if desk is None or not desk.is_active or not desk.room.is_active:
        raise HTTPException(status_code=404, detail="Schreibtisch nicht gefunden oder nicht buchbar.")
    if desk.assigned_user_id is not None:
        raise HTTPException(status_code=409, detail="Dieser Schreibtisch ist als fester Arbeitsplatz dauerhaft vergeben.")

    target_user, external_name = _resolve_target_user(db, payload, actor)

    # Tageslimits (Administration > Buchung & System; 0 = unbegrenzt):
    # eigene Buchungen zählen pro Ziel-Person, Buchungen für andere pro Buchendem
    day_begin = datetime.combine(payload.date, time.min)
    day_finish = day_begin + timedelta(days=1)
    for_self = external_name is None and target_user is not None and target_user.id == actor.id
    if for_self:
        limit = int(cfg["booking.limit_self_per_day"])
        if limit > 0:
            own = db.scalar(
                select(func.count()).select_from(Booking).where(
                    Booking.user_id == actor.id,
                    Booking.status == "active",
                    Booking.start_at >= day_begin,
                    Booking.start_at < day_finish,
                )
            )
            if own >= limit:
                raise HTTPException(status_code=422, detail=(
                    f"Tageslimit erreicht: Es sind höchstens {limit} eigene "
                    f"Buchung{'en' if limit != 1 else ''} pro Tag möglich."))
    else:
        limit = int(cfg["booking.limit_others_per_day"])
        if limit > 0:
            others = db.scalar(
                select(func.count()).select_from(Booking).where(
                    Booking.booked_by_id == actor.id,
                    or_(Booking.user_id.is_(None), Booking.user_id != actor.id),
                    Booking.status == "active",
                    Booking.start_at >= day_begin,
                    Booking.start_at < day_finish,
                )
            )
            if others >= limit:
                raise HTTPException(status_code=422, detail=(
                    f"Tageslimit erreicht: Es sind höchstens {limit} "
                    f"Buchung{'en' if limit != 1 else ''} für andere Personen pro Tag möglich."))

    conflict = db.scalar(
        select(Booking).where(
            Booking.desk_id == desk.id,
            Booking.status == "active",
            Booking.start_at < end_at,
            Booking.end_at > start_at,
        )
    )
    if conflict:
        raise HTTPException(status_code=409, detail="Der Schreibtisch ist im gewählten Zeitraum bereits gebucht.")

    booking = Booking(
        desk_id=desk.id,
        user_id=target_user.id if target_user else None,
        external_name=external_name,
        booked_by_id=actor.id,
        start_at=start_at,
        end_at=end_at,
        is_full_day=payload.full_day,
        auto_presence=payload.auto_presence and target_user is not None,
        auto_presence_hour=payload.auto_presence_hour,
    )
    db.add(booking)
    db.flush()
    return _booking_dict(booking, actor)


def _booking_dict(b: Booking, viewer: User) -> dict:
    desk = b.desk
    room = desk.room if desk else None
    return {
        "id": b.id,
        "desk_id": b.desk_id,
        "desk_name": desk.name if desk else "–",
        # Bereich (Gang) und das Zimmer, in dem der Schreibtisch steht
        "room_name": room.name if room else "–",
        "room_number": room.room_number if room else "",
        "zimmer": roomio.zimmer_label_for_desk(desk) if desk else "",
        "start": b.start_at.isoformat(),
        "end": b.end_at.isoformat(),
        "is_full_day": b.is_full_day,
        "status": b.status,
        "booked_for": b.booked_for_label(),
        "booked_by": b.booked_by.display_name if b.booked_by else "–",
        "for_me": b.user_id == viewer.id,
    }


@router.get("/bookings/mine")
def my_bookings(
    include_past: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cfg = settings_service.get_all(db)
    q = select(Booking).where(
        Booking.status == "active",
        or_(Booking.user_id == user.id, Booking.booked_by_id == user.id),
    )
    if include_past and cfg["booking.history_enabled"]:
        q = q.where(Booking.end_at >= datetime.now() - timedelta(days=365))
    else:
        q = q.where(Booking.end_at >= datetime.now())
    q = q.order_by(Booking.start_at)
    return {
        "history_enabled": bool(cfg["booking.history_enabled"]),
        "bookings": [_booking_dict(b, user) for b in db.scalars(q)],
    }


@router.delete("/bookings/{booking_id}")
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    booking = db.get(Booking, booking_id)
    if booking is None or booking.status != "active":
        raise HTTPException(status_code=404, detail="Buchung nicht gefunden.")
    allowed = user.id in (booking.user_id, booking.booked_by_id) or user.has_any_admin_perm()
    if not allowed:
        raise HTTPException(status_code=403, detail="Keine Berechtigung, diese Buchung zu stornieren.")
    booking.status = "cancelled"
    booking.cancelled_at = datetime.now()
    return {"ok": True}


@router.get("/users/search")
def search_users(
    q: str = Query(min_length=2, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Nutzersuche (lokal + AD) für 'Buchung für andere' und feste Zuweisungen."""
    if not (user.has_perm("booking.others") or user.has_any_admin_perm()):
        raise HTTPException(status_code=403, detail="Keine Berechtigung für die Benutzersuche.")
    pattern = f"%{q}%"
    local = db.scalars(
        select(User)
        .where(
            User.is_active.is_(True),
            or_(User.username.ilike(pattern), User.display_name.ilike(pattern)),
        )
        .limit(10)
    ).all()
    results = [
        {"source": u.auth_source, "username": u.username, "display_name": u.display_name, "email": u.email}
        for u in local
    ]
    known = {r["username"] for r in results}
    for entry in ldap_auth.search_users(db, q):
        if entry["username"] not in known:
            results.append(entry)
    return results[:15]

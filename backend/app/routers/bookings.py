"""Buchungen: anlegen (auch für Dritte), eigene Übersicht, stornieren, Nutzersuche."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import clock, geometry, ldap_auth, settings_service
from ..db import get_db
from ..deps import get_current_user, require_perms
from ..i18n import tr
from ..models import Booking, User
from ..services import bookings as booking_service
from ..services.booking_rules import STATUS_ACTIVE
from ..services.booking_rules import cancel_booking as cancel
from ..services import series as series_service
from ..services.bookings import BookingPayload
from ..services.series import SeriesPayload

router = APIRouter(prefix="/api")


@router.post("/bookings", status_code=201)
def create_booking(
    payload: BookingPayload,
    db: Session = Depends(get_db),
    actor: User = Depends(require_perms("booking.create")),
):
    booking = booking_service.create_booking(db, payload, actor)
    return _booking_dict(booking, actor)


@router.post("/bookings/series")
def create_series(
    payload: SeriesPayload,
    db: Session = Depends(get_db),
    actor: User = Depends(require_perms("booking.create", "booking.series")),
):
    """Serie buchen; mit `preview` nur prüfen, welche Termine möglich sind."""
    result = series_service.create_series(db, payload, actor)
    if payload.preview:
        db.rollback()  # auch ein dabei aus dem AD übernommenes Konto
    return result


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
        "zimmer": geometry.zimmer_label_for_desk(desk) if desk else "",
        "start": b.start_at.isoformat(),
        "end": b.end_at.isoformat(),
        "is_full_day": b.is_full_day,
        "status": b.status,
        "series_id": b.series_id,
        "booked_for": b.booked_for_label(),
        "booked_by": b.booked_by.display_name if b.booked_by else "–",
        "for_me": b.user_id == viewer.id,
        "timezone": clock.zone_name(room),
        "can_cancel": b.status == STATUS_ACTIVE and b.end_at > clock.room_now(room),
    }


@router.get("/bookings/mine")
def my_bookings(
    include_past: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cfg = settings_service.get_all(db)
    q = select(Booking).where(
        Booking.status == STATUS_ACTIVE,
        or_(Booking.user_id == user.id, Booking.booked_by_id == user.id),
    )
    if include_past and cfg["booking.history_enabled"]:
        q = q.where(Booking.end_at >= clock.booking_now(db, lambda now: now - timedelta(days=365)))
    else:
        q = q.where(Booking.end_at > clock.booking_now(db))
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
    following: bool = False,
):
    """Stornieren; mit `following` samt allen späteren Terminen der Serie."""
    # Sperre: ordnet Stornierung und automatische Anwesenheit (scheduler.py)
    booking = db.scalar(select(Booking).where(Booking.id == booking_id).with_for_update(of=Booking))
    if booking is None or booking.status != STATUS_ACTIVE:
        raise HTTPException(status_code=404, detail=tr("Buchung nicht gefunden."))
    allowed = user.id in (booking.user_id, booking.booked_by_id) or user.has_perm("admin.rooms")
    if not allowed:
        raise HTTPException(status_code=403, detail=tr("Keine Berechtigung, diese Buchung zu stornieren."))
    if booking.end_at <= clock.room_now(booking.desk.room):
        raise HTTPException(status_code=409, detail=tr("Beendete Buchungen können nicht mehr storniert werden."))
    if following and booking.series_id is not None:
        return {"ok": True, "cancelled": series_service.cancel_series_from(db, booking)}
    cancel(db, booking)
    return {"ok": True, "cancelled": 1}


@router.get("/users/search")
def search_users(
    q: str = Query(min_length=2, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Nutzersuche (lokal + AD) für 'Buchung für andere' und feste Zuweisungen."""
    if not (user.has_perm("booking.others") or user.has_perm("admin.rooms")):
        raise HTTPException(status_code=403, detail=tr("Keine Berechtigung für die Benutzersuche."))
    local = db.scalars(
        select(User)
        .where(
            User.is_active.is_(True),
            or_(User.username.icontains(q, autoescape=True), User.display_name.icontains(q, autoescape=True)),
        )
        .limit(10)
    ).all()
    results = [
        {"source": u.auth_source, "username": u.username, "display_name": u.display_name}
        for u in local
    ]
    found = ldap_auth.search_users(db, q)
    # Auch hier deaktivierte Konten: Für sie lässt sich nicht buchen
    known = {r["username"] for r in results} | set(db.scalars(select(User.username).where(
        User.username.in_([entry["username"] for entry in found]), User.is_active.is_(False))))
    for entry in found:
        if entry["username"] not in known:
            # Ohne Mailadresse: Zum Auswählen genügt der Name
            results.append({key: entry[key] for key in ("source", "username", "display_name")})
    return results[:15]

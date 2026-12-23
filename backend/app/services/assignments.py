"""Feste Arbeitsplätze: Zuweisung eines Schreibtischs an eine Person
(gemeinsam für den grafischen Editor und den Raum-Import)."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..i18n import tr
from ..models import Desk, User
from .booking_rules import cancel_future_bookings
from .users import get_or_fetch_user


def _ensure_active(user: User) -> None:
    if not user.is_active:
        raise HTTPException(
            status_code=422,
            detail=tr("Das Konto '{name}' ist deaktiviert und kann keinen festen Arbeitsplatz erhalten.", name=user.username),
        )


def find_assignee(db: Session, username: str, entries: dict[str, dict | None] | None = None) -> User:
    """Person für eine feste Zuweisung: lokal, sonst aus dem AD. HTTPException, wenn
    es sie nicht gibt oder das Konto deaktiviert ist. entries: aus look_up_unknown."""
    user = get_or_fetch_user(db, username, for_assignment=True, entries=entries)
    _ensure_active(user)
    return user


def assign_desk(db: Session, desk: Desk, user: User | None) -> int:
    """Weist den Tisch fest zu (None = frei buchbar). Künftige Buchungen anderer
    Personen werden storniert; Rückgabe: deren Anzahl."""
    if user is None:
        desk.assigned_user_id = None
        return 0
    cancelled = 0
    if desk.assigned_user_id != user.id:
        # Eine bestehende Zuweisung an ein inzwischen deaktiviertes Konto darf das
        # Speichern des Plans nicht blockieren – nur neue werden geprüft
        _ensure_active(user)
        if desk.id:
            cancelled = cancel_future_bookings(db, desk_id=desk.id, except_user_id=user.id)
    desk.assigned_user_id = user.id
    return cancelled

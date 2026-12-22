"""Buchungsregeln: Statuswerte, Datumsfenster, Stornierung betroffener Buchungen."""
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from .. import settings_service
from ..models import Booking, Desk

STATUS_ACTIVE = "active"
STATUS_CANCELLED = "cancelled"


def validate_date_in_range(db: Session, day: date, *, for_booking: bool, cfg: dict | None = None) -> None:
    """Prüft, ob ein Tag im buchbaren bzw. sichtbaren Fenster liegt (422 sonst).
    cfg: bereits geladene Einstellungen (vermeidet erneutes Laden)."""
    cfg = cfg if cfg is not None else settings_service.get_all(db)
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


def cancel_future_bookings(
    db: Session, *, user_id: int | None = None, desk_id: int | None = None,
    except_user_id: int | None = None,
) -> int:
    """Storniert aktive, noch nicht beendete Buchungen einer Person (user_id) bzw.
    an einem Tisch (desk_id; optional außer denen von except_user_id).
    Rückgabe: Anzahl stornierter Buchungen."""
    now = datetime.now()
    stmt = update(Booking).where(Booking.status == STATUS_ACTIVE, Booking.end_at > now)
    if user_id is not None:
        stmt = stmt.where(Booking.user_id == user_id)
    if desk_id is not None:
        stmt = stmt.where(Booking.desk_id == desk_id)
    if except_user_id is not None:
        stmt = stmt.where(or_(Booking.user_id.is_(None), Booking.user_id != except_user_id))
    result = db.execute(
        stmt.values(status=STATUS_CANCELLED, cancelled_at=now).execution_options(synchronize_session="fetch")
    )
    return result.rowcount or 0


def lock_desks_of_rooms(db: Session, room_ids: list[int]) -> None:
    """Sperrt alle Tische der Bereiche (nach ID sortiert, gleiche Sperrart wie
    beim Buchen): Stornierungen und gleichzeitige Buchungen können sich so nicht
    überholen – eine laufende Buchung wird abgewartet, eine neue wartet und sieht
    danach den neuen Stand (deaktiviert/fest vergeben). populate_existing
    aktualisiert bereits geladene Tisch-Objekte auf den gesperrten Stand."""
    if not room_ids:
        return
    db.execute(
        select(Desk).where(Desk.room_id.in_(room_ids)).order_by(Desk.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).scalars().all()

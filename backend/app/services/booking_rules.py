"""Buchungsregeln: Statuswerte, Datumsfenster, Stornierung betroffener Buchungen
und die daran hängende automatische Anwesenheit."""
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from .. import clock, geometry, settings_service
from ..i18n import fmt_date, tr
from ..locks import PRESENCE, advisory_lock
from ..models import Booking, Desk, Presence, Role, RolePermission, Room

STATUS_ACTIVE = "active"
STATUS_CANCELLED = "cancelled"


def validate_date_in_range(db: Session, day: date, *, for_booking: bool, room: Room | None = None,
                           cfg: dict | None = None) -> None:
    """Prüft, ob ein Tag im buchbaren bzw. sichtbaren Fenster liegt (422 sonst).
    Maßgeblich ist der heutige Tag am Standort des Bereichs; ohne Bereich genügt es, wenn der
    Tag an irgendeinem Standort passt.
    cfg: bereits geladene Einstellungen (vermeidet erneutes Laden)."""
    cfg = cfg if cfg is not None else settings_service.get_all(db)
    todays = [clock.room_now(room).date()] if room else [clock.now_in(zone).date() for zone in clock.zones(db)]
    horizon = max(todays) + timedelta(days=int(cfg["booking.horizon_days"]))
    if day > horizon:
        raise HTTPException(
            status_code=422,
            detail=tr("Buchungen sind nur bis {date} im Voraus möglich.", date=fmt_date(horizon)),
        )
    if day < min(todays):
        if for_booking:
            raise HTTPException(status_code=422, detail=tr("Buchungen in der Vergangenheit sind nicht möglich."))
        if not cfg["booking.history_enabled"]:
            raise HTTPException(status_code=422, detail=tr("Die Vergangenheitsansicht ist deaktiviert."))


def cancel_future_bookings(
    db: Session, *, user_id: int | None = None, desk_id: int | None = None,
    room_id: int | None = None, except_user_id: int | None = None,
) -> int:
    """Storniert aktive, noch nicht beendete Buchungen einer Person (user_id) bzw.
    an einem Tisch (desk_id; optional außer denen von except_user_id) oder in einem
    Bereich (room_id).
    Rückgabe: Anzahl stornierter Buchungen."""
    conditions = [Booking.status == STATUS_ACTIVE, Booking.end_at > clock.booking_now(db)]
    if user_id is not None:
        conditions.append(Booking.user_id == user_id)
    if desk_id is not None:
        conditions.append(Booking.desk_id == desk_id)
    if room_id is not None:
        conditions.append(Booking.desk_id.in_(select(Desk.id).where(Desk.room_id == room_id)))
    if except_user_id is not None:
        conditions.append(or_(Booking.user_id.is_(None), Booking.user_id != except_user_id))
    # RETURNING statt vorherigem SELECT: der Anwesenheitsjob kann dazwischen gelaufen sein
    cancelled = db.execute(
        update(Booking).where(*conditions).values(status=STATUS_CANCELLED, cancelled_at=datetime.now())
        .returning(Booking.user_id, Booking.auto_presence_done)
        .execution_options(synchronize_session="fetch")
    ).all()
    clear_auto_presence(db, {user_id for user_id, shown in cancelled if shown and user_id is not None})
    return len(cancelled)


def count_future_bookings(db: Session, room_id: int) -> int:
    """Aktive, noch nicht beendete Buchungen im Bereich. Vorher die Tische sperren
    (lock_desks_of_rooms), sonst fehlt eine gerade entstehende Buchung."""
    return db.scalar(
        select(func.count(Booking.id)).join(Desk, Booking.desk_id == Desk.id)
        .where(Desk.room_id == room_id, Booking.status == STATUS_ACTIVE, Booking.end_at > clock.booking_now(db))
    ) or 0


def cancel_booking(db: Session, booking: Booking) -> None:
    """Storniert eine Buchung (Freigabe). Eine daraus automatisch gesetzte
    Anwesenheit endet mit ihr; selbst eingetragene Anwesenheit bleibt."""
    booking.status = STATUS_CANCELLED
    booking.cancelled_at = datetime.now()
    db.flush()
    if booking.auto_presence_done and booking.user_id is not None:
        clear_auto_presence(db, {booking.user_id})


def clear_auto_presence(db: Session, user_ids: set[int]) -> None:
    """Entfernt automatisch gesetzte Anwesenheiten, sofern keine andere laufende
    Buchung der Person sie ebenfalls ausgelöst hat."""
    if not user_ids:
        return
    still_shown = select(Booking.user_id).where(
        Booking.status == STATUS_ACTIVE, Booking.auto_presence_done.is_(True),
        Booking.end_at > clock.booking_now(db), Booking.user_id.is_not(None))
    db.execute(delete(Presence).where(
        Presence.user_id.in_(user_ids), Presence.auto.is_(True), Presence.user_id.not_in(still_shown)))
    # Die Übrigen haben eine weitere laufende Buchung: den Raum der zuletzt begonnenen nennen
    remaining = db.scalars(select(Booking).where(
        Booking.user_id.in_(user_ids), Booking.status == STATUS_ACTIVE, Booking.auto_presence_done.is_(True),
        Booking.end_at > clock.booking_now(db)).order_by(Booking.start_at)).all()
    for booking in {b.user_id: b for b in remaining}.values():
        db.execute(update(Presence).where(Presence.user_id == booking.user_id, Presence.auto.is_(True))
                   .values(**auto_presence_entry(booking)))


def auto_presence_entry(booking: Booking) -> dict:
    """Angaben der Anwesenheitsliste, die sich aus einer Buchung ergeben."""
    room = booking.desk.room
    return {"room_number": geometry.zimmer_number_for_desk(booking.desk),
            "since": clock.midnight(clock.room_now(room)), "timezone": clock.zone_name(room)}


def purge_stale_presence(db: Session) -> None:
    """Löscht Anwesenheits-Einträge vergangener Tage (Mitternacht am jeweiligen Standort)."""
    for zone in db.scalars(select(Presence.timezone).distinct()).all():
        db.execute(delete(Presence).where(Presence.timezone == zone,
                                          Presence.since < clock.midnight(clock.now_in(zone))))


def clear_all_presence(db: Session) -> None:
    """Leert die Anwesenheitsliste und nimmt die automatische Anzeige bei allen
    Buchungen zurück: wenn die Liste ausgeschaltet oder für mehr Personen sichtbar
    wird – die Zustimmung galt nur für den bisherigen Kreis."""
    # Laufende Zustimmungen abwarten (ensure_presence_consent); spätere sehen den neuen Kreis
    advisory_lock(db, PRESENCE)
    # Erst die Buchungen, dann die Liste – in dieser Reihenfolge sperren auch Storno und
    # Minutenjob; ein gerade laufender Job hat seine Einträge danach festgeschrieben
    db.execute(
        update(Booking)
        .where(or_(Booking.auto_presence.is_(True), Booking.auto_presence_done.is_(True)))
        .values(auto_presence=False, auto_presence_done=False, auto_presence_hour=8)
        .execution_options(synchronize_session=False)
    )
    db.execute(delete(Presence))


class PresenceShown(BaseModel):
    """Personenkreis, den die Oberfläche beim Eintragen angezeigt hat (aus GET /api/presence)."""
    visibility: str = Field(max_length=32)
    audience: list[str] = Field(default=[], max_length=1000)


def presence_audience(db: Session) -> list[str]:
    """Namen der Rollen, die die beschränkte Anwesenheitsliste sehen."""
    return list(db.scalars(
        select(Role.name).join(RolePermission, RolePermission.role_id == Role.id)
        .where(RolePermission.permission == "presence.view").distinct().order_by(Role.name)))


def ensure_presence_consent(db: Session, shown: PresenceShown | None) -> None:
    """409, wenn die Liste inzwischen für einen anderen Kreis sichtbar ist, als die Seite
    beim Eintragen angezeigt hat (None: Aufrufer ohne Oberfläche)."""
    # Bis zum Ende dieser Transaktion ändert niemand den Kreis (clear_all_presence).
    # Letzte Sperre vor dem Schreiben: Tische und Personen vorher sperren (sonst Deadlock)
    advisory_lock(db, PRESENCE, shared=True)
    if shown is None:
        return
    visibility = settings_service.get(db, "presence.visibility", fresh=True)
    audience = presence_audience(db) if visibility == "permission" else []
    if (visibility, audience) != (shown.visibility, shown.audience):
        raise HTTPException(status_code=409, detail=tr("Wer die Anwesenheitsliste sieht, wurde inzwischen geändert. Bitte prüfen Sie die Angabe auf der Startseite und bestätigen Sie erneut."))


def reset_auto_presence(db: Session) -> None:
    """Setzt die Angaben zur automatischen Anwesenheit an allen vor
    heute beendeten sowie an stornierten Buchungen zurück: Sonst bliebe bis zur Löschung der
    Buchung nachlesbar, wer ab wann als anwesend angezeigt wurde (AW-03)."""
    db.execute(
        update(Booking)
        .where(
            or_(Booking.auto_presence.is_(True), Booking.auto_presence_done.is_(True),
                Booking.auto_presence_hour != 8),
            or_(Booking.end_at <= clock.booking_now(db, clock.midnight), Booking.status == STATUS_CANCELLED),
        )
        .values(auto_presence=False, auto_presence_done=False, auto_presence_hour=8)
        .execution_options(synchronize_session=False)
    )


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

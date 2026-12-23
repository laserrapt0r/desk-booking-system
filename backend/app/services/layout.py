"""Editor-Logik: Layout veröffentlichen, Entwürfe, Standard-Schriftbild der Zimmer."""
import copy
import itertools
import uuid

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session

from .. import clock, geometry, object_types, roomio, settings_service
from ..fields import Name, ParamValue
from ..i18n import tr
from ..models import Booking, Desk, Room, User
from .assignments import assign_desk
from .booking_rules import STATUS_ACTIVE, cancel_future_bookings, lock_desks_of_rooms
from .parameters import apply_param_values, definitions_by_name
from .users import get_or_fetch_user, look_up_unknown


class DeskPayload(BaseModel):
    id: int | None = None
    name: Name
    desk_type: str = Field(default="desk", pattern="^(desk|meeting)$")
    x: roomio.Coord = 0
    y: roomio.Coord = 0
    w: roomio.PositiveSize = 120
    h: roomio.PositiveSize = 70
    rotation: roomio.Angle = 0
    color: str = Field(default="#d9c8a9", max_length=16, pattern=roomio.COLOR_PATTERN)
    is_active: bool = True
    assigned_username: str = Field(default="", max_length=255)  # fester Arbeitsplatz
    params: dict[str, ParamValue] = Field(default={}, max_length=roomio.MAX_PARAMS)


class LayoutPayload(BaseModel):
    layout: roomio.ExportLayout
    desks: list[DeskPayload] = Field(default=[], max_length=roomio.MAX_DESKS)
    room_params: dict[str, ParamValue] = Field(default={}, max_length=roomio.MAX_PARAMS)
    # Stand (Room.revision), auf dem die Bearbeitung beruht; None = ohne Prüfung überschreiben
    base_revision: int | None = None
    # Bestätigung: entfernte Tische mit heutigen/zukünftigen Buchungen wirklich
    # löschen (inklusive aller Buchungen)
    confirm_desk_deletion: bool = False


def _validated(db: Session, payload: LayoutPayload) -> tuple[dict, list[dict]]:
    """Platzierungsregeln: Tische nur innerhalb von Zimmern, keine Überlappungen."""
    layout = payload.layout.model_dump()
    desks = [d.model_dump() for d in payload.desks]
    object_types.ensure_known(db, [layout])
    errors = list(itertools.islice(geometry.validate_furniture(layout, desks, object_types.furniture_names(db)), 3))
    if errors:
        raise HTTPException(status_code=422, detail=" ".join(errors))
    return layout, desks


def advance_revision(db: Session, room: Room, expected: int | None = None) -> None:
    """Vor jeder Änderung an layout/draft: sperrt den Bereich, prüft den erwarteten
    Stand und zählt ihn hoch. Tische immer VOR dem Bereich sperren (sonst Deadlock)."""
    try:
        db.refresh(room, with_for_update=True)
    except InvalidRequestError as exc:  # inzwischen gelöscht
        raise HTTPException(status_code=404, detail=tr("Bereich nicht gefunden.")) from exc
    if expected is not None and expected != room.revision:
        raise HTTPException(
            status_code=409,
            detail=tr("BEREICH_GEAENDERT: Der Bereich wurde zwischenzeitlich an anderer Stelle geändert."),
        )
    room.revision += 1


def save_draft(db: Session, room: Room, payload: LayoutPayload) -> None:
    """Speichert den Editor-Stand als unveröffentlichten Entwurf (gleiche Regeln
    wie beim Veröffentlichen, damit Entwürfe konsistent bleiben)."""
    layout, desks = _validated(db, payload)
    advance_revision(db, room, payload.base_revision)
    room.draft = {"layout": layout, "desks": desks, "room_params": payload.room_params}


def _remove_desks(db: Session, room: Room, sent_ids: set[int], confirmed: bool) -> list[str]:
    """Löscht nicht mehr enthaltene Tische (inkl. Buchungen per CASCADE). Bei
    heutigen/zukünftigen Buchungen ist eine ausdrückliche Bestätigung nötig."""
    today_start = clock.midnight(clock.room_now(room))
    removed = [desk for desk in room.desks if desk.id not in sent_ids]
    if not confirmed:
        warnings = []
        for desk in removed:
            upcoming = db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.desk_id == desk.id,
                    Booking.status == STATUS_ACTIVE,
                    Booking.end_at > today_start,  # Ganztags gestern endet heute 0:00
                )
            )
            if upcoming:
                warnings.append(tr("'{desk}' ({n} Buchung(en) heute/zukünftig)", desk=desk.name, n=upcoming))
        if warnings:
            raise HTTPException(
                status_code=409,
                detail=tr("BESTAETIGUNG_ERFORDERLICH: Folgende Schreibtische haben aktuelle oder zukünftige Buchungen, die beim Löschen mit entfernt werden: {desks}", desks=", ".join(warnings)),
            )
    notices = []
    for desk in removed:
        cancel_future_bookings(db, desk_id=desk.id)  # beendet auch die automatische Anwesenheit
        db.delete(desk)
        notices.append(tr("Schreibtisch '{desk}' wurde inklusive aller Buchungen gelöscht.", desk=desk.name))
    db.flush()
    return notices


def save_layout(db: Session, room: Room, payload: LayoutPayload) -> list[str]:
    """Veröffentlicht Layout und Schreibtische aus dem grafischen Editor.
    Rückgabe: Hinweise für die Oberfläche (gelöschte Tische, Stornierungen)."""
    names = [d.name for d in payload.desks]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise HTTPException(status_code=422, detail=tr("Doppelter Schreibtischname: '{name}'", name=duplicates[0]))
    # Vor dem Sperren der Objektarten und Tische: das Nachschlagen im AD kann dauern
    assigned = sorted({d.assigned_username.strip() for d in payload.desks} - {""})
    entries = look_up_unknown(db, assigned)
    people = {name: get_or_fetch_user(db, name, for_assignment=True, entries=entries) for name in assigned}
    layout, _desks = _validated(db, payload)
    lock_desks_of_rooms(db, [room.id])
    advance_revision(db, room, payload.base_revision)
    room.layout = layout
    room.draft = None  # Veröffentlichen löst den Entwurf ab

    notices = _remove_desks(db, room, {d.id for d in payload.desks if d.id},
                            payload.confirm_desk_deletion)
    existing: dict[int, Desk] = {}
    for dp in payload.desks:
        if dp.id:
            desk = db.get(Desk, dp.id)
            if desk is None:
                dp.id = None  # inzwischen anderswo gelöscht: mit diesem Stand neu anlegen
                continue
            if desk.room_id != room.id:
                raise HTTPException(status_code=422, detail=tr("Ungültige Schreibtisch-ID."))
            existing[dp.id] = desk
    # Umbenennungen über eindeutige Zwischennamen: Tauschen oder Weiterreichen von
    # Namen (A→B, B→A) verletzt sonst kurzzeitig die Eindeutigkeit je Bereich
    renamed = [dp for dp in payload.desks if dp.id and existing[dp.id].name != dp.name]
    if renamed:
        for dp in renamed:
            existing[dp.id].name = f"__umbenennen_{dp.id}_{uuid.uuid4().hex[:8]}"
        db.flush()

    defs = definitions_by_name(db)
    for dp in payload.desks:
        if dp.id:
            desk = existing[dp.id]
        else:
            desk = Desk(room_id=room.id)
            db.add(desk)
        desk.name = dp.name
        desk.desk_type = dp.desk_type
        desk.x, desk.y, desk.w, desk.h = dp.x, dp.y, dp.w, dp.h
        desk.rotation = dp.rotation
        desk.color = dp.color
        if desk.id and desk.is_active and not dp.is_active:
            cancelled = cancel_future_bookings(db, desk_id=desk.id)
            if cancelled:
                notices.append(tr("Schreibtisch '{desk}' wurde deaktiviert; {n} Buchung(en) wurden storniert.",
                                  desk=dp.name, n=cancelled))
        desk.is_active = dp.is_active
        _apply_assignment(db, desk, dp, people, notices)
        db.flush()
        apply_param_values(db, dp.params, desk_id=desk.id, defs=defs)

    apply_param_values(db, payload.room_params, room_id=room.id, defs=defs)
    db.flush()
    db.expire(room)  # Relation "desks" neu laden, damit neue Tische in der Antwort erscheinen
    return notices


def _apply_assignment(db: Session, desk: Desk, dp: DeskPayload, people: dict[str, User], notices: list[str]) -> None:
    """Fester Arbeitsplatz laut Editor (leer = keiner)."""
    cancelled = assign_desk(db, desk, people.get(dp.assigned_username.strip()))
    if cancelled:
        notices.append(tr("Schreibtisch '{desk}' ist jetzt fest vergeben; {n} Buchung(en) anderer Personen wurden storniert.",
                          desk=dp.name, n=cancelled))


def apply_room_text_styles(db: Session, room: Room) -> int:
    """Wendet das Standard-Schriftbild (Einstellung editor.room_text_styles) auf
    ALLE Zimmer-Elemente des Bereichs an – im veröffentlichten Layout und, falls
    vorhanden, auch im gespeicherten Entwurf. Rückgabe: Anzahl im Layout."""
    styles = settings_service.get(db, "editor.room_text_styles")

    def apply(layout: dict | None) -> tuple[dict | None, int]:
        if not layout:
            return layout, 0
        data = copy.deepcopy(layout)  # neue Objekte → JSONB-Änderung wird erkannt
        count = 0
        for element in data.get("elements", []):
            if element.get("type") == "room":
                element["text_styles"] = copy.deepcopy(styles)
                count += 1
        return data, count

    advance_revision(db, room)
    room.layout, updated = apply(room.layout)
    if isinstance(room.draft, dict) and room.draft.get("layout"):
        draft = copy.deepcopy(room.draft)
        draft["layout"], _count = apply(draft["layout"])
        room.draft = draft
    return updated

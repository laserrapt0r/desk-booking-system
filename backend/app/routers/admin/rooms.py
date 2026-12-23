"""Administration: Bereiche (Gänge), Editor (Layout, Entwurf, Textstile) und
Export/Import der Raumkonfiguration."""
import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import geometry, roomio, settings_service
from ...db import get_db
from ...deps import require_perms
from ...fields import Name, SortOrder, parse_json_file
from ...i18n import tr
from ...models import Floor, ParameterDefinition, Room, User
from ...services import layout as layout_service
from ...services.booking_rules import cancel_future_bookings, count_future_bookings, lock_desks_of_rooms
from ...services.layout import LayoutPayload
from ...services.parameters import params_for_desks, room_params
from ...services.rooms import default_layout, layout_or_default, location_floor_names

router = APIRouter()


class RoomPayload(BaseModel):
    name: Name
    room_number: Annotated[Name, Field(max_length=64)]
    description: str = ""
    is_active: bool = True
    floor_id: int | None = None
    sort_order: SortOrder = 0
    # Bestätigung: beim Deaktivieren künftige Buchungen des Bereichs stornieren
    cancel_bookings: bool = False


class RoomUpdate(RoomPayload):
    """Nur mitgeschickte Felder ändern: Ein länger offenes Formular soll nicht
    zurückschreiben, was inzwischen jemand anderes geändert hat."""
    name: Name = ""
    room_number: Annotated[Name, Field(max_length=64)] = ""


def _room_dict(db: Session, r: Room, include_desks: bool = True) -> dict:
    location, floor = location_floor_names(r)
    data = {
        "id": r.id,
        "name": r.name,
        "room_number": r.room_number,
        "description": r.description,
        "is_active": r.is_active,
        "floor_id": r.floor_id,
        "sort_order": r.sort_order or 0,
        "location": location,
        "floor": floor,
        "layout": layout_or_default(r),
        # Unveröffentlichter Entwurf (nur für den Editor relevant)
        "draft": r.draft if include_desks else None,
        "has_draft": bool(r.draft),
        "revision": r.revision,
        "params": room_params(db, r.id),
        "desk_count": len([d for d in r.desks if d.is_active]),
    }
    if include_desks:
        desks = sorted(r.desks, key=lambda d: d.name)
        values = params_for_desks(db, [d.id for d in desks])
        data["desks"] = [
            {
                "id": d.id, "name": d.name, "desk_type": d.desk_type or "desk",
                **geometry.desk_box(d),
                "color": d.color, "is_active": d.is_active,
                "assigned_username": d.assigned_user.username if d.assigned_user else "",
                "assigned_display_name": d.assigned_user.display_name if d.assigned_user else "",
                "params": values[d.id],
            }
            for d in desks
        ]
    return data


def _get_room(db: Session, room_id: int, detail: str | None = None) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail=detail or tr("Raum nicht gefunden."))
    return room


def _check_floor(db: Session, floor_id: int | None) -> None:
    if floor_id is not None and db.get(Floor, floor_id) is None:
        raise HTTPException(status_code=404, detail=tr("Stockwerk nicht gefunden."))


# Für den Editor nötige, nicht geheime Einstellungen
EDITOR_SETTING_KEYS = ("editor.object_sizes", "editor.label_style",
                       "editor.room_text_styles", "editor.object_hover")


@router.get("/editor-config")
def editor_config(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    """Daten für den grafischen Editor mit reinem admin.rooms-Recht: Parameterkatalog
    (wie GET /parameters) und die Editor-Einstellungen (Form wie GET /settings)."""
    cfg = settings_service.get_all(db)
    return {
        "parameters": [
            {"id": p.id, "name": p.name, "applies_to": p.applies_to, "value_type": p.value_type}
            for p in db.scalars(select(ParameterDefinition).order_by(ParameterDefinition.name))
        ],
        "settings": {key: cfg[key] for key in EDITOR_SETTING_KEYS},
    }


@router.get("/rooms")
def admin_list_rooms(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    # Hier umwandeln, nicht von FastAPI: Das liefe im Event-Loop und hielte alle auf
    return JSONResponse([_room_dict(db, r, include_desks=False)
                         for r in db.scalars(select(Room).order_by(Room.room_number))])


@router.get("/rooms/{room_id}")
def admin_get_room(room_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.rooms"))):
    return _room_dict(db, _get_room(db, room_id))


@router.post("/rooms", status_code=201)
def create_room(payload: RoomPayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    if db.scalar(select(Room).where(Room.room_number == payload.room_number)):
        raise HTTPException(status_code=409, detail=tr("Die Kennung ist bereits vergeben."))
    _check_floor(db, payload.floor_id)
    room = Room(
        name=payload.name,
        room_number=payload.room_number,
        description=payload.description,
        is_active=payload.is_active,
        floor_id=payload.floor_id,
        sort_order=payload.sort_order,
        layout=default_layout(),
    )
    db.add(room)
    db.flush()
    return _room_dict(db, room)


@router.put("/rooms/{room_id}")
def update_room(room_id: int, payload: RoomUpdate, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    room = _get_room(db, room_id)
    changes = payload.model_dump(exclude_unset=True, exclude={"cancel_bookings"})
    if "room_number" in changes and db.scalar(
            select(Room).where(Room.room_number == payload.room_number, Room.id != room_id)):
        raise HTTPException(status_code=409, detail=tr("Die Kennung ist bereits vergeben."))
    _check_floor(db, payload.floor_id)
    cancelled = 0
    if not payload.is_active:
        lock_desks_of_rooms(db, [room.id])
        future = count_future_bookings(db, room.id)
        if future and not payload.cancel_bookings:
            return JSONResponse(status_code=409, content={
                "detail": tr("BESTAETIGUNG_ERFORDERLICH: Der Bereich hat noch {n} künftige Buchung(en), die beim Deaktivieren storniert werden.", n=future),
                "future_bookings": future,
            })
        cancelled = cancel_future_bookings(db, room_id=room.id)
    for key, value in changes.items():
        setattr(room, key, value)
    db.flush()
    db.expire(room, ["floor"])  # die Antwort soll das neue Stockwerk nennen
    return {**_room_dict(db, room, include_desks=False), "cancelled_bookings": cancelled}


@router.delete("/rooms/{room_id}")
def delete_room(room_id: int, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    room = _get_room(db, room_id)
    lock_desks_of_rooms(db, [room.id])
    future = count_future_bookings(db, room.id)
    if future:
        raise HTTPException(
            status_code=409,
            detail=tr("Der Bereich hat noch {n} zukünftige Buchung(en). Bitte zuerst stornieren oder den Bereich deaktivieren.", n=future),
        )
    db.delete(room)
    return {"ok": True}


@router.post("/rooms/{room_id}/apply-room-text-styles")
def apply_room_text_styles(room_id: int, db: Session = Depends(get_db),
                           _: User = Depends(require_perms("admin.rooms"))):
    """Wendet das Standard-Schriftbild auf alle Zimmer des Bereichs an
    (veröffentlichtes Layout und ggf. Entwurf)."""
    room = _get_room(db, room_id, tr("Bereich nicht gefunden."))
    return {"updated": layout_service.apply_room_text_styles(db, room)}


@router.put("/rooms/{room_id}/draft")
def save_draft(room_id: int, payload: LayoutPayload, db: Session = Depends(get_db),
               _: User = Depends(require_perms("admin.rooms"))):
    """Speichert den Editor-Stand als unveröffentlichten Entwurf. Die Buchungsseite
    zeigt weiterhin den zuletzt veröffentlichten Stand."""
    room = _get_room(db, room_id)
    layout_service.save_draft(db, room, payload)
    return {"ok": True, "revision": room.revision}


@router.delete("/rooms/{room_id}/draft")
def discard_draft(room_id: int, base_revision: int | None = None, db: Session = Depends(get_db),
                  _: User = Depends(require_perms("admin.rooms"))):
    """Verwirft den Entwurf; es gilt wieder der zuletzt veröffentlichte Stand.
    `base_revision` wie beim Speichern: 409, wenn der Entwurf inzwischen neuer ist."""
    room = _get_room(db, room_id)
    layout_service.advance_revision(db, room, base_revision)
    room.draft = None
    return {"ok": True, "revision": room.revision}


@router.put("/rooms/{room_id}/layout")
def save_layout(room_id: int, payload: LayoutPayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    """Speichert Layout und Schreibtische aus dem grafischen Editor."""
    room = _get_room(db, room_id)
    notices = layout_service.save_layout(db, room, payload)
    result = _room_dict(db, room)
    result["notices"] = notices
    return result


# --- Export / Import ------------------------------------------------------------

# Größer als bei den Einstellungen: enthält die Bilder eigener Objektarten (nginx: 27 MB)
MAX_ROOM_IMPORT_SIZE = 25_000_000


@router.get("/export")
def export_config(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    data = roomio.export_rooms(db)
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=1),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="raumkonfiguration.json"'},
    )


@router.post("/import")
def import_config(file: UploadFile, db: Session = Depends(get_db),
                  _: User = Depends(require_perms("admin.rooms"))):
    raw = file.file.read(MAX_ROOM_IMPORT_SIZE + 1)
    if len(raw) > MAX_ROOM_IMPORT_SIZE:
        raise HTTPException(status_code=422, detail=tr("Datei zu groß (max. 25 MB)."))
    data = parse_json_file(raw)
    try:
        result = roomio.import_rooms(db, data)
    except roomio.ImportError_ as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse({"ok": True, **result})

"""Export und Import der Raumkonfiguration im JSON-Austauschformat."""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Desk, ParameterDefinition, ParameterValue, Room

FORMAT_ID = "shared-desk-buchung/rooms"
FORMAT_VERSION = 1


class ExportParameter(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    applies_to: Literal["desk", "room", "both"] = "desk"
    value_type: Literal["int", "bool", "text"] = "text"


class ExportElement(BaseModel):
    id: str = ""
    type: Literal["wall", "corridor", "door", "window", "label", "cabinet", "zone"] = "zone"
    x: float = 0
    y: float = 0
    w: float = 10
    h: float = 10
    rotation: float = 0
    text: str = ""
    color: str = Field(default="", max_length=16)


class ExportLayout(BaseModel):
    width: int = Field(default=1000, ge=200, le=5000)
    height: int = Field(default=600, ge=200, le=5000)
    elements: list[ExportElement] = []


class ExportDesk(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    x: float = 0
    y: float = 0
    w: float = 120
    h: float = 70
    rotation: float = 0
    color: str = Field(default="#d9c8a9", max_length=16)
    is_active: bool = True
    params: dict[str, str] = {}


class ExportRoom(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    room_number: str = Field(min_length=1, max_length=64)
    description: str = ""
    is_active: bool = True
    layout: ExportLayout = ExportLayout()
    desks: list[ExportDesk] = []
    params: dict[str, str] = {}


class ExportFile(BaseModel):
    format: str
    version: int
    parameters: list[ExportParameter] = []
    rooms: list[ExportRoom] = []


def _param_values(db: Session, *, desk_id: int | None = None, room_id: int | None = None) -> dict[str, str]:
    q = select(ParameterValue)
    q = q.where(ParameterValue.desk_id == desk_id) if desk_id else q.where(ParameterValue.room_id == room_id)
    return {v.definition.name: v.value for v in db.scalars(q) if v.definition}


def export_rooms(db: Session) -> dict:
    parameters = [
        ExportParameter(name=d.name, applies_to=d.applies_to, value_type=d.value_type)
        for d in db.scalars(select(ParameterDefinition).order_by(ParameterDefinition.name))
    ]
    rooms = []
    for room in db.scalars(select(Room).order_by(Room.room_number)):
        desks = [
            ExportDesk(
                name=d.name, x=d.x, y=d.y, w=d.w, h=d.h, rotation=d.rotation,
                color=d.color, is_active=d.is_active,
                params=_param_values(db, desk_id=d.id),
            )
            for d in sorted(room.desks, key=lambda d: d.name)
        ]
        rooms.append(
            ExportRoom(
                name=room.name,
                room_number=room.room_number,
                description=room.description,
                is_active=room.is_active,
                layout=ExportLayout(**(room.layout or {})),
                desks=desks,
                params=_param_values(db, room_id=room.id),
            )
        )
    return ExportFile(
        format=FORMAT_ID, version=FORMAT_VERSION, parameters=parameters, rooms=rooms
    ).model_dump()


class ImportError_(Exception):
    pass


def _set_param(db: Session, defs: dict[str, ParameterDefinition], name: str, value: str,
               *, desk_id: int | None = None, room_id: int | None = None) -> None:
    definition = defs.get(name)
    if definition is None:
        return
    existing = db.scalar(
        select(ParameterValue).where(
            ParameterValue.definition_id == definition.id,
            ParameterValue.desk_id == desk_id,
            ParameterValue.room_id == room_id,
        )
    )
    if existing:
        existing.value = value
    else:
        db.add(ParameterValue(definition_id=definition.id, desk_id=desk_id, room_id=room_id, value=value))


def import_rooms(db: Session, data: dict) -> dict:
    """Importiert eine Raumkonfiguration. Räume werden anhand der Raumnummer aktualisiert
    oder neu angelegt; Schreibtische anhand ihres Namens im Raum."""
    try:
        parsed = ExportFile.model_validate(data)
    except ValidationError as exc:
        raise ImportError_(f"Ungültiges JSON-Format: {exc.errors()[0].get('msg', exc)}") from exc
    if parsed.format != FORMAT_ID:
        raise ImportError_(f"Unbekanntes Format '{parsed.format}' (erwartet: '{FORMAT_ID}')")
    if parsed.version != FORMAT_VERSION:
        raise ImportError_(f"Nicht unterstützte Version {parsed.version}")

    stats = {"rooms_created": 0, "rooms_updated": 0, "desks_created": 0, "desks_updated": 0,
             "desks_deactivated": 0, "parameters_created": 0}

    defs: dict[str, ParameterDefinition] = {
        d.name: d for d in db.scalars(select(ParameterDefinition))
    }
    for p in parsed.parameters:
        if p.name not in defs:
            d = ParameterDefinition(name=p.name, applies_to=p.applies_to, value_type=p.value_type)
            db.add(d)
            db.flush()
            defs[p.name] = d
            stats["parameters_created"] += 1

    for r in parsed.rooms:
        room = db.scalar(select(Room).where(Room.room_number == r.room_number))
        if room is None:
            room = Room(room_number=r.room_number, name=r.name)
            db.add(room)
            stats["rooms_created"] += 1
        else:
            stats["rooms_updated"] += 1
        room.name = r.name
        room.description = r.description
        room.is_active = r.is_active
        room.layout = r.layout.model_dump()
        db.flush()

        imported_names = {d.name for d in r.desks}
        existing = {d.name: d for d in room.desks}
        for dd in r.desks:
            desk = existing.get(dd.name)
            if desk is None:
                desk = Desk(room_id=room.id, name=dd.name)
                db.add(desk)
                stats["desks_created"] += 1
            else:
                stats["desks_updated"] += 1
            desk.x, desk.y, desk.w, desk.h = dd.x, dd.y, dd.w, dd.h
            desk.rotation = dd.rotation
            desk.color = dd.color
            desk.is_active = dd.is_active
            db.flush()
            for name, value in dd.params.items():
                _set_param(db, defs, name, value, desk_id=desk.id)
        # Nicht mehr enthaltene Tische deaktivieren (Buchungshistorie bleibt erhalten)
        for name, desk in existing.items():
            if name not in imported_names and desk.is_active:
                desk.is_active = False
                stats["desks_deactivated"] += 1

        for name, value in r.params.items():
            _set_param(db, defs, name, value, room_id=room.id)

    db.flush()
    return stats

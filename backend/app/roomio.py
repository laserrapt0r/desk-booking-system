"""Export und Import der Raumkonfiguration im JSON-Austauschformat."""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Desk, Floor, Location, ParameterDefinition, ParameterValue, Room, User


def _get_or_create_floor(db: Session, location_name: str, floor_name: str) -> Floor:
    location = db.scalar(select(Location).where(Location.name == location_name))
    if location is None:
        location = Location(name=location_name)
        db.add(location)
        db.flush()
    floor = db.scalar(
        select(Floor).where(Floor.location_id == location.id, Floor.name == floor_name)
    )
    if floor is None:
        floor = Floor(location_id=location.id, name=floor_name)
        db.add(floor)
        db.flush()
    return floor

FORMAT_ID = "shared-desk-buchung/rooms"
FORMAT_VERSION = 2  # v2: Zimmer-Elemente ("room"), Gänge als Polylinie (points)
SUPPORTED_VERSIONS = (1, 2)


class ExportParameter(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    applies_to: Literal["desk", "room", "both"] = "desk"
    value_type: Literal["int", "bool", "text"] = "text"


class Point(BaseModel):
    x: float = 0
    y: float = 0


ELEMENT_TYPES = (
    "room", "wall", "corridor", "door", "window", "label", "cabinet", "locker",
    "stairs", "zone", "server", "copier", "supply_cabinet",
    "fire_extinguisher", "defibrillator", "first_aid",
    # Küche & Versorgung (frei platzierbar, z. B. Kaffeemaschine auf der Küchenzeile)
    "water_dispenser", "kitchen", "coffee_machine", "fridge", "dishwasher",
    # Sanitär-Piktogramme und Aktenvernichter
    "wc_women", "wc_men", "wc_accessible", "shower", "shredder",
    # Fluchtweg-Schilder (Rettungszeichen mit Richtungspfeil)
    "escape_route_left", "escape_route_right",
    # Viko-System (Videokonferenz) und Tischkicker
    "viko_system", "kicker",
)

# Einrichtung, die der Überlappungsprüfung unterliegt (Sicherheits-Icons sind
# wandmontiert und ausgenommen)
FURNITURE_ELEMENT_TYPES = ("cabinet", "locker", "server", "copier", "supply_cabinet",
                           "shredder", "viko_system", "kicker")

FURNITURE_LABELS = {
    "cabinet": "Schrank", "locker": "Spind", "server": "Server",
    "copier": "Kopierer", "supply_cabinet": "Büromittelschrank",
    "viko_system": "Viko-System", "kicker": "Tischkicker",
    "shredder": "Aktenvernichter",
}


class TextStyle(BaseModel):
    """Schriftbild einer Zimmer-Textausgabe; 0/""/None = Standardwert."""
    font_size: float = 0
    color: str = Field(default="", max_length=16)
    bold: bool | None = None
    italic: bool | None = None


class RoomTextStyles(BaseModel):
    """Schriftbild der drei Textausgaben eines Zimmers."""
    name: TextStyle = Field(default_factory=TextStyle)
    number: TextStyle = Field(default_factory=TextStyle)
    area: TextStyle = Field(default_factory=TextStyle)


class ExportElement(BaseModel):
    id: str = ""
    type: Literal[ELEMENT_TYPES] = "zone"  # type: ignore[valid-type]
    x: float = 0
    y: float = 0
    w: float = 10
    h: float = 10
    rotation: float = 0
    text: str = ""
    color: str = Field(default="", max_length=16)
    # Gänge (Altformat): Polylinien-Stützpunkte (können "ums Eck" gehen); Dicke = h
    points: list[Point] = []
    # Gangabschnitte (ab 0.6): vier Eckpunkte als freies Viereck (auch trapezförmig);
    # jeder Abschnitt ist ein eigenes Element und wird über gemeinsame Ecken angekoppelt
    corners: list[Point] = []
    # Mouseover im Buchungsplan: "" = Standard (Einstellung "Objekte"), "on"/"off" = Override
    hover: Literal["", "on", "off"] = ""
    # Treppenhaus: Richtung des Pfeils ("" = rauf, "down" = runter)
    direction: Literal["", "up", "down"] = ""
    # Zimmer: Beamer vorhanden
    beamer: bool = False
    # Zimmer: Viko-Anlage (Videokonferenz) vorhanden – Standard: nein
    viko: bool = False
    # Zimmer: Raumgröße (m²) im Plan anzeigen (Default: ja)
    show_area: bool = True
    # Zimmer: Raumnummer (Raumnummern gehören an Zimmer, nicht an Gänge)
    room_number: str = Field(default="", max_length=64)
    # Zimmer: frei verschieb- und rotierbarer Beschriftungsblock (Name/Nr./m²);
    # None = automatische Position
    label_x: float | None = None
    label_y: float | None = None
    label_rotation: float = 0
    # Objekt "Beschriftung": Schriftbild (0 = Standardgröße)
    font_size: float = 0
    bold: bool = False
    italic: bool = False
    # Zimmer: Schriftbild der Textausgaben Beschriftung/Raumnummer/Fläche
    text_styles: RoomTextStyles | None = None
    # Zimmer: fest vorgegebene Innenwinkel (Grad) je Ecken-Index ("0", "1", …);
    # nicht enthaltene Ecken sind automatisch (frei ziehbar)
    corner_angles: dict[str, float] = {}


class ExportLayout(BaseModel):
    width: int = Field(default=1000, ge=100, le=20000)
    height: int = Field(default=600, ge=100, le=20000)
    elements: list[ExportElement] = []


class ExportDesk(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    desk_type: Literal["desk", "meeting"] = "desk"
    x: float = 0
    y: float = 0
    w: float = 120
    h: float = 70
    rotation: float = 0
    color: str = Field(default="#d9c8a9", max_length=16)
    is_active: bool = True
    assigned_username: str = ""  # fester Arbeitsplatz (Benutzername)
    params: dict[str, str] = {}


class ExportRoom(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    room_number: str = Field(min_length=1, max_length=64)
    description: str = ""
    is_active: bool = True
    location: str = ""   # Standortname
    floor: str = ""      # Stockwerkname
    sort_order: int = 0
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
                name=d.name, desk_type=d.desk_type or "desk",
                x=d.x, y=d.y, w=d.w, h=d.h, rotation=d.rotation,
                color=d.color, is_active=d.is_active,
                assigned_username=d.assigned_user.username if d.assigned_user else "",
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
                location=room.floor.location.name if room.floor and room.floor.location else "",
                floor=room.floor.name if room.floor else "",
                sort_order=room.sort_order or 0,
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


# --- Geometrie-Validierung ----------------------------------------------------
# Zimmer sind Layout-Elemente vom Typ "room"; Schreibtische müssen mit ihrem
# Mittelpunkt in einem Zimmer liegen. Einrichtungsobjekte (Tische, Schränke)
# dürfen sich nicht überlappen (Prüfung über achsenparallele Hüllrechtecke
# der ggf. rotierten Objekte).

def room_rects(layout: dict) -> list[dict]:
    return [e for e in (layout or {}).get("elements", []) if e.get("type") == "room"]


def _point_in_polygon(px: float, py: float, points: list[dict]) -> bool:
    """Ray-Casting-Test für Polygon-Zimmer (z. B. Trapeze)."""
    inside = False
    j = len(points) - 1
    for i in range(len(points)):
        xi, yi = points[i]["x"], points[i]["y"]
        xj, yj = points[j]["x"], points[j]["y"]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def zimmer_label_for_desk(desk) -> str:
    """Bezeichnung des Zimmers, in dem ein Schreibtisch steht
    (Raumnummer, sonst Beschriftung; leer wenn keinem Zimmer zuordenbar)."""
    layout = desk.room.layout if desk.room else None
    cx, cy = desk.x + desk.w / 2, desk.y + desk.h / 2
    for zimmer in room_rects(layout or {}):
        points = zimmer.get("points") or []
        if len(points) >= 3:
            inside = _point_in_polygon(cx, cy, points)
        else:
            inside = (zimmer["x"] <= cx <= zimmer["x"] + zimmer["w"]
                      and zimmer["y"] <= cy <= zimmer["y"] + zimmer["h"])
        if inside:
            return (zimmer.get("room_number") or "").strip() or (zimmer.get("text") or "").strip()
    return ""


def center_in_any_room(layout: dict, x: float, y: float, w: float, h: float) -> bool:
    cx, cy = x + w / 2, y + h / 2
    for room in room_rects(layout):
        points = room.get("points") or []
        if len(points) >= 3:
            # Polygon-Zimmer (z. B. Trapez)
            if _point_in_polygon(cx, cy, points):
                return True
        elif room["x"] <= cx <= room["x"] + room["w"] and room["y"] <= cy <= room["y"] + room["h"]:
            return True
    return False


def _rotated_aabb(x: float, y: float, w: float, h: float, rotation: float) -> tuple[float, float, float, float]:
    """Achsenparalleles Hüllrechteck eines um den Mittelpunkt rotierten Rechtecks."""
    import math

    cx, cy = x + w / 2, y + h / 2
    rad = math.radians(rotation or 0)
    half_w = (abs(w * math.cos(rad)) + abs(h * math.sin(rad))) / 2
    half_h = (abs(w * math.sin(rad)) + abs(h * math.cos(rad))) / 2
    return cx - half_w, cy - half_h, cx + half_w, cy + half_h


def _overlaps(a: tuple, b: tuple, tolerance: float = 1.0) -> bool:
    return (
        a[0] < b[2] - tolerance and a[2] > b[0] + tolerance
        and a[1] < b[3] - tolerance and a[3] > b[1] + tolerance
    )


def validate_furniture(layout: dict, desks: list[dict]) -> list[str]:
    """Prüft Platzierungsregeln; liefert Liste verständlicher Fehlermeldungen.

    - Aktive Schreibtische müssen in einem Zimmer liegen.
    - Einrichtungsobjekte (aktive Tische + Schränke) dürfen sich nicht überlappen.
    """
    errors: list[str] = []
    if not room_rects(layout):
        if any(d.get("is_active", True) for d in desks):
            errors.append("Es ist kein Zimmer angelegt. Bitte zuerst ein Zimmer (Raum) platzieren.")
        return errors

    furniture: list[tuple[str, tuple]] = []
    for desk in desks:
        if not desk.get("is_active", True):
            continue
        if not center_in_any_room(layout, desk["x"], desk["y"], desk["w"], desk["h"]):
            errors.append(f"Schreibtisch '{desk['name']}' liegt außerhalb eines Zimmers.")
        furniture.append((f"Schreibtisch '{desk['name']}'",
                          _rotated_aabb(desk["x"], desk["y"], desk["w"], desk["h"], desk.get("rotation", 0))))
    for element in (layout or {}).get("elements", []):
        if element.get("type") in FURNITURE_ELEMENT_TYPES:
            kind = FURNITURE_LABELS.get(element.get("type"), "Objekt")
            label = f"{kind} '{element.get('text') or element.get('id')}'"
            furniture.append((label, _rotated_aabb(element["x"], element["y"],
                                                   element["w"], element["h"], element.get("rotation", 0))))
    for i, (name_a, box_a) in enumerate(furniture):
        for name_b, box_b in furniture[i + 1:]:
            if _overlaps(box_a, box_b):
                errors.append(f"{name_a} überlappt mit {name_b}.")
    return errors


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
    if parsed.version not in SUPPORTED_VERSIONS:
        raise ImportError_(f"Nicht unterstützte Version {parsed.version}")

    # Kompatibilität Version 1: Layouts ohne Zimmer-Elemente erhalten automatisch
    # ein Zimmer um alle Schreibtische, damit die Platzierungsregeln erfüllt sind.
    for r in parsed.rooms:
        has_room = any(e.type == "room" for e in r.layout.elements)
        if not has_room and r.desks:
            x0 = max(0.0, min(d.x for d in r.desks) - 40)
            y0 = max(0.0, min(d.y for d in r.desks) - 40)
            x1 = max(d.x + d.w for d in r.desks) + 40
            y1 = max(d.y + d.h for d in r.desks) + 40
            r.layout.elements.append(ExportElement(
                id="auto-zimmer", type="room", x=x0, y=y0, w=x1 - x0, h=y1 - y0,
                text="Zimmer", color="#f8fafc",
            ))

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
        room.sort_order = r.sort_order
        room.layout = r.layout.model_dump()
        if r.location or r.floor:
            room.floor_id = _get_or_create_floor(db, r.location or "Standort", r.floor or "Stockwerk").id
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
            desk.desk_type = dd.desk_type
            desk.x, desk.y, desk.w, desk.h = dd.x, dd.y, dd.w, dd.h
            desk.rotation = dd.rotation
            desk.color = dd.color
            desk.is_active = dd.is_active
            if dd.assigned_username:
                assigned = db.scalar(
                    select(User).where(User.username == dd.assigned_username.lower())
                )
                desk.assigned_user_id = assigned.id if assigned else None
            else:
                desk.assigned_user_id = None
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

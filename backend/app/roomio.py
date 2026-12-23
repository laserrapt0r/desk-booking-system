"""Export und Import der Raumkonfiguration im JSON-Austauschformat.

Geometrie (Zimmer, Platzierungsregeln) liegt in geometry.py; hier steht nur
das Austauschformat samt Export/Import.
"""
import base64
import binascii
import itertools
import re
from collections import Counter
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import clock, geometry, images, object_types
from .fields import ImportName, OptionalName, ParamValue, SortOrder, german_message
from .i18n import SOURCE, default_language, tr, use_language
from .locks import OBJECT_TYPES, ROOM_IMPORT, advisory_lock
from .models import Desk, Floor, Location, ObjectType, ParameterDefinition, Room, User
from .services.assignments import assign_desk, find_assignee
from .services.booking_rules import cancel_future_bookings, lock_desks_of_rooms
from .services.parameters import (
    apply_param_values,
    definitions_by_name,
    params_for_desks,
    params_for_rooms,
)
from .services.rooms import location_floor_names
from .services.users import look_up_unknown


# Farbangaben: Hex-Farbe (#rgb … #rrggbbaa), bei Layout-Elementen/Textstilen
# zusätzlich leer (= Standardfarbe)
COLOR_PATTERN = r"^#[0-9a-fA-F]{3,8}$"
OPTIONAL_COLOR_PATTERN = r"^(#[0-9a-fA-F]{3,8})?$"

FORMAT_ID = "shared-desk-buchung/rooms"
SETTINGS_FORMAT_ID = "shared-desk-buchung/settings"
FORMAT_VERSION = 2  # v2: Zimmer-Elemente ("room"), Gänge als Polylinie (points)
SUPPORTED_VERSIONS = (1, 2)


def format_matches(value: object, expected: str) -> bool:
    """Bis 0.21.0 trug die Kennung einen Zusatz (`shared-desk-buchung-<zusatz>/…`):
    Damit exportierte Dateien bleiben importierbar."""
    return isinstance(value, str) and re.sub(r"^(shared-desk-buchung)-[a-z]+/", r"\1/", value) == expected


# Wertebereiche für Geometrie: großzügig (Pläne sind höchstens 20000 px groß),
# aber endlich – NaN/Unendlich würden Speichern (JSONB) bzw. jede spätere
# Ausgabe scheitern lassen
COORD_LIMIT = 50000
Coord = Annotated[float, Field(ge=-COORD_LIMIT, le=COORD_LIMIT, allow_inf_nan=False)]
Size = Annotated[float, Field(ge=0, le=COORD_LIMIT, allow_inf_nan=False)]
PositiveSize = Annotated[float, Field(gt=0, le=COORD_LIMIT, allow_inf_nan=False)]
Angle = Annotated[float, Field(ge=-36000, le=36000, allow_inf_nan=False)]
FontSize = Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)]
# Höchstzahlen je Plan bzw. Datei
MAX_ELEMENTS = 5000
MAX_POINTS = 100  # Ecken je Zimmer; die Prüfung auf Überschneidungen wächst quadratisch
MAX_DESKS = 2000
MAX_ROOMS = 1000
MAX_PARAMS = 200


class ExportParameter(BaseModel):
    name: ImportName
    applies_to: Literal["desk", "room", "both"] = "desk"
    value_type: Literal["int", "bool", "text"] = "text"


class Point(BaseModel):
    x: Coord = 0
    y: Coord = 0


ELEMENT_TYPES = (
    "room", "wall", "corridor", "door", "window", "label", "cabinet", "locker",
    "stairs", "elevator", "zone", "server", "copier", "supply_cabinet",
    "fire_extinguisher", "defibrillator", "first_aid",
    # Küche & Versorgung (frei platzierbar, z. B. Kaffeemaschine auf der Küchenzeile)
    "water_dispenser", "kitchen", "coffee_machine", "fridge", "dishwasher",
    # Sanitär-Piktogramme und Aktenvernichter
    "wc_women", "wc_men", "wc_accessible", "shower", "shredder",
    # Fluchtweg-Schilder (Rettungszeichen mit Richtungspfeil)
    "escape_route_left", "escape_route_right",
    # Viko-System (Videokonferenz) und Tischkicker
    "viko_system", "kicker",
    # Weitere Sicherheitszeichen
    "fire_alarm", "fire_hose", "assembly_point", "emergency_phone", "eye_wash", "emergency_shower",
    # Weitere Piktogramme
    "reception", "coat_rack", "phone_booth", "quiet_room", "canteen", "library", "mail_room",
    "bulletin_board", "snack_machine", "drinks_machine", "plant", "waste_bin", "recycling",
    "wc_all", "bicycle_parking", "car_parking", "ev_charging",
)

class TextStyle(BaseModel):
    """Schriftbild einer Zimmer-Textausgabe; 0/""/None = Standardwert."""
    font_size: FontSize = 0
    color: str = Field(default="", max_length=16, pattern=OPTIONAL_COLOR_PATTERN)
    bold: bool | None = None
    italic: bool | None = None


class RoomTextStyles(BaseModel):
    """Schriftbild der drei Textausgaben eines Zimmers."""
    name: TextStyle = Field(default_factory=TextStyle)
    number: TextStyle = Field(default_factory=TextStyle)
    area: TextStyle = Field(default_factory=TextStyle)


class ExportElement(BaseModel):
    id: str = Field(default="", max_length=200)
    type: Literal[ELEMENT_TYPES] | object_types.Key = "zone"  # type: ignore[valid-type]
    x: Coord = 0
    y: Coord = 0
    w: Size = 10
    h: Size = 10
    rotation: Angle = 0
    text: str = Field(default="", max_length=5000)
    color: str = Field(default="", max_length=16, pattern=OPTIONAL_COLOR_PATTERN)
    # Gänge (Altformat): Polylinien-Stützpunkte (können "ums Eck" gehen); Dicke = h
    points: list[Point] = Field(default=[], max_length=MAX_POINTS)
    # Gangabschnitte (ab 0.6): vier Eckpunkte als freies Viereck (auch trapezförmig);
    # jeder Abschnitt ist ein eigenes Element und wird über gemeinsame Ecken angekoppelt
    corners: list[Point] = Field(default=[], max_length=MAX_POINTS)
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
    label_x: Coord | None = None
    label_y: Coord | None = None
    label_rotation: Angle = 0
    # Objekt "Beschriftung": Schriftbild (0 = Standardgröße)
    font_size: FontSize = 0
    bold: bool = False
    italic: bool = False
    # Zimmer: Schriftbild der Textausgaben Beschriftung/Raumnummer/Fläche
    text_styles: RoomTextStyles | None = None
    # Zimmer: fest vorgegebene Innenwinkel (Grad) je Ecken-Index ("0", "1", …);
    # nicht enthaltene Ecken sind automatisch (frei ziehbar)
    corner_angles: dict[Annotated[str, Field(max_length=10)], Angle] = Field(default={}, max_length=MAX_POINTS)


class ExportLayout(BaseModel):
    width: int = Field(default=1000, ge=100, le=20000)
    height: int = Field(default=600, ge=100, le=20000)
    elements: list[ExportElement] = Field(default=[], max_length=MAX_ELEMENTS)


class ExportDesk(BaseModel):
    name: ImportName
    desk_type: Literal["desk", "meeting"] = "desk"
    x: Coord = 0
    y: Coord = 0
    w: PositiveSize = 120
    h: PositiveSize = 70
    rotation: Angle = 0
    color: str = Field(default="#d9c8a9", max_length=16, pattern=COLOR_PATTERN)
    is_active: bool = True
    assigned_username: str = Field(default="", max_length=255)  # fester Arbeitsplatz (Benutzername)
    params: dict[str, ParamValue] = Field(default={}, max_length=MAX_PARAMS)


class ExportRoom(BaseModel):
    name: ImportName
    room_number: Annotated[ImportName, Field(max_length=64)]
    description: str = ""
    is_active: bool = True
    location: OptionalName = ""   # Standortname
    floor: OptionalName = ""      # Stockwerkname
    # Stelle des Standorts in `locations`: Namen sind nicht eindeutig (None: Datei vor 0.29.0)
    location_ref: int | None = Field(default=None, ge=0)
    sort_order: SortOrder = 0
    layout: ExportLayout = ExportLayout()
    desks: list[ExportDesk] = Field(default=[], max_length=MAX_DESKS)
    params: dict[str, ParamValue] = Field(default={}, max_length=MAX_PARAMS)


class ExportFloor(BaseModel):
    name: ImportName
    sort_order: SortOrder = 0


class ExportLocation(BaseModel):
    name: ImportName
    address: str = Field(default="", max_length=1000)
    country: str = Field(default="", max_length=2)
    region: str = Field(default="", max_length=32)
    timezone: str = Field(default="", max_length=64)
    sort_order: SortOrder = 0
    floors: list[ExportFloor] = Field(default=[], max_length=MAX_ROOMS)  # auch solche ohne Bereiche


class ExportObjectType(BaseModel):
    """Eigene Objektart samt Bild (PNG, base64)."""
    key: object_types.Key
    name: Annotated[ImportName, Field(max_length=100)]
    w: object_types.Centimetres = 100
    h: object_types.Centimetres = 100
    hover: bool = True
    furniture: bool = False
    color: str = Field(default="#94a3b8", pattern=r"^#[0-9a-fA-F]{6}$")
    image: str = Field(default="", max_length=8_000_000)


class ExportFile(BaseModel):
    format: str
    version: int
    parameters: list[ExportParameter] = Field(default=[], max_length=MAX_PARAMS)
    object_types: list[ExportObjectType] = Field(default=[], max_length=object_types.MAX_TYPES)
    locations: list[ExportLocation] = Field(default=[], max_length=MAX_ROOMS)
    rooms: list[ExportRoom] = Field(default=[], max_length=MAX_ROOMS)


def _export_layout(layout: dict | None) -> ExportLayout | dict:
    """Layout im Austauschformat; Altbestände, die die heutige Validierung nicht
    mehr erfüllen, werden unverändert exportiert statt den Export abzubrechen."""
    try:
        return ExportLayout.model_validate(layout or {})
    except ValidationError:
        return layout or {}


def export_rooms(db: Session) -> dict:
    parameters = [
        ExportParameter(name=d.name, applies_to=d.applies_to, value_type=d.value_type).model_dump()
        for d in db.scalars(select(ParameterDefinition).order_by(ParameterDefinition.name))
    ]
    kinds = [
        ExportObjectType.model_construct(
            key=k.key, name=k.name, w=k.w, h=k.h, hover=k.hover, furniture=k.furniture, color=k.color,
            image=base64.b64encode(k.image).decode() if k.image else "").model_dump()
        for k in object_types.all_types(db, with_images=True)
    ]
    stored = db.scalars(select(Location).order_by(Location.sort_order, Location.name, Location.id)).all()
    position = {loc.id: index for index, loc in enumerate(stored)}
    locations = [
        ExportLocation.model_construct(name=loc.name, address=loc.address, country=loc.country,
                                       region=loc.region, timezone=loc.timezone, sort_order=loc.sort_order or 0,
                                       floors=[ExportFloor.model_construct(name=f.name, sort_order=f.sort_order or 0)
                                               for f in loc.floors]).model_dump()
        for loc in stored
    ]
    all_rooms = db.scalars(select(Room).order_by(Room.room_number)).all()
    desk_values = params_for_desks(db, [d.id for r in all_rooms for d in r.desks])
    room_values = params_for_rooms(db, [r.id for r in all_rooms])
    rooms = []
    for room in all_rooms:
        desks = [
            ExportDesk.model_construct(
                name=d.name, desk_type=d.desk_type or "desk",
                **geometry.desk_box(d),
                color=d.color, is_active=d.is_active,
                assigned_username=d.assigned_user.username if d.assigned_user else "",
                params=desk_values[d.id],
            ).model_dump()
            for d in sorted(room.desks, key=lambda d: d.name)
        ]
        location, floor = location_floor_names(room)
        layout = _export_layout(room.layout)
        rooms.append({
            "name": room.name,
            "room_number": room.room_number,
            "description": room.description,
            "is_active": room.is_active,
            "location": location,
            "floor": floor,
            "location_ref": position.get(room.floor.location_id) if room.floor else None,
            "sort_order": room.sort_order or 0,
            "layout": layout.model_dump() if isinstance(layout, ExportLayout) else layout,
            "desks": desks,
            "params": room_values[room.id],
        })
    return {"format": FORMAT_ID, "version": FORMAT_VERSION, "parameters": parameters, "object_types": kinds,
            "locations": locations, "rooms": rooms}


class ImportError_(Exception):
    pass


# Höchstzahl einzeln aufgeführter Platzierungs-Hinweise je Import
MAX_WARNINGS = 50


def _placement_warnings(rooms: list[ExportRoom], own_furniture: dict[str, str]) -> list[str]:
    """Verstöße gegen die Platzierungsregeln. Der Import lehnt sie nicht ab (ältere
    Exporte bleiben nutzbar), nennt sie aber: Der Editor speichert den Bereich erst
    wieder, wenn sie behoben sind."""
    found = (
        tr("Bereich '{area}': {message}", area=r.room_number, message=message)
        for r in rooms
        for message in geometry.validate_furniture(
            r.layout.model_dump(), [d.model_dump() for d in r.desks], own_furniture)
    )
    warnings = list(itertools.islice(found, MAX_WARNINGS))
    if next(found, None) is not None:
        warnings.append(tr("… und weitere Hinweise."))
    return warnings


def _find_assignees(db: Session, rooms: list[ExportRoom]) -> dict[str, User]:
    """Personen aller festen Zuweisungen. Unbekannte oder deaktivierte brechen den
    Import ab – sonst würden ihre Plätze unbemerkt frei buchbar."""
    found: dict[str, User] = {}
    problems: list[str] = []
    names = sorted({d.assigned_username.strip() for r in rooms for d in r.desks} - {""})
    entries = look_up_unknown(db, names)  # AD nicht erreichbar: bricht hier mit 503 ab
    for name in names:
        try:
            found[name] = find_assignee(db, name, entries)
        except HTTPException as exc:
            problems.append(str(exc.detail))
    if problems:
        shown = " ".join(problems[:5])
        if len(problems) > 5:
            shown += " " + tr("(und {n} weitere)", n=len(problems) - 5)
        raise ImportError_(tr("Feste Arbeitsplätze können nicht zugewiesen werden: {names}", names=shown))
    return found


def _checked_images(db: Session, parsed: ExportFile) -> dict[str, bytes]:
    """Bilder der neuen Objektarten prüfen und neu aufbauen. Vor allen Sperren: Der Virenscan kann dauern."""
    keys = [entry.key for entry in parsed.object_types]
    repeated = sorted({entry.name for entry in parsed.object_types if keys.count(entry.key) > 1})
    if repeated:
        raise ImportError_(tr("Die Datei enthält eigene Objektarten mehrfach: {names}", names=", ".join(repeated)))
    known = set(db.scalars(select(ObjectType.key)))
    object_types.ensure_room_for(db, extra_types=len(set(keys) - known))  # vor der Rechenarbeit
    return {entry.key: object_types.checked_image(_decoded(entry))
            for entry in parsed.object_types if entry.image and entry.key not in known}


def _differs(present: ObjectType, entry: ExportObjectType) -> bool:
    return (any(getattr(present, f) != getattr(entry, f) for f in ("name", "w", "h", "hover", "furniture", "color"))
            or present.image_hash != (images.fingerprint(_decoded(entry)) if entry.image else ""))


def _free_name(name: str, taken: set[str]) -> str:
    """Der Name selbst oder, wenn er vergeben ist, mit Zähler: Gleiche Namen wären nicht zu unterscheiden."""
    candidate, number = name, 2
    while candidate.casefold() in taken:
        suffix = f" ({number})"
        candidate, number = name[:100 - len(suffix)] + suffix, number + 1
    return candidate


def _import_object_types(db: Session, parsed: ExportFile, checked: dict[str, bytes]) -> tuple[int, list[str]]:
    """Legt fehlende eigene Objektarten an; vorhandene bleiben, wie sie sind. Rückgabe: (Anzahl neuer, Hinweise)."""
    if parsed.object_types:
        advisory_lock(db, OBJECT_TYPES)
    known = {k.key: k for k in db.scalars(select(ObjectType).execution_options(populate_existing=True))}
    created, notes = 0, []
    for entry in parsed.object_types:
        present = known.get(entry.key)
        if present:
            if _differs(present, entry):
                notes.append(tr("Die eigene Objektart '{name}' ist schon vorhanden und bleibt unverändert; die Datei beschreibt sie anders.", name=present.name))
            continue
        object_types.ensure_room_for(db, extra_types=1)
        name = _free_name(entry.name, {k.name.casefold() for k in known.values()})
        if name != entry.name:
            notes.append(tr("Eine eigene Objektart namens '{name}' gibt es schon; die aus der Datei heißt jetzt '{new}'.", name=entry.name, new=name))
        kind = ObjectType(**{**entry.model_dump(exclude={"image"}), "name": name})
        db.add(kind)
        db.flush()
        known[entry.key] = kind
        if entry.image:
            # Fehlt nur, wenn die Art seit _checked_images gelöscht wurde
            object_types.set_image(db, kind, checked.get(entry.key) or object_types.checked_image(_decoded(entry)))
            db.flush()
        created += 1
    try:
        object_types.ensure_known(db, [r.layout.model_dump() for r in parsed.rooms])
    except HTTPException as exc:
        raise ImportError_(tr("Die Datei verwendet eigene Objektarten, die sie nicht mitliefert.")) from exc
    return created, notes


def _decoded(entry: ExportObjectType) -> bytes:
    try:
        return base64.b64decode(entry.image, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImportError_(tr("Das Bild der Objektart '{name}' ist beschädigt.", name=entry.name)) from exc


def _match_twins(db: Session, parsed: ExportFile, twins: set[str]) -> dict[int, Location]:
    """Vorhandene Standorte zu den Einträgen, deren Namen die Datei mehrfach enthält. Zuerst zählen genau
    dieselben Angaben, dann, wo die Bereiche des Eintrags heute liegen (Adresse geändert), zuletzt nur der
    Name – wie bei eindeutigen Namen behält der Standort seine Angaben. Reihenfolge wie im Export."""
    free = list(db.scalars(select(Location).where(Location.name.in_(twins))
                           .order_by(Location.sort_order, Location.name, Location.id)))
    if not free:
        return {}
    homes = dict(db.execute(select(Room.room_number, Floor.location_id).join(Floor, Room.floor_id == Floor.id)).tuples().all())
    here = Counter((r.location_ref, homes.get(r.room_number)) for r in parsed.rooms)  # (Eintrag, Standort) → Bereiche
    matched: dict[int, Location] = {}
    place = ("country", "region", "timezone")
    for fields, with_rooms in ((("address", *place), True), (("address", *place), False), ((), True), (place, False), ((), False)):
        pairs = [(index, loc) for index, known in enumerate(parsed.locations) for loc in free
                 if index not in matched and loc.name == known.name and (here[index, loc.id] or not with_rooms)
                 and all(getattr(loc, f) == getattr(known, f) for f in fields)]
        for index, loc in sorted(pairs, key=lambda pair: -here[pair[0], pair[1].id]):  # die meisten Bereiche zuerst
            if index not in matched and loc in free:
                matched[index] = loc
                free.remove(loc)
    return matched


def _create_location(db: Session, known: ExportLocation) -> Location:
    try:
        clock.check_place(known.country, known.region, known.timezone)
    except ValueError as exc:
        raise ImportError_(tr("Standort '{location}': {error}", location=known.name, error=exc)) from exc
    location = Location(**known.model_dump(exclude={"floors"}))
    db.add(location)
    db.flush()
    db.add_all(Floor(location_id=location.id, **f.model_dump()) for f in known.floors)
    db.flush()
    return location


def _get_or_create_floor(db: Session, location_name: str, floor_name: str,
                         details: dict[str, ExportLocation], location: Location | None = None) -> Floor:
    """Neue Standorte erhalten Adresse, Land und Zeitzone aus `details`; vorhandene bleiben,
    wie sie sind. Leerer Name: Vorgabe in der Sprache der Installation – vorhandene deutsch benannte
    (vor einem Sprachwechsel angelegt) werden weiterverwendet."""
    with use_language(default_language(db) or SOURCE):
        default_location, default_floor = tr("Standort"), tr("Stockwerk")
    if location is None:
        location = db.scalar(select(Location).where(Location.name == (location_name or default_location))
                             .order_by(Location.id).limit(1))
    if location is None and not location_name:
        location = db.scalar(select(Location).where(Location.name == "Standort").order_by(Location.id).limit(1))
    location_name, wanted_floor = location_name or default_location, floor_name or default_floor
    if location is None:
        location = _create_location(db, details.get(location_name) or ExportLocation(name=location_name))
    floor = db.scalar(
        select(Floor).where(Floor.location_id == location.id, Floor.name == wanted_floor).order_by(Floor.id).limit(1)
    )
    if floor is None and not floor_name:
        floor = db.scalar(select(Floor).where(Floor.location_id == location.id, Floor.name == "Stockwerk"))
    if floor is None:
        known = details.get(location.name)
        order = {f.name: f.sort_order for f in known.floors} if known else {}
        floor = Floor(location_id=location.id, name=wanted_floor, sort_order=order.get(wanted_floor, 0))
        db.add(floor)
        db.flush()
    return floor


def _where(error: dict) -> str:
    """Meldung samt Stelle in der Datei, z. B. „rooms.3.desks.12.w: …“ (gezählt ab 0 wie in JSON)."""
    # Bei mehreren zulässigen Arten hängt Pydantic die Bezeichnung der Art an, z. B. "literal['room', …]"
    path = ".".join(str(part) for part in error["loc"] if not re.search(r"\W", str(part)))
    message = german_message({**error, "loc": ()})
    return f"{path}: {message}" if path else message


def import_rooms(db: Session, data: dict) -> dict:
    """Importiert eine Raumkonfiguration. Bereiche werden anhand der Kennung aktualisiert
    oder neu angelegt; Schreibtische anhand ihres Namens im Raum.
    Rückgabe: {"stats": Zähler, "warnings": Hinweise zu Stornierungen und
    zur Platzierung}."""
    try:
        parsed = ExportFile.model_validate(data)
    except ValidationError as exc:
        raise ImportError_(tr("Ungültiges JSON-Format: {error}", error=_where(exc.errors()[0]))) from exc
    if not format_matches(parsed.format, FORMAT_ID):
        raise ImportError_(tr("Unbekanntes Format '{format}' (erwartet: '{expected}')", format=parsed.format, expected=FORMAT_ID))
    if parsed.version not in SUPPORTED_VERSIONS:
        raise ImportError_(tr("Nicht unterstützte Version {version}", version=parsed.version))

    numbers = [r.room_number for r in parsed.rooms]
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    if repeated:
        # Der zweite Eintrag überschriebe den ersten und stornierte Buchungen
        raise ImportError_(tr("Die Datei enthält Bereichskennungen mehrfach: {numbers}", numbers=", ".join(repeated)))
    for r in parsed.rooms:
        names = [d.name for d in r.desks]
        duplicates = sorted({n for n in names if names.count(n) > 1})
        if duplicates:
            raise ImportError_(
                tr("Bereich '{area}': doppelte Schreibtischnamen: {names}", area=r.room_number, names=", ".join(duplicates))
            )

    # Der Vorgabename wird gespeichert: in der Sprache der Installation, nicht der Person
    with use_language(default_language(db) or SOURCE):
        default_room = tr("Zimmer")

    # Kompatibilität Version 1: Layouts ohne Zimmer-Elemente erhalten automatisch
    # ein Zimmer um alle Schreibtische, damit die Platzierungsregeln erfüllt sind.
    for r in parsed.rooms:
        has_room = any(e.type == "room" for e in r.layout.elements)
        if not has_room and r.desks:
            x0 = max(0.0, min(d.x for d in r.desks) - 40)
            y0 = max(0.0, min(d.y for d in r.desks) - 40)
            x1 = max(d.x + d.w for d in r.desks) + 40
            y1 = max(d.y + d.h for d in r.desks) + 40
            try:
                r.layout.elements.append(ExportElement(
                    id="auto-zimmer", type="room", x=x0, y=y0, w=x1 - x0, h=y1 - y0,
                    text=default_room, color="#f8fafc",
                ))
            except ValidationError as exc:
                raise ImportError_(tr("Bereich '{area}': Die Schreibtische liegen außerhalb des darstellbaren Bereichs.", area=r.room_number)) from exc

    checked = _checked_images(db, parsed)
    # Parallele Importe nacheinander: Standorte und Stockwerke werden per Name
    # gesucht und sonst angelegt – ohne Eindeutigkeit in der Datenbank
    advisory_lock(db, ROOM_IMPORT)
    locations = {loc.name: loc for loc in parsed.locations}
    places_by_name: dict[str, set[tuple[str, str, str]]] = {}
    for loc in parsed.locations:
        places_by_name.setdefault(loc.name, set()).add((loc.country, loc.region, loc.timezone))
    # Mehrfach vergebene Namen: nach der Stelle in der Datei zuordnen
    twins = {name for name in locations if sum(loc.name == name for loc in parsed.locations) > 1}
    resolved = _match_twins(db, parsed, twins)

    def twin(index: int) -> Location:
        if index not in resolved:
            resolved[index] = _create_location(db, parsed.locations[index])
        return resolved[index]

    # Vor dem Sperren der Tische und Objektarten: das Nachschlagen im AD kann dauern
    assignees = _find_assignees(db, parsed.rooms)
    types_created, notes = _import_object_types(db, parsed, checked)
    warnings = notes + _placement_warnings(parsed.rooms, object_types.furniture_names(db))
    ambiguous = {r.location for r in parsed.rooms if r.location in twins and r.location_ref is None}
    warnings += [tr("Die Datei enthält mehrere Standorte namens '{location}'. Bitte die Zuordnung der Bereiche prüfen.",
                    location=name) for name in sorted(ambiguous)]
    warnings += [tr("Der Standort '{location}' enthält in der Datei mehrere Stockwerke namens '{floor}'. Bitte die Zuordnung der Bereiche prüfen.",
                    location=loc.name, floor=name)
                 for loc in parsed.locations for name, n in Counter(f.name for f in loc.floors).items() if n > 1]

    cancellations: list[str] = []

    stats = {"rooms_created": 0, "rooms_updated": 0, "desks_created": 0, "desks_updated": 0,
             "desks_deactivated": 0, "parameters_created": 0, "object_types_created": types_created}

    defs = definitions_by_name(db)
    # Merkmale, die der Export kannte: Fehlt ein Wert in der Datei, war er dort nicht gesetzt
    exported = {p.name for p in parsed.parameters}
    for p in parsed.parameters:
        if p.name not in defs:
            d = ParameterDefinition(name=p.name, applies_to=p.applies_to, value_type=p.value_type)
            db.add(d)
            db.flush()
            defs[p.name] = d
            stats["parameters_created"] += 1

    # Alle Tische der betroffenen Bereiche vorab gemeinsam sperren (siehe
    # lock_desks_of_rooms) – vor jeder Änderung, in fester Reihenfolge
    lock_desks_of_rooms(db, list(db.scalars(
        select(Room.id).where(Room.room_number.in_([r.room_number for r in parsed.rooms]))
    )))

    differing: set[str] = set()  # vorhandene Standorte mit anderen Angaben als in der Datei
    for r in parsed.rooms:
        # Sperren: ein gleichzeitig gespeicherter Entwurf zählt sonst dieselbe Revision hoch
        room = db.scalar(select(Room).where(Room.room_number == r.room_number)
                         .with_for_update().execution_options(populate_existing=True))
        if room is None:
            room = Room(room_number=r.room_number, name=r.name)
            db.add(room)
            stats["rooms_created"] += 1
        else:
            stats["rooms_updated"] += 1
        room.name = r.name
        room.description = r.description
        if not r.is_active and room.id:
            cancelled = cancel_future_bookings(db, room_id=room.id)
            if cancelled:
                cancellations.append(tr("Bereich '{area}' ist deaktiviert; {n} künftige Buchung(en) wurden storniert.",
                                        area=r.room_number, n=cancelled))
        room.is_active = r.is_active
        room.sort_order = r.sort_order
        room.layout = r.layout.model_dump()
        room.revision = (room.revision or 0) + 1  # offene Editoren erkennen den neuen Stand
        room.draft = None  # Import ersetzt den Stand – ein alter Entwurf passt nicht mehr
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
            if desk.id and desk.is_active and not dd.is_active:
                cancelled = cancel_future_bookings(db, desk_id=desk.id)
                if cancelled:
                    cancellations.append(tr("Bereich '{area}': Schreibtisch '{desk}' ist deaktiviert; {n} künftige Buchung(en) wurden storniert.",
                                            area=r.room_number, desk=dd.name, n=cancelled))
            desk.is_active = dd.is_active
            cancelled = assign_desk(db, desk, assignees.get(dd.assigned_username.strip()))
            if cancelled:
                cancellations.append(tr("Bereich '{area}': Schreibtisch '{desk}' ist jetzt fest vergeben; {n} künftige Buchung(en) wurden storniert.",
                                        area=r.room_number, desk=dd.name, n=cancelled))
            db.flush()
            apply_param_values(db, dd.params, desk_id=desk.id, delete_empty=False, defs=defs, replace=exported)
        # Nicht mehr enthaltene Tische deaktivieren (Buchungshistorie bleibt erhalten)
        for name, desk in existing.items():
            if name not in imported_names and desk.is_active:
                cancelled = cancel_future_bookings(db, desk_id=desk.id)
                if cancelled:
                    cancellations.append(tr("Bereich '{area}': Schreibtisch '{desk}' fehlt im Import und wurde deaktiviert; {n} künftige Buchung(en) wurden storniert.",
                                            area=r.room_number, desk=name, n=cancelled))
                desk.is_active = False
                stats["desks_deactivated"] += 1

        apply_param_values(db, r.params, room_id=room.id, delete_empty=False, defs=defs, replace=exported)
        # Erst nach den Stornierungen umhängen: Was „künftig“ ist, bestimmt die bisherige Ortszeit
        if r.location or r.floor:
            floor = room.floor
            own = None
            if r.location in twins and r.location_ref is not None and r.location_ref < len(parsed.locations) \
                    and parsed.locations[r.location_ref].name == r.location:
                own = twin(r.location_ref)
            # Liegt der Bereich schon dort, bleibt er: Namen von Standorten sind nicht eindeutig
            if floor is None or (floor.location.name, floor.name) != (r.location, r.floor) or (own and floor.location_id != own.id):
                floor = _get_or_create_floor(db, r.location or "", r.floor or "", locations, own)
                room.floor_id = floor.id
            here, known = floor.location, locations.get(floor.location.name)
            if known and (known.country or known.timezone) and (
                    (here.country, here.region, here.timezone) not in places_by_name[here.name]):
                differing.add(here.name)
    # Standorte ohne Bereiche gehören zur Sicherung dazu; unbrauchbare Angaben halten den Import nicht auf
    skipped: list[str] = []
    for index, known in enumerate(parsed.locations):
        if known.name in twins:
            try:
                twin(index)
            except ImportError_ as exc:
                skipped.append(str(exc))
        elif db.scalar(select(Location.id).where(Location.name == known.name).limit(1)) is None:
            try:
                _create_location(db, known)
            except ImportError_ as exc:
                skipped.append(str(exc))

    db.flush()
    places = [tr("Standort '{location}' ist schon vorhanden und behält sein Land und seine Zeitzone; die Datei nennt andere.",
                 location=name) for name in sorted(differing)]
    return {"stats": stats, "warnings": cancellations + places + skipped + warnings}

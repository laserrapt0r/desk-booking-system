"""Erstbefüllung der Datenbank: Rollen, Admin-Konto, Parameter und zwei Gänge."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config, security
from .models import (
    Desk,
    Floor,
    Location,
    ParameterDefinition,
    ParameterValue,
    Role,
    RolePermission,
    Room,
    User,
)

log = logging.getLogger(__name__)


# Geometrie des Default-Gangs: 14 Zimmer (7 oben, 7 unten) à 3 m × 4 m,
# dazwischen ein 2 m breiter Gang. Maßstab: 1 m = 100 px.
ZIMMER_W, ZIMMER_H = 300, 400
GANG_BREITE = 200
MARGIN = 15
ZIMMER_JE_REIHE = 7


def _corridor_layout(prefix: str, room_number: str) -> tuple[dict, list[dict]]:
    """Erzeugt Layout (Zimmer, Gang, Türen, Wände) und Zimmer-Rechtecke eines Gangs."""
    wall = "#4b5563"
    width = ZIMMER_JE_REIHE * ZIMMER_W + 2 * MARGIN
    height = 2 * ZIMMER_H + GANG_BREITE + 2 * MARGIN
    corridor_y = MARGIN + ZIMMER_H + GANG_BREITE / 2

    elements = [
        # Außenwände
        {"id": f"{prefix}-w-oben", "type": "wall", "x": 0, "y": 0, "w": width, "h": 12, "rotation": 0, "text": "", "color": wall},
        {"id": f"{prefix}-w-unten", "type": "wall", "x": 0, "y": height - 12, "w": width, "h": 12, "rotation": 0, "text": "", "color": wall},
        {"id": f"{prefix}-w-links", "type": "wall", "x": 0, "y": 0, "w": 12, "h": height, "rotation": 0, "text": "", "color": wall},
        {"id": f"{prefix}-w-rechts", "type": "wall", "x": width - 12, "y": 0, "w": 12, "h": height, "rotation": 0, "text": "", "color": wall},
        # Gang als Polylinie (kann im Editor um Ecken erweitert werden)
        {"id": f"{prefix}-gang", "type": "corridor", "x": 0, "y": 0, "w": 0, "h": GANG_BREITE,
         "rotation": 0, "text": "Gang", "color": "#e5e7eb",
         "points": [{"x": MARGIN, "y": corridor_y}, {"x": width - MARGIN, "y": corridor_y}]},
    ]

    zimmer_rects = []
    for i in range(2 * ZIMMER_JE_REIHE):
        col = i % ZIMMER_JE_REIHE
        top = i < ZIMMER_JE_REIHE
        zx = MARGIN + col * ZIMMER_W
        zy = MARGIN if top else MARGIN + ZIMMER_H + GANG_BREITE
        name = f"Zimmer {room_number}.{i + 1:02d}"
        elements.append({
            "id": f"{prefix}-z{i + 1:02d}", "type": "room", "x": zx, "y": zy,
            "w": ZIMMER_W, "h": ZIMMER_H, "rotation": 0, "text": name, "color": "#f8fafc",
        })
        # Tür zur Gangseite
        door_y = zy + ZIMMER_H - 6 if top else zy - 6
        elements.append({
            "id": f"{prefix}-t{i + 1:02d}", "type": "door", "x": zx + 110, "y": door_y,
            "w": 80, "h": 12, "rotation": 0, "text": "", "color": "#b45309",
        })
        zimmer_rects.append({"x": zx, "y": zy, "top": top, "name": name})

    # Spinde entlang des Flurs
    for s_idx, sx in enumerate([MARGIN + 60, width - MARGIN - 180], start=1):
        elements.append({
            "id": f"{prefix}-spind{s_idx}", "type": "locker",
            "x": sx, "y": MARGIN + ZIMMER_H + 8, "w": 120, "h": 50,
            "rotation": 0, "text": "Spinde", "color": "#94a3b8",
        })

    return {"width": width, "height": height, "elements": elements}, zimmer_rects


def _seed_roles(db: Session) -> dict[str, Role]:
    roles = {
        "Administrator": ("Vollzugriff auf alle Funktionen", list(security.PERMISSIONS)),
        "Buchungsverwalter": (
            "Darf buchen und Buchungen für Dritte anlegen",
            ["booking.create", "booking.others"],
        ),
        "Benutzer": ("Darf Schreibtische buchen", ["booking.create"]),
    }
    result = {}
    for name, (desc, perms) in roles.items():
        role = Role(name=name, description=desc, is_system=True)
        role.permissions = [RolePermission(permission=p) for p in perms]
        db.add(role)
        result[name] = role
    return result


def _seed_rooms(db: Session, param_defs: dict[str, ParameterDefinition]) -> None:
    # Default-Hierarchie: Standort "Standort" mit einem Stockwerk "Stockwerk"
    location = Location(name="Standort", address="", sort_order=0)
    db.add(location)
    db.flush()
    floor = Floor(location_id=location.id, name="Stockwerk", sort_order=0)
    db.add(floor)
    db.flush()

    for idx, (name, number) in enumerate([("Gang 1", "G1"), ("Gang 2", "G2")], start=1):
        layout, zimmer_rects = _corridor_layout(f"g{idx}", number)
        room = Room(
            name=name,
            room_number=number,
            description=f"Vorkonfigurierter {name} mit 14 Zimmern (2 oder 4 Schreibtische)",
            layout=layout,
            floor_id=floor.id,
            sort_order=idx - 1,
        )
        db.add(room)
        db.flush()
        # Tische links und rechts gegenüber voneinander; abwechselnd Zimmer mit 2 und 4 Tischen.
        # Tischmaß 140×80, um 90°/270° gedreht (Hüllrechteck 80×140).
        desk_no = 0
        for z_idx, zimmer in enumerate(zimmer_rects, start=1):
            four_desks = z_idx % 2 == 0
            if four_desks:
                centers = [(75, 110, 90), (75, 290, 90), (225, 110, 270), (225, 290, 270)]
            else:
                centers = [(75, 200, 90), (225, 200, 270)]
            for pos, (cx, cy, rotation) in enumerate(centers):
                desk = Desk(
                    room_id=room.id,
                    name=f"{number}.{z_idx:02d}-{chr(ord('A') + pos)}",
                    x=zimmer["x"] + cx - 70,
                    y=zimmer["y"] + cy - 40,
                    w=140,
                    h=80,
                    rotation=rotation,
                    color="#d9c8a9",
                )
                db.add(desk)
                db.flush()
                db.add(ParameterValue(definition_id=param_defs["Anzahl Bildschirme"].id, desk_id=desk.id, value=str(2 if desk_no % 2 == 0 else 1)))
                db.add(ParameterValue(definition_id=param_defs["Dockingstation"].id, desk_id=desk.id, value="true"))
                db.add(ParameterValue(definition_id=param_defs["Höhenverstellbar"].id, desk_id=desk.id, value="true" if desk_no % 3 == 0 else "false"))
                desk_no += 1
        db.add(ParameterValue(definition_id=param_defs["Beamer"].id, room_id=room.id, value="false"))


def seed(db: Session) -> None:
    if db.scalar(select(func.count(User.id))):
        return
    log.info("Leere Datenbank erkannt – Erstbefüllung wird angelegt.")

    roles = _seed_roles(db)

    admin = User(
        username="admin",
        display_name="Administrator",
        email="",
        password_hash=security.hash_password(config.INITIAL_ADMIN_PASSWORD),
        auth_source="local",
    )
    admin.roles = [roles["Administrator"]]
    db.add(admin)

    param_defs = {}
    for name, applies_to, value_type in [
        ("Anzahl Bildschirme", "desk", "int"),
        ("Dockingstation", "desk", "bool"),
        ("Höhenverstellbar", "desk", "bool"),
        ("Beamer", "room", "bool"),
    ]:
        d = ParameterDefinition(name=name, applies_to=applies_to, value_type=value_type)
        db.add(d)
        param_defs[name] = d
    db.flush()

    _seed_rooms(db, param_defs)
    db.commit()
    log.info("Erstbefüllung abgeschlossen (Admin-Konto: 'admin').")

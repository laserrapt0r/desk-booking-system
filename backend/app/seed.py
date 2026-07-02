"""Erstbefüllung der Datenbank: Rollen, Admin-Konto, Parameter und zwei Gänge."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config, security
from .models import (
    Desk,
    ParameterDefinition,
    ParameterValue,
    Role,
    RolePermission,
    Room,
    User,
)

log = logging.getLogger(__name__)


def _corridor_layout(prefix: str) -> dict:
    """Layout eines Gangs: Wände außen, Gang-Zone in der Mitte, Fenster und Tür."""
    wall = "#4b5563"
    return {
        "width": 1000,
        "height": 600,
        "elements": [
            # Außenwände
            {"id": f"{prefix}-w1", "type": "wall", "x": 0, "y": 0, "w": 1000, "h": 12, "rotation": 0, "text": "", "color": wall},
            {"id": f"{prefix}-w2", "type": "wall", "x": 0, "y": 588, "w": 1000, "h": 12, "rotation": 0, "text": "", "color": wall},
            {"id": f"{prefix}-w3", "type": "wall", "x": 0, "y": 0, "w": 12, "h": 600, "rotation": 0, "text": "", "color": wall},
            {"id": f"{prefix}-w4", "type": "wall", "x": 988, "y": 0, "w": 12, "h": 600, "rotation": 0, "text": "", "color": wall},
            # Gang-Zone in der Mitte
            {"id": f"{prefix}-gang", "type": "corridor", "x": 12, "y": 250, "w": 976, "h": 100, "rotation": 0, "text": "Gang", "color": "#e5e7eb"},
            # Tür und Fenster
            {"id": f"{prefix}-tuer", "type": "door", "x": 12, "y": 260, "w": 14, "h": 80, "rotation": 0, "text": "", "color": "#b45309"},
            {"id": f"{prefix}-f1", "type": "window", "x": 200, "y": 0, "w": 180, "h": 12, "rotation": 0, "text": "", "color": "#7dd3fc"},
            {"id": f"{prefix}-f2", "type": "window", "x": 620, "y": 0, "w": 180, "h": 12, "rotation": 0, "text": "", "color": "#7dd3fc"},
            # Schränke
            {"id": f"{prefix}-s1", "type": "cabinet", "x": 850, "y": 480, "w": 120, "h": 45, "rotation": 0, "text": "Schrank", "color": "#a16207"},
            {"id": f"{prefix}-s2", "type": "cabinet", "x": 30, "y": 480, "w": 120, "h": 45, "rotation": 0, "text": "Schrank", "color": "#a16207"},
        ],
    }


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
    for idx, (name, number) in enumerate([("Gang 1", "G1"), ("Gang 2", "G2")], start=1):
        room = Room(
            name=name,
            room_number=number,
            description=f"Vorkonfigurierter {name} mit 8 Schreibtischen",
            layout=_corridor_layout(f"g{idx}"),
        )
        db.add(room)
        db.flush()
        # 4 Tische oben, 4 Tische unten entlang des Gangs
        for i in range(8):
            col = i % 4
            top = i < 4
            desk = Desk(
                room_id=room.id,
                name=f"{number}-{i + 1:02d}",
                x=80 + col * 230,
                y=90 if top else 420,
                w=140,
                h=80,
                rotation=0,
                color="#d9c8a9",
            )
            db.add(desk)
            db.flush()
            db.add(ParameterValue(definition_id=param_defs["Anzahl Bildschirme"].id, desk_id=desk.id, value=str(2 if i % 2 == 0 else 1)))
            db.add(ParameterValue(definition_id=param_defs["Dockingstation"].id, desk_id=desk.id, value="true"))
            db.add(ParameterValue(definition_id=param_defs["Höhenverstellbar"].id, desk_id=desk.id, value="true" if i % 3 == 0 else "false"))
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

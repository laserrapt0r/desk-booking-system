"""Erstbefüllung der Datenbank: Rollen, Admin-Konto, Parameter und zwei Gänge."""
import hashlib
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config, security, settings_service
from .i18n import LANGUAGES, SOURCE, tr, use_language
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

# SHA-256 früher dokumentierter/ausgelieferter Startpasswörter ("bitte-aendern"
# und der alte Wert aus .env.example). Als Hash hinterlegt, damit der Klartext
# nicht weiter im Code verbreitet wird.
_KNOWN_DEFAULT_PASSWORDS = {
    "cd776098fd036d702c33040a5a66f84ee32325074090d7dc538e49148689c495",
    "0f9c700af3c310dc6c66f937d6cd36ff36ba5ad83098c03e25bf03caae436090",
}


def _is_known_default(password: str) -> bool:
    return hashlib.sha256(password.encode()).hexdigest() in _KNOWN_DEFAULT_PASSWORDS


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
         "rotation": 0, "text": tr("Gang"), "color": "#e5e7eb",
         "points": [{"x": MARGIN, "y": corridor_y}, {"x": width - MARGIN, "y": corridor_y}]},
    ]

    zimmer_rects = []
    for i in range(2 * ZIMMER_JE_REIHE):
        col = i % ZIMMER_JE_REIHE
        top = i < ZIMMER_JE_REIHE
        zx = MARGIN + col * ZIMMER_W
        zy = MARGIN if top else MARGIN + ZIMMER_H + GANG_BREITE
        name = tr("Zimmer {number}", number=f"{room_number}.{i + 1:02d}")
        elements.append({
            "id": f"{prefix}-z{i + 1:02d}", "type": "room", "x": zx, "y": zy,
            "w": ZIMMER_W, "h": ZIMMER_H, "rotation": 0, "text": name, "color": "#f8fafc",
            "room_number": f"{room_number}.{i + 1:02d}",  # Raumnummern gehören an Zimmer
        })
        # Tür zur Gangseite
        door_y = zy + ZIMMER_H - 6 if top else zy - 6
        elements.append({
            "id": f"{prefix}-t{i + 1:02d}", "type": "door", "x": zx + 110, "y": door_y,
            "w": 80, "h": 12, "rotation": 0, "text": "", "color": "#b45309",
        })
        zimmer_rects.append({"x": zx, "y": zy, "top": top, "name": name})

    return {"width": width, "height": height, "elements": elements}, zimmer_rects


def _seed_roles(db: Session) -> dict[str, Role]:
    roles = {
        "Administrator": (tr("Vollzugriff auf alle Funktionen"), [p for p in security.PERMISSIONS if p not in security.OPT_IN_PERMS]),
        "Buchungsverwalter": (
            tr("Darf buchen und Buchungen für Dritte anlegen"),
            ["booking.create", "booking.others", "booking.series"],
        ),
        "Benutzer": (tr("Darf Schreibtische buchen"), ["booking.create", "booking.series"]),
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
    location = Location(name=tr("Standort"), address="", sort_order=0)
    db.add(location)
    db.flush()
    floor = Floor(location_id=location.id, name=tr("Stockwerk"), sort_order=0)
    db.add(floor)
    db.flush()

    for idx, (name, number) in enumerate([(tr("Gang 1"), "G1"), (tr("Gang 2"), "G2")], start=1):
        layout, zimmer_rects = _corridor_layout(f"g{idx}", number)
        room = Room(
            name=name,
            room_number=number,
            description=tr("Vorkonfigurierter {name} mit 14 Zimmern (2 oder 4 Schreibtische)", name=name),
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
                # Oben bleibt Platz für die Zimmerbeschriftung
                centers = [(75, 140, 90), (75, 305, 90), (225, 140, 270), (225, 305, 270)]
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


def seed(db: Session) -> None:
    if db.scalar(select(func.count(User.id))):
        return
    log.info("Leere Datenbank erkannt – Erstbefüllung wird angelegt.")
    if not config.INITIAL_ADMIN_PASSWORD:
        # Kein unsicheres Standardpasswort: ohne Vorgabe startet die Anwendung nicht
        raise RuntimeError(
            "INITIAL_ADMIN_PASSWORD ist nicht gesetzt - das Konto 'admin' kann nicht "
            "angelegt werden. Bitte in der .env ein Startpasswort hinterlegen."
        )
    if _is_known_default(config.INITIAL_ADMIN_PASSWORD):
        # Öffentlich bekannter Vorlagenwert: wer ihn kennt, hätte bis zur ersten
        # Anmeldung Volladmin-Zugriff. Gilt nur für die Neuinstallation.
        raise RuntimeError(
            "INITIAL_ADMIN_PASSWORD ist ein öffentlich bekannter Vorlagenwert - bitte in der "
            ".env ein eigenes Startpasswort hinterlegen."
        )

    with use_language(config.APP_LANGUAGE or SOURCE):
        _seed_data(db)
    if config.APP_LANGUAGE in LANGUAGES:
        settings_service.set_value(db, "app.language", config.APP_LANGUAGE)
        with use_language(config.APP_LANGUAGE):
            settings_service.set_value(db, "app.name", tr("Shared-Desk-Buchung"))
    db.commit()
    log.info("Erstbefüllung abgeschlossen (Admin-Konto: 'admin').")


def _seed_data(db: Session) -> None:
    """Beispieldaten in der aktuellen Sprache. Rollen- und Merkmalsnamen sind Kennungen
    (z. B. ldap.default_role) und bleiben deutsch; die Oberfläche übersetzt sie."""
    roles = _seed_roles(db)

    admin = User(
        username="admin",
        display_name="Administrator",
        email="",
        password_hash=security.hash_password(config.INITIAL_ADMIN_PASSWORD),
        auth_source="local",
        # Startpasswort steht in der .env/Doku: bei der ersten Anmeldung ändern
        must_change_password=True,
    )
    admin.roles = [roles["Administrator"]]
    db.add(admin)

    # Beamer ist eine Eigenschaft der ZIMMER (Layout-Element), kein Bereichsparameter
    param_defs = {}
    for name, applies_to, value_type in [
        ("Anzahl Bildschirme", "desk", "int"),
        ("Dockingstation", "desk", "bool"),
        ("Höhenverstellbar", "desk", "bool"),
        ("Webcam", "desk", "bool"),
    ]:
        # get-or-create: Migrationen (z. B. 0.13 "Webcam") können Definitionen
        # bereits vor der Erstbefüllung angelegt haben
        d = db.scalar(select(ParameterDefinition).where(ParameterDefinition.name == name))
        if d is None:
            d = ParameterDefinition(name=name, applies_to=applies_to, value_type=value_type)
            db.add(d)
        param_defs[name] = d
    db.flush()

    _seed_rooms(db, param_defs)

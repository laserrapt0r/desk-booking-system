"""Administrations-API: Benutzer, Rollen, AD-Mappings, Räume/Editor, Parameter,
Einstellungen, LDAP-/Mail-Tests, Keytab-/Zertifikats-Upload, Export/Import."""
import json
import logging
import os
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config, ldap_auth, mailer, roomio, security, settings_service
from ..db import get_db
from ..deps import require_perms
from ..models import (
    AdGroupMapping,
    Booking,
    Desk,
    ParameterDefinition,
    ParameterValue,
    Role,
    RolePermission,
    Room,
    User,
)
from .rooms import desk_params, room_params

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin")


# --- Dashboard --------------------------------------------------------------

@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(require_perms())):
    if not user.has_any_admin_perm():
        raise HTTPException(status_code=403, detail="Keine Berechtigung")
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "users": db.scalar(select(func.count(User.id))),
        "rooms": db.scalar(select(func.count(Room.id)).where(Room.is_active.is_(True))),
        "desks": db.scalar(select(func.count(Desk.id)).where(Desk.is_active.is_(True))),
        "bookings_today": db.scalar(
            select(func.count(Booking.id)).where(
                Booking.status == "active",
                Booking.start_at < today.replace(hour=23, minute=59),
                Booking.end_at > today,
            )
        ),
        "permissions_catalog": security.PERMISSIONS,
    }


# --- Benutzerverwaltung -----------------------------------------------------

class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=255, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=255)
    email: str = Field(default="", max_length=255)
    password: str = Field(min_length=10, max_length=1024)
    role_ids: list[int] = []
    is_active: bool = True


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=10, max_length=1024)
    role_ids: list[int] | None = None
    is_active: bool | None = None


def _user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "display_name": u.display_name,
        "email": u.email,
        "auth_source": u.auth_source,
        "is_active": u.is_active,
        "roles": [{"id": r.id, "name": r.name} for r in u.roles],
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.users"))):
    return [_user_dict(u) for u in db.scalars(select(User).order_by(User.username))]


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.users"))):
    if db.scalar(select(User).where(User.username == payload.username.lower())):
        raise HTTPException(status_code=409, detail="Benutzername ist bereits vergeben.")
    user = User(
        username=payload.username.lower(),
        display_name=payload.display_name,
        email=payload.email,
        password_hash=security.hash_password(payload.password),
        auth_source="local",
        is_active=payload.is_active,
    )
    user.roles = list(db.scalars(select(Role).where(Role.id.in_(payload.role_ids)))) if payload.role_ids else []
    db.add(user)
    db.flush()
    return _user_dict(user)


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.email is not None:
        user.email = payload.email
    if payload.password:
        if user.auth_source != "local":
            raise HTTPException(status_code=400, detail="AD-Passwörter werden im Active Directory verwaltet.")
        user.password_hash = security.hash_password(payload.password)
    if payload.role_ids is not None:
        user.roles = list(db.scalars(select(Role).where(Role.id.in_(payload.role_ids))))
    if payload.is_active is not None:
        if user.id == actor.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="Das eigene Konto kann nicht deaktiviert werden.")
        user.is_active = payload.is_active
    db.flush()
    return _user_dict(user)


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden.")
    if user.id == actor.id:
        raise HTTPException(status_code=400, detail="Das eigene Konto kann nicht gelöscht werden.")
    db.delete(user)
    return {"ok": True}


# --- Rollen & Berechtigungen -------------------------------------------------

class RolePayload(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=512)
    permissions: list[str] = []


def _role_dict(r: Role) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "description": r.description,
        "is_system": r.is_system,
        "permissions": sorted(p.permission for p in r.permissions),
    }


@router.get("/roles")
def list_roles(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.users"))):
    return {
        "catalog": security.PERMISSIONS,
        "roles": [_role_dict(r) for r in db.scalars(select(Role).order_by(Role.name))],
    }


def _validate_perms(perms: list[str]) -> list[str]:
    invalid = [p for p in perms if p not in security.PERMISSIONS]
    if invalid:
        raise HTTPException(status_code=422, detail=f"Unbekannte Berechtigung: {', '.join(invalid)}")
    return sorted(set(perms))


@router.post("/roles", status_code=201)
def create_role(payload: RolePayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.users"))):
    if db.scalar(select(Role).where(Role.name == payload.name)):
        raise HTTPException(status_code=409, detail="Eine Rolle mit diesem Namen existiert bereits.")
    role = Role(name=payload.name, description=payload.description)
    role.permissions = [RolePermission(permission=p) for p in _validate_perms(payload.permissions)]
    db.add(role)
    db.flush()
    return _role_dict(role)


@router.put("/roles/{role_id}")
def update_role(role_id: int, payload: RolePayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.users"))):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Rolle nicht gefunden.")
    role.name = payload.name
    role.description = payload.description
    role.permissions = [RolePermission(permission=p) for p in _validate_perms(payload.permissions)]
    db.flush()
    return _role_dict(role)


@router.delete("/roles/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.users"))):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Rolle nicht gefunden.")
    if role.is_system:
        raise HTTPException(status_code=400, detail="Systemrollen können nicht gelöscht werden.")
    db.delete(role)
    return {"ok": True}


# --- AD-Gruppen-Mapping -------------------------------------------------------

class MappingPayload(BaseModel):
    group_dn: str = Field(min_length=1, max_length=512)
    role_id: int


@router.get("/ad-mappings")
def list_mappings(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.users"))):
    return [
        {"id": m.id, "group_dn": m.group_dn, "role": {"id": m.role.id, "name": m.role.name} if m.role else None}
        for m in db.scalars(select(AdGroupMapping).order_by(AdGroupMapping.group_dn))
    ]


@router.post("/ad-mappings", status_code=201)
def create_mapping(payload: MappingPayload, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.users"))):
    if db.get(Role, payload.role_id) is None:
        raise HTTPException(status_code=404, detail="Rolle nicht gefunden.")
    mapping = AdGroupMapping(group_dn=payload.group_dn.strip(), role_id=payload.role_id)
    db.add(mapping)
    db.flush()
    return {"id": mapping.id}


@router.delete("/ad-mappings/{mapping_id}")
def delete_mapping(mapping_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.users"))):
    mapping = db.get(AdGroupMapping, mapping_id)
    if mapping is None:
        raise HTTPException(status_code=404, detail="Zuordnung nicht gefunden.")
    db.delete(mapping)
    return {"ok": True}


# --- Räume & Editor -----------------------------------------------------------

class RoomPayload(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    room_number: str = Field(min_length=1, max_length=64)
    description: str = ""
    is_active: bool = True


class DeskPayload(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=255)
    x: float = 0
    y: float = 0
    w: float = Field(default=120, gt=0)
    h: float = Field(default=70, gt=0)
    rotation: float = 0
    color: str = Field(default="#d9c8a9", max_length=16, pattern=r"^#[0-9a-fA-F]{3,8}$")
    is_active: bool = True
    params: dict[str, str] = {}


class LayoutPayload(BaseModel):
    layout: roomio.ExportLayout
    desks: list[DeskPayload] = []
    room_params: dict[str, str] = {}


def _room_dict(db: Session, r: Room, include_desks: bool = True) -> dict:
    data = {
        "id": r.id,
        "name": r.name,
        "room_number": r.room_number,
        "description": r.description,
        "is_active": r.is_active,
        "layout": r.layout or {"width": 1000, "height": 600, "elements": []},
        "params": room_params(db, r.id),
        "desk_count": len([d for d in r.desks if d.is_active]),
    }
    if include_desks:
        data["desks"] = [
            {
                "id": d.id, "name": d.name, "x": d.x, "y": d.y, "w": d.w, "h": d.h,
                "rotation": d.rotation, "color": d.color, "is_active": d.is_active,
                "params": desk_params(db, d.id),
            }
            for d in sorted(r.desks, key=lambda d: d.name)
        ]
    return data


@router.get("/rooms")
def admin_list_rooms(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    return [_room_dict(db, r, include_desks=False)
            for r in db.scalars(select(Room).order_by(Room.room_number))]


@router.get("/rooms/{room_id}")
def admin_get_room(room_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.rooms"))):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")
    return _room_dict(db, room)


@router.post("/rooms", status_code=201)
def create_room(payload: RoomPayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    if db.scalar(select(Room).where(Room.room_number == payload.room_number)):
        raise HTTPException(status_code=409, detail="Die Raumnummer ist bereits vergeben.")
    room = Room(
        name=payload.name,
        room_number=payload.room_number,
        description=payload.description,
        is_active=payload.is_active,
        layout={"width": 1000, "height": 600, "elements": []},
    )
    db.add(room)
    db.flush()
    return _room_dict(db, room)


@router.put("/rooms/{room_id}")
def update_room(room_id: int, payload: RoomPayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")
    other = db.scalar(select(Room).where(Room.room_number == payload.room_number, Room.id != room_id))
    if other:
        raise HTTPException(status_code=409, detail="Die Raumnummer ist bereits vergeben.")
    room.name = payload.name
    room.room_number = payload.room_number
    room.description = payload.description
    room.is_active = payload.is_active
    return _room_dict(db, room, include_desks=False)


@router.delete("/rooms/{room_id}")
def delete_room(room_id: int, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")
    future = db.scalar(
        select(func.count(Booking.id))
        .join(Desk, Booking.desk_id == Desk.id)
        .where(Desk.room_id == room_id, Booking.status == "active", Booking.end_at > datetime.now())
    )
    if future:
        raise HTTPException(
            status_code=409,
            detail=f"Der Raum hat noch {future} zukünftige Buchung(en). Bitte zuerst stornieren oder Raum deaktivieren.",
        )
    db.delete(room)
    return {"ok": True}


def _apply_param_values(db: Session, values: dict[str, str], *, desk_id: int | None = None,
                        room_id: int | None = None) -> None:
    defs = {d.name: d for d in db.scalars(select(ParameterDefinition))}
    for name, value in values.items():
        definition = defs.get(name)
        if definition is None:
            continue
        existing = db.scalar(
            select(ParameterValue).where(
                ParameterValue.definition_id == definition.id,
                ParameterValue.desk_id == desk_id,
                ParameterValue.room_id == room_id,
            )
        )
        if value == "":
            if existing:
                db.delete(existing)
        elif existing:
            existing.value = value
        else:
            db.add(ParameterValue(definition_id=definition.id, desk_id=desk_id, room_id=room_id, value=value))


@router.put("/rooms/{room_id}/layout")
def save_layout(room_id: int, payload: LayoutPayload, db: Session = Depends(get_db),
                _: User = Depends(require_perms("admin.rooms"))):
    """Speichert Layout und Schreibtische aus dem grafischen Editor."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")

    # Platzierungsregeln: Tische nur innerhalb von Zimmern, keine Überlappungen
    new_layout = payload.layout.model_dump()
    placement_errors = roomio.validate_furniture(
        new_layout, [d.model_dump() for d in payload.desks]
    )
    if placement_errors:
        raise HTTPException(status_code=422, detail=" ".join(placement_errors[:3]))

    room.layout = new_layout

    sent_ids = {d.id for d in payload.desks if d.id}
    notices: list[str] = []
    # Entfernte Schreibtische: löschen bzw. deaktivieren, wenn Buchungen existieren
    for desk in list(room.desks):
        if desk.id not in sent_ids:
            has_bookings = db.scalar(select(Booking).where(Booking.desk_id == desk.id).limit(1))
            if has_bookings:
                desk.is_active = False
                notices.append(f"'{desk.name}' hat Buchungen und wurde deaktiviert statt gelöscht.")
            else:
                db.delete(desk)
    db.flush()

    names_seen: set[str] = set()
    for dp in payload.desks:
        if dp.name in names_seen:
            raise HTTPException(status_code=422, detail=f"Doppelter Schreibtischname: '{dp.name}'")
        names_seen.add(dp.name)
        if dp.id:
            desk = db.get(Desk, dp.id)
            if desk is None or desk.room_id != room.id:
                raise HTTPException(status_code=422, detail="Ungültige Schreibtisch-ID.")
        else:
            desk = Desk(room_id=room.id)
            db.add(desk)
        desk.name = dp.name
        desk.x, desk.y, desk.w, desk.h = dp.x, dp.y, dp.w, dp.h
        desk.rotation = dp.rotation
        desk.color = dp.color
        desk.is_active = dp.is_active
        db.flush()
        _apply_param_values(db, dp.params, desk_id=desk.id)

    _apply_param_values(db, payload.room_params, room_id=room.id)
    db.flush()
    db.expire(room)  # Relation "desks" neu laden, damit neue Tische in der Antwort erscheinen
    result = _room_dict(db, room)
    result["notices"] = notices
    return result


# --- Parameterkatalog ---------------------------------------------------------

class ParameterPayload(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    applies_to: str = Field(default="desk", pattern="^(desk|room|both)$")
    value_type: str = Field(default="text", pattern="^(int|bool|text)$")


@router.get("/parameters")
def list_parameters(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    return [
        {"id": p.id, "name": p.name, "applies_to": p.applies_to, "value_type": p.value_type}
        for p in db.scalars(select(ParameterDefinition).order_by(ParameterDefinition.name))
    ]


@router.post("/parameters", status_code=201)
def create_parameter(payload: ParameterPayload, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    if db.scalar(select(ParameterDefinition).where(ParameterDefinition.name == payload.name)):
        raise HTTPException(status_code=409, detail="Ein Parameter mit diesem Namen existiert bereits.")
    p = ParameterDefinition(**payload.model_dump())
    db.add(p)
    db.flush()
    return {"id": p.id}


@router.delete("/parameters/{param_id}")
def delete_parameter(param_id: int, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    p = db.get(ParameterDefinition, param_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Parameter nicht gefunden.")
    db.delete(p)  # Werte werden per CASCADE entfernt
    return {"ok": True}


# --- Einstellungen ------------------------------------------------------------

@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    values = settings_service.get_all(db)
    masked = {}
    for key, value in values.items():
        if key in settings_service.SECRET_KEYS:
            masked[key] = ""
            masked[key + ".is_set"] = bool(value)
        else:
            masked[key] = value
    masked["kerberos.keytab_present"] = os.path.isfile(config.KEYTAB_PATH)
    masked["mail.cert_present"] = os.path.isfile(config.MAIL_CERT_PATH) and os.path.isfile(config.MAIL_KEY_PATH)
    return masked


@router.put("/settings")
def update_settings(payload: dict, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.settings"))):
    for key, value in payload.items():
        if key not in settings_service.DEFAULTS:
            raise HTTPException(status_code=422, detail=f"Unbekannte Einstellung: {key}")
        # Leere Passwortfelder bedeuten: vorhandenes Passwort beibehalten
        if key in settings_service.SECRET_KEYS and value == "":
            continue
        try:
            settings_service.set_value(db, key, value)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=f"Ungültiger Wert für {key}: {exc}") from exc
    return {"ok": True}


# --- LDAP-Test / Kerberos-Keytab ----------------------------------------------

@router.post("/ldap/test")
def ldap_test(payload: dict | None = None, db: Session = Depends(get_db),
              _: User = Depends(require_perms("admin.settings"))):
    overrides = payload or {}
    if overrides.get("ldap.bind_password") == "":
        overrides.pop("ldap.bind_password")
    ok, message = ldap_auth.test_connection(db, overrides)
    return {"ok": ok, "message": message}


@router.post("/kerberos/keytab")
async def upload_keytab(file: UploadFile, db: Session = Depends(get_db),
                        _: User = Depends(require_perms("admin.settings"))):
    data = await file.read()
    if not data or len(data) > 1_000_000:
        raise HTTPException(status_code=422, detail="Ungültige Keytab-Datei.")
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(config.KEYTAB_PATH, "wb") as fh:
        fh.write(data)
    os.chmod(config.KEYTAB_PATH, 0o600)
    os.environ["KRB5_KTNAME"] = config.KEYTAB_PATH
    return {"ok": True}


@router.delete("/kerberos/keytab")
def delete_keytab(_: User = Depends(require_perms("admin.settings"))):
    if os.path.isfile(config.KEYTAB_PATH):
        os.remove(config.KEYTAB_PATH)
    return {"ok": True}


# --- Mail: Client-Zertifikat & Test --------------------------------------------

@router.post("/mail/cert")
async def upload_mail_cert(cert: UploadFile, key: UploadFile,
                           _: User = Depends(require_perms("admin.settings"))):
    cert_data = await cert.read()
    key_data = await key.read()
    if not cert_data or not key_data or len(cert_data) > 1_000_000 or len(key_data) > 1_000_000:
        raise HTTPException(status_code=422, detail="Ungültige Zertifikats-/Schlüsseldatei.")
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(config.MAIL_CERT_PATH, "wb") as fh:
        fh.write(cert_data)
    with open(config.MAIL_KEY_PATH, "wb") as fh:
        fh.write(key_data)
    os.chmod(config.MAIL_CERT_PATH, 0o600)
    os.chmod(config.MAIL_KEY_PATH, 0o600)
    return {"ok": True}


@router.delete("/mail/cert")
def delete_mail_cert(_: User = Depends(require_perms("admin.settings"))):
    for path in (config.MAIL_CERT_PATH, config.MAIL_KEY_PATH):
        if os.path.isfile(path):
            os.remove(path)
    return {"ok": True}


class TestMailPayload(BaseModel):
    to: EmailStr


@router.post("/mail/test")
def mail_test(payload: TestMailPayload, db: Session = Depends(get_db),
              _: User = Depends(require_perms("admin.settings"))):
    try:
        mailer.send_test_mail(db, payload.to)
        return {"ok": True, "message": f"Testmail an {payload.to} versendet."}
    except Exception as exc:  # noqa: BLE001 - Fehlertext für Admin-UI
        log.warning("Testmail fehlgeschlagen: %s", exc)
        return {"ok": False, "message": f"Fehler: {exc}"}


# --- Export / Import ------------------------------------------------------------

@router.get("/export")
def export_config(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    data = roomio.export_rooms(db)
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="raumkonfiguration.json"'},
    )


@router.post("/import")
async def import_config(file: UploadFile, db: Session = Depends(get_db),
                        _: User = Depends(require_perms("admin.rooms"))):
    raw = await file.read()
    if len(raw) > 10_000_000:
        raise HTTPException(status_code=422, detail="Datei zu groß (max. 10 MB).")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"Datei ist kein gültiges JSON: {exc}") from exc
    try:
        stats = roomio.import_rooms(db, data)
    except roomio.ImportError_ as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse({"ok": True, "stats": stats})

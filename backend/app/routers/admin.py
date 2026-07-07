"""Administrations-API: Benutzer, Rollen, AD-Mappings, Räume/Editor, Parameter,
Einstellungen, LDAP-/Mail-Tests, Keytab-/Zertifikats-Upload, Export/Import."""
import json
import logging
import os
from datetime import date, datetime, time, timedelta

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config, ldap_auth, mailer, roomio, security, settings_service
from ..db import get_db
from ..deps import require_perms
from ..models import (
    AdGroupMapping,
    Booking,
    BugReport,
    BugReportComment,
    Desk,
    FeatureRequest,
    Floor,
    Location,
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


# --- Buchungsübersicht ------------------------------------------------------

@router.get("/bookings")
def all_bookings(
    start: date,
    end: date,
    db: Session = Depends(get_db),
    _: User = Depends(require_perms("admin.rooms")),
):
    """Alle Buchungen aller Personen im gewählten Zeitraum. Rückblick höchstens
    BOOKING_RETENTION_DAYS Tage – ältere Buchungen sind endgültig gelöscht."""
    earliest = date.today() - timedelta(days=config.BOOKING_RETENTION_DAYS)
    if start < earliest:
        start = earliest
    if end < start:
        raise HTTPException(status_code=422, detail="Das Ende der Datumsspanne liegt vor dem Beginn.")
    window_start = datetime.combine(start, time.min)
    window_end = datetime.combine(end, time.min) + timedelta(days=1)
    bookings = db.scalars(
        select(Booking)
        .where(Booking.start_at < window_end, Booking.end_at > window_start)
        .order_by(Booking.start_at, Booking.id)
    ).all()

    def entry(b: Booking) -> dict:
        desk = b.desk
        room = desk.room if desk else None
        return {
            "id": b.id,
            "start": b.start_at.isoformat(),
            "end": b.end_at.isoformat(),
            "is_full_day": b.is_full_day,
            "status": b.status,
            "desk_name": desk.name if desk else "–",
            "area_name": room.name if room else "–",
            "area_number": room.room_number if room else "",
            "zimmer": roomio.zimmer_label_for_desk(desk) if desk else "",
            "booked_for": b.booked_for_label(),
            "booked_by": b.booked_by.display_name if b.booked_by else "–",
        }

    return {
        "earliest": earliest.isoformat(),
        "retention_days": config.BOOKING_RETENTION_DAYS,
        "bookings": [entry(b) for b in bookings],
    }


# --- Benutzerverwaltung -----------------------------------------------------

def _check_email(value: str | None) -> str | None:
    """Prüft das E-Mail-Format nur bei nicht-leerer Eingabe (leer = keine Prüfung)."""
    if value is None:
        return value
    value = value.strip()
    if not value:
        return ""
    try:
        return validate_email(value, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError(f"Ungültige E-Mail-Adresse: {exc}") from exc


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=255, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=255)
    email: str = Field(default="", max_length=255)
    password: str = Field(min_length=10, max_length=1024)
    role_ids: list[int] = []
    is_active: bool = True
    must_change_password: bool = False

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        return _check_email(value)


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=10, max_length=1024)
    role_ids: list[int] | None = None
    is_active: bool | None = None
    must_change_password: bool | None = None

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str | None) -> str | None:
        return _check_email(value)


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
        must_change_password=payload.must_change_password,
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
    if payload.must_change_password is not None:
        if user.auth_source != "local":
            raise HTTPException(status_code=400, detail="Nur für lokale Konten möglich.")
        user.must_change_password = payload.must_change_password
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
    floor_id: int | None = None
    sort_order: int = 0


class DeskPayload(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=255)
    desk_type: str = Field(default="desk", pattern="^(desk|meeting)$")
    x: float = 0
    y: float = 0
    w: float = Field(default=120, gt=0)
    h: float = Field(default=70, gt=0)
    rotation: float = 0
    color: str = Field(default="#d9c8a9", max_length=16, pattern=r"^#[0-9a-fA-F]{3,8}$")
    is_active: bool = True
    assigned_username: str = Field(default="", max_length=255)  # fester Arbeitsplatz
    params: dict[str, str] = {}


class LayoutPayload(BaseModel):
    layout: roomio.ExportLayout
    desks: list[DeskPayload] = []
    room_params: dict[str, str] = {}
    # Bestätigung: entfernte Tische mit heutigen/zukünftigen Buchungen wirklich
    # löschen (inklusive aller Buchungen)
    confirm_desk_deletion: bool = False


def _room_dict(db: Session, r: Room, include_desks: bool = True) -> dict:
    data = {
        "id": r.id,
        "name": r.name,
        "room_number": r.room_number,
        "description": r.description,
        "is_active": r.is_active,
        "floor_id": r.floor_id,
        "sort_order": r.sort_order or 0,
        "location": r.floor.location.name if r.floor and r.floor.location else "",
        "floor": r.floor.name if r.floor else "",
        "layout": r.layout or {"width": 1000, "height": 600, "elements": []},
        # Unveröffentlichter Entwurf (nur für den Editor relevant)
        "draft": r.draft if include_desks else None,
        "has_draft": bool(r.draft),
        "params": room_params(db, r.id),
        "desk_count": len([d for d in r.desks if d.is_active]),
    }
    if include_desks:
        data["desks"] = [
            {
                "id": d.id, "name": d.name, "desk_type": d.desk_type or "desk",
                "x": d.x, "y": d.y, "w": d.w, "h": d.h,
                "rotation": d.rotation, "color": d.color, "is_active": d.is_active,
                "assigned_username": d.assigned_user.username if d.assigned_user else "",
                "assigned_display_name": d.assigned_user.display_name if d.assigned_user else "",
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
    if payload.floor_id is not None and db.get(Floor, payload.floor_id) is None:
        raise HTTPException(status_code=404, detail="Stockwerk nicht gefunden.")
    room = Room(
        name=payload.name,
        room_number=payload.room_number,
        description=payload.description,
        is_active=payload.is_active,
        floor_id=payload.floor_id,
        sort_order=payload.sort_order,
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
    room.sort_order = payload.sort_order
    if payload.floor_id is not None and db.get(Floor, payload.floor_id) is None:
        raise HTTPException(status_code=404, detail="Stockwerk nicht gefunden.")
    room.floor_id = payload.floor_id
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


@router.post("/rooms/{room_id}/apply-room-text-styles")
def apply_room_text_styles(room_id: int, db: Session = Depends(get_db),
                           _: User = Depends(require_perms("admin.rooms"))):
    """Wendet das Standard-Schriftbild (Einstellung editor.room_text_styles) auf
    ALLE Zimmer-Elemente des Bereichs an – im veröffentlichten Layout und, falls
    vorhanden, auch im gespeicherten Entwurf."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Bereich nicht gefunden.")
    styles = settings_service.get(db, "editor.room_text_styles")

    def apply(layout: dict | None) -> tuple[dict | None, int]:
        if not layout:
            return layout, 0
        data = json.loads(json.dumps(layout))  # tiefe Kopie (JSONB-Änderungserkennung)
        count = 0
        for element in data.get("elements", []):
            if element.get("type") == "room":
                element["text_styles"] = json.loads(json.dumps(styles))
                count += 1
        return data, count

    room.layout, updated = apply(room.layout)
    if room.draft and isinstance(room.draft, dict) and room.draft.get("layout"):
        draft = json.loads(json.dumps(room.draft))
        draft["layout"], _n = apply(draft["layout"])
        room.draft = draft
    db.commit()
    return {"updated": updated}


@router.put("/rooms/{room_id}/draft")
def save_draft(room_id: int, payload: LayoutPayload, db: Session = Depends(get_db),
               _: User = Depends(require_perms("admin.rooms"))):
    """Speichert den Editor-Stand als unveröffentlichten Entwurf. Die Buchungsseite
    zeigt weiterhin den zuletzt veröffentlichten Stand."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")
    new_layout = payload.layout.model_dump()
    desks = [d.model_dump() for d in payload.desks]
    # Platzierungsregeln auch für Entwürfe (konsistente Daten)
    placement_errors = roomio.validate_furniture(new_layout, desks)
    if placement_errors:
        raise HTTPException(status_code=422, detail=" ".join(placement_errors[:3]))
    room.draft = {"layout": new_layout, "desks": desks, "room_params": payload.room_params}
    return {"ok": True}


@router.delete("/rooms/{room_id}/draft")
def discard_draft(room_id: int, db: Session = Depends(get_db),
                  _: User = Depends(require_perms("admin.rooms"))):
    """Verwirft den Entwurf; es gilt wieder der zuletzt veröffentlichte Stand."""
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Raum nicht gefunden.")
    room.draft = None
    return {"ok": True}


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
    room.draft = None  # Veröffentlichen löst den Entwurf ab

    sent_ids = {d.id for d in payload.desks if d.id}
    notices: list[str] = []
    # Entfernte Schreibtische: Löschen entfernt auch alle verbundenen Buchungen.
    # Bei heutigen/zukünftigen Buchungen ist eine ausdrückliche Bestätigung nötig.
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    removed = [desk for desk in room.desks if desk.id not in sent_ids]
    if not payload.confirm_desk_deletion:
        warnings = []
        for desk in removed:
            upcoming = db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.desk_id == desk.id,
                    Booking.status == "active",
                    Booking.end_at >= today_start,
                )
            )
            if upcoming:
                warnings.append(f"'{desk.name}' ({upcoming} Buchung(en) heute/zukünftig)")
        if warnings:
            raise HTTPException(
                status_code=409,
                detail="BESTAETIGUNG_ERFORDERLICH: Folgende Schreibtische haben aktuelle oder "
                       "zukünftige Buchungen, die beim Löschen mit entfernt werden: "
                       + ", ".join(warnings),
            )
    for desk in removed:
        db.delete(desk)  # Buchungen werden per ON DELETE CASCADE mitgelöscht
        notices.append(f"Schreibtisch '{desk.name}' wurde inklusive aller Buchungen gelöscht.")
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
        desk.desk_type = dp.desk_type
        desk.x, desk.y, desk.w, desk.h = dp.x, dp.y, dp.w, dp.h
        desk.rotation = dp.rotation
        desk.color = dp.color
        desk.is_active = dp.is_active
        # Fester Arbeitsplatz: dauerhafte Zuweisung an lokalen oder AD-Benutzer
        if dp.assigned_username.strip():
            uname = dp.assigned_username.strip().lower()
            assigned = db.scalar(select(User).where(User.username == uname))
            if assigned is None:
                info = ldap_auth.fetch_user(db, uname)
                if info is None:
                    raise HTTPException(status_code=404,
                                        detail=f"Benutzer '{uname}' für feste Zuweisung nicht gefunden.")
                assigned = ldap_auth.upsert_ldap_user(
                    db, info["username"], info["display_name"], info["email"], None,
                    first_name=info.get("first_name", ""), last_name=info.get("last_name", ""),
                    ldap_uuid=info.get("ldap_uuid", ""), upn=info.get("upn", ""),
                )
            desk.assigned_user_id = assigned.id
        else:
            desk.assigned_user_id = None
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


def _write_data_file(path: str, data: bytes, label: str) -> None:
    """Schreibt eine Upload-Datei nach /data (Host: ./data/app) und übersetzt
    Dateisystem-Fehler in eine verständliche Meldung: Ist das Verzeichnis für
    den Container-Benutzer (appuser, UID 1000) nicht schreibbar – z. B. weil
    Docker es beim ersten Start als root angelegt hat –, schlug der Upload
    vorher mit einem nackten 500 fehl (PermissionError nur im Docker-Log)."""
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        os.chmod(path, 0o600)
    except OSError as exc:
        log.error("%s konnte nicht gespeichert werden (%s): %s", label, path, exc)
        raise HTTPException(
            status_code=500,
            detail=(f"{label} konnte nicht gespeichert werden: {exc.strerror or exc}. "
                    "Bitte auf dem Docker-Host die Schreibrechte des Verzeichnisses "
                    "./data/app prüfen (muss für UID 1000 beschreibbar sein, "
                    "z. B. mit: sudo chown -R 1000 ./data/app)."),
        ) from exc


@router.post("/kerberos/keytab")
async def upload_keytab(file: UploadFile, db: Session = Depends(get_db),
                        _: User = Depends(require_perms("admin.settings"))):
    data = await file.read()
    if not data or len(data) > 1_000_000:
        raise HTTPException(status_code=422, detail="Ungültige Keytab-Datei.")
    _write_data_file(config.KEYTAB_PATH, data, "Keytab")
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
    _write_data_file(config.MAIL_CERT_PATH, cert_data, "Mail-Zertifikat")
    _write_data_file(config.MAIL_KEY_PATH, key_data, "Mail-Schlüssel")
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


# --- Standorte & Stockwerke -----------------------------------------------------

class LocationPayload(BaseModel):
    name: str = Field(default="Standort", min_length=1, max_length=255)
    address: str = Field(default="", max_length=1000)
    sort_order: int = 0


class FloorPayload(BaseModel):
    location_id: int
    name: str = Field(default="Stockwerk", min_length=1, max_length=255)
    sort_order: int = 0


@router.get("/locations")
def list_locations(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    locations = db.scalars(
        select(Location).order_by(Location.sort_order, Location.name)
    ).all()
    return [
        {
            "id": loc.id, "name": loc.name, "address": loc.address, "sort_order": loc.sort_order,
            "floors": [
                {"id": f.id, "name": f.name, "sort_order": f.sort_order,
                 "room_count": db.scalar(select(func.count(Room.id)).where(Room.floor_id == f.id))}
                for f in loc.floors
            ],
        }
        for loc in locations
    ]


@router.post("/locations", status_code=201)
def create_location(payload: LocationPayload, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    location = Location(**payload.model_dump())
    db.add(location)
    db.flush()
    return {"id": location.id}


@router.put("/locations/{location_id}")
def update_location(location_id: int, payload: LocationPayload, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    location = db.get(Location, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail="Standort nicht gefunden.")
    location.name = payload.name
    location.address = payload.address
    location.sort_order = payload.sort_order
    return {"ok": True}


@router.delete("/locations/{location_id}")
def delete_location(location_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    location = db.get(Location, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail="Standort nicht gefunden.")
    floor_ids = [f.id for f in location.floors]
    if floor_ids and db.scalar(select(Room).where(Room.floor_id.in_(floor_ids)).limit(1)):
        raise HTTPException(status_code=409,
                            detail="Der Standort enthält noch Gänge/Bereiche. Bitte zuerst umziehen.")
    db.delete(location)
    return {"ok": True}


@router.post("/floors", status_code=201)
def create_floor(payload: FloorPayload, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    if db.get(Location, payload.location_id) is None:
        raise HTTPException(status_code=404, detail="Standort nicht gefunden.")
    floor = Floor(**payload.model_dump())
    db.add(floor)
    db.flush()
    return {"id": floor.id}


@router.put("/floors/{floor_id}")
def update_floor(floor_id: int, payload: FloorPayload, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    floor = db.get(Floor, floor_id)
    if floor is None:
        raise HTTPException(status_code=404, detail="Stockwerk nicht gefunden.")
    if db.get(Location, payload.location_id) is None:
        raise HTTPException(status_code=404, detail="Standort nicht gefunden.")
    floor.location_id = payload.location_id
    floor.name = payload.name
    floor.sort_order = payload.sort_order
    return {"ok": True}


@router.delete("/floors/{floor_id}")
def delete_floor(floor_id: int, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    floor = db.get(Floor, floor_id)
    if floor is None:
        raise HTTPException(status_code=404, detail="Stockwerk nicht gefunden.")
    if db.scalar(select(Room).where(Room.floor_id == floor_id).limit(1)):
        raise HTTPException(status_code=409,
                            detail="Das Stockwerk enthält noch Gänge/Bereiche. Bitte zuerst umziehen.")
    db.delete(floor)
    return {"ok": True}


# --- Einstellungen: JSON-Export/-Import -------------------------------------------

@router.get("/settings/export")
def export_settings(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    """Exportiert alle Einstellungen als JSON. Geheimnisse (Passwörter) werden aus
    Sicherheitsgründen NICHT exportiert."""
    values = {k: v for k, v in settings_service.get_all(db).items()
              if k not in settings_service.SECRET_KEYS}
    data = {"format": "shared-desk-buchung/settings", "version": 1, "settings": values}
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="einstellungen.json"'},
    )


@router.post("/settings/import")
async def import_settings(file: UploadFile, db: Session = Depends(get_db),
                          _: User = Depends(require_perms("admin.settings"))):
    raw = await file.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"Datei ist kein gültiges JSON: {exc}") from exc
    if data.get("format") != "shared-desk-buchung/settings":
        raise HTTPException(status_code=422, detail="Unbekanntes Einstellungs-Format.")
    imported = 0
    skipped = []
    for key, value in (data.get("settings") or {}).items():
        if key not in settings_service.DEFAULTS or key in settings_service.SECRET_KEYS:
            skipped.append(key)
            continue
        try:
            settings_service.set_value(db, key, value)
            imported += 1
        except (ValueError, TypeError):
            skipped.append(key)
    return {"ok": True, "imported": imported, "skipped": skipped}


# --- Fehlermeldungen (Admin) --------------------------------------------------------

BUG_STATUSES = ("new", "in_progress", "resolved")


@router.get("/bugreports")
def list_bugreports(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    reports = db.scalars(select(BugReport).order_by(BugReport.created_at.desc())).all()
    return [
        {
            "id": r.id, "title": r.title, "description": r.description, "steps": r.steps,
            "status": r.status,
            "created_by": r.user.display_name if r.user else "Unbekannt",
            "created_at": r.created_at.strftime("%d.%m.%Y %H:%M"),
            "images": [{"id": img.id, "filename": img.filename} for img in r.images],
            "comments": [
                {"id": c.id, "text": c.text,
                 "author": c.user.display_name if c.user else "Unbekannt",
                 "created_at": c.created_at.strftime("%d.%m.%Y %H:%M")}
                for c in r.comments
            ],
        }
        for r in reports
    ]


class BugStatusPayload(BaseModel):
    status: str = Field(pattern="^(new|in_progress|resolved)$")


class BugCommentPayload(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


@router.post("/bugreports/{report_id}/comments", status_code=201)
def add_bugreport_comment(report_id: int, payload: BugCommentPayload,
                          db: Session = Depends(get_db),
                          actor: User = Depends(require_perms("admin.settings"))):
    """Kommentar der Administration zu einer Fehlermeldung (Verlauf)."""
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Fehlermeldung nicht gefunden.")
    db.add(BugReportComment(report_id=report.id, user_id=actor.id, text=payload.text.strip()))
    return {"ok": True}


@router.put("/bugreports/{report_id}")
def update_bugreport(report_id: int, payload: BugStatusPayload, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Fehlermeldung nicht gefunden.")
    report.status = payload.status
    return {"ok": True}


@router.delete("/bugreports/{report_id}")
def delete_bugreport(report_id: int, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Fehlermeldung nicht gefunden.")
    for image in report.images:
        try:
            os.remove(image.path)
        except OSError:
            pass
    db.delete(report)
    return {"ok": True}


@router.get("/bugreports/{report_id}/images/{image_id}")
def bugreport_image(report_id: int, image_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    image = next((i for i in (report.images if report else []) if i.id == image_id), None)
    if image is None or not os.path.isfile(image.path):
        raise HTTPException(status_code=404, detail="Bild nicht gefunden.")
    with open(image.path, "rb") as fh:
        content = fh.read()
    return Response(content=content, media_type=image.content_type)


# --- Featurewünsche (Admin) ----------------------------------------------------------

class FeatureAdminPayload(BaseModel):
    done: bool


@router.put("/features/{feature_id}")
def update_feature(feature_id: int, payload: FeatureAdminPayload, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.settings"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Featurewunsch nicht gefunden.")
    feature.done = payload.done
    return {"ok": True}


@router.delete("/features/{feature_id}")
def delete_feature(feature_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.settings"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Featurewunsch nicht gefunden.")
    db.delete(feature)
    return {"ok": True}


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

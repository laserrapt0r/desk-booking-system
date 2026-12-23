"""Administration: Benutzer, Rollen & Berechtigungen, AD-Gruppen-Zuordnungen."""
import json

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ... import config, security, settings_service
from ...db import get_db
from ...deps import require_perms
from ...fields import Name
from ...i18n import LanguageChoice, tr
from ...models import AdGroupMapping, Presence, Role, RolePermission, User
from ...services.authz import (
    FULL_ADMIN_PERMS,
    ensure_can_grant,
    ensure_can_manage,
    ensure_full_admin_remains,
    lock_accounts,
    role_perms,
)
from ...services.booking_rules import cancel_future_bookings, clear_all_presence

router = APIRouter()


# --- Benutzerverwaltung -----------------------------------------------------

def _check_email(value: str) -> str:
    """Prüft das E-Mail-Format nur bei nicht-leerer Eingabe (leer = keine Prüfung)."""
    value = value.strip()
    if not value:
        return ""
    try:
        return validate_email(value, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError(tr("Ungültige E-Mail-Adresse.")) from exc


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=255, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: Name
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
    display_name: Name | None = None
    email: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=10, max_length=1024)
    role_ids: list[int] | None = None  # ersetzt alle Rollen
    # Ändern einzelne Rollen, ohne die übrigen zu berühren (wie grant/revoke bei Rollen)
    add_role_ids: list[int] = []
    remove_role_ids: list[int] = []
    is_active: bool | None = None
    must_change_password: bool | None = None


def _user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "display_name": u.display_name,
        "email": u.email,
        "auth_source": u.auth_source,
        "is_active": u.is_active,
        "must_change_password": u.must_change_password,
        "roles": [{"id": r.id, "name": r.name} for r in u.roles],
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.users"))):
    return [_user_dict(u) for u in db.scalars(select(User).order_by(User.username))]


def _roles_for_assignment(db: Session, actor: User, current: list[Role], role_ids: list[int]) -> list[Role]:
    """Lädt die Zielrollen und prüft, dass alle hinzugefügten/entzogenen Rollen
    nur Rechte enthalten, die der Handelnde selbst besitzt."""
    roles = list(db.scalars(select(Role).where(Role.id.in_(role_ids)))) if role_ids else []
    changed = {r.id: r for r in roles}
    for r in current:
        changed.setdefault(r.id, r)
    current_ids = {r.id for r in current}
    new_ids = {r.id for r in roles}
    perms: set[str] = set()
    for role_id in current_ids ^ new_ids:
        perms |= role_perms(changed[role_id])
    ensure_can_grant(actor, perms)
    return roles


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    lock_accounts(db, actor)
    if db.scalar(select(User).where(User.username == payload.username.lower())):
        raise HTTPException(status_code=409, detail=tr("Benutzername ist bereits vergeben."))
    user = User(
        username=payload.username.lower(),
        display_name=payload.display_name,
        email=payload.email,
        password_hash=security.hash_password(payload.password),
        auth_source="local",
        is_active=payload.is_active,
        must_change_password=payload.must_change_password,
    )
    user.roles = _roles_for_assignment(db, actor, [], payload.role_ids)
    db.add(user)
    db.flush()
    return _user_dict(user)


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate, request: Request, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    before = lock_accounts(db, actor)
    # Sperrt die Zeile auch gegen gleichzeitige Buchungen (create_booking): Beim
    # Deaktivieren käme sonst eine nach dem Stornieren noch durch
    user = db.scalar(select(User).where(User.id == user_id).with_for_update(key_share=True))
    if user is None:
        raise HTTPException(status_code=404, detail=tr("Benutzer nicht gefunden."))
    ensure_can_manage(actor, user)
    if payload.display_name is not None:
        user.display_name = payload.display_name
    # Unveränderte Adressen nicht prüfen: Das AD liefert auch solche, die der Prüfung nicht
    # genügen (z. B. @firma.local) – das Konto muss trotzdem bearbeitbar bleiben
    if payload.email is not None and payload.email.strip() != user.email:
        try:
            user.email = _check_email(payload.email)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        security.revoke_reset_links(db, user)  # gingen an die bisherige Adresse
    if payload.password:
        if user.auth_source != "local":
            raise HTTPException(status_code=400, detail=tr("AD-Passwörter werden im Active Directory verwaltet."))
        user.password_hash = security.hash_password(payload.password)
        # Bestehende Sitzungen des Kontos beenden (eigene aktuelle bleibt erhalten)
        keep = request.cookies.get(config.SESSION_COOKIE) if user.id == actor.id else None
        security.revoke_credentials(db, user, keep_token=keep)
    if payload.must_change_password is not None:
        if user.auth_source != "local":
            raise HTTPException(status_code=400, detail=tr("Nur für lokale Konten möglich."))
        user.must_change_password = payload.must_change_password
    current_ids = {r.id for r in user.roles}
    wanted = current_ids if payload.role_ids is None else set(payload.role_ids)
    wanted = (wanted | set(payload.add_role_ids)) - set(payload.remove_role_ids)
    if payload.role_ids is not None or wanted != current_ids:
        user.roles = _roles_for_assignment(db, actor, list(user.roles), list(wanted))
    if payload.is_active is not None:
        if user.id == actor.id and not payload.is_active:
            raise HTTPException(status_code=400, detail=tr("Das eigene Konto kann nicht deaktiviert werden."))
        user.is_active = payload.is_active
        if not payload.is_active:
            # Sonst lebten alte Sitzungen und Reset-Links beim Reaktivieren wieder auf
            security.revoke_credentials(db, user)
            cancel_future_bookings(db, user_id=user.id)
            db.execute(delete(Presence).where(Presence.user_id == user.id))
    ensure_full_admin_remains(db, before)
    return _user_dict(user)


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    before = lock_accounts(db, actor)
    # Laufende Buchungen für die Person abwarten, neue scheitern danach
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail=tr("Benutzer nicht gefunden."))
    if user.id == actor.id:
        raise HTTPException(status_code=400, detail=tr("Das eigene Konto kann nicht gelöscht werden."))
    ensure_can_manage(actor, user)
    # Künftige Buchungen der Person freigeben (sonst blockieren verwaiste Buchungen
    # ohne Person die Tische)
    cancel_future_bookings(db, user_id=user.id)
    db.delete(user)
    ensure_full_admin_remains(db, before)
    return {"ok": True}


# --- Rollen & Berechtigungen -------------------------------------------------

class RolePayload(BaseModel):
    name: Name
    description: str = Field(default="", max_length=512)
    permissions: list[str] = []
    language: LanguageChoice | None = None  # vorgegebene Sprache, leer = keine; None = unverändert


class RoleUpdate(BaseModel):
    """Alle Angaben freiwillig: Weggelassenes bleibt, wie es ist. `grant`/`revoke` ändern einzelne Rechte,
    ohne die übrigen zu berühren – zwei gleichzeitig geöffnete Formulare überschreiben sich so nicht."""
    name: Name | None = None
    description: str | None = Field(default=None, max_length=512)
    permissions: list[str] | None = None
    grant: list[str] = []
    revoke: list[str] = []
    language: LanguageChoice | None = None


def _role_dict(r: Role) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "description": r.description,
        "is_system": r.is_system,
        "language": r.language,
        "permissions": sorted(p.permission for p in r.permissions),
    }


@router.get("/roles")
def list_roles(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.users"))):
    return {
        "catalog": security.permissions_catalog(),
        "roles": [_role_dict(r) for r in db.scalars(select(Role).order_by(Role.name))],
    }


def _validate_perms(perms: list[str]) -> list[str]:
    invalid = [p for p in perms if p not in security.PERMISSIONS]
    if invalid:
        raise HTTPException(status_code=422, detail=tr("Unbekannte Berechtigung: {names}", names=", ".join(invalid)))
    return sorted(set(perms))


@router.post("/roles", status_code=201)
def create_role(payload: RolePayload, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    lock_accounts(db, actor)
    if db.scalar(select(Role).where(Role.name == payload.name)):
        raise HTTPException(status_code=409, detail=tr("Eine Rolle mit diesem Namen existiert bereits."))
    perms = _validate_perms(payload.permissions)
    ensure_can_grant(actor, set(perms))
    role = Role(name=payload.name, description=payload.description, language=payload.language or "")
    role.permissions = [RolePermission(permission=p) for p in perms]
    db.add(role)
    db.flush()
    if "presence.view" in perms:
        _clear_presence_for_wider_audience(db)
    return _role_dict(role)


def _clear_presence_for_wider_audience(db: Session) -> None:
    """Eine weitere Rolle darf die Anwesenheitsliste sehen, die beim Eintragen nicht
    genannt war: bisherige Einträge entfernen, neue Entscheidung nötig."""
    if settings_service.get(db, "presence.visibility") == "permission":
        clear_all_presence(db)


@router.put("/roles/{role_id}")
def update_role(role_id: int, payload: RoleUpdate, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    before = lock_accounts(db, actor)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail=tr("Rolle nicht gefunden."))
    old_perms = role_perms(role)
    perms = old_perms if payload.permissions is None else set(_validate_perms(payload.permissions))
    perms = (perms | set(_validate_perms(payload.grant))) - set(_validate_perms(payload.revoke))
    name = role.name if payload.name is None else payload.name
    if role.is_system:
        # Systemrollen werden per Name referenziert (z. B. ldap.default_role)
        if name != role.name:
            raise HTTPException(status_code=400, detail=tr("Systemrollen können nicht umbenannt werden."))
        if old_perms - perms - security.REVOCABLE_PERMS:
            raise HTTPException(status_code=400,
                                detail=tr("Systemrollen können keine Berechtigungen entzogen werden."))
    if name != role.name:
        if db.scalar(select(Role).where(Role.name == name)):
            raise HTTPException(status_code=409, detail=tr("Eine Rolle mit diesem Namen existiert bereits."))
        _ensure_not_default_role(
            db, role, tr("Die Rolle ist als Standardrolle für neue AD-Konten eingestellt und kann nicht umbenannt werden."))
        # Umbenennen ändert, welche Rolle über ihren Namen (z. B. Standardrolle,
        # Absprachen) gemeint ist: nur mit allen Admin-Rechten der Rolle
        ensure_can_grant(actor, old_perms)
        _rename_ad_role(db, role.name, name)
    ensure_can_grant(actor, perms ^ old_perms)
    role.name = name
    if payload.description is not None:
        role.description = payload.description
    if payload.language is not None:
        role.language = payload.language
    # Nur die Differenz anwenden: Ein komplettes Neusetzen der Liste fügt die
    # neuen Zeilen VOR dem Löschen der alten ein → Unique-Verletzung
    for entry in [p for p in role.permissions if p.permission not in perms]:
        role.permissions.remove(entry)
    for perm in sorted(perms - old_perms):
        role.permissions.append(RolePermission(permission=perm))
    if "presence.view" in perms - old_perms:
        _clear_presence_for_wider_audience(db)
    ensure_full_admin_remains(db, before)
    return _role_dict(role)


def _rename_ad_role(db: Session, old: str, new: str | None) -> None:
    """Zieht den Namen in users.ad_role_names mit (None: Rolle gelöscht): Der Merker führt
    AD-Rollen per Name; sonst gälte die Rolle als manuell vergeben und bliebe trotz
    Gruppenentzug, oder eine spätere gleichen Namens ginge bei der Anmeldung verloren."""
    for user in db.scalars(select(User).where(User.ad_role_names != "[]")):
        try:
            names = json.loads(user.ad_role_names)
        except ValueError:
            continue
        if old in names:
            # Nie leer: ein leerer Merker hieße „rein von Hand gepflegt“, und die Person
            # bekäme bei der nächsten Anmeldung keine Standardrolle mehr
            user.ad_role_names = json.dumps(sorted(({*names} - {old}) | ({new} if new else set())) or [""])


def _ensure_not_default_role(db: Session, role: Role, message: str) -> None:
    """Die Standardrolle für neue AD-Konten wird per Name referenziert."""
    if role.name == settings_service.get(db, "ldap.default_role"):
        raise HTTPException(status_code=409, detail=message)


@router.delete("/roles/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db),
                actor: User = Depends(require_perms("admin.users"))):
    before = lock_accounts(db, actor)
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail=tr("Rolle nicht gefunden."))
    if role.is_system:
        raise HTTPException(status_code=400, detail=tr("Systemrollen können nicht gelöscht werden."))
    _ensure_not_default_role(
        db, role, tr("Die Rolle ist als Standardrolle für neue AD-Konten eingestellt und kann nicht gelöscht werden."))
    ensure_can_grant(actor, role_perms(role))
    _rename_ad_role(db, role.name, None)
    db.delete(role)
    ensure_full_admin_remains(db, before)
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
                   actor: User = Depends(require_perms("admin.users"))):
    lock_accounts(db, actor)
    role = db.get(Role, payload.role_id)
    if role is None:
        raise HTTPException(status_code=404, detail=tr("Rolle nicht gefunden."))
    # Sonst könnte man die eigene AD-Gruppe auf eine mächtigere Rolle abbilden
    ensure_can_grant(actor, role_perms(role))
    mapping = AdGroupMapping(group_dn=payload.group_dn.strip(), role_id=payload.role_id)
    db.add(mapping)
    db.flush()
    return {"id": mapping.id}


@router.delete("/ad-mappings/{mapping_id}")
def delete_mapping(mapping_id: int, db: Session = Depends(get_db),
                   actor: User = Depends(require_perms("admin.users"))):
    before = lock_accounts(db, actor)
    mapping = db.get(AdGroupMapping, mapping_id)
    if mapping is None:
        raise HTTPException(status_code=404, detail=tr("Zuordnung nicht gefunden."))
    if mapping.role:
        ensure_can_grant(actor, role_perms(mapping.role))
    db.delete(mapping)
    db.flush()
    # Hängen alle Volladministratoren am AD, wirkt das Entfernen der letzten
    # Zuordnung erst bei ihrer nächsten Anmeldung – dann aber endgültig
    if mapping.role and FULL_ADMIN_PERMS <= role_perms(mapping.role) and not before.safe and not any(
            m.role and FULL_ADMIN_PERMS <= role_perms(m.role) for m in db.scalars(select(AdGroupMapping))):
        raise HTTPException(
            status_code=409,
            detail=tr("Diese Zuordnung vergibt als letzte die vollen Administrationsrechte. Bitte zuerst einen Volladministrator mit lokalem Konto oder von Hand zugewiesener Rolle anlegen."),
        )
    return {"ok": True}

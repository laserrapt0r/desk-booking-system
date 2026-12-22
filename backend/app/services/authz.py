"""Schutz vor Rechteausweitung: Vergleich der admin.*-Rechte von Handelndem und Ziel.

Verglichen werden bewusst nur admin.*-Berechtigungen: Reine Benutzerverwalter
sollen normale Benutzer verwalten und z. B. die Rolle "Benutzer" vergeben
können, aber sich und anderen keine Administrationsrechte verschaffen."""
import json
from typing import NamedTuple

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import settings_service
from ..locks import ACCOUNTS, advisory_lock
from ..models import Role, RolePermission, User, user_roles

FULL_ADMIN_PERMS = {"admin.rooms", "admin.users", "admin.settings"}


def admin_perms(perms: set[str]) -> set[str]:
    return {p for p in perms if p.startswith("admin.")}


def role_perms(role: Role) -> set[str]:
    return {p.permission for p in role.permissions}


def ensure_can_grant(actor: User, perms: set[str]) -> None:
    """Nur admin.*-Rechte vergeben/entziehen, die der Handelnde selbst besitzt."""
    missing = admin_perms(perms) - actor.permissions
    if missing:
        raise HTTPException(
            status_code=403,
            detail="Sie können nur Berechtigungen vergeben oder entziehen, die Sie selbst besitzen "
                   f"(fehlend: {', '.join(sorted(missing))}).",
        )


def ensure_can_manage(actor: User, target: User) -> None:
    """Konten mit Administrationsrechten, die der Handelnde nicht hat, darf er nicht
    verwalten (z. B. Passwort eines Volladministrators zurücksetzen)."""
    if target.id != actor.id and not admin_perms(target.permissions) <= actor.permissions:
        raise HTTPException(status_code=403,
                            detail="Dieses Konto hat Berechtigungen, die Sie selbst nicht besitzen.")


def ensure_can_change_settings(actor: User, changed: set[str]) -> None:
    """Sicherheitskritische Einstellungen (LDAP, Kerberos, Mailserver, Basis-URL,
    Cookie-Schutz) darf nur ein Volladministrator ÄNDERN – wer sie kontrolliert,
    kann sich sonst über eigene Anmelde- oder Mailserver beliebige Konten
    verschaffen. Unveränderte Werte im Payload sind erlaubt."""
    critical = sorted(k for k in changed if settings_service.is_security_critical(k))
    if critical and not actor.has_all_admin_perms():
        raise HTTPException(
            status_code=403,
            detail="Diese Einstellungen dürfen nur Volladministratoren (alle Administrationsrechte) "
                   f"ändern: {', '.join(critical)}.",
        )


# --- Letzter Volladministrator ------------------------------------------------

class FullAdmins(NamedTuple):
    """Anzahl aktiver Volladministratoren. safe: deren Rechte nicht am AD hängen –
    lokale Konten sowie AD-Konten mit von Hand vergebenen Rollen. Aus AD-Gruppen
    übernommene Rollen kann eine Änderung im AD (oder an den Zuordnungen) jederzeit
    entziehen, ohne dass die Anwendung es verhindern könnte. AD-Konten zählen gar
    nicht, solange weder LDAP noch SSO eingeschaltet ist: Sie können sich nicht anmelden."""
    safe: int
    total: int


def directory_login_possible(cfg: dict) -> bool:
    return bool((cfg["ldap.enabled"] and cfg["ldap.host"]) or cfg["kerberos.enabled"])


def count_full_admins(db: Session) -> FullAdmins:
    # Bewusst per Abfrage statt über geladene Objekte: nach flush() der wahre Stand
    db.flush()
    cfg = settings_service.get_all(db)
    directory_login = directory_login_possible(cfg)
    rows = db.execute(
        select(User.id, User.auth_source, User.ad_role_names, Role.name, RolePermission.permission)
        .join(user_roles, user_roles.c.user_id == User.id)
        .join(Role, Role.id == user_roles.c.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(User.is_active.is_(True), RolePermission.permission.in_(FULL_ADMIN_PERMS))
    )
    everything: dict[int, set[str]] = {}
    safe: dict[int, set[str]] = {}
    for user_id, source, ad_role_names, role_name, permission in rows:
        if source != "local" and not directory_login:
            continue
        everything.setdefault(user_id, set()).add(permission)
        if source == "local" or role_name not in _ad_roles(ad_role_names):
            safe.setdefault(user_id, set()).add(permission)
    return FullAdmins(*(sum(perms == FULL_ADMIN_PERMS for perms in group.values())
                        for group in (safe, everything)))


def _ad_roles(raw: str) -> list[str]:
    try:
        return json.loads(raw or "[]")
    except ValueError:
        return []


def lock_accounts(db: Session, actor: User) -> FullAdmins:
    """Vor jeder Änderung an Benutzern, Rollen und Zuordnungen: ordnet parallele
    Änderungen und prüft das Recht des Handelnden erneut – es kann ihm während des
    Wartens entzogen worden sein. Rückgabe: Stand für ensure_full_admin_remains()."""
    actor_id = actor.id
    advisory_lock(db, ACCOUNTS)
    db.expire_all()  # alles vor der Sperre Gelesene kann veraltet sein
    current = db.get(User, actor_id)
    if current is None or not current.is_active:
        raise HTTPException(status_code=401, detail="Nicht angemeldet")
    if not current.has_perm("admin.users"):
        raise HTTPException(status_code=403, detail="Keine Berechtigung für diese Aktion")
    return count_full_admins(db)


def ensure_full_admin_remains(db: Session, before: FullAdmins) -> None:
    """Nach der Änderung: 409, wenn sie den letzten Volladministrator beseitigt.
    Installationen, die nie einen „sicheren" hatten, bleiben bedienbar, solange
    überhaupt einer übrig ist."""
    after = count_full_admins(db)
    if (before.safe and not after.safe) or (before.total and not after.total):
        raise HTTPException(
            status_code=409,
            detail="Es muss mindestens ein aktiver Volladministrator bestehen bleiben, dessen Rechte "
                   "nicht aus einer AD-Gruppe stammen (lokales Konto oder von Hand zugewiesene Rolle).",
        )


def ensure_local_full_admin(db: Session) -> None:
    """Beim Abschalten der Verzeichnis-Anmeldung (LDAP, Kerberos): 409, wenn sich danach kein Volladministrator mehr
    anmelden könnte (AD-Konten gehen dann nicht, auch nicht mit manueller Rolle)."""
    advisory_lock(db, ACCOUNTS)  # nicht gleichzeitig das letzte lokale Konto entfernen
    local = db.scalars(
        select(User).where(User.is_active.is_(True), User.auth_source == "local",
                           User.password_hash.is_not(None))
        .execution_options(populate_existing=True))
    if not any(user.has_all_admin_perms() for user in local):
        raise HTTPException(
            status_code=409,
            detail="Die Anmeldung über das Verzeichnis (LDAP/Kerberos) kann nicht abgeschaltet werden: Es gibt keinen aktiven Volladministrator mit "
                   "lokalem Konto, danach könnte sich niemand mehr zur Verwaltung anmelden. "
                   "Bitte zuerst unter „Benutzer“ ein lokales Konto mit allen Administrationsrechten anlegen.",
        )

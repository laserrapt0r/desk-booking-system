"""Schutz vor Rechteausweitung: Vergleich der admin.*-Rechte von Handelndem und Ziel.

Verglichen werden bewusst nur admin.*-Berechtigungen: Reine Benutzerverwalter
sollen normale Benutzer verwalten und z. B. die Rolle "Benutzer" vergeben
können, aber sich und anderen keine Administrationsrechte verschaffen."""
from fastapi import HTTPException

from .. import settings_service
from ..models import Role, User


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

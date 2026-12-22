"""Benutzer-Auflösung: lokal, aus dem AD nachladen, SSO-Anmeldung."""
import json
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ldap_auth, settings_service
from ..models import Role, User

log = logging.getLogger(__name__)

DIRECTORY_DOWN = ("Das Benutzerverzeichnis (Active Directory) ist derzeit nicht erreichbar. "
                  "Bitte versuchen Sie es in einigen Minuten erneut.")


def get_or_fetch_user(db: Session, username: str, *, purpose: str = "",
                      keep_id: int | None = None) -> User:
    """Liefert einen Benutzer anhand des Anmeldenamens. Unbekannte Namen werden
    im AD nachgeschlagen und als AD-Konto angelegt (z. B. Buchung für eine
    Person, die sich noch nie angemeldet hat). 404, wenn es niemanden gibt;
    409, wenn das Konto deaktiviert ist oder mit einem lokalen Konto kollidiert;
    503, wenn das AD nicht verfügbar ist. keep_id: bereits eingetragene Person, die
    auch deaktiviert stehen bleiben darf (sonst wäre das Objekt nicht mehr speicherbar)."""
    uname = username.strip().lower()
    user = db.scalar(select(User).where(User.username == uname))
    if user is None:
        user = _import_from_directory(db, uname, f" {purpose}" if purpose else "")
    if not user.is_active and user.id != keep_id:
        raise HTTPException(status_code=409, detail=f"Das Konto '{user.username}' ist deaktiviert.")
    return user


def _import_from_directory(db: Session, uname: str, suffix: str) -> User:
    try:
        info = ldap_auth.fetch_user(db, uname)
    except ldap_auth.DirectoryUnavailable as exc:
        raise HTTPException(status_code=503, detail=DIRECTORY_DOWN) from exc
    if info is None:
        raise HTTPException(status_code=404, detail=f"Benutzer '{uname}'{suffix} nicht gefunden.")
    try:
        return ldap_auth.upsert_ldap_user(db, info["username"], **info["details"])
    except ldap_auth.AccountConflict as exc:
        log.error("AD-Konto %r nicht übernommen: %s", uname, exc)
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def login_directory_user(db: Session, info: dict) -> User:
    """Konto zu einem authentifizierten AD-Benutzer (ldap_auth.fetch_user) anlegen
    bzw. auffrischen und die Rollen aus seinen Gruppen übernehmen. AccountConflict,
    wenn der Name schon anders vergeben ist."""
    user = ldap_auth.upsert_ldap_user(db, info["username"], **info["details"])
    ldap_auth.sync_ad_roles(db, user, info["groups"], settings_service.get_all(db))
    return user


def _assign_default_role(db: Session, user: User, cfg: dict) -> None:
    role = db.scalar(select(Role).where(Role.name == cfg["ldap.default_role"]))
    if role:
        user.roles = [role]
        user.ad_role_names = json.dumps([role.name])


def sso_user(db: Session, principal_name: str, cfg: dict) -> User:
    """Ermittelt das Konto zu einem per Kerberos authentifizierten Kurznamen.

    - LDAP aktiv: Der Benutzer MUSS im AD gefunden werden (Details + Gruppen);
      sonst keine Anmeldung.
    - LDAP aus (reines Kerberos): vorhandene AD-Konten (auth_source "ldap")
      werden angemeldet, unbekannte mit der Standardrolle angelegt.
    - Lokale Konten werden NIE per SSO übernommen (Kollision → 403)."""
    if cfg["ldap.enabled"] and cfg["ldap.host"]:
        try:
            info = ldap_auth.fetch_user(db, principal_name)
        except ldap_auth.DirectoryUnavailable as exc:
            raise HTTPException(status_code=503, detail=DIRECTORY_DOWN) from exc
        if info is None:
            log.warning("SSO für %r abgelehnt: kein nutzbares AD-Konto.", principal_name)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung nicht möglich (kein aktives Konto im Verzeichnis gefunden).")
        try:
            return login_directory_user(db, info)
        except ldap_auth.AccountConflict as exc:
            log.error("SSO für %r abgelehnt: %s", principal_name, exc)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung für dieses Konto nicht möglich.") from exc

    existing = db.scalar(select(User).where(User.username == principal_name.lower()))
    if existing is not None:
        if existing.auth_source != "ldap":
            log.error("SSO für %r abgelehnt: lokales Konto gleichen Namens.", principal_name)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung für dieses Konto nicht möglich.")
        return existing
    user = ldap_auth.upsert_ldap_user(db, principal_name)
    _assign_default_role(db, user, cfg)
    return user

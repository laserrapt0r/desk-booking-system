"""Benutzer-Auflösung: lokal, aus dem AD nachladen, SSO-Anmeldung."""
import json
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ldap_auth
from ..models import Role, User

log = logging.getLogger(__name__)


def upsert_from_info(db: Session, info: dict) -> User:
    """Übernimmt einen per ldap_auth.fetch_user gelesenen AD-Datensatz."""
    return ldap_auth.upsert_ldap_user(
        db, info["username"], info["display_name"], info["email"], None,
        first_name=info.get("first_name", ""), last_name=info.get("last_name", ""),
        ldap_uuid=info.get("ldap_uuid", ""), upn=info.get("upn", ""),
    )


def get_or_fetch_user(db: Session, username: str, *, purpose: str = "") -> User:
    """Liefert einen Benutzer anhand des Anmeldenamens. Unbekannte Namen werden
    im AD nachgeschlagen und als AD-Konto angelegt (z. B. Buchung für eine
    Person, die sich noch nie angemeldet hat). 404, wenn es niemanden gibt;
    409, wenn das AD-Konto mit einem lokalen Konto kollidiert."""
    uname = username.strip().lower()
    user = db.scalar(select(User).where(User.username == uname))
    if user is not None:
        return user
    info = ldap_auth.fetch_user(db, uname)
    if info is None:
        suffix = f" {purpose}" if purpose else ""
        raise HTTPException(status_code=404, detail=f"Benutzer '{uname}'{suffix} nicht gefunden.")
    try:
        return upsert_from_info(db, info)
    except ldap_auth.AccountConflict as exc:
        log.error("AD-Konto %r kollidiert mit lokalem Konto: %r", uname, exc)
        raise HTTPException(status_code=409, detail=str(exc)) from exc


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
        info = ldap_auth.fetch_user(db, principal_name)
        if info is None:
            log.warning("SSO für %r abgelehnt: kein AD-Eintrag abrufbar.", principal_name)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung nicht möglich (Konto im Verzeichnis nicht gefunden).")
        try:
            user = upsert_from_info(db, info)
        except ldap_auth.AccountConflict as exc:
            log.error("SSO für %r abgelehnt: %r", principal_name, exc)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung für dieses Konto nicht möglich.") from exc
        ldap_auth.sync_ad_roles(db, user, info["groups"], cfg)
        return user

    existing = db.scalar(select(User).where(User.username == principal_name.lower()))
    if existing is not None:
        if existing.auth_source != "ldap":
            log.error("SSO für %r abgelehnt: lokales Konto gleichen Namens.", principal_name)
            raise HTTPException(status_code=403, detail="SSO-Anmeldung für dieses Konto nicht möglich.")
        return existing
    user = ldap_auth.upsert_ldap_user(db, principal_name, principal_name, "", None)
    _assign_default_role(db, user, cfg)
    return user

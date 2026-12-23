"""Benutzer-Auflösung: lokal, aus dem AD nachladen, SSO-Anmeldung."""
import json
import logging
import re
from collections.abc import Iterable

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import kerberos_auth, ldap_auth, settings_service
from ..i18n import tr
from ..locks import ACCOUNTS, advisory_lock
from ..models import Role, User

log = logging.getLogger(__name__)

DIRECTORY_DOWN = "Das Benutzerverzeichnis (Active Directory) ist derzeit nicht erreichbar. Bitte versuchen Sie es in einigen Minuten erneut."  # tr


def look_up_unknown(db: Session, names: Iterable[str]) -> dict[str, dict | None]:
    """AD-Einträge der noch unbekannten Namen für get_or_fetch_user – für viele Personen auf einmal.
    Erst alle nachschlagen, dann anlegen: Jede angelegte, noch nicht festgeschriebene Person hält ihre
    eigene erste Anmeldung auf, und die wiederum alle anderen."""
    wanted = {name.strip().lower() for name in names}
    known = set(db.scalars(select(User.username).where(User.username.in_(wanted))))
    return {name: _directory_entry(db, name) for name in sorted(wanted - known)}


def get_or_fetch_user(db: Session, username: str, *, for_assignment: bool = False,
                      entries: dict[str, dict | None] | None = None) -> User:
    """Liefert einen Benutzer anhand des Anmeldenamens. Unbekannte Namen werden
    im AD nachgeschlagen und als AD-Konto angelegt (z. B. Buchung für eine
    Person, die sich noch nie angemeldet hat). 404, wenn es niemanden gibt;
    409, wenn das AD-Konto mit einem lokalen Konto kollidiert; 503, wenn das AD nicht
    verfügbar ist. Im AD deaktivierte Personen gelten als unbekannt; in der Anwendung
    deaktivierte Konten werden zurückgegeben – ob das zulässig ist, prüft der Aufrufer
    (eine bestehende feste Zuweisung darf z. B. stehen bleiben). entries: aus look_up_unknown."""
    uname = username.strip().lower()
    user = db.scalar(select(User).where(User.username == uname))
    if user is None:
        info = entries[uname] if entries and uname in entries else _directory_entry(db, uname)
        user = _import_from_directory(db, uname, info, for_assignment)
    return user


def _adopt_kerberos_account(db: Session, info: dict) -> None:
    """Vor dem Einschalten von LDAP per Kerberos angelegte Konten heißen nach dem Kurznamen
    und haben weder UUID noch UPN. Dieselbe Person behält ihr Konto samt Buchungen, statt
    ein zweites zu erhalten – nur, wenn der Eintrag aus der Domäne des Realms stammt."""
    name, uuid = info["username"].lower(), info["details"]["ldap_uuid"]
    short = (info.get("short_name") or "").lower()
    domain = ".".join(re.findall(r"(?:^|,)\s*dc=([^,]+)", info["dn"], re.IGNORECASE)).lower()
    if not short or name == short or domain != kerberos_auth.expected_realm(settings_service.get_all(db)).lower():
        return
    known = or_(User.username == name, User.ldap_uuid == uuid) if uuid else User.username == name
    if db.scalar(select(User.id).where(known).limit(1)):
        return
    user = db.scalar(select(User).where(
        User.username == short, User.auth_source == "ldap", User.ldap_uuid.is_(None), User.upn == ""))
    if user is not None:
        user.username = name
        db.flush()


def _directory_entry(db: Session, uname: str) -> dict | None:
    try:
        return ldap_auth.fetch_user(db, uname)
    except ldap_auth.DirectoryUnavailable as exc:
        raise HTTPException(status_code=503, detail=tr(DIRECTORY_DOWN)) from exc


def _import_from_directory(db: Session, uname: str, info: dict | None, for_assignment: bool) -> User:
    if info is None:
        raise HTTPException(status_code=404, detail=(
            tr("Benutzer '{name}' für feste Zuweisung nicht gefunden.", name=uname) if for_assignment
            else tr("Benutzer '{name}' wurde nicht gefunden.", name=uname)))
    _adopt_kerberos_account(db, info)
    try:
        return ldap_auth.upsert_ldap_user(db, info["username"], **info["details"])
    except ldap_auth.AccountConflict as exc:
        log.error("AD-Konto %r nicht übernommen: %s", uname, exc)
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def login_directory_user(db: Session, info: dict) -> User:
    """Konto zu einem authentifizierten AD-Benutzer (ldap_auth.fetch_user) anlegen
    bzw. auffrischen und die Rollen aus seinen Gruppen übernehmen. AccountConflict,
    wenn der Name schon anders vergeben ist."""
    # Wird gerade eine Rolle umbenannt oder gelöscht, erst danach abgleichen: Der Merker
    # der AD-Rollen führt Namen. Vor jeder Zeilensperre, wie in der Benutzerverwaltung
    advisory_lock(db, ACCOUNTS)
    _adopt_kerberos_account(db, info)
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
            raise HTTPException(status_code=503, detail=tr(DIRECTORY_DOWN)) from exc
        if info is None:
            log.warning("SSO für %r abgelehnt: kein nutzbares AD-Konto.", principal_name)
            raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung nicht möglich (kein aktives Konto im Verzeichnis gefunden)."))
        info["short_name"] = info.get("short_name") or principal_name
        try:
            return login_directory_user(db, info)
        except ldap_auth.AccountConflict as exc:
            log.error("SSO für %r abgelehnt: %s", principal_name, exc)
            raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung für dieses Konto nicht möglich.")) from exc

    # Computerkonten (PC01$) und Dienste (HTTP/server) erkennt sonst nur das Verzeichnis
    if principal_name.endswith("$") or "/" in principal_name:
        log.warning("SSO für %r abgelehnt: Computer- oder Dienstkonto.", principal_name)
        raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung für dieses Konto nicht möglich."))
    existing = db.scalar(select(User).where(User.username == principal_name.lower()))
    if existing is not None:
        if existing.auth_source != "ldap":
            log.error("SSO für %r abgelehnt: lokales Konto gleichen Namens.", principal_name)
            raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung für dieses Konto nicht möglich."))
        return existing
    # Mit LDAP angelegte Konten heißen nach dem UPN (mmuster@firma.de): dasselbe Konto
    # verwenden, sonst stünde die Person ohne ihre Buchungen und Rollen da
    short = principal_name.lower()
    known = list(db.scalars(select(User).where(
        User.auth_source == "ldap",
        or_(func.split_part(User.username, "@", 1) == short,
            func.split_part(func.lower(User.upn), "@", 1) == short))))
    upn = f"{short}@{kerberos_auth.expected_realm(cfg).lower()}"
    matches = [u for u in known if upn in (u.username, u.upn.lower())]
    if len(matches) == 1:
        return matches[0]
    if known:
        # Andere Domäne oder mehrdeutig: weder ein fremdes Konto nehmen noch ein zweites anlegen
        log.error("SSO für %r abgelehnt: vorhandene AD-Konten passen nicht eindeutig zu %r.", principal_name, upn)
        raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung nicht möglich: Das vorhandene AD-Konto lässt sich der Windows-Domäne nicht eindeutig zuordnen. Bitte wenden Sie sich an die Administration."))
    user = ldap_auth.upsert_ldap_user(db, principal_name)
    _assign_default_role(db, user, cfg)
    return user

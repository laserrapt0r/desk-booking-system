"""Administration: Parameterkatalog, Systemeinstellungen (inkl. Export/Import),
LDAP-Test, Kerberos-Keytab und Mail (Client-Zertifikat, Testmail)."""
import contextlib
import json
import logging
import os
import tempfile
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, create_model
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import branding, config, holidays, images, kerberos_auth, ldap_auth, mailer, settings_service, virus_scan
from ...db import get_db
from ...deps import require_full_admin, require_perms
from ...fields import Name, parse_json_file
from ...i18n import tr
from ...locks import ACCOUNTS, advisory_lock
from ...models import ParameterDefinition, Role, User
from ...services.authz import (
    directory_login_possible,
    ensure_can_change_settings,
    ensure_can_grant,
    ensure_local_full_admin,
    role_perms,
)
from ...services.booking_rules import clear_all_presence
from ...roomio import SETTINGS_FORMAT_ID, format_matches
from .common import MAX_IMPORT_SIZE

log = logging.getLogger(__name__)
router = APIRouter()


# --- Parameterkatalog ---------------------------------------------------------

class ParameterPayload(BaseModel):
    name: Name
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
        raise HTTPException(status_code=409, detail=tr("Ein Parameter mit diesem Namen existiert bereits."))
    p = ParameterDefinition(**payload.model_dump())
    db.add(p)
    db.flush()
    return {"id": p.id}


@router.delete("/parameters/{param_id}")
def delete_parameter(param_id: int, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    p = db.get(ParameterDefinition, param_id)
    if p is None:
        raise HTTPException(status_code=404, detail=tr("Parameter nicht gefunden."))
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
    masked["upload.virus_scan"] = virus_scan.enabled()
    return masked


def _check_default_role(db: Session, actor: User, updates: dict[str, Any]) -> None:
    """ldap.default_role erhalten alle AD-Benutzer ohne Gruppen-Zuordnung: Nur eine
    Rolle wählen lassen, deren Administrationsrechte der Handelnde selbst hat."""
    new = updates.get("ldap.default_role")
    if new is None or new == settings_service.get(db, "ldap.default_role"):
        return
    advisory_lock(db, ACCOUNTS)  # die Rolle nicht gleichzeitig löschen oder umbenennen
    role = db.scalar(select(Role).where(Role.name == str(new)))
    if role is None:
        raise HTTPException(status_code=422, detail=tr("Die Standardrolle '{name}' gibt es nicht.", name=new))
    ensure_can_grant(actor, role_perms(role))


def _store_settings(db: Session, actor: User, updates: dict[str, Any]) -> None:
    """Gemeinsamer Weg für Speichern und Import: Rechte, Standardrolle, Werte und
    Anmeldbarkeit prüfen. Bei einem Fehler macht der Rollback alles rückgängig."""
    ensure_can_change_settings(actor, settings_service.changed_keys(db, updates))
    _check_default_role(db, actor, updates)
    before = settings_service.get_all(db)
    try:
        settings_service.set_many(db, updates)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    after = settings_service.get_all(db)
    visibility = after["presence.visibility"]
    if visibility != before["presence.visibility"] and visibility != "permission":
        clear_all_presence(db)
    if (ldap_auth.is_configured(before) and not ldap_auth.is_configured(after)) or (
            directory_login_possible(before) and not directory_login_possible(after)):
        ensure_local_full_admin(db)


@router.get("/holidays")
def holiday_catalog(_: User = Depends(require_perms("admin.settings"))):
    """Auswahl für die Einstellung holidays.active."""
    return holidays.catalog()


@router.put("/settings")
def update_settings(payload: dict[str, Any], db: Session = Depends(get_db),
                    actor: User = Depends(require_perms("admin.settings"))):
    updates = {}
    for key, value in payload.items():
        if key not in settings_service.DEFAULTS:
            raise HTTPException(status_code=422, detail=tr("Unbekannte Einstellung: {key}", key=key))
        # Leere Passwortfelder bedeuten: vorhandenes Passwort beibehalten
        if key in settings_service.SECRET_KEYS and value == "":
            continue
        updates[key] = value
    _store_settings(db, actor, updates)
    return {"ok": True}


MAX_LOGO_SIZE = 5 * 1024 * 1024


@router.post("/logo")
def upload_logo(file: UploadFile, _: User = Depends(require_perms("admin.settings"))):
    data = file.file.read(MAX_LOGO_SIZE + 1)
    if len(data) > MAX_LOGO_SIZE:
        raise HTTPException(status_code=422, detail=tr("Bilder dürfen höchstens 5 MB groß sein."))
    virus_scan.check(data)
    try:
        clean = images.rebuild(data, branding.LOGO_SIZE)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _write_data_file(config.LOGO_PATH, clean, tr("Logo"))
    return {"ok": True}


@router.delete("/logo")
def delete_logo(_: User = Depends(require_perms("admin.settings"))):
    with contextlib.suppress(FileNotFoundError):
        os.remove(config.LOGO_PATH)
    return {"ok": True}


# --- LDAP-Test / Kerberos-Keytab ----------------------------------------------

# Eingabe des Verbindungstests: alle ldap.*-Einstellungen optional (Schlüssel
# wie in der Einstellungs-API, z. B. "ldap.host"); Typen aus den Defaults
LdapTestPayload = create_model(
    "LdapTestPayload",
    __config__=ConfigDict(extra="ignore"),
    **{
        key.replace(".", "_"): (type(default) | None, Field(default=None, alias=key))
        for key, default in settings_service.DEFAULTS.items()
        if key.startswith("ldap.")
    },
)


@router.post("/ldap/test")
def ldap_test(payload: LdapTestPayload | None = None, db: Session = Depends(get_db),
              _: User = Depends(require_full_admin)):
    """Verbindungstest (nur Volladmins: er baut Verbindungen zu frei wählbaren
    Zielen auf und taugt sonst zur Port-Abtastung des internen Netzes)."""
    overrides = {k: v for k, v in (payload.model_dump(by_alias=True) if payload else {}).items()
                 if v is not None}
    if overrides.get("ldap.bind_password") == "":
        overrides.pop("ldap.bind_password")
    # Das gespeicherte Bind-Passwort nie an ein abweichendes Ziel schicken (sonst
    # ließe es sich an einen fremden Server oder unverschlüsselt ausleiten)
    stored = settings_service.get_all(db)
    try:
        settings_service.check_secret_targets(stored, {**stored, **overrides}, overrides)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    ok, message = ldap_auth.test_connection(db, overrides)
    return {"ok": ok, "message": message}


def _write_data_file(path: str, data: bytes, label: str,
                     check: Callable[[str], str | None] | None = None) -> str | None:
    """Schreibt eine Upload-Datei nach /data (Host: ./data/app) und übersetzt
    Dateisystem-Fehler in eine verständliche Meldung: Ist das Verzeichnis für
    den Container-Benutzer (appuser, UID 1000) nicht schreibbar – z. B. weil
    Docker es beim ersten Start als root angelegt hat –, schlug der Upload
    vorher mit einem nackten 500 fehl (PermissionError nur im Docker-Log).

    Die bisherige Datei wird erst ersetzt, wenn die neue vollständig geschrieben ist
    und check(temporärer Pfad) sie nicht per ValueError ablehnt (422). Rückgabe:
    Hinweistext von check."""
    temp = None
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=config.DATA_DIR, prefix=".upload-")  # Rechte 0600
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        hint = check(temp) if check else None
        os.replace(temp, path)
        temp = None
        return hint
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        log.error("Datei konnte nicht gespeichert werden (%s): %s", path, exc)
        raise HTTPException(
            status_code=500,
            detail=tr("{label} konnte nicht gespeichert werden: {error}. Bitte auf dem Docker-Host die Schreibrechte des Verzeichnisses ./data/app prüfen (muss für UID 1000 beschreibbar sein, z. B. mit: sudo chown -R 1000 ./data/app).", label=label, error=exc.strerror or exc),
        ) from exc
    finally:
        if temp:
            os.unlink(temp)


@router.post("/kerberos/keytab")
def upload_keytab(file: UploadFile, db: Session = Depends(get_db), _: User = Depends(require_full_admin)):
    data = file.file.read(1_000_001)
    if not data or len(data) > 1_000_000:
        raise HTTPException(status_code=422, detail=tr("Ungültige Keytab-Datei."))
    spn = kerberos_auth.service_principal(settings_service.get_all(db))
    hint = _write_data_file(config.KEYTAB_PATH, data, tr("Keytab"),
                            check=lambda path: kerberos_auth.check_keytab(path, spn))
    kerberos_auth.apply_keytab_env()
    return {"ok": True, "warning": hint}


@router.delete("/kerberos/keytab")
def delete_keytab(db: Session = Depends(get_db), _: User = Depends(require_full_admin)):
    cfg = settings_service.get_all(db)
    if cfg["kerberos.enabled"] and not ldap_auth.is_configured(cfg):
        ensure_local_full_admin(db)  # ohne Keytab meldet sich niemand mehr per SSO an
    if os.path.isfile(config.KEYTAB_PATH):
        os.remove(config.KEYTAB_PATH)
    kerberos_auth.reset_keytab_env()
    return {"ok": True}


# --- Mail: Client-Zertifikat & Test --------------------------------------------

@router.post("/mail/cert")
def upload_mail_cert(cert: UploadFile, key: UploadFile,
                     _: User = Depends(require_full_admin)):
    cert_data = cert.file.read(1_000_001)
    key_data = key.file.read(1_000_001)
    if not cert_data or not key_data or len(cert_data) > 1_000_000 or len(key_data) > 1_000_000:
        raise HTTPException(status_code=422, detail=tr("Ungültige Zertifikats-/Schlüsseldatei."))
    try:
        mailer.check_client_cert(cert_data, key_data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _write_data_file(config.MAIL_CERT_PATH, cert_data, tr("Mail-Zertifikat"))
    _write_data_file(config.MAIL_KEY_PATH, key_data, tr("Mail-Schlüssel"))
    return {"ok": True}


@router.delete("/mail/cert")
def delete_mail_cert(_: User = Depends(require_full_admin)):
    for path in (config.MAIL_CERT_PATH, config.MAIL_KEY_PATH):
        if os.path.isfile(path):
            os.remove(path)
    return {"ok": True}


class TestMailPayload(BaseModel):
    to: EmailStr


@router.post("/mail/test")
def mail_test(payload: TestMailPayload, db: Session = Depends(get_db),
              _: User = Depends(require_full_admin)):
    try:
        mailer.send_test_mail(db, payload.to)
        return {"ok": True, "message": tr("Testmail an {address} versendet.", address=payload.to)}
    except mailer.MailConfigError as exc:
        return {"ok": False, "message": tr("Fehler: {error}", error=exc)}
    except Exception as exc:  # noqa: BLE001 - Details nur ins Log (keine rohen Netzwerkfehler)
        log.warning("Testmail fehlgeschlagen: %s", mailer.log_text(exc))
        return {"ok": False, "message": tr("Fehler: {error} Details im Backend-Log.", error=mailer.describe_error(exc))}


# --- Einstellungen: JSON-Export/-Import -------------------------------------------

@router.get("/settings/export")
def export_settings(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    """Exportiert alle Einstellungen als JSON. Geheimnisse (Passwörter) werden aus
    Sicherheitsgründen NICHT exportiert."""
    values = {k: v for k, v in settings_service.get_all(db).items()
              if k not in settings_service.SECRET_KEYS}
    data = {"format": SETTINGS_FORMAT_ID, "version": 1, "settings": values}
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="einstellungen.json"'},
    )


@router.post("/settings/import")
def import_settings(file: UploadFile, db: Session = Depends(get_db),
                    actor: User = Depends(require_perms("admin.settings"))):
    raw = file.file.read(MAX_IMPORT_SIZE + 1)
    if len(raw) > MAX_IMPORT_SIZE:
        raise HTTPException(status_code=422, detail=tr("Datei zu groß (max. 10 MB)."))
    data = parse_json_file(raw)
    if not isinstance(data, dict) or not format_matches(data.get("format"), SETTINGS_FORMAT_ID):
        raise HTTPException(status_code=422, detail=tr("Unbekanntes Einstellungs-Format."))
    settings = data.get("settings") or {}
    if not isinstance(settings, dict):
        raise HTTPException(status_code=422, detail=tr("Unbekanntes Einstellungs-Format."))
    accepted = {}
    skipped = []
    for key, value in settings.items():
        if key not in settings_service.DEFAULTS or key in settings_service.SECRET_KEYS:
            skipped.append(key)
            continue
        try:
            accepted[key] = settings_service.normalize(key, value)
        except (ValueError, TypeError):
            skipped.append(key)
    # Zeigt der Import auf einen anderen Server, darf das gespeicherte Passwort nicht dorthin
    current = settings_service.get_all(db)
    cleared = list(settings_service.moved_secret_targets(current, {**current, **accepted}))
    _store_settings(db, actor, {**accepted, **dict.fromkeys(cleared, "")})
    return {"ok": True, "imported": len(accepted), "skipped": skipped,
            "cleared": [tr(settings_service.SECRET_LABELS[key]) for key in cleared]}

"""Zentraler Zugriff auf konfigurierbare Systemeinstellungen (Key-Value in DB)."""
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Setting

DEFAULTS: dict[str, Any] = {
    # Allgemein
    "app.name": "Shared-Desk-Buchung",   # Anzeigename der Anwendung
    # Buchung
    "booking.horizon_days": 28,          # wie weit im Voraus buchbar (Standard: 4 Wochen)
    "booking.allow_hourly": True,
    "booking.allow_daily": True,
    "booking.day_start": 6,              # frühester buchbarer Beginn (Stunde)
    "booking.day_end": 20,               # spätestes buchbares Ende (Stunde)
    "booking.show_booker": True,         # anzeigen, wer gebucht hat
    "booking.history_enabled": False,    # Blick in die Vergangenheit
    # Sicherheit
    "security.cookie_secure": False,     # bei HTTPS-Betrieb aktivieren
    # LDAP / Active Directory
    "ldap.enabled": False,
    "ldap.host": "",
    "ldap.port": 389,
    "ldap.use_ssl": False,
    "ldap.use_starttls": False,
    "ldap.verify_cert": True,
    "ldap.bind_dn": "",
    "ldap.bind_password": "",
    "ldap.base_dn": "",
    "ldap.user_filter": "(&(objectClass=user)(sAMAccountName={username}))",
    "ldap.attr_username": "sAMAccountName",     # UID
    "ldap.attr_display_name": "displayName",
    "ldap.attr_first_name": "givenName",        # Vorname
    "ldap.attr_last_name": "sn",                # Nachname
    "ldap.attr_email": "mail",
    "ldap.attr_groups": "memberOf",
    "ldap.default_role": "Benutzer",     # Rolle für AD-Nutzer ohne Gruppen-Mapping
    # Kerberos-SSO
    "kerberos.enabled": False,
    "kerberos.service_principal": "",
    # Mail
    "mail.enabled": False,
    "mail.host": "",
    "mail.port": 587,
    "mail.security": "starttls",         # none | starttls | ssl
    "mail.username": "",
    "mail.password": "",
    "mail.from": "",
    "mail.use_client_cert": False,
    # Erinnerungen
    "reminder.enabled": False,
    "reminder.lead_hours": 24,
    # Editor: Default-Maße neuer Objekte in Zentimetern (Länge × Breite/Tiefe)
    "editor.desk_default_w": 140,
    "editor.desk_default_h": 80,
    "editor.cabinet_default_w": 120,
    "editor.cabinet_default_h": 45,
    "editor.room_default_w": 300,
    "editor.room_default_h": 400,
}

SECRET_KEYS = {"ldap.bind_password", "mail.password"}


def get(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    if row is None:
        return DEFAULTS.get(key)
    try:
        return json.loads(row.value)
    except (ValueError, TypeError):
        return DEFAULTS.get(key)


def get_all(db: Session) -> dict[str, Any]:
    values = dict(DEFAULTS)
    for row in db.scalars(select(Setting)):
        if row.key in values:
            try:
                values[row.key] = json.loads(row.value)
            except (ValueError, TypeError):
                pass
    return values


def set_value(db: Session, key: str, value: Any) -> None:
    if key not in DEFAULTS:
        raise ValueError(f"Unbekannte Einstellung: {key}")
    default = DEFAULTS[key]
    # Typprüfung anhand des Default-Werts (bool vor int prüfen!)
    if isinstance(default, bool):
        value = bool(value)
    elif isinstance(default, int):
        value = int(value)
    elif isinstance(default, str):
        value = str(value)
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=json.dumps(value)))
    else:
        row.value = json.dumps(value)

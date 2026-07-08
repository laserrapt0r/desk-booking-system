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
    "booking.limit_self_per_day": 1,     # Tageslimit eigene Buchungen (0 = unbegrenzt)
    "booking.limit_others_per_day": 6,   # Tageslimit Buchungen für andere, intern+extern (0 = unbegrenzt)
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
    # Anmeldung mit UPN ODER sAMAccountName; derselbe Filter löst auch den
    # Kerberos-Principal (Kurzname ohne Realm) nach dem SSO-Handshake auf
    "ldap.user_filter": "(&(objectClass=user)(|(userPrincipalName={username})(sAMAccountName={username})))",
    "ldap.attr_uuid": "objectGUID",             # eindeutige Zuordnung (UUID/GUID)
    "ldap.attr_upn": "userPrincipalName",       # User Principal Name (UPN)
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
    # Editor: Default-Maße neuer Objekte in Zentimetern ({"typ": {"w": .., "h": ..}}).
    # Beim Einfügen im grafischen Editor werden diese Maße zunächst angewendet.
    "editor.object_sizes": {
        "room": {"w": 300, "h": 400},
        "desk": {"w": 140, "h": 80},
        "meeting": {"w": 220, "h": 120},
        "corridor": {"w": 300, "h": 100},
        "wall": {"w": 200, "h": 8},
        "door": {"w": 90, "h": 12},
        "window": {"w": 160, "h": 12},
        "cabinet": {"w": 120, "h": 45},
        "locker": {"w": 120, "h": 50},
        "supply_cabinet": {"w": 120, "h": 50},
        "copier": {"w": 100, "h": 60},
        "server": {"w": 80, "h": 120},
        "stairs": {"w": 250, "h": 300},
        "fire_extinguisher": {"w": 26, "h": 26},
        "defibrillator": {"w": 30, "h": 30},
        "first_aid": {"w": 30, "h": 30},
        "label": {"w": 160, "h": 30},
        "water_dispenser": {"w": 35, "h": 35},
        "kitchen": {"w": 240, "h": 60},
        "coffee_machine": {"w": 35, "h": 30},
        "fridge": {"w": 60, "h": 65},
        "dishwasher": {"w": 60, "h": 60},
        "wc_women": {"w": 40, "h": 40},
        "wc_men": {"w": 40, "h": 40},
        "wc_accessible": {"w": 40, "h": 40},
        "shower": {"w": 40, "h": 40},
        "escape_route_left": {"w": 40, "h": 20},
        "escape_route_right": {"w": 40, "h": 20},
        "viko_system": {"w": 120, "h": 15},
        "kicker": {"w": 140, "h": 75},
        "shredder": {"w": 40, "h": 35},
    },
    # Editor: Standard-Schriftbild des Objekts "Beschriftung"
    "editor.label_style": {
        "font_size": 14,
        "bold": False,
        "italic": False,
        "color": "#334155",
    },
    # Editor: Standard-Schriftbild der Zimmer-Textausgaben (Name/Raumnummer/Fläche)
    "editor.room_text_styles": {
        "name": {"font_size": 15, "color": "#334155", "bold": True, "italic": False},
        "number": {"font_size": 13, "color": "#1d4ed8", "bold": True, "italic": False},
        "area": {"font_size": 12, "color": "#64748b", "bold": False, "italic": False},
    },
    # Editor: Standardverhalten "Mouseover im Buchungsplan" je Objekttyp
    # (Tooltip mit dem Objektnamen; im Editor je Objekt übersteuerbar)
    "editor.object_hover": {
        "room": False,
        "corridor": False,
        "wall": False,
        "door": False,
        "window": False,
        "cabinet": False,
        "locker": True,
        "supply_cabinet": False,
        "copier": True,
        "server": True,
        "stairs": False,
        "fire_extinguisher": True,
        "defibrillator": True,
        "first_aid": True,
        "label": False,
        "water_dispenser": True,
        "kitchen": True,
        "coffee_machine": True,
        "fridge": True,
        "dishwasher": True,
        "wc_women": True,
        "wc_men": True,
        "wc_accessible": True,
        "shower": True,
        "escape_route_left": True,
        "escape_route_right": True,
        "viko_system": True,
        "kicker": True,
        "shredder": True,
    },
}

SECRET_KEYS = {"ldap.bind_password", "mail.password"}


def _sanitize_object_sizes(value: dict) -> dict:
    """Validiert die Default-Maße-Struktur: nur bekannte Typen, w/h als Ints in cm."""
    allowed = set(DEFAULTS["editor.object_sizes"].keys())
    result = {}
    for key, dims in value.items():
        if key not in allowed or not isinstance(dims, dict):
            continue
        try:
            w = max(1, min(2000, int(dims.get("w", 100))))
            h = max(1, min(2000, int(dims.get("h", 100))))
        except (ValueError, TypeError):
            continue
        result[key] = {"w": w, "h": h}
    # Fehlende Typen aus dem Default ergänzen
    for key, dims in DEFAULTS["editor.object_sizes"].items():
        result.setdefault(key, dict(dims))
    return result


def _sanitize_object_hover(value: dict) -> dict:
    """Validiert die Mouseover-Defaults: nur bekannte Typen, Werte als Bool."""
    allowed = set(DEFAULTS["editor.object_hover"].keys())
    result = {key: bool(val) for key, val in value.items() if key in allowed}
    for key, default in DEFAULTS["editor.object_hover"].items():
        result.setdefault(key, default)
    return result


# Dict-Einstellungen mit eigener Validierung/Default-Ergänzung
def _sanitize_label_style(value: dict) -> dict:
    defaults = DEFAULTS["editor.label_style"]
    result = dict(defaults)
    if isinstance(value, dict):
        try:
            size = float(value.get("font_size", defaults["font_size"]))
            result["font_size"] = max(6, min(80, size))
        except (TypeError, ValueError):
            pass
        result["bold"] = bool(value.get("bold", defaults["bold"]))
        result["italic"] = bool(value.get("italic", defaults["italic"]))
        color = str(value.get("color", defaults["color"]))[:16]
        if color.startswith("#"):
            result["color"] = color
    return result


def _sanitize_room_text_styles(value: dict) -> dict:
    defaults = DEFAULTS["editor.room_text_styles"]
    result = {}
    for key, default in defaults.items():
        entry = dict(default)
        raw = value.get(key) if isinstance(value, dict) else None
        if isinstance(raw, dict):
            try:
                size = float(raw.get("font_size", default["font_size"]))
                entry["font_size"] = max(6, min(80, size))
            except (TypeError, ValueError):
                pass
            entry["bold"] = bool(raw.get("bold", default["bold"]))
            entry["italic"] = bool(raw.get("italic", default["italic"]))
            color = str(raw.get("color", default["color"]))[:16]
            if color.startswith("#"):
                entry["color"] = color
        result[key] = entry
    return result


_DICT_SANITIZERS = {
    "editor.object_sizes": _sanitize_object_sizes,
    "editor.object_hover": _sanitize_object_hover,
    "editor.label_style": _sanitize_label_style,
    "editor.room_text_styles": _sanitize_room_text_styles,
}


def get(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    if row is None:
        return DEFAULTS.get(key)
    try:
        value = json.loads(row.value)
    except (ValueError, TypeError):
        return DEFAULTS.get(key)
    # Dict-Einstellungen mit dem Default mergen (neu hinzugekommene Schlüssel ergänzen)
    sanitizer = _DICT_SANITIZERS.get(key)
    if sanitizer and isinstance(value, dict):
        return sanitizer(value)
    return value


def get_all(db: Session) -> dict[str, Any]:
    values = dict(DEFAULTS)
    for row in db.scalars(select(Setting)):
        if row.key in values:
            try:
                loaded = json.loads(row.value)
            except (ValueError, TypeError):
                continue
            sanitizer = _DICT_SANITIZERS.get(row.key)
            if sanitizer and isinstance(loaded, dict):
                loaded = sanitizer(loaded)
            values[row.key] = loaded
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
    elif isinstance(default, dict):
        if not isinstance(value, dict):
            raise ValueError("Objekt (dict) erwartet")
        sanitizer = _DICT_SANITIZERS.get(key)
        value = sanitizer(value) if sanitizer else dict(value)
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=json.dumps(value)))
    else:
        row.value = json.dumps(value)

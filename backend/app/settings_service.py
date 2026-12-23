"""Zentraler Zugriff auf konfigurierbare Systemeinstellungen (Key-Value in DB)."""
import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from .fields import check_single_line, ensure_safe_text, replace_unsafe, to_single_line
from .holidays import DEFAULT_ACTIVE, GERMANY, check_custom, check_region
from .i18n import LANGUAGES, tr, use_language
from .locks import SETTINGS, advisory_lock
from .models import Setting

# Filterteil: keine Computerkonten (im AD ebenfalls objectClass=user), keine
# deaktivierten Konten (userAccountControl, Bit 2)
LDAP_ACTIVE_PERSON = ("(!(objectClass=computer))"
                      "(!(userAccountControl:1.2.840.113556.1.4.803:=2))")

DEFAULTS: dict[str, Any] = {
    # Allgemein
    "app.name": "",                      # Anzeigename; leer = Standardname je Sprache, siehe app_name()
    "app.logo_position": "left",         # left (statt des Symbols neben dem Namen) | right
    "app.logo_alt": "",                  # Textalternative des Logos
    # Impressum und Datenschutzerklärung in der Fußzeile: off | link | text (Markdown je Sprache)
    "legal.imprint_mode": "off",
    "legal.imprint_url": "",
    "legal.imprint_text": dict.fromkeys(LANGUAGES, ""),
    "legal.privacy_mode": "off",
    "legal.privacy_url": "",
    "legal.privacy_text": dict.fromkeys(LANGUAGES, ""),
    "app.language": "auto",              # auto (nach dem Browser) | de | en | fr | es | it | pt
    # Öffentliche Basis-URL (z. B. https://buchung.firma.de) für Links in E-Mails
    # (Passwort-Reset). Leer = Umgebungsvariable PUBLIC_BASE_URL als Fallback.
    "app.base_url": "",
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
    "calendar.feed_enabled": True,       # persönlicher Kalenderlink (Abo der eigenen Buchungen)
    # Land und Region der Feiertage für Standorte ohne eigene Angabe
    "holidays.country": GERMANY,
    "holidays.region": "",
    # Deutschland: einzeln gewählte Feiertage ({"schlüssel": bool}, Katalog: holidays.py)
    "holidays.active": DEFAULT_ACTIVE,
    # Eigene Feiertage und freie Tage: [{"name", "start", "end", "yearly"}]
    "holidays.custom": [],
    # Wer die Anwesenheitsliste sieht: all | permission (Recht presence.view) | off
    "presence.visibility": "all",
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
    "ldap.user_filter": f"(&(objectClass=user){LDAP_ACTIVE_PERSON}(|(userPrincipalName={{username}})(sAMAccountName={{username}})))",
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
    # Zulässiger Kerberos-Realm (leer = Realm des Service-Principals)
    "kerberos.realm": "",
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
        "elevator": {"w": 160, "h": 180},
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
        "fire_alarm": {"w": 30, "h": 30},
        "fire_hose": {"w": 30, "h": 30},
        "assembly_point": {"w": 30, "h": 30},
        "emergency_phone": {"w": 30, "h": 30},
        "eye_wash": {"w": 30, "h": 30},
        "emergency_shower": {"w": 30, "h": 30},
        "reception": {"w": 40, "h": 40},
        "coat_rack": {"w": 40, "h": 40},
        "phone_booth": {"w": 40, "h": 40},
        "quiet_room": {"w": 40, "h": 40},
        "canteen": {"w": 40, "h": 40},
        "library": {"w": 40, "h": 40},
        "mail_room": {"w": 40, "h": 40},
        "bulletin_board": {"w": 40, "h": 40},
        "snack_machine": {"w": 40, "h": 40},
        "drinks_machine": {"w": 40, "h": 40},
        "plant": {"w": 40, "h": 40},
        "waste_bin": {"w": 40, "h": 40},
        "recycling": {"w": 40, "h": 40},
        "wc_all": {"w": 40, "h": 40},
        "bicycle_parking": {"w": 40, "h": 40},
        "car_parking": {"w": 40, "h": 40},
        "ev_charging": {"w": 40, "h": 40},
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
        "elevator": True,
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
        "fire_alarm": True,
        "fire_hose": True,
        "assembly_point": True,
        "emergency_phone": True,
        "eye_wash": True,
        "emergency_shower": True,
        "reception": True,
        "coat_rack": True,
        "phone_booth": True,
        "quiet_room": True,
        "canteen": True,
        "library": True,
        "mail_room": True,
        "bulletin_board": True,
        "snack_machine": True,
        "drinks_machine": True,
        "plant": True,
        "waste_bin": True,
        "recycling": True,
        "wc_all": True,
        "bicycle_parking": True,
        "car_parking": True,
        "ev_charging": True,
    },
}

SECRET_KEYS = {"ldap.bind_password", "mail.password"}

# Sicherheitskritische Einstellungen: Wer sie ändert, bestimmt, wer sich anmelden
# kann (LDAP/Kerberos), wohin Reset-Links und Passwörter gehen (Mail, Basis-URL)
# oder wie Sessions geschützt sind. Ändern dürfen sie nur Volladministratoren.
SECURITY_CRITICAL_PREFIXES = ("ldap.", "kerberos.")
SECURITY_CRITICAL_KEYS = {
    "mail.host", "mail.port", "mail.security", "mail.username", "mail.password",
    "mail.use_client_cert", "app.base_url", "security.cookie_secure",
}


def is_security_critical(key: str) -> bool:
    return key in SECURITY_CRITICAL_KEYS or key.startswith(SECURITY_CRITICAL_PREFIXES)


COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
_COLOR_RE = re.compile(COLOR_PATTERN)


def parse_bool(value: Any) -> bool:
    """Bool aus JSON/Formular: Strings werden explizit geparst
    (bool("false") wäre sonst True)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "ja", "yes", "on"):
            return True
        if text in ("false", "0", "nein", "no", "off", ""):
            return False
    raise ValueError(tr("Wahrheitswert erwartet, erhalten: {value}", value=repr(value)))


def _parse_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError(tr("Zahl erwartet"))
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(tr("Ganze Zahl erwartet"))
    return int(value)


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
        except (ValueError, TypeError, OverflowError):  # Overflow: 1e999
            continue
        result[key] = {"w": w, "h": h}
    # Fehlende Typen aus dem Default ergänzen
    for key, dims in DEFAULTS["editor.object_sizes"].items():
        result.setdefault(key, dict(dims))
    return result


def _sanitize_flags(value: dict, defaults: dict[str, bool]) -> dict:
    """Nur bekannte Schlüssel, Werte als Bool; Fehlendes und Ungültiges aus dem Default."""
    result = dict(defaults)
    for key, val in value.items():
        if key in defaults:
            try:
                result[key] = parse_bool(val)
            except ValueError:
                continue
    return result


def _sanitize_object_hover(value: dict) -> dict:
    return _sanitize_flags(value, DEFAULTS["editor.object_hover"])


def _sanitize_holidays(value: dict) -> dict:
    return _sanitize_flags(value, DEFAULT_ACTIVE)


def sanitize_text_style(raw: Any, default: dict) -> dict:
    """Gemeinsame Bereinigung eines Schriftbilds (Größe 6–80, Bool-Flags,
    Farbe nur als #rrggbb; Ungültiges fällt auf den Standard zurück)."""
    entry = dict(default)
    if not isinstance(raw, dict):
        return entry
    try:
        size = float(raw.get("font_size", default["font_size"]))
        entry["font_size"] = max(6, min(80, size))
    except (TypeError, ValueError, OverflowError):
        pass
    for flag in ("bold", "italic"):
        try:
            entry[flag] = parse_bool(raw.get(flag, default[flag]))
        except ValueError:
            pass
    color = str(raw.get("color", default["color"]))
    if _COLOR_RE.fullmatch(color):
        entry["color"] = color
    return entry


def _sanitize_label_style(value: dict) -> dict:
    return sanitize_text_style(value, DEFAULTS["editor.label_style"])


def _sanitize_room_text_styles(value: dict) -> dict:
    defaults = DEFAULTS["editor.room_text_styles"]
    source = value if isinstance(value, dict) else {}
    return {key: sanitize_text_style(source.get(key), default) for key, default in defaults.items()}


MAX_LEGAL_TEXT = 100_000


def _sanitize_legal_text(value: dict) -> dict:
    return {code: str(value.get(code) or "").replace("\r\n", "\n").strip() for code in LANGUAGES}


# Dict-Einstellungen mit eigener Validierung/Default-Ergänzung
_DICT_SANITIZERS = {
    "editor.object_sizes": _sanitize_object_sizes,
    "editor.object_hover": _sanitize_object_hover,
    "editor.label_style": _sanitize_label_style,
    "holidays.active": _sanitize_holidays,
    "editor.room_text_styles": _sanitize_room_text_styles,
    "legal.imprint_text": _sanitize_legal_text,
    "legal.privacy_text": _sanitize_legal_text,
}


def _check_base_url(value: str) -> None:
    if value and not re.match(r"^https?://[^\s/?#]+(/[^\s?#]*)?$", value):
        raise ValueError(tr("Bitte eine vollständige URL angeben, z. B. https://buchung.firma.de"))


def _check_link(value: str) -> None:
    if value and not (len(value) <= 500 and re.fullmatch(r"https?://[^\s/?#<>\"]+[^\s<>\"]*", value)):
        raise ValueError(tr("Bitte eine vollständige Adresse angeben, z. B. https://www.firma.de/impressum"))


# Wertebereiche einzelner Einstellungen (ValueError → 422)
_RANGES: dict[str, tuple[int, int]] = {
    "booking.horizon_days": (1, 365),
    "booking.day_start": (0, 23),
    "booking.day_end": (1, 24),
    "booking.limit_self_per_day": (0, 100),
    "booking.limit_others_per_day": (0, 100),
    "ldap.port": (1, 65535),
    "mail.port": (1, 65535),
    "reminder.lead_hours": (1, 24 * 30),
}
_CHOICES: dict[str, tuple[str, ...]] = {
    "mail.security": ("none", "starttls", "ssl"),
    "presence.visibility": ("all", "permission", "off"),
    "app.language": ("auto", *LANGUAGES),
    "app.logo_position": ("left", "right"),
    "legal.imprint_mode": ("off", "link", "text"),
    "legal.privacy_mode": ("off", "link", "text"),
}
_STR_CHECKS = {
    "app.base_url": _check_base_url,
    "legal.imprint_url": _check_link,
    "legal.privacy_url": _check_link,
}


def _default_names() -> set[str]:
    names = set()
    for code in LANGUAGES:
        with use_language(code):
            names.add(tr("Shared-Desk-Buchung"))
    return names


# Frühere Versionen speicherten den Standardnamen in einer festen Sprache. Er gilt wie ein
# leerer Name: Jede Person sieht ihn in ihrer Sprache.
DEFAULT_NAMES = _default_names()


def app_name(cfg: dict[str, Any]) -> str:
    """Eigener Name der Anwendung, sonst der Standardname in der aktuellen Sprache."""
    return cfg["app.name"] or tr("Shared-Desk-Buchung")


def _decode(key: str, raw: str) -> Any:
    """Gespeicherten JSON-Wert lesen; Dict-Einstellungen mit dem Default mergen.
    Unlesbare Werte fallen auf den Default zurück; Zahlen außerhalb des (evtl. später
    verengten) Wertebereichs gelten als nächstliegender erlaubter Wert – sonst ließe sich
    das Einstellungsformular mit einem Altwert nicht mehr speichern."""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return DEFAULTS.get(key)
    sanitizer = _DICT_SANITIZERS.get(key)
    if sanitizer and isinstance(value, dict):
        return sanitizer(value)
    if key in _RANGES and isinstance(value, int):
        low, high = _RANGES[key]
        return max(low, min(high, value))
    if isinstance(value, str):
        # Altbestand: darf weder die Ausgabe noch das Einstellungsformular blockieren
        value = replace_unsafe(value) if key in SECRET_KEYS else to_single_line(value)
        return "" if key == "app.name" and value.strip() in DEFAULT_NAMES else value
    return value


def get(db: Session, key: str, fresh: bool = False) -> Any:
    """fresh: auch dann neu lesen, wenn diese Transaktion den Wert schon kennt."""
    row = db.get(Setting, key, populate_existing=fresh)
    if row is None:
        return DEFAULTS.get(key)
    return _decode(key, row.value)


def get_all(db: Session) -> dict[str, Any]:
    values = dict(DEFAULTS)
    for row in db.scalars(select(Setting)):
        if row.key in values:
            values[row.key] = _decode(row.key, row.value)
    return values


def normalize(key: str, value: Any) -> Any:
    """Typ- und Wertebereichsprüfung anhand des Default-Werts; ValueError/TypeError
    bei ungültigen Eingaben, 422 bei nicht speicherbaren Zeichen."""
    if key not in DEFAULTS:
        raise ValueError(tr("Unbekannte Einstellung: {key}", key=key))
    ensure_safe_text(value)
    default = DEFAULTS[key]
    # bool vor int prüfen (bool ist Unterklasse von int)
    if isinstance(default, bool):
        return parse_bool(value)
    if isinstance(default, int):
        value = _parse_int(value)
        if key in _RANGES:
            low, high = _RANGES[key]
            if not low <= value <= high:
                raise ValueError(tr("Wert muss zwischen {low} und {high} liegen", low=low, high=high))
        return value
    if isinstance(default, str):
        if value is None or isinstance(value, (dict, list)):
            raise ValueError(tr("Text erwartet"))
        value = str(value).strip() if key in _STR_CHECKS or key in _CHOICES else str(value)
        if key not in SECRET_KEYS:
            check_single_line(value)
        if key in _CHOICES and value not in _CHOICES[key]:
            raise ValueError(tr("Erlaubt sind: {values}", values=", ".join(_CHOICES[key])))
        if key in _STR_CHECKS:
            _STR_CHECKS[key](value)
        if key == "app.name" and (not value.strip() or value.strip() in DEFAULT_NAMES):
            return ""
        return value
    if isinstance(default, dict):
        if not isinstance(value, dict):
            raise ValueError(tr("Objekt (dict) erwartet"))
        sanitizer = _DICT_SANITIZERS.get(key)
        value = sanitizer(value) if sanitizer else dict(value)
        if key.startswith("legal.") and any(len(text) > MAX_LEGAL_TEXT for text in value.values()):
            raise ValueError(tr("Der Text ist zu lang (höchstens {max} Zeichen je Sprache).", max=MAX_LEGAL_TEXT))
        return value
    if key == "holidays.custom":
        return check_custom(value)
    return value


def _store(db: Session, key: str, value: Any) -> None:
    insert = pg_insert(Setting).values(key=key, value=json.dumps(value))
    db.scalars(
        insert.on_conflict_do_update(index_elements=["key"], set_={"value": insert.excluded.value})
        .returning(Setting),
        execution_options={"populate_existing": True},
    ).one()


def _lock_and_reload(db: Session) -> dict[str, Any]:
    """Ordnet parallele Änderungen und liefert den danach gültigen Stand: Sonst
    prüfte jede Anfrage Regeln über mehrere Felder gegen veraltete Werte."""
    advisory_lock(db, SETTINGS)
    db.scalars(select(Setting), execution_options={"populate_existing": True}).all()
    return get_all(db)


def check_consistency(values: dict[str, Any], changed: set[str] | None = None) -> None:
    """Feldübergreifende Regeln (ValueError bei Verstoß). changed: geänderte
    Schlüssel – Regeln werden nur geprüft, wenn einer ihrer Schlüssel betroffen ist
    (ein Altbestand blockiert so keine fremden Änderungen)."""
    keys = {"booking.day_start", "booking.day_end"}
    if (changed is None or changed & keys) and values["booking.day_start"] >= values["booking.day_end"]:
        raise ValueError(tr("Der Buchungsbeginn (booking.day_start) muss vor dem Ende (booking.day_end) liegen"))
    keys = {"holidays.country", "holidays.region"}
    if changed is None or changed & keys:
        if not values["holidays.country"]:
            raise ValueError(tr("Unbekanntes Land: {country}", country="–"))
        check_region(values["holidays.country"], values["holidays.region"])
    for page in ("legal.imprint", "legal.privacy"):
        keys = {f"{page}_mode", f"{page}_url", f"{page}_text"}
        if changed is None or changed & keys:
            if values[f"{page}_mode"] == "link" and not values[f"{page}_url"]:
                raise ValueError(tr("Impressum und Datenschutzerklärung: Bitte die Adresse des Links eintragen."))
            if values[f"{page}_mode"] == "text" and not any(values[f"{page}_text"].values()):
                raise ValueError(tr("Impressum und Datenschutzerklärung: Bitte den Text in mindestens einer Sprache eintragen."))
    keys = {"booking.allow_daily", "booking.allow_hourly"}
    if (changed is None or changed & keys) and not any(values[k] for k in keys):
        raise ValueError(tr("Tages- und Stundenbuchung können nicht beide abgeschaltet sein – sonst ist keine Buchung mehr möglich"))


# Gespeicherte Passwörter und das Verbindungsziel, an das sie gesendet werden.
# Ändert sich das Ziel, muss das Passwort neu eingegeben werden – sonst ließe es
# sich per geändertem Host (oder ohne Verschlüsselung) ausleiten.
SECRET_TARGETS = {
    "ldap.bind_password": ("ldap.host", "ldap.port", "ldap.use_ssl", "ldap.use_starttls", "ldap.verify_cert"),
    "mail.password": ("mail.host", "mail.port", "mail.security"),
}


def _target_value(key: str, value: Any) -> Any:
    return value.strip().lower() if isinstance(value, str) and key.endswith(".host") else value


def moved_secret_targets(current: dict[str, Any], merged: dict[str, Any]) -> dict[str, list[str]]:
    """Gespeicherte Passwörter, deren Verbindungsziel sich ändert, mit den betroffenen Schlüsseln."""
    moved = {}
    for secret, keys in SECRET_TARGETS.items():
        # Ziel entfernt: nichts, wohin das Passwort gehen könnte
        if current[secret] and merged[keys[0]].strip():
            changed = [k for k in keys if _target_value(k, merged[k]) != _target_value(k, current[k])]
            if changed:
                moved[secret] = changed
    return moved


SECRET_LABELS = {
    "ldap.bind_password": "Bind-Passwort (LDAP)",  # tr
    "mail.password": "Passwort des Mailservers",  # tr
}


def check_secret_targets(current: dict[str, Any], merged: dict[str, Any], updates: dict[str, Any]) -> None:
    for secret, changed in moved_secret_targets(current, merged).items():
        if secret not in updates:  # sonst: wird gerade neu gesetzt oder (Import) gelöscht
            raise ValueError(tr("Das Verbindungsziel wurde geändert ({keys}). Bitte das {password} erneut eingeben – das gespeicherte Passwort wird an ein neues Ziel nicht übertragen.",
                                keys=", ".join(changed), password=tr(SECRET_LABELS[secret])))


def changed_keys(db: Session, updates: dict[str, Any]) -> set[str]:
    """Schlüssel, deren Wert sich durch updates tatsächlich ändern würde.
    Ungültige Werte zählen als Änderung (die Prüfung meldet sie später)."""
    current = _lock_and_reload(db)
    changed = set()
    for key, value in updates.items():
        try:
            if normalize(key, value) != current.get(key):
                changed.add(key)
        except (ValueError, TypeError):
            changed.add(key)
    return changed


def set_value(db: Session, key: str, value: Any) -> None:
    set_many(db, {key: value})


def set_many(db: Session, updates: dict[str, Any]) -> None:
    """Prüft und speichert mehrere Einstellungen gemeinsam (alles oder nichts).
    ValueError nennt den betroffenen Schlüssel."""
    normalized = {}
    for key, value in updates.items():
        try:
            normalized[key] = normalize(key, value)
        except (ValueError, TypeError) as exc:
            raise ValueError(tr("Ungültiger Wert für {key}: {error}", key=key, error=exc)) from exc
    current = _lock_and_reload(db)
    merged = dict(current)
    merged.update(normalized)
    check_consistency(merged, {k for k, v in normalized.items() if v != current.get(k)})
    check_secret_targets(current, merged, normalized)
    for key, value in normalized.items():
        _store(db, key, value)

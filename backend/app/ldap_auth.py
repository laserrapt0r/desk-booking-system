"""LDAP-/Active-Directory-Anbindung: Authentifizierung, Benutzersuche, Gruppen-Mapping."""
import json
import logging
import os
import re
import socket
import ssl
import threading
from contextlib import contextmanager

from ldap3 import ALL_ATTRIBUTES, Connection, Server, Tls
from ldap3.core.exceptions import LDAPInvalidDnError, LDAPPasswordIsMandatoryError, LDAPSASLPrepError
from ldap3.utils.conv import escape_filter_chars
from ldap3.utils.dn import parse_dn
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import config, security, settings_service
from .i18n import tr
from .models import AdGroupMapping, Role, User

log = logging.getLogger(__name__)

# Zeitgrenzen in Sekunden: Verbindungsaufbau, einzelne Antwort, gesamter Vorgang.
# Die Gesamtfrist ist nötig, weil die Antwortgrenze bei jedem empfangenen Byte neu
# beginnt (ein tröpfelnder Server hielte die Anfrage sonst beliebig lange fest).
CONNECT_TIMEOUT = 5
RECEIVE_TIMEOUT = 5
TOTAL_TIMEOUT = 10
# Höchstens so viele Vorgänge gleichzeitig (und ebenso viele kurz wartend): Ein
# hängendes AD darf nicht alle 40 Worker-Threads der Anwendung belegen.
MAX_PARALLEL = 8
SLOT_TIMEOUT = 1
_places = threading.BoundedSemaphore(MAX_PARALLEL * 2)
_slots = threading.BoundedSemaphore(MAX_PARALLEL)

# LDAP-Ergebniscodes
_SUCCESS, _SIZE_LIMIT_EXCEEDED, _STRONGER_AUTH_REQUIRED = 0, 4, 8
# Bind-Ergebnisse, die nichts über das Passwort aussagen: operationsError,
# protocolError, timeLimitExceeded, strongerAuthRequired, busy, unavailable, other
_BIND_NOT_CHECKED = {1, 2, 3, _STRONGER_AUTH_REQUIRED, 51, 52, 80}

MAX_TEXT = 255  # Spaltenbreite der Textfelder in users
_UAC_DISABLED = 0x2  # userAccountControl: ACCOUNTDISABLE


class DirectoryUnavailable(Exception):
    """Das Verzeichnis konnte die Frage nicht beantworten (nicht erreichbar, zu
    langsam, überlastet, falsch konfiguriert). Sagt NICHTS über Benutzer oder Passwort."""


class BindRejected(ConnectionError):
    """Der LDAP-Server hat den Bind abgelehnt (z. B. falsches Passwort)."""

    def __init__(self, result: dict):
        super().__init__(f"LDAP-Bind abgelehnt: {result.get('description')}")
        self.code = result.get("result")


def _server(cfg: dict) -> Server:
    # Interne Zertifizierungsstelle: Liegt die Datei vor, wird NUR ihr vertraut
    ca_file = config.LDAP_CA_PATH if os.path.isfile(config.LDAP_CA_PATH) else None
    tls = Tls(
        validate=ssl.CERT_REQUIRED if cfg["ldap.verify_cert"] else ssl.CERT_NONE,
        ca_certs_file=ca_file if cfg["ldap.verify_cert"] else None,
    )
    # get_info bleibt beim Standard (Schema laden): Ohne Schema liefert ldap3 die
    # objectGUID in anderer Form, und kein bestehendes Konto würde wiedererkannt.
    return Server(
        cfg["ldap.host"],
        port=int(cfg["ldap.port"]),
        use_ssl=bool(cfg["ldap.use_ssl"]),
        tls=tls,
        connect_timeout=CONNECT_TIMEOUT,
        # Keine Referral-Verfolgung: Ein Server könnte sonst Folgeverbindungen
        # (samt Bind-Daten) zu beliebigen Hosts auslösen
        allowed_referral_hosts=[],
    )


class _Deadline:
    """Trennt nach Ablauf der Gesamtfrist die gerade benutzte Verbindung."""

    def __init__(self):
        self.conn: Connection | None = None
        self._done = threading.Event()

    def __enter__(self):
        threading.Thread(target=self._watch, name="ldap-frist", daemon=True).start()
        return self

    def __exit__(self, *_):
        self._done.set()

    def _watch(self) -> None:
        if self._done.wait(TOTAL_TIMEOUT):
            return
        # Wiederholen: ldap3 kann gerade den Socket wechseln (TLS, nächste Adresse)
        while not self._done.wait(0.2):
            try:
                self.conn.socket.shutdown(socket.SHUT_RDWR)
            except (AttributeError, OSError):
                pass


@contextmanager
def _directory(cfg: dict):
    """Ein Vorgang im Verzeichnis. Liefert connect(benutzer, passwort) als
    Kontextmanager; jeder Fehler wird zu DirectoryUnavailable (Ursache: __cause__)."""
    if not _places.acquire(blocking=False):
        log.warning("LDAP-Zugriff abgewiesen: zu viele gleichzeitige Vorgänge.")
        raise DirectoryUnavailable("überlastet")
    try:
        if not _slots.acquire(timeout=SLOT_TIMEOUT):
            log.warning("LDAP-Zugriff abgewiesen: alle Verbindungen sind belegt.")
            raise DirectoryUnavailable("überlastet")
        try:
            with _Deadline() as deadline:
                yield lambda user, password: _bound(cfg, user, password, deadline)
        except Exception as exc:  # noqa: BLE001 - ldap3 wirft sehr verschiedene Typen
            log.warning("LDAP-Zugriff fehlgeschlagen: %s: %s", type(exc).__name__, exc)
            raise DirectoryUnavailable(str(exc)) from exc
        finally:
            _slots.release()
    finally:
        _places.release()


@contextmanager
def _bound(cfg: dict, user: str | None, password: str | None, deadline: _Deadline):
    """Gebundene LDAP-Verbindung; wird in JEDEM Fall wieder getrennt."""
    conn = Connection(_server(cfg), user=user, password=password,
                      receive_timeout=RECEIVE_TIMEOUT, auto_bind=False, auto_referrals=False)
    deadline.conn = conn
    try:
        if cfg["ldap.use_starttls"] and not cfg["ldap.use_ssl"]:
            # Vor der Verschlüsselung nichts lesen, erst nach dem Bind
            conn.open(read_server_info=False)
            conn.start_tls(read_server_info=False)
        if not conn.bind():
            raise BindRejected(conn.result)
        yield conn
    finally:
        try:
            conn.unbind()
        except Exception:  # noqa: BLE001 - Aufräumen darf den eigentlichen Fehler nicht verdecken
            pass


def _service_account(cfg: dict) -> tuple[str | None, str | None]:
    return cfg["ldap.bind_dn"] or None, cfg["ldap.bind_password"] or None


def is_configured(cfg: dict) -> bool:
    return bool(cfg["ldap.enabled"] and cfg["ldap.host"])


def _search(conn: Connection, *args, **kwargs) -> list:
    """Suche, die einen Fehler des Servers (z. B. falscher Basis-DN) nicht als
    „nichts gefunden“ ausgibt."""
    conn.search(*args, **kwargs)
    if conn.result["result"] not in (_SUCCESS, _SIZE_LIMIT_EXCEEDED):
        raise ConnectionError(f"LDAP-Suche fehlgeschlagen: {conn.result['description']}")
    return list(conn.entries)


def test_connection(db: Session, overrides: dict | None = None) -> tuple[bool, str]:
    cfg = settings_service.get_all(db)
    if overrides:
        cfg.update({k: v for k, v in overrides.items() if k.startswith("ldap.")})
    if not cfg["ldap.host"]:
        return False, tr("Kein LDAP-Server konfiguriert.")
    try:
        with _directory(cfg) as connect, connect(*_service_account(cfg)) as conn:
            _search(conn, cfg["ldap.base_dn"], "(objectClass=*)", search_scope="BASE")
        return True, tr("Verbindung und Bind erfolgreich, Basis-DN erreichbar.")
    except DirectoryUnavailable as exc:  # nur die Kategorie an die Oberfläche
        return False, tr("Fehler: {error} Details im Backend-Log.", error=_describe(exc.__cause__))


def _describe(cause: BaseException | None) -> str:
    if isinstance(cause, BindRejected):
        if cause.code == _STRONGER_AUTH_REQUIRED:
            return tr("Der Server verlangt eine verschlüsselte Verbindung (LDAPS oder StartTLS).")
        return tr("Der Server hat den Bind abgelehnt (Bind-DN/Passwort prüfen).")
    if "certificate" in str(cause).lower():
        return tr("Das Serverzertifikat ist nicht vertrauenswürdig (Zertifizierungsstelle, Ablaufdatum und Hostname prüfen).")
    if "LDAP-Suche" in str(cause):
        return tr("Der Bind war erfolgreich, aber der Basis-DN ist nicht lesbar.")
    return tr("Verbindung zum LDAP-Server fehlgeschlagen.")


def _is_usable(entry, username: str) -> bool:
    """Deaktivierte Konten und Computerkonten (im AD ebenfalls objectClass=user)
    ausschließen – unabhängig vom konfigurierten Filter. Wichtig für SSO: Ein vor der
    Deaktivierung ausgestelltes Kerberos-Ticket bleibt noch stundenlang gültig."""
    uac = _attr(entry, "userAccountControl")
    if uac.lstrip("-").isdigit() and int(uac) & _UAC_DISABLED:
        log.info("AD-Konto %r ist im Verzeichnis deaktiviert.", username)
        return False
    if "computer" in {c.lower() for c in _groups(entry, "objectClass")}:
        log.info("%r ist ein Computerkonto – abgelehnt.", username)
        return False
    return True


def _find_user_entry(conn: Connection, cfg: dict, username: str):
    flt = cfg["ldap.user_filter"].replace("{username}", escape_filter_chars(username))
    # Zwei genügen, um Mehrdeutigkeit zu erkennen
    entries = _search(conn, cfg["ldap.base_dn"], flt, attributes=ALL_ATTRIBUTES, size_limit=2)
    if len(entries) > 1:
        # Nie raten: Der erste Treffer könnte das Konto einer anderen Person sein
        log.error("Anmeldename %r ist im Verzeichnis nicht eindeutig (%s) – abgelehnt.",
                  username, "; ".join(e.entry_dn for e in entries))
        return None
    return entries[0] if entries and _is_usable(entries[0], username) else None


def _attr(entry, name: str) -> str:
    try:
        value = entry[name].value
    except Exception:  # noqa: BLE001
        return ""
    if isinstance(value, list):
        value = value[0] if value else ""
    return str(value) if value else ""


def _uuid(entry, attr_name: str) -> str:
    """Liest die UUID/GUID (z. B. objectGUID) und normalisiert sie zu einem String.
    Binärwerte werden als Hex kodiert, damit die Zuordnung stabil ist."""
    try:
        value = entry[attr_name].value
    except Exception:  # noqa: BLE001
        return ""
    if not value:
        return ""
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, list):
        value = value[0] if value else ""
    return str(value).strip("{}").lower()


def _login_name(entry, cfg: dict, fallback: str) -> str:
    """Interner Anmeldename (username) aus dem UPN; Fallback auf Eingabe."""
    return (_attr(entry, cfg["ldap.attr_upn"]) or fallback).lower()


def _groups(entry, attr_name: str) -> list[str]:
    try:
        value = entry[attr_name].value
    except Exception:  # noqa: BLE001
        return []
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def _dn_parts(dn: str) -> list[tuple[str, str]]:
    """DN in vergleichbare Teile zerlegen (Schreibweise, Leerzeichen und Maskierung
    wie "Nord\\, Süd" egal); leer, wenn es kein DN ist."""
    def unescape(value: str) -> str:
        raw = re.sub(rb"\\([0-9a-fA-F]{2}|.)",
                     lambda m: bytes.fromhex(m[1].decode()) if len(m[1]) == 2 else m[1], value.encode())
        return raw.decode("utf-8", "replace").strip().lower()
    try:
        return [(attr.strip().lower(), unescape(value)) for attr, value, _ in parse_dn(dn)]
    except LDAPInvalidDnError:
        return []


def _map_roles(db: Session, groups: list[str]) -> list[Role]:
    """Rollen, die laut Gruppen-Mapping aus den AD-Gruppen folgen (OHNE Standardrolle).
    Zugeordnet wird über den vollständigen DN oder nur den Gruppennamen (CN)."""
    dns = [parts for parts in map(_dn_parts, groups) if parts]
    names = {parts[0][1] for parts in dns if parts[0][0] == "cn"}
    roles: list[Role] = []
    for mapping in db.scalars(select(AdGroupMapping)):
        target = mapping.group_dn.strip()
        if target.lower() in names or _dn_parts(target) in dns:
            if mapping.role and mapping.role not in roles:
                roles.append(mapping.role)
    return roles


def sync_ad_roles(db: Session, user: User, groups: list[str], cfg: dict) -> None:
    """Synchronisiert bei der Anmeldung NUR die AD-verwalteten Rollen.

    Manuell (Administration > Benutzer) zugewiesene Rollen bleiben erhalten -
    frueher wurden bei jedem Login saemtliche Rollen aus den Gruppen-Mappings
    neu gesetzt und manuelle Zuweisungen gingen verloren. Der Merker
    user.ad_role_names haelt fest, welche Rollen zuletzt aus dem AD kamen:
    genau diese werden ersetzt bzw. entzogen, wenn sich die Gruppen aendern.
    Die Standardrolle gilt, solange keine Gruppe eine Rolle liefert, auch neben
    manuellen Rollen. Hat ein Administrator sie entzogen, bleibt es dabei,
    solange der Benutzer eine andere Rolle hat."""
    mapped = _map_roles(db, groups)
    try:
        previously_ad = set(json.loads(user.ad_role_names or "[]"))
    except ValueError:
        previously_ad = set()
    # Manuell zugewiesen = alles, was NICHT von der letzten AD-Synchronisation stammt
    manual = [r for r in user.roles if r.name not in previously_ad]
    result: dict[str, Role] = {r.name: r for r in manual}
    for role in mapped:
        result[role.name] = role
    # Eine schon manuell zugewiesene Rolle bleibt manuell, auch wenn sie zusätzlich
    # aus einer Gruppe folgt – sonst ginge sie beim Wegfall der Gruppe verloren
    ad_names = {r.name for r in mapped} - {r.name for r in manual}
    default = db.scalar(select(Role).where(Role.name == cfg["ldap.default_role"]))
    if default and not mapped and default.name not in result:
        withdrawn = default.name in previously_ad and default not in user.roles
        # Leerer Merker = rein manuell gepflegtes Konto: nichts ungefragt ergaenzen
        if not manual or (previously_ad and not withdrawn):
            result[default.name] = default
            ad_names.add(default.name)  # Fallback zaehlt als AD-verwaltet (ersetzbar)
    user.roles = list(result.values())
    user.ad_role_names = json.dumps(sorted(ad_names))


class AccountConflict(Exception):
    """Ein AD-Konto würde ein lokales Konto gleichen Namens übernehmen."""


def upsert_ldap_user(db: Session, username: str, **details) -> User:
    """Legt einen AD-Benutzer an oder aktualisiert ihn (Felder: siehe _upsert).
    Melden sich mehrere Anfragen gleichzeitig erstmals an, gewinnt eine; die
    übrigen lesen deren Konto beim zweiten Versuch."""
    for _ in range(2):
        try:
            with db.begin_nested():
                return _upsert(db, username, **details)
        except IntegrityError:
            continue
    raise AccountConflict(tr("Das Konto '{name}' ließ sich nicht eindeutig zuordnen.", name=username))


def _upsert(
    db: Session, username: str, *, display_name: str = "", email: str = "",
    first_name: str = "", last_name: str = "", ldap_uuid: str = "", upn: str = "",
) -> User:
    """Die eindeutige Zuordnung erfolgt vorrangig über die UUID/GUID (stabil auch bei
    Umbenennung), mit Fallback auf den Anmeldenamen (UPN/username).

    Es werden ausschließlich Konten mit auth_source "ldap" übernommen: Existiert
    unter dem Namen ein LOKALES Konto (z. B. "admin"), wird AccountConflict
    ausgelöst – sonst könnte ein gleichnamiges AD-Konto das lokale Konto samt
    Rollen übernehmen."""
    username = username.lower()
    if max(len(username), len(ldap_uuid), len(upn)) > MAX_TEXT:
        # Kennungen nie kürzen: Zwei Konten könnten sonst zusammenfallen
        raise AccountConflict(tr("Anmeldename oder UUID ist länger als {max} Zeichen: {name}…", max=MAX_TEXT, name=username[:60]))
    user = security.locked_user(db, User.ldap_uuid == ldap_uuid) if ldap_uuid else None
    if user is None:
        user = security.locked_user(db, User.username == username)
        if user is not None and user.ldap_uuid and user.ldap_uuid != ldap_uuid:
            # Gleicher Name, aber anderes (oder kein) AD-Objekt – z. B. neu
            # angelegte Kennung mit dem Namen einer gelöschten oder ein falsch
            # konfiguriertes UUID-Attribut: nicht übernehmen
            raise AccountConflict(
                tr("Der Anmeldename '{name}' gehört bereits zu einem anderen AD-Objekt.", name=username)
            )
    elif user.username != username:
        holder = db.scalar(select(User).where(User.username == username, User.id != user.id))
        if holder is not None:
            raise AccountConflict(
                tr("Der Anmeldename '{name}' ist bereits einem anderen Konto zugeordnet.", name=username)
            )
    if user is not None and user.auth_source != "ldap":
        raise AccountConflict(
            tr("Es existiert bereits ein lokales Konto '{name}' - AD-Konto wird nicht zugeordnet.", name=user.username)
        )
    if user is None:
        user = User(username=username, display_name=username, auth_source="ldap", password_hash=None)
        db.add(user)
    user.username = username  # bei UUID-Treffer ggf. geänderten Anmeldenamen übernehmen
    user.ldap_uuid = ldap_uuid or user.ldap_uuid
    user.upn = upn or user.upn or ""
    user.display_name = display_name[:MAX_TEXT] or user.display_name
    # Das AD ist maßgeblich: Dort gelöschte Angaben auch hier entfernen, sonst gingen
    # Mails weiter an eine alte Adresse. Eine gekürzte Adresse wäre eine falsche.
    user.first_name = first_name[:MAX_TEXT]
    user.last_name = last_name[:MAX_TEXT]
    user.email = email if len(email) <= MAX_TEXT else ""
    db.flush()
    return user


def verify_password(db: Session, dn: str, password: str) -> bool:
    """Prüft das Passwort per Bind mit dem DN aus fetch_user."""
    if not password:
        return False  # leeres Passwort wäre ein anonymer Bind
    cfg = settings_service.get_all(db)
    with _directory(cfg) as connect:
        try:
            with connect(dn, password):
                return True
        except BindRejected as exc:
            if exc.code in _BIND_NOT_CHECKED:
                raise
            return False
        except (LDAPSASLPrepError, LDAPPasswordIsMandatoryError):
            return False  # im Passwort unzulässige Zeichen (z. B. NUL): kann nicht stimmen


def search_users(db: Session, query: str, limit: int = 10) -> list[dict]:
    """Sucht aktive AD-Benutzer (für 'Buchung für andere'). Ist das Verzeichnis nicht
    verfügbar, bleibt die Liste leer – lokale Treffer sind trotzdem nutzbar."""
    cfg = settings_service.get_all(db)
    if not is_configured(cfg):
        return []
    safe = escape_filter_chars(query)
    upn, name, email = (cfg[f"ldap.attr_{key}"] for key in ("upn", "display_name", "email"))
    flt = (f"(&(objectClass=user){settings_service.LDAP_ACTIVE_PERSON}"
           f"(|({upn}=*{safe}*)({name}=*{safe}*)))")
    try:
        with _directory(cfg) as connect, connect(*_service_account(cfg)) as conn:
            entries = _search(conn, cfg["ldap.base_dn"], flt, attributes=[upn, name, email],
                              size_limit=limit)
    except DirectoryUnavailable:
        return []
    return [
        {
            "source": "ldap",
            "username": _attr(entry, upn).lower(),
            "display_name": _attr(entry, name) or _attr(entry, upn),
            "email": _attr(entry, email),
        }
        for entry in entries if _attr(entry, upn)
    ]


def fetch_user(db: Session, username: str) -> dict | None:
    """Liest einen einzelnen AD-Benutzer. None: LDAP ist aus oder es gibt kein
    (eindeutiges, aktives) Konto; DirectoryUnavailable: keine Aussage möglich."""
    cfg = settings_service.get_all(db)
    if not is_configured(cfg):
        return None
    with _directory(cfg) as connect, connect(*_service_account(cfg)) as conn:
        entry = _find_user_entry(conn, cfg, username)
    if entry is None:
        return None
    return {
        "dn": entry.entry_dn,
        "groups": _groups(entry, cfg["ldap.attr_groups"]),
        "username": _login_name(entry, cfg, username),
        "short_name": _attr(entry, "sAMAccountName"),
        "details": {
            "display_name": _attr(entry, cfg["ldap.attr_display_name"]),
            "first_name": _attr(entry, cfg["ldap.attr_first_name"]),
            "last_name": _attr(entry, cfg["ldap.attr_last_name"]),
            "email": _attr(entry, cfg["ldap.attr_email"]),
            "ldap_uuid": _uuid(entry, cfg["ldap.attr_uuid"]),
            "upn": _attr(entry, cfg["ldap.attr_upn"]),
        },
    }

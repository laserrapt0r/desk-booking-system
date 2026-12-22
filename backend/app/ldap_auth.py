"""LDAP-/Active-Directory-Anbindung: Authentifizierung, Benutzersuche, Gruppen-Mapping."""
import json
import logging
import ssl
from contextlib import contextmanager

from ldap3 import ALL_ATTRIBUTES, Connection, Server, Tls
from ldap3.utils.conv import escape_filter_chars
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import settings_service
from .models import AdGroupMapping, Role, User

log = logging.getLogger(__name__)


def _server(cfg: dict) -> Server:
    tls = Tls(
        validate=ssl.CERT_REQUIRED if cfg["ldap.verify_cert"] else ssl.CERT_NONE
    )
    return Server(
        cfg["ldap.host"],
        port=int(cfg["ldap.port"]),
        use_ssl=bool(cfg["ldap.use_ssl"]),
        tls=tls,
        connect_timeout=10,
        # Keine Referral-Verfolgung: Ein Server könnte sonst Folgeverbindungen
        # (samt Bind-Daten) zu beliebigen Hosts auslösen
        allowed_referral_hosts=[],
    )


def _unbind_quietly(conn: Connection) -> None:
    try:
        conn.unbind()
    except Exception:  # noqa: BLE001 - Aufräumen darf den eigentlichen Fehler nicht verdecken
        pass


class BindRejected(ConnectionError):
    """Der LDAP-Server hat den Bind abgelehnt (z. B. falsches Passwort)."""


@contextmanager
def _bound(cfg: dict, user: str | None, password: str | None):
    """Gebundene LDAP-Verbindung; wird in JEDEM Fall wieder getrennt."""
    conn = Connection(_server(cfg), user=user, password=password,
                      receive_timeout=10, auto_bind=False, auto_referrals=False)
    try:
        if cfg["ldap.use_starttls"] and not cfg["ldap.use_ssl"]:
            conn.open()
            conn.start_tls()
        if not conn.bind():
            raise BindRejected(f"LDAP-Bind fehlgeschlagen: {conn.result.get('description')}")
        yield conn
    finally:
        _unbind_quietly(conn)


def _service_connection(cfg: dict):
    """Verbindung mit dem Dienstkonto (Bind-DN) als Kontextmanager."""
    return _bound(cfg, cfg["ldap.bind_dn"] or None, cfg["ldap.bind_password"] or None)


def test_connection(db: Session, overrides: dict | None = None) -> tuple[bool, str]:
    cfg = settings_service.get_all(db)
    if overrides:
        cfg.update({k: v for k, v in overrides.items() if k.startswith("ldap.")})
    if not cfg["ldap.host"]:
        return False, "Kein LDAP-Server konfiguriert."
    try:
        with _service_connection(cfg) as conn:
            conn.search(cfg["ldap.base_dn"], "(objectClass=*)", search_scope="BASE")
        return True, "Verbindung und Bind erfolgreich, Basis-DN erreichbar."
    except BindRejected as exc:
        log.warning("LDAP-Test fehlgeschlagen: %r", exc)
        return False, "Fehler: Der Server hat den Bind abgelehnt (Bind-DN/Passwort prüfen)."
    except Exception as exc:  # noqa: BLE001 - nur Kategorie an die Oberfläche
        log.warning("LDAP-Test fehlgeschlagen: %r", exc)
        return False, "Fehler: Verbindung zum LDAP-Server fehlgeschlagen. Details im Backend-Log."


def _find_user_entry(conn: Connection, cfg: dict, username: str):
    flt = cfg["ldap.user_filter"].replace("{username}", escape_filter_chars(username))
    conn.search(
        cfg["ldap.base_dn"],
        flt,
        attributes=ALL_ATTRIBUTES,
    )
    return conn.entries[0] if conn.entries else None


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


def _map_roles(db: Session, groups: list[str]) -> list[Role]:
    """Rollen, die laut Gruppen-Mapping aus den AD-Gruppen folgen (OHNE Standardrolle)."""
    groups_lower = {g.lower() for g in groups}
    # Zusätzlich nur den CN vergleichen, damit auch "Gruppenname" statt DN gemappt werden kann
    cns_lower = set()
    for g in groups_lower:
        if g.startswith("cn="):
            cns_lower.add(g.split(",", 1)[0][3:])
    roles: list[Role] = []
    for mapping in db.scalars(select(AdGroupMapping)):
        target = mapping.group_dn.lower().strip()
        if target in groups_lower or target in cns_lower:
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
    Die Standardrolle greift nur, wenn sonst keine Rolle uebrig bleibt."""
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
    ad_names = {r.name for r in mapped}
    if not result:
        default = db.scalar(select(Role).where(Role.name == cfg["ldap.default_role"]))
        if default:
            result[default.name] = default
            ad_names.add(default.name)  # Fallback zaehlt als AD-verwaltet (ersetzbar)
    user.roles = list(result.values())
    user.ad_role_names = json.dumps(sorted(ad_names))


class AccountConflict(Exception):
    """Ein AD-Konto würde ein lokales Konto gleichen Namens übernehmen."""


def upsert_ldap_user(
    db: Session, username: str, display_name: str, email: str, roles: list[Role] | None,
    first_name: str = "", last_name: str = "", ldap_uuid: str = "", upn: str = "",
) -> User:
    """Legt einen AD-Benutzer an oder aktualisiert ihn. Die eindeutige Zuordnung
    erfolgt vorrangig über die UUID/GUID (stabil auch bei Umbenennung), mit
    Fallback auf den Anmeldenamen (UPN/username).

    Es werden ausschließlich Konten mit auth_source "ldap" übernommen: Existiert
    unter dem Namen ein LOKALES Konto (z. B. "admin"), wird AccountConflict
    ausgelöst – sonst könnte ein gleichnamiges AD-Konto das lokale Konto samt
    Rollen übernehmen."""
    username = username.lower()
    user = None
    if ldap_uuid:
        user = db.scalar(select(User).where(User.ldap_uuid == ldap_uuid))
    if user is None:
        user = db.scalar(select(User).where(User.username == username))
        if user is not None and user.ldap_uuid and user.ldap_uuid != ldap_uuid:
            # Gleicher Name, aber anderes (oder kein) AD-Objekt – z. B. neu
            # angelegte Kennung mit dem Namen einer gelöschten oder ein falsch
            # konfiguriertes UUID-Attribut: nicht übernehmen
            raise AccountConflict(
                f"Der Anmeldename '{username}' gehört bereits zu einem anderen AD-Objekt."
            )
    elif user.username != username:
        holder = db.scalar(select(User).where(User.username == username, User.id != user.id))
        if holder is not None:
            raise AccountConflict(
                f"Der Anmeldename '{username}' ist bereits einem anderen Konto zugeordnet."
            )
    if user is not None and user.auth_source != "ldap":
        raise AccountConflict(
            f"Es existiert bereits ein lokales Konto '{user.username}' - AD-Konto wird nicht zugeordnet."
        )
    if user is None:
        user = User(
            username=username,
            display_name=display_name or username,
            first_name=first_name or "",
            last_name=last_name or "",
            email=email or "",
            ldap_uuid=ldap_uuid or None,
            upn=upn or "",
            auth_source="ldap",
            password_hash=None,
        )
        db.add(user)
    else:
        user.username = username  # bei UUID-Treffer ggf. geänderten Anmeldenamen übernehmen
        if ldap_uuid:
            user.ldap_uuid = ldap_uuid
        if upn:
            user.upn = upn
        if display_name:
            user.display_name = display_name
        if first_name:
            user.first_name = first_name
        if last_name:
            user.last_name = last_name
        if email:
            user.email = email
    if roles is not None:
        user.roles = roles
    db.flush()
    return user


def authenticate(db: Session, username: str, password: str) -> User | None:
    """Authentifiziert gegen AD: Suche per Service-Bind, dann Bind mit Nutzer-DN."""
    cfg = settings_service.get_all(db)
    if not cfg["ldap.enabled"] or not cfg["ldap.host"] or not password:
        return None
    try:
        with _service_connection(cfg) as conn:
            entry = _find_user_entry(conn, cfg, username)
        if entry is None:
            return None
        # Passwort des Nutzers per Bind prüfen
        try:
            with _bound(cfg, entry.entry_dn, password):
                pass
        except BindRejected:
            return None

        user = upsert_ldap_user(
            db,
            _login_name(entry, cfg, username),
            _attr(entry, cfg["ldap.attr_display_name"]),
            _attr(entry, cfg["ldap.attr_email"]),
            None,
            first_name=_attr(entry, cfg["ldap.attr_first_name"]),
            last_name=_attr(entry, cfg["ldap.attr_last_name"]),
            ldap_uuid=_uuid(entry, cfg["ldap.attr_uuid"]),
            upn=_attr(entry, cfg["ldap.attr_upn"]),
        )
        sync_ad_roles(db, user, _groups(entry, cfg["ldap.attr_groups"]), cfg)
        return user
    except AccountConflict as exc:
        log.error("LDAP-Anmeldung von %r abgelehnt: %r", username, exc)
        return None
    except Exception as exc:  # noqa: BLE001
        log.warning("LDAP-Authentifizierung fehlgeschlagen: %s", exc)
        return None


def search_users(db: Session, query: str, limit: int = 10) -> list[dict]:
    """Sucht AD-Benutzer (für 'Buchung für andere')."""
    cfg = settings_service.get_all(db)
    if not cfg["ldap.enabled"] or not cfg["ldap.host"]:
        return []
    try:
        safe = escape_filter_chars(query)
        flt = (
            f"(&(objectClass=user)(|({cfg['ldap.attr_upn']}=*{safe}*)"
            f"({cfg['ldap.attr_display_name']}=*{safe}*)))"
        )
        with _service_connection(cfg) as conn:
            conn.search(
                cfg["ldap.base_dn"],
                flt,
                attributes=[
                    cfg["ldap.attr_upn"],
                    cfg["ldap.attr_display_name"],
                    cfg["ldap.attr_email"],
                ],
                size_limit=limit,
            )
            entries = list(conn.entries)
        results = []
        for entry in entries:
            uname = _attr(entry, cfg["ldap.attr_upn"])
            if uname:
                results.append(
                    {
                        "source": "ldap",
                        "username": uname.lower(),
                        "display_name": _attr(entry, cfg["ldap.attr_display_name"]) or uname,
                        "email": _attr(entry, cfg["ldap.attr_email"]),
                    }
                )
        return results
    except Exception as exc:  # noqa: BLE001
        log.warning("LDAP-Suche fehlgeschlagen: %s", exc)
        return []


def fetch_user(db: Session, username: str) -> dict | None:
    """Holt einen einzelnen AD-Benutzer (z. B. nach Kerberos-SSO)."""
    cfg = settings_service.get_all(db)
    if not cfg["ldap.enabled"] or not cfg["ldap.host"]:
        return None
    try:
        with _service_connection(cfg) as conn:
            entry = _find_user_entry(conn, cfg, username)
        if entry is None:
            return None
        return {
            "username": _login_name(entry, cfg, username),
            "display_name": _attr(entry, cfg["ldap.attr_display_name"]),
            "first_name": _attr(entry, cfg["ldap.attr_first_name"]),
            "last_name": _attr(entry, cfg["ldap.attr_last_name"]),
            "email": _attr(entry, cfg["ldap.attr_email"]),
            "ldap_uuid": _uuid(entry, cfg["ldap.attr_uuid"]),
            "upn": _attr(entry, cfg["ldap.attr_upn"]),
            "groups": _groups(entry, cfg["ldap.attr_groups"]),
        }
    except Exception as exc:  # noqa: BLE001
        log.warning("LDAP-Abruf fehlgeschlagen: %s", exc)
        return None

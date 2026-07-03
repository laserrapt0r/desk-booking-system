"""LDAP-/Active-Directory-Anbindung: Authentifizierung, Benutzersuche, Gruppen-Mapping."""
import logging
import ssl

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
    )


def _service_connection(cfg: dict) -> Connection:
    conn = Connection(
        _server(cfg),
        user=cfg["ldap.bind_dn"] or None,
        password=cfg["ldap.bind_password"] or None,
        receive_timeout=10,
        auto_bind=False,
    )
    if cfg["ldap.use_starttls"] and not cfg["ldap.use_ssl"]:
        conn.open()
        conn.start_tls()
    if not conn.bind():
        raise ConnectionError(f"LDAP-Bind fehlgeschlagen: {conn.result.get('description')}")
    return conn


def test_connection(db: Session, overrides: dict | None = None) -> tuple[bool, str]:
    cfg = settings_service.get_all(db)
    if overrides:
        cfg.update({k: v for k, v in overrides.items() if k.startswith("ldap.")})
    if not cfg["ldap.host"]:
        return False, "Kein LDAP-Server konfiguriert."
    try:
        conn = _service_connection(cfg)
        conn.search(cfg["ldap.base_dn"], "(objectClass=*)", search_scope="BASE")
        conn.unbind()
        return True, "Verbindung und Bind erfolgreich, Basis-DN erreichbar."
    except Exception as exc:  # noqa: BLE001 - Fehlertext für Admin-UI
        log.warning("LDAP-Test fehlgeschlagen: %s", exc)
        return False, f"Fehler: {exc}"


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


def _map_roles(db: Session, groups: list[str], cfg: dict) -> list[Role]:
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
    if not roles:
        default = db.scalar(select(Role).where(Role.name == cfg["ldap.default_role"]))
        if default:
            roles.append(default)
    return roles


def upsert_ldap_user(
    db: Session, username: str, display_name: str, email: str, roles: list[Role] | None,
    first_name: str = "", last_name: str = "",
) -> User:
    user = db.scalar(select(User).where(User.username == username.lower()))
    if user is None:
        user = User(
            username=username.lower(),
            display_name=display_name or username,
            first_name=first_name or "",
            last_name=last_name or "",
            email=email or "",
            auth_source="ldap",
            password_hash=None,
        )
        db.add(user)
    else:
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
        conn = _service_connection(cfg)
        entry = _find_user_entry(conn, cfg, username)
        conn.unbind()
        if entry is None:
            return None
        user_dn = entry.entry_dn
        # Passwort des Nutzers per Bind prüfen
        check = Connection(_server(cfg), user=user_dn, password=password, auto_bind=False)
        if cfg["ldap.use_starttls"] and not cfg["ldap.use_ssl"]:
            check.open()
            check.start_tls()
        if not check.bind():
            check.unbind()
            return None
        check.unbind()

        groups = _groups(entry, cfg["ldap.attr_groups"])
        roles = _map_roles(db, groups, cfg)
        return upsert_ldap_user(
            db,
            _attr(entry, cfg["ldap.attr_username"]) or username,
            _attr(entry, cfg["ldap.attr_display_name"]),
            _attr(entry, cfg["ldap.attr_email"]),
            roles,
            first_name=_attr(entry, cfg["ldap.attr_first_name"]),
            last_name=_attr(entry, cfg["ldap.attr_last_name"]),
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("LDAP-Authentifizierung fehlgeschlagen: %s", exc)
        return None


def search_users(db: Session, query: str, limit: int = 10) -> list[dict]:
    """Sucht AD-Benutzer (für 'Buchung für andere')."""
    cfg = settings_service.get_all(db)
    if not cfg["ldap.enabled"] or not cfg["ldap.host"]:
        return []
    try:
        conn = _service_connection(cfg)
        safe = escape_filter_chars(query)
        flt = (
            f"(&(objectClass=user)(|({cfg['ldap.attr_username']}=*{safe}*)"
            f"({cfg['ldap.attr_display_name']}=*{safe}*)))"
        )
        conn.search(
            cfg["ldap.base_dn"],
            flt,
            attributes=[
                cfg["ldap.attr_username"],
                cfg["ldap.attr_display_name"],
                cfg["ldap.attr_email"],
            ],
            size_limit=limit,
        )
        results = []
        for entry in conn.entries:
            uname = _attr(entry, cfg["ldap.attr_username"])
            if uname:
                results.append(
                    {
                        "source": "ldap",
                        "username": uname.lower(),
                        "display_name": _attr(entry, cfg["ldap.attr_display_name"]) or uname,
                        "email": _attr(entry, cfg["ldap.attr_email"]),
                    }
                )
        conn.unbind()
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
        conn = _service_connection(cfg)
        entry = _find_user_entry(conn, cfg, username)
        conn.unbind()
        if entry is None:
            return None
        return {
            "username": (_attr(entry, cfg["ldap.attr_username"]) or username).lower(),
            "display_name": _attr(entry, cfg["ldap.attr_display_name"]),
            "first_name": _attr(entry, cfg["ldap.attr_first_name"]),
            "last_name": _attr(entry, cfg["ldap.attr_last_name"]),
            "email": _attr(entry, cfg["ldap.attr_email"]),
            "groups": _groups(entry, cfg["ldap.attr_groups"]),
        }
    except Exception as exc:  # noqa: BLE001
        log.warning("LDAP-Abruf fehlgeschlagen: %s", exc)
        return None

"""Kerberos-SSO (HTTP Negotiate / SPNEGO) für Windows-Anmeldung."""
import base64
import logging
import os

from . import config

log = logging.getLogger(__name__)

try:
    import gssapi

    GSSAPI_AVAILABLE = True
except ImportError:  # pragma: no cover - Abhängigkeit optional
    gssapi = None
    GSSAPI_AVAILABLE = False


def keytab_present() -> bool:
    return os.path.isfile(config.KEYTAB_PATH)


def apply_keytab_env() -> None:
    if keytab_present():
        os.environ["KRB5_KTNAME"] = config.KEYTAB_PATH


def reset_keytab_env() -> None:
    """Nach dem Löschen der Keytab: Verweis aus der Prozessumgebung entfernen."""
    if os.environ.get("KRB5_KTNAME") == config.KEYTAB_PATH:
        del os.environ["KRB5_KTNAME"]


def split_principal(principal: str) -> tuple[str, str]:
    """"mmuster@EXAMPLE.COM" -> ("mmuster", "EXAMPLE.COM")."""
    name, _, realm = principal.partition("@")
    return name.lower(), realm


def expected_realm(cfg: dict) -> str:
    """Zulässiger Realm: Einstellung kerberos.realm, sonst der Realm des
    Service-Principals (z. B. HTTP/host@EXAMPLE.COM); leer = nicht ermittelbar."""
    realm = (cfg.get("kerberos.realm") or "").strip()
    if not realm:
        realm = (cfg.get("kerberos.service_principal") or "").partition("@")[2].strip()
    return realm


def accept_negotiate(authorization_header: str, service_principal: str) -> tuple[str | None, str | None]:
    """Verarbeitet einen 'Authorization: Negotiate <token>'-Header.

    Rückgabe: (vollständiger Principal "name@REALM", Antwort-Token base64) oder
    (None, None) bzw. (None, Token) bei Fehlschlag/unvollständigem Handshake.
    """
    if not GSSAPI_AVAILABLE:
        raise RuntimeError("gssapi-Bibliothek nicht verfügbar")
    if not keytab_present():
        raise RuntimeError("Keine Keytab hinterlegt")
    apply_keytab_env()

    try:
        in_token = base64.b64decode(authorization_header.split(" ", 1)[1])
    except Exception as exc:  # noqa: BLE001
        log.warning("Ungültiges Negotiate-Token: %s", exc)
        return None, None

    try:
        creds = None
        if service_principal:
            name = gssapi.Name(service_principal, name_type=gssapi.NameType.krb5_nt_principal_name)
            creds = gssapi.Credentials(name=name, usage="accept")
        ctx = gssapi.SecurityContext(creds=creds, usage="accept")
        out_token = ctx.step(in_token)
        if not ctx.complete:
            return None, base64.b64encode(out_token).decode() if out_token else None
        principal = str(ctx.initiator_name)  # z. B. "mmuster@EXAMPLE.COM"
        out_b64 = base64.b64encode(out_token).decode() if out_token else None
        return principal, out_b64
    except Exception as exc:  # noqa: BLE001
        log.warning("Kerberos-Handshake fehlgeschlagen: %s", exc)
        return None, None

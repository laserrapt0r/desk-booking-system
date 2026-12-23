"""Kerberos-SSO (HTTP Negotiate / SPNEGO) für Windows-Anmeldung."""
import base64
import logging
import os

from . import config
from .i18n import tr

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


def service_principal(cfg: dict) -> str:
    """Konfigurierter Service-Principal mit Realm. Der Container hat keine krb5.conf
    und damit keinen Standard-Realm: "HTTP/host" allein kann gssapi nicht auflösen."""
    spn = (cfg.get("kerberos.service_principal") or "").strip()
    if spn and "@" not in spn and expected_realm(cfg):
        spn = f"{spn}@{expected_realm(cfg)}"
    return spn


def _accept_credentials(spn: str, store: dict | None = None):
    name = gssapi.Name(spn, name_type=gssapi.NameType.krb5_nt_principal_name) if spn else None
    return gssapi.Credentials(name=name, usage="accept", store=store)


def check_keytab(path: str, spn: str) -> str | None:
    """Prüft eine Keytab vor der Übernahme: ValueError, wenn sie unlesbar ist;
    Hinweistext, wenn sie keinen Schlüssel für den Service-Principal enthält."""
    if not GSSAPI_AVAILABLE:
        return None
    store = {"keytab": f"FILE:{path}"}
    try:
        _accept_credentials("", store)
    except gssapi.exceptions.GSSError as exc:
        log.warning("Keytab abgelehnt: %s", exc)
        raise ValueError(tr("Die Datei ist keine gültige Keytab oder enthält keine Schlüssel.")) from exc
    try:
        if spn:
            _accept_credentials(spn, store)
    except gssapi.exceptions.GSSError:
        return tr("Die Keytab enthält keinen Schlüssel für den eingestellten Service-Principal '{spn}'.", spn=spn)
    return None


def accept_negotiate(authorization_header: str, spn: str) -> tuple[str | None, str | None]:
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
        ctx = gssapi.SecurityContext(creds=_accept_credentials(spn), usage="accept")
        out_token = ctx.step(in_token)
        if not ctx.complete:
            return None, base64.b64encode(out_token).decode() if out_token else None
        principal = str(ctx.initiator_name)  # z. B. "mmuster@EXAMPLE.COM"
        out_b64 = base64.b64encode(out_token).decode() if out_token else None
        return principal, out_b64
    except Exception as exc:  # noqa: BLE001
        log.warning("Kerberos-Handshake fehlgeschlagen: %s", exc)
        return None, None

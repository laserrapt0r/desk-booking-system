"""E-Mail-Versand über den in der Administration konfigurierten Mailserver.

Unterstützt STARTTLS/SSL und optional ein Client-Zertifikat zur Authentifizierung.
"""
import logging
import os
import re
import smtplib
import ssl
import tempfile
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from sqlalchemy.orm import Session

from . import config, settings_service
from .fields import to_single_line
from .i18n import tr

log = logging.getLogger(__name__)


class MailConfigError(RuntimeError):
    """Mailversand ist nicht (vollständig) konfiguriert – Text ist für die Oberfläche."""


class AddressNotSupported(RuntimeError):
    """Empfängeradresse mit Umlauten o. Ä., die der Mailserver nicht annimmt (kein SMTPUTF8)."""


def describe_error(exc: Exception) -> str:
    """Grobe, ungefährliche Fehlerkategorie für die Oberfläche (ohne Netzwerkdetails)."""
    if isinstance(exc, AddressNotSupported):
        return str(exc)
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return tr("Anmeldung am Mailserver fehlgeschlagen.")
    if isinstance(exc, smtplib.SMTPException):
        return tr("Der Mailserver hat den Versand abgelehnt.")
    if isinstance(exc, ssl.SSLError):
        return tr("TLS-Verbindung zum Mailserver fehlgeschlagen.")
    if isinstance(exc, OSError):
        return tr("Mailserver nicht erreichbar.")
    return tr("Versand fehlgeschlagen.")


def log_text(exc: Exception) -> str:
    """Fehlertext ohne E-Mail-Adressen: Protokolle überdauern Buchung und Konto."""
    text = f"{type(exc).__name__}: {exc}"
    if isinstance(exc, smtplib.SMTPRecipientsRefused):  # manche Server nennen nur den Teil vor dem @
        for address in exc.recipients:
            text = text.replace(address, "(Adresse)").replace(address.partition("@")[0], "(Adresse)")
    return re.sub(r"[^\s<>()'\",;:]+@[^\s<>()'\",;:]+", "(Adresse)", text)


def is_rejected(exc: Exception) -> bool:
    """Endgültig abgelehnt (Empfänger oder Inhalt, SMTP 5xx): Wiederholen ist zwecklos."""
    if isinstance(exc, AddressNotSupported):
        return True
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return all(code >= 500 for code, _ in exc.recipients.values())
    return isinstance(exc, smtplib.SMTPDataError) and exc.smtp_code >= 500


def is_relay_refused(exc: Exception) -> bool:
    """Der Server leitet nicht an diese Adresse weiter: ein Fehler seiner Einstellungen, nicht der Adresse."""
    return isinstance(exc, smtplib.SMTPRecipientsRefused) and any(
        b"relay" in (text if isinstance(text, bytes) else str(text).encode()).lower()
        for _, text in exc.recipients.values())


def is_outage(exc: Exception) -> bool:
    """Störung, die jede Mail trifft: Server nicht erreichbar, TLS, Anmeldung, Absender,
    Konfiguration. (SMTPException ist selbst ein OSError.)"""
    return isinstance(exc, (OSError, MailConfigError)) and not isinstance(
        exc, (smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError))


def check_client_cert(cert: bytes, key: bytes) -> None:
    """ValueError, wenn Zertifikat und Schlüssel unlesbar sind oder nicht zusammenpassen –
    sonst ersetzte ein Fehlgriff ein funktionierendes Paar und fiele erst beim Versand auf."""
    with tempfile.TemporaryDirectory() as folder:
        paths = [os.path.join(folder, name) for name in ("cert", "key")]
        for path, data in zip(paths, (cert, key)):
            with open(path, "wb") as fh:
                fh.write(data)
        try:
            ssl.create_default_context().load_cert_chain(*paths, password="")
        except (ssl.SSLError, OSError, ValueError) as exc:
            raise ValueError(tr("Zertifikat und Schlüssel sind nicht lesbar oder passen nicht zusammen. Erwartet werden zwei PEM-Dateien, der Schlüssel ohne Passwort.")) from exc


def _ssl_context(cfg: dict) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if cfg["mail.use_client_cert"]:
        if not (os.path.isfile(config.MAIL_CERT_PATH) and os.path.isfile(config.MAIL_KEY_PATH)):
            raise MailConfigError(tr("Client-Zertifikat aktiviert, aber nicht hochgeladen"))
        # password: sonst fragte OpenSSL bei verschlüsseltem Schlüssel am Terminal nach
        ctx.load_cert_chain(certfile=config.MAIL_CERT_PATH, keyfile=config.MAIL_KEY_PATH, password="")
    return ctx


def send_mail(db: Session, to: str, subject: str, body: str, *, patience: int = 50) -> None:
    """`patience`: so viele Sekunden darf der verbundene Server für eine Antwort brauchen.
    Manche prüfen die Mail erst auf Viren; bräche der Versand vorher ab, käme sie an und
    ginge trotzdem beim nächsten Versuch noch einmal hinaus."""
    cfg = settings_service.get_all(db)
    if not cfg["mail.enabled"] or not cfg["mail.host"]:
        raise MailConfigError(tr("Mailversand ist nicht konfiguriert/aktiviert"))

    msg = EmailMessage()
    msg["From"] = cfg["mail.from"] or cfg["mail.username"]
    msg["To"] = to
    msg["Subject"] = to_single_line(subject)  # Namen aus Altbeständen
    # Ohne Date und Message-ID stufen viele Mailserver die Mail als Spam ein
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=parseaddr(str(msg["From"]))[1].partition("@")[2] or "localhost")
    msg["Auto-Submitted"] = "auto-generated"  # keine Abwesenheitsantworten
    msg.set_content(body)

    host, port = cfg["mail.host"], int(cfg["mail.port"])
    ctx = _ssl_context(cfg)

    if cfg["mail.security"] == "ssl":
        server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=15)
    else:
        server = smtplib.SMTP(host, port, timeout=15)
    try:
        if cfg["mail.security"] == "starttls":
            server.starttls(context=ctx)
        if cfg["mail.username"]:
            server.login(cfg["mail.username"], cfg["mail.password"])
        server.ehlo_or_helo_if_needed()
        if not to.isascii() and not server.has_extn("smtputf8"):
            # smtplib meldete das wie eine Serverstörung – betroffen ist aber nur diese Mail
            raise AddressNotSupported(tr("Der Mailserver unterstützt keine Umlaute oder Sonderzeichen in E-Mail-Adressen."))
        if getattr(server, "sock", None):
            server.sock.settimeout(patience)
        server.send_message(msg)
    finally:
        # quit() kann selbst scheitern (Verbindung bereits weg) – das darf den
        # eigentlichen Fehler nicht überdecken
        try:
            server.quit()
        except (smtplib.SMTPException, OSError):
            server.close()


def send_test_mail(db: Session, to: str) -> None:
    app_name = settings_service.app_name(settings_service.get_all(db))
    send_mail(
        db,
        to,
        tr("Testmail – {app}", app=app_name),
        tr("Diese Testnachricht bestätigt, dass der Mailversand korrekt konfiguriert ist."),
    )

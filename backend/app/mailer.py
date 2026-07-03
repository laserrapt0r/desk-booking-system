"""E-Mail-Versand über den in der Administration konfigurierten Mailserver.

Unterstützt STARTTLS/SSL und optional ein Client-Zertifikat zur Authentifizierung.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from sqlalchemy.orm import Session

from . import config, settings_service

log = logging.getLogger(__name__)


def _ssl_context(cfg: dict) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if cfg["mail.use_client_cert"]:
        if not (os.path.isfile(config.MAIL_CERT_PATH) and os.path.isfile(config.MAIL_KEY_PATH)):
            raise RuntimeError("Client-Zertifikat aktiviert, aber nicht hochgeladen")
        ctx.load_cert_chain(certfile=config.MAIL_CERT_PATH, keyfile=config.MAIL_KEY_PATH)
    return ctx


def send_mail(db: Session, to: str, subject: str, body: str) -> None:
    cfg = settings_service.get_all(db)
    if not cfg["mail.enabled"] or not cfg["mail.host"]:
        raise RuntimeError("Mailversand ist nicht konfiguriert/aktiviert")

    msg = EmailMessage()
    msg["From"] = cfg["mail.from"] or cfg["mail.username"]
    msg["To"] = to
    msg["Subject"] = subject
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
        server.send_message(msg)
    finally:
        server.quit()


def send_test_mail(db: Session, to: str) -> None:
    app_name = settings_service.get(db, "app.name")
    send_mail(
        db,
        to,
        f"Testmail – {app_name}",
        "Diese Testnachricht bestätigt, dass der Mailversand korrekt konfiguriert ist.",
    )

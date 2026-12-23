"""Login (lokal + LDAP), Logout, Kerberos-SSO, /api/me und Passwort vergessen."""
import html
import ipaddress
import logging
import re
import secrets
from datetime import datetime, timedelta
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import branding, config, i18n, kerberos_auth, ldap_auth, mailer, security, settings_service
from ..db import SessionLocal, get_db
from ..deps import get_current_session
from ..i18n import tr
from ..models import PasswordReset, SessionRecord, User
from ..services import users as user_service

log = logging.getLogger(__name__)
router = APIRouter()


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError(tr("Unzulässiges Zeichen"))
    return value


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=1024)

    _check_username = field_validator("username")(_no_nul)


def _client_ip(request: Request) -> str:
    """Schlüssel für die Drosselung: IPv4-Adresse oder IPv6-Netz /64 – ein einzelner
    IPv6-Anschluss verfügt über das ganze /64 und könnte sonst beliebig oft wechseln."""
    raw = _raw_client_ip(request)
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return raw
    if address.version == 6:
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network((int(address), 64), strict=False))
    return raw


def _raw_client_ip(request: Request) -> str:
    """Client-Adresse für den Brute-Force-Schutz. Der erste X-Forwarded-For-Eintrag
    stammt vom Client selbst und ist fälschbar; verlässlich ist nur, was der
    vorgeschaltete Proxy (nginx) einträgt: X-Real-IP bzw. der LETZTE XFF-Eintrag."""
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        last = fwd.split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else "unknown"


def set_session_cookie(response: Response, db: Session, token: str) -> None:
    secure = bool(settings_service.get(db, "security.cookie_secure"))
    response.set_cookie(
        config.SESSION_COOKIE,
        token,
        max_age=config.SESSION_LIFETIME_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def set_language_cookie(response: Response, db: Session, code: str) -> None:
    """Für den Browser lesbar (i18n.js); gilt bis zum Ende der Browser-Sitzung, damit eine
    geänderte Voreinstellung ankommt."""
    response.set_cookie(i18n.COOKIE, code, samesite="lax", path="/",
                        secure=bool(settings_service.get(db, "security.cookie_secure")))


@router.get("/auth/language")
def language(request: Request, response: Response, db: Session = Depends(get_db)):
    """Öffentlich: Sprache des angemeldeten Kontos, sonst der Installation, sonst des Browsers."""
    rec = security.get_session(db, request.cookies.get(config.SESSION_COOKIE))
    own = rec.user.preferred_language if rec else ""
    code = own if own in i18n.LANGUAGES else i18n.default_language(db) or i18n.browser_language(request)
    set_language_cookie(response, db, code)
    return {"language": code}


class LanguagePayload(BaseModel):
    language: i18n.LanguageChoice


@router.put("/api/me/language")
def change_language(payload: LanguagePayload, request: Request, response: Response,
                    rec: SessionRecord = Depends(get_current_session), db: Session = Depends(get_db)):
    """Eigene Sprache, auch für E-Mails; leer = Voreinstellung."""
    if rec.user.forced_language:
        raise HTTPException(status_code=403, detail=tr("Die Sprache ist durch Ihre Rolle vorgegeben."))
    rec.user.language = payload.language
    set_language_cookie(response, db, payload.language or i18n.default_language(db) or i18n.browser_language(request))
    return {"ok": True}


def _user_payload(db: Session, user: User, csrf: str) -> dict:
    cfg = settings_service.get_all(db)
    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "language": user.language,
            "forced_language": user.forced_language,
            "auth_source": user.auth_source,
            "permissions": sorted(user.permissions),
            "is_admin": user.has_any_admin_perm(),
            "must_change_password": user.must_change_password,
        },
        "csrf": csrf,
        **branding.public_info(cfg),
        "app_version": config.APP_VERSION,
        "settings": {
            "horizon_days": cfg["booking.horizon_days"],
            "allow_hourly": cfg["booking.allow_hourly"],
            "allow_daily": cfg["booking.allow_daily"],
            "day_start": cfg["booking.day_start"],
            "day_end": cfg["booking.day_end"],
            "show_booker": cfg["booking.show_booker"],
            "history_enabled": cfg["booking.history_enabled"],
            "calendar_feed": cfg["calendar.feed_enabled"],
            "timezone": config.TIMEZONE,
            "presence_visibility": cfg["presence.visibility"],
            # Mouseover-Defaults je Objekttyp für den Buchungsplan
            "object_hover": cfg["editor.object_hover"],
        },
    }


@router.get("/auth/methods")
def auth_methods(db: Session = Depends(get_db)):
    """Öffentlich: welche Anmeldeverfahren stehen zur Verfügung (für die Login-Seite)."""
    return {
        **branding.public_info(settings_service.get_all(db)),
        "ldap": bool(settings_service.get(db, "ldap.enabled")),
        "kerberos": bool(settings_service.get(db, "kerberos.enabled"))
        and kerberos_auth.GSSAPI_AVAILABLE
        and kerberos_auth.keytab_present(),
    }


_TOO_MANY_FAILURES = "Zu viele Fehlversuche. Bitte warten Sie 15 Minuten und versuchen Sie es erneut."  # tr


@router.post("/auth/login")
def login(payload: LoginPayload, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    username = payload.username.strip()
    if security.is_login_blocked(db, username, ip):
        raise HTTPException(status_code=429, detail=tr(_TOO_MANY_FAILURES))

    user: User | None = None
    account: str | None = None  # Anmeldename des im Verzeichnis gefundenen Kontos
    local = db.scalar(select(User).where(User.username == username.lower()))
    is_local = local is not None and local.auth_source == "local"
    checked_hash = local.password_hash if is_local else None
    if is_local and local.is_active and local.password_hash:
        if security.verify_password(local.password_hash, payload.password):
            user = local
    else:
        # Gleiche Laufzeit wie bei einem lokalen Konto (keine Konten-Ermittlung)
        security.burn_verify(payload.password)
    if user is None:
        try:
            info = ldap_auth.fetch_user(db, username)
            if info is not None:
                account = info["username"]
                if security.is_login_blocked(db, username, ip, account):
                    raise HTTPException(status_code=429, detail=tr(_TOO_MANY_FAILURES))
                if ldap_auth.verify_password(db, info["dn"], payload.password):
                    user = user_service.login_directory_user(db, info)
        except ldap_auth.DirectoryUnavailable as exc:
            # Kein Fehlversuch: Das Passwort wurde nicht geprüft. Ausnahme sind lokale
            # Konten – dort war es falsch, und ein AD-Ausfall darf das Raten nicht freigeben
            if is_local:
                security.record_login_failure(db, username, ip)
            raise HTTPException(status_code=503, detail=tr(user_service.DIRECTORY_DOWN)) from exc
        except ldap_auth.AccountConflict as exc:
            log.error("LDAP-Anmeldung von %r abgelehnt: %s", username, exc)

    if user is not None:
        # Während der Prüfung kann das Passwort geändert oder das Konto deaktiviert
        # worden sein: Zeile sperren und den aktuellen Stand vergleichen
        user = security.locked_user(db, User.id == user.id)
        if user is not None and user.password_hash != checked_hash and not account:
            user = None
    if user is None or not user.is_active:
        security.record_login_failure(db, username, ip, account)
        raise HTTPException(status_code=401, detail=tr("Anmeldung fehlgeschlagen. Bitte prüfen Sie Benutzername und Passwort."))

    if account:
        security.clear_login_failures(db, account, ip)
    security.clear_login_failures(db, username, ip)
    security.cleanup_expired_sessions(db)
    token, csrf = security.create_session(db, user)
    set_session_cookie(response, db, token)
    if user.preferred_language in i18n.LANGUAGES:
        set_language_cookie(response, db, user.preferred_language)
    return _user_payload(db, user, csrf)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    security.destroy_session(db, request.cookies.get(config.SESSION_COOKIE))
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    response.delete_cookie(i18n.COOKIE, path="/")  # die nächste Person hat vielleicht eine andere
    return {"ok": True}


def _sso_page(request: Request, status: int, message: str, negotiate: str | None = None) -> HTMLResponse:
    """Antwort für Menschen: /auth/sso wird direkt im Browser geöffnet. Ohne Ticket
    zeigt er den Inhalt der 401-Antwort an – mit Weg zurück zur Passwort-Anmeldung."""
    title = tr("Windows-Anmeldung nicht möglich")
    target = quote(_local_target(request.query_params.get("next", "")), safe="")
    return HTMLResponse(
        f"""<!DOCTYPE html>
<html lang="{i18n.current_language()}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title></head>
<body>
<main>
<h1>{title}</h1>
<p>{html.escape(message)}</p>
<p><a href="/login.html?next={target}">{tr("Mit Benutzername und Passwort anmelden")}</a></p>
</main>
</body>
</html>
""",
        status_code=status,
        headers={"WWW-Authenticate": negotiate} if negotiate else None,
    )


def _local_target(target: str) -> str:
    """Seite dieser Anwendung, sonst die Startseite. "//host" und "/\\host" deutet der Browser als fremden Server."""
    return target if re.fullmatch(r"/(?![/\\])[^\\\s\x00-\x1f]*", target) else "/"


@router.get("/auth/sso")
def sso(request: Request, db: Session = Depends(get_db)):
    """Kerberos-SSO per HTTP Negotiate (SPNEGO)."""
    if request.cookies.get(i18n.COOKIE) not in i18n.LANGUAGES:  # direkt aufgerufen, ohne Anmeldeseite
        i18n.set_language(i18n.default_language(db) or i18n.browser_language(request))
    try:
        return _sso_login(request, db)
    except HTTPException as exc:
        return _sso_page(request, exc.status_code, exc.detail)


def _sso_login(request: Request, db: Session) -> Response:
    cfg = settings_service.get_all(db)
    if not cfg["kerberos.enabled"]:
        raise HTTPException(status_code=404, detail=tr("SSO ist nicht aktiviert."))
    if not kerberos_auth.GSSAPI_AVAILABLE or not kerberos_auth.keytab_present():
        raise HTTPException(status_code=503, detail=tr("SSO ist nicht vollständig konfiguriert (Keytab fehlt)."))
    allowed_realm = kerberos_auth.expected_realm(cfg)
    if not allowed_realm:
        # Ohne erwarteten Realm könnte ein Principal aus einem vertrauten Fremd-Realm
        # (Cross-Realm-Trust) gleichnamige Konten übernehmen: lieber ablehnen
        log.error(
            "SSO abgelehnt: kein erwarteter Kerberos-Realm ermittelbar. Bitte 'kerberos.realm' "
            "setzen oder den Service-Principal mit @REALM angeben."
        )
        raise HTTPException(status_code=403, detail=tr("SSO ist nicht vollständig konfiguriert (Kerberos-Realm fehlt)."))

    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Negotiate "):
        return _sso_page(request, 401, tr("Ihr Browser hat keine Windows-Anmeldung (Kerberos-Ticket) übermittelt."),
                         "Negotiate")
    principal, out_token = kerberos_auth.accept_negotiate(
        auth_header, kerberos_auth.service_principal(cfg)
    )
    if principal is None:
        return _sso_page(request, 401, tr("Die Windows-Anmeldung (Kerberos) ist fehlgeschlagen."),
                         f"Negotiate {out_token}" if out_token else "Negotiate")

    username, realm = kerberos_auth.split_principal(principal)
    if realm.upper() != allowed_realm.upper():
        log.error("SSO abgelehnt: Principal %r gehört nicht zum Realm %r.", principal, allowed_realm)
        raise HTTPException(status_code=403, detail=tr("SSO-Anmeldung aus diesem Realm ist nicht zulässig."))

    # Konto ermitteln (AD-Abgleich, keine Übernahme lokaler Konten)
    user = user_service.sso_user(db, username, cfg)
    user = security.locked_user(db, User.id == user.id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail=tr("Das Konto ist deaktiviert."))

    token, _ = security.create_session(db, user)
    redirect = RedirectResponse(_local_target(request.query_params.get("next", "")), status_code=303)
    if out_token:
        redirect.headers["WWW-Authenticate"] = f"Negotiate {out_token}"
    set_session_cookie(redirect, db, token)
    if user.preferred_language in i18n.LANGUAGES:
        set_language_cookie(redirect, db, user.preferred_language)
    return redirect


@router.get("/api/me")
def me(rec: SessionRecord = Depends(get_current_session), db: Session = Depends(get_db)):
    left = (rec.expires_at - datetime.now()).total_seconds()
    return {**_user_payload(db, rec.user, rec.csrf_token), "session_seconds": max(0, int(left))}


class PasswordChangePayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=10, max_length=1024)


def _set_new_password(db: Session, user: User, new_password: str, keep_token: str | None = None) -> None:
    """Neues Passwort setzen (eigener Wechsel und Reset-Link). Auch beim erzwungenen
    Wechsel darf das bisherige, womöglich bekannte Passwort nicht bleiben. Beendet
    alle Sitzungen außer keep_token und entwertet offene Reset-Links."""
    if user.password_hash and security.verify_password(user.password_hash, new_password):
        raise HTTPException(status_code=422, detail=tr("Das neue Passwort muss sich vom bisherigen unterscheiden."))
    user.password_hash = security.hash_password(new_password)
    user.must_change_password = False
    security.revoke_credentials(db, user, keep_token=keep_token)


@router.post("/api/me/password")
def change_own_password(
    payload: PasswordChangePayload,
    request: Request,
    rec: SessionRecord = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Lokale Benutzer können ihr eigenes Passwort ändern (AD-Passwörter verwaltet das AD)."""
    user = rec.user
    if user.auth_source != "local" or not user.password_hash:
        raise HTTPException(status_code=400, detail=tr("Das Passwort von AD-Konten wird im Active Directory verwaltet."))
    # Gleichzeitige Wechsel nacheinander: Der zweite prüft gegen das neue Passwort
    security.locked_user(db, User.id == user.id)
    if security.password_change_blocked(db, user.id):
        raise HTTPException(status_code=429, detail=tr(_TOO_MANY_FAILURES))
    if not security.verify_password(user.password_hash, payload.current_password):
        security.record_password_change_failure(db, user.id)
        raise HTTPException(status_code=403, detail=tr("Das aktuelle Passwort ist nicht korrekt."))
    _set_new_password(db, user, payload.new_password, keep_token=request.cookies.get(config.SESSION_COOKIE))
    return {"ok": True}


# --- Passwort vergessen (nur lokale Konten) ----------------------------------


class ResetRequestPayload(BaseModel):
    username_or_email: str = Field(min_length=1, max_length=200)

    _check_value = field_validator("username_or_email")(_no_nul)


def public_base_url(db: Session) -> str:
    """Konfigurierte öffentliche Basis-URL ohne abschließenden Schrägstrich."""
    base = (settings_service.get(db, "app.base_url") or config.PUBLIC_BASE_URL or "").strip()
    return base.rstrip("/")


@router.post("/auth/password-reset/request")
def password_reset_request(payload: ResetRequestPayload, request: Request,
                           background: BackgroundTasks, db: Session = Depends(get_db)):
    """Fordert einen Reset-Link an. Antwortet immer gleich und gleich schnell
    (keine User-Enumeration): Kontosuche, Token und Mailversand laufen erst NACH
    der Antwort im Hintergrund. Gedrosselt je Eingabe und IP – über eigene
    Zähler, damit Reset-Anfragen nie den Login des Kontos sperren."""
    generic = {"ok": True, "message": tr("Falls ein passendes lokales Konto mit E-Mail-Adresse existiert, wurde eine E-Mail versendet.")}
    value = payload.username_or_email.strip().lower()
    if security.reset_request_allowed(db, value, _client_ip(request)):
        background.add_task(_send_reset_mail, value)
    else:
        log.warning("Passwort-Reset-Anfrage gedrosselt.")
    return generic


MAX_RESET_MAILS = 10  # je Anfrage, falls sich viele Konten eine Adresse teilen


def _send_reset_mail(value: str) -> None:
    """Hintergrundaufgabe: Konten suchen und je Konto einen Link versenden. Eine Adresse
    kann zu mehreren Konten gehören; ein Benutzername geht vor und meint genau eines."""
    with SessionLocal() as db:
        accounts = db.execute(
            select(User.id, User.username).where(
                User.auth_source == "local", User.is_active.is_(True), User.email != "",
                (User.username == value) | (func.lower(User.email) == value),
            ).order_by(User.id)
        ).all()
    exact = [user_id for user_id, username in accounts if username == value]
    for user_id in exact or [user_id for user_id, _ in accounts[:MAX_RESET_MAILS]]:
        _send_reset_link(user_id)


def _send_reset_link(user_id: int) -> None:
    with SessionLocal() as db:
        try:
            user = db.get(User, user_id)
            if user is None:
                return
            # Link NIE aus Request-Headern (Origin/Host) bauen - sonst könnte ein
            # Angreifer Links auf seinen eigenen Server verschicken lassen
            base = public_base_url(db)
            if not base:
                log.error("Passwort-Reset für %r nicht versendet: Basis-URL fehlt "
                          "(Einstellung app.base_url bzw. Umgebungsvariable PUBLIC_BASE_URL).",
                          user.username)
                return
            token = secrets.token_urlsafe(32)
            db.add(PasswordReset(
                user_id=user.id,
                token_hash=security.token_hash(token),
                expires_at=datetime.now() + timedelta(hours=2),
            ))
            db.commit()
            link = f"{base}/passwort-reset.html#token={token}"
            with i18n.use_language(i18n.mail_language(db, user.preferred_language)):
                app_name = settings_service.app_name(settings_service.get_all(db))
                subject = tr("Passwort zurücksetzen – {app}", app=app_name)
                body = "\n".join([
                    tr("Guten Tag {name},", name=user.display_name),
                    "",
                    tr("für Ihr Konto wurde das Zurücksetzen des Passworts angefordert."),
                    tr("Benutzername: {username}", username=user.username),
                    tr("Öffnen Sie dazu folgenden Link (gültig für 2 Stunden):"),
                    "",
                    link,
                    "",
                    tr("Falls Sie das nicht angefordert haben, ignorieren Sie diese E-Mail."),
                    "",
                    app_name,
                ])
            mailer.send_mail(db, user.email, subject, body)
        except Exception as exc:  # noqa: BLE001 - Hintergrundaufgabe darf nicht abbrechen
            log.warning("Passwort-Reset-Mail fehlgeschlagen: %s", mailer.log_text(exc))
            db.rollback()


class ResetConfirmPayload(BaseModel):
    token: str = Field(min_length=10, max_length=255)
    new_password: str = Field(min_length=10, max_length=1024)


@router.post("/auth/password-reset/confirm")
def password_reset_confirm(payload: ResetConfirmPayload, db: Session = Depends(get_db)):
    # Atomar einlösen: Von gleichzeitigen Anfragen mit demselben Link gewinnt genau eine.
    # Scheitert sie danach (4xx), macht der Rollback das Einlösen rückgängig.
    user_id = db.scalar(
        update(PasswordReset)
        .where(PasswordReset.token_hash == security.token_hash(payload.token),
               PasswordReset.used.is_(False), PasswordReset.expires_at >= datetime.now())
        .values(used=True).returning(PasswordReset.user_id)
    )
    if user_id is None:
        raise HTTPException(status_code=400, detail=tr("Der Link ist ungültig oder abgelaufen. Bitte fordern Sie einen neuen an."))
    user = security.locked_user(db, User.id == user_id)
    if user is None or user.auth_source != "local" or not user.is_active:
        raise HTTPException(status_code=400, detail=tr("Der Link ist ungültig."))
    _set_new_password(db, user, payload.new_password)
    security.clear_login_failures(db, user.username)
    return {"ok": True}

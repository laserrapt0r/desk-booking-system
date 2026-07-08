"""Login (lokal + LDAP), Logout, Kerberos-SSO und /api/me."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, kerberos_auth, ldap_auth, security, settings_service
from ..db import get_db
from ..deps import get_current_session
from ..models import SessionRecord, User

log = logging.getLogger(__name__)
router = APIRouter()


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=1024)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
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
            "auth_source": user.auth_source,
            "permissions": sorted(user.permissions),
            "is_admin": user.has_any_admin_perm(),
            "must_change_password": user.must_change_password,
        },
        "csrf": csrf,
        "app_name": cfg["app.name"],
        "app_version": config.APP_VERSION,
        "settings": {
            "horizon_days": cfg["booking.horizon_days"],
            "allow_hourly": cfg["booking.allow_hourly"],
            "allow_daily": cfg["booking.allow_daily"],
            "day_start": cfg["booking.day_start"],
            "day_end": cfg["booking.day_end"],
            "show_booker": cfg["booking.show_booker"],
            "history_enabled": cfg["booking.history_enabled"],
            # Mouseover-Defaults je Objekttyp für den Buchungsplan
            "object_hover": cfg["editor.object_hover"],
        },
    }


@router.get("/auth/methods")
def auth_methods(db: Session = Depends(get_db)):
    """Öffentlich: welche Anmeldeverfahren stehen zur Verfügung (für die Login-Seite)."""
    return {
        "app_name": settings_service.get(db, "app.name"),
        "ldap": bool(settings_service.get(db, "ldap.enabled")),
        "kerberos": bool(settings_service.get(db, "kerberos.enabled"))
        and kerberos_auth.GSSAPI_AVAILABLE
        and kerberos_auth.keytab_present(),
    }


@router.post("/auth/login")
def login(payload: LoginPayload, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    username = payload.username.strip()
    if security.is_login_blocked(db, username, ip):
        raise HTTPException(
            status_code=429,
            detail="Zu viele Fehlversuche. Bitte warten Sie 15 Minuten und versuchen Sie es erneut.",
        )

    user: User | None = None
    local = db.scalar(select(User).where(User.username == username.lower()))
    if local and local.auth_source == "local" and local.is_active and local.password_hash:
        if security.verify_password(local.password_hash, payload.password):
            user = local
    if user is None:
        user = ldap_auth.authenticate(db, username, payload.password)

    if user is None or not user.is_active:
        security.record_login_failure(db, username, ip)
        raise HTTPException(status_code=401, detail="Anmeldung fehlgeschlagen. Bitte prüfen Sie Benutzername und Passwort.")

    security.clear_login_failures(db, username)
    security.cleanup_expired_sessions(db)
    token, csrf = security.create_session(db, user)
    set_session_cookie(response, db, token)
    return _user_payload(db, user, csrf)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    security.destroy_session(db, request.cookies.get(config.SESSION_COOKIE))
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/sso")
def sso(request: Request, db: Session = Depends(get_db)):
    """Kerberos-SSO per HTTP Negotiate (SPNEGO)."""
    cfg = settings_service.get_all(db)
    if not cfg["kerberos.enabled"]:
        raise HTTPException(status_code=404, detail="SSO ist nicht aktiviert")
    if not kerberos_auth.GSSAPI_AVAILABLE or not kerberos_auth.keytab_present():
        raise HTTPException(status_code=503, detail="SSO ist nicht vollständig konfiguriert (Keytab fehlt)")

    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Negotiate "):
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": "Negotiate"},
            content="Kerberos-Authentifizierung erforderlich",
        )

    username, out_token = kerberos_auth.accept_negotiate(
        auth_header, cfg["kerberos.service_principal"]
    )
    if username is None:
        headers = {"WWW-Authenticate": f"Negotiate {out_token}" if out_token else "Negotiate"}
        return Response(status_code=401, headers=headers, content="SSO fehlgeschlagen")

    # Benutzer anlegen/aktualisieren – Details und Gruppen aus dem AD, wenn LDAP aktiv ist
    info = ldap_auth.fetch_user(db, username)
    if info:
        user = ldap_auth.upsert_ldap_user(
            db, info["username"], info["display_name"], info["email"], None,
            first_name=info.get("first_name", ""), last_name=info.get("last_name", ""),
            ldap_uuid=info.get("ldap_uuid", ""), upn=info.get("upn", ""),
        )
        ldap_auth.sync_ad_roles(db, user, info["groups"], cfg)
    else:
        existing = db.scalar(select(User).where(User.username == username))
        if existing:
            user = existing
        else:
            user = ldap_auth.upsert_ldap_user(db, username, username, "", None)
            default = settings_service.get(db, "ldap.default_role")
            from ..models import Role

            role = db.scalar(select(Role).where(Role.name == default))
            if role:
                user.roles = [role]
                import json as _json

                user.ad_role_names = _json.dumps([role.name])
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Konto ist deaktiviert")

    token, _ = security.create_session(db, user)
    db.commit()
    redirect = RedirectResponse("/", status_code=303)
    if out_token:
        redirect.headers["WWW-Authenticate"] = f"Negotiate {out_token}"
    secure = bool(settings_service.get(db, "security.cookie_secure"))
    redirect.set_cookie(
        config.SESSION_COOKIE,
        token,
        max_age=config.SESSION_LIFETIME_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    return redirect


@router.get("/api/me")
def me(rec: SessionRecord = Depends(get_current_session), db: Session = Depends(get_db)):
    return _user_payload(db, rec.user, rec.csrf_token)


class PasswordChangePayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=10, max_length=1024)


@router.post("/api/me/password")
def change_own_password(
    payload: PasswordChangePayload,
    rec: SessionRecord = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """Lokale Benutzer können ihr eigenes Passwort ändern (AD-Passwörter verwaltet das AD)."""
    user = rec.user
    if user.auth_source != "local" or not user.password_hash:
        raise HTTPException(status_code=400, detail="Das Passwort von AD-Konten wird im Active Directory verwaltet.")
    if not security.verify_password(user.password_hash, payload.current_password):
        raise HTTPException(status_code=403, detail="Das aktuelle Passwort ist nicht korrekt.")
    user.password_hash = security.hash_password(payload.new_password)
    user.must_change_password = False
    return {"ok": True}


# --- Passwort vergessen (nur lokale Konten) ----------------------------------

import hashlib  # noqa: E402
import secrets as secrets_mod  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402

from ..models import PasswordReset  # noqa: E402


class ResetRequestPayload(BaseModel):
    username_or_email: str = Field(min_length=1, max_length=255)


@router.post("/auth/password-reset/request")
def password_reset_request(payload: ResetRequestPayload, request: Request, db: Session = Depends(get_db)):
    """Fordert einen Reset-Link an. Antwortet immer gleich (keine User-Enumeration)."""
    generic = {"ok": True, "message": "Falls ein passendes lokales Konto mit E-Mail-Adresse existiert, wurde eine E-Mail versendet."}
    ip = _client_ip(request)
    if security.is_login_blocked(db, payload.username_or_email, ip):
        return generic
    value = payload.username_or_email.strip().lower()
    user = db.scalar(
        select(User).where(
            User.auth_source == "local",
            User.is_active.is_(True),
            (User.username == value) | (User.email == value),
        )
    )
    if user is None or not user.email:
        security.record_login_failure(db, value, ip)  # Missbrauch drosseln
        return generic
    token = secrets_mod.token_urlsafe(32)
    db.add(PasswordReset(
        user_id=user.id,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=datetime.now() + timedelta(hours=2),
    ))
    base = str(request.headers.get("origin") or "").rstrip("/")
    link = f"{base}/passwort-reset.html?token={token}" if base else f"/passwort-reset.html?token={token}"
    app_name = settings_service.get(db, "app.name")
    try:
        from .. import mailer

        mailer.send_mail(
            db, user.email, f"Passwort zurücksetzen – {app_name}",
            f"Guten Tag {user.display_name},\n\n"
            f"für Ihr Konto wurde das Zurücksetzen des Passworts angefordert.\n"
            f"Öffnen Sie dazu folgenden Link (gültig für 2 Stunden):\n\n{link}\n\n"
            f"Falls Sie das nicht angefordert haben, ignorieren Sie diese E-Mail.\n\n"
            f"{app_name}",
        )
    except Exception as exc:  # noqa: BLE001 - Mailversand darf nichts verraten
        log.warning("Passwort-Reset-Mail fehlgeschlagen: %s", exc)
    return generic


class ResetConfirmPayload(BaseModel):
    token: str = Field(min_length=10, max_length=255)
    new_password: str = Field(min_length=10, max_length=1024)


@router.post("/auth/password-reset/confirm")
def password_reset_confirm(payload: ResetConfirmPayload, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    reset = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == token_hash))
    if reset is None or reset.used or reset.expires_at < datetime.now():
        raise HTTPException(status_code=400, detail="Der Link ist ungültig oder abgelaufen. Bitte fordern Sie einen neuen an.")
    user = reset.user
    if user is None or user.auth_source != "local" or not user.is_active:
        raise HTTPException(status_code=400, detail="Der Link ist ungültig.")
    user.password_hash = security.hash_password(payload.new_password)
    user.must_change_password = False
    reset.used = True
    security.clear_login_failures(db, user.username)
    return {"ok": True}

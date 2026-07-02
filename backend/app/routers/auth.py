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
            "email": user.email,
            "auth_source": user.auth_source,
            "permissions": sorted(user.permissions),
            "is_admin": user.has_any_admin_perm(),
        },
        "csrf": csrf,
        "app_name": config.APP_NAME,
        "settings": {
            "horizon_days": cfg["booking.horizon_days"],
            "allow_hourly": cfg["booking.allow_hourly"],
            "allow_daily": cfg["booking.allow_daily"],
            "day_start": cfg["booking.day_start"],
            "day_end": cfg["booking.day_end"],
            "show_booker": cfg["booking.show_booker"],
            "history_enabled": cfg["booking.history_enabled"],
        },
    }


@router.get("/auth/methods")
def auth_methods(db: Session = Depends(get_db)):
    """Öffentlich: welche Anmeldeverfahren stehen zur Verfügung (für die Login-Seite)."""
    return {
        "app_name": config.APP_NAME,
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
        roles = ldap_auth._map_roles(db, info["groups"], cfg)
        user = ldap_auth.upsert_ldap_user(db, info["username"], info["display_name"], info["email"], roles)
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
    return {"ok": True}

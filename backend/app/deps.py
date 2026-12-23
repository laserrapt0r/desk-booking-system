"""FastAPI-Dependencies: DB, aktueller Benutzer, Berechtigungsprüfung."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import config, security
from .db import get_db
from .i18n import tr
from .models import SessionRecord, User


def get_current_session(request: Request, db: Session = Depends(get_db)) -> SessionRecord:
    token = request.cookies.get(config.SESSION_COOKIE)
    rec = security.get_session(db, token)
    if rec is None:
        raise HTTPException(status_code=401, detail=tr("Nicht angemeldet"))
    return rec


# Bei erzwungenem Passwortwechsel bleiben nur diese Pfade nutzbar
PASSWORD_CHANGE_ALLOWED_PATHS = {"/api/me", "/api/me/password"}


def get_current_user(
    request: Request, rec: SessionRecord = Depends(get_current_session)
) -> User:
    user = rec.user
    if (
        user.must_change_password
        and request.url.path not in PASSWORD_CHANGE_ALLOWED_PATHS
    ):
        raise HTTPException(
            status_code=403,
            detail="PASSWORT_AENDERN",  # Frontend leitet zur Passwort-Änderung
        )
    return user


def require_perms(*perms: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        missing = [p for p in perms if not user.has_perm(p)]
        if missing:
            raise HTTPException(status_code=403, detail=tr("Keine Berechtigung für diese Aktion"))
        return user

    return checker


def require_any_admin_perm(user: User = Depends(get_current_user)) -> User:
    """Mindestens eine admin.*-Berechtigung (Fach- oder Volladmin)."""
    if not user.has_any_admin_perm():
        raise HTTPException(status_code=403, detail=tr("Keine Berechtigung"))
    return user


def require_full_admin(user: User = Depends(get_current_user)) -> User:
    """Volladministrator: alle admin.*-Berechtigungen (sicherheitskritische Funktionen)."""
    if not user.has_all_admin_perms():
        raise HTTPException(status_code=403,
                            detail=tr("Nur Volladministratoren (alle Administrationsrechte) dürfen dies."))
    return user

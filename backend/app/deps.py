"""FastAPI-Dependencies: DB, aktueller Benutzer, Berechtigungsprüfung."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import config, security
from .db import get_db
from .models import SessionRecord, User


def get_current_session(request: Request, db: Session = Depends(get_db)) -> SessionRecord:
    token = request.cookies.get(config.SESSION_COOKIE)
    rec = security.get_session(db, token)
    if rec is None:
        raise HTTPException(status_code=401, detail="Nicht angemeldet")
    return rec


def get_current_user(rec: SessionRecord = Depends(get_current_session)) -> User:
    return rec.user


def require_perms(*perms: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        missing = [p for p in perms if not user.has_perm(p)]
        if missing:
            raise HTTPException(status_code=403, detail="Keine Berechtigung für diese Aktion")
        return user

    return checker

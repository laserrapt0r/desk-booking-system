"""Passwort-Hashing, Sessions, CSRF und Brute-Force-Schutz."""
import hashlib
import secrets
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import config
from .models import LoginFailure, SessionRecord, User

_hasher = PasswordHasher()

# Berechtigungskatalog (serverseitig geprüft)
PERMISSIONS = {
    "booking.create": "Schreibtische buchen",
    "booking.others": "Für andere Personen buchen (AD-Nutzer und Externe)",
    "admin.rooms": "Räume, Schreibtische und Raumeditor verwalten",
    "admin.users": "Benutzer, Rollen und AD-Gruppen-Zuordnungen verwalten",
    "admin.settings": "Systemeinstellungen (Buchung, LDAP, E-Mail, Parameter) verwalten",
}


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User) -> tuple[str, str]:
    """Legt eine Session an; gibt (Session-Token, CSRF-Token) zurück."""
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    db.add(
        SessionRecord(
            token_hash=_token_hash(token),
            user_id=user.id,
            csrf_token=csrf,
            expires_at=datetime.now() + timedelta(hours=config.SESSION_LIFETIME_HOURS),
        )
    )
    db.flush()
    return token, csrf


def get_session(db: Session, token: str | None) -> SessionRecord | None:
    if not token:
        return None
    rec = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == _token_hash(token)))
    if rec is None or rec.expires_at < datetime.now():
        return None
    if not rec.user or not rec.user.is_active:
        return None
    return rec


def destroy_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(SessionRecord).where(SessionRecord.token_hash == _token_hash(token)))


def cleanup_expired_sessions(db: Session) -> None:
    db.execute(delete(SessionRecord).where(SessionRecord.expires_at < datetime.now()))


# --- Brute-Force-Schutz -----------------------------------------------------

def is_login_blocked(db: Session, username: str, ip: str) -> bool:
    window_start = datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES)

    def count_for(key: str) -> int:
        return db.scalar(
            select(func.count(LoginFailure.id)).where(
                LoginFailure.key == key, LoginFailure.at >= window_start
            )
        ) or 0

    # Sperre je Benutzername; je IP großzügiger (mehrere Nutzer hinter einem NAT)
    return (
        count_for(f"u:{username.lower()}") >= config.LOGIN_MAX_FAILURES
        or count_for(f"ip:{ip}") >= config.LOGIN_MAX_FAILURES * 3
    )


def record_login_failure(db: Session, username: str, ip: str) -> None:
    db.add(LoginFailure(key=f"u:{username.lower()}"))
    db.add(LoginFailure(key=f"ip:{ip}"))
    # Alte Einträge aufräumen
    db.execute(
        delete(LoginFailure).where(
            LoginFailure.at < datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES * 4)
        )
    )
    # Sofort persistieren: der anschließende 401-Fehler löst sonst ein Rollback aus
    db.commit()


def clear_login_failures(db: Session, username: str) -> None:
    db.execute(delete(LoginFailure).where(LoginFailure.key == f"u:{username.lower()}"))

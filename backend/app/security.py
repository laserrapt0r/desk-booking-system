"""Passwort-Hashing, Sessions, CSRF und Brute-Force-Schutz."""
import hashlib
import secrets
import threading
import unicodedata
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from . import config
from .i18n import tr
from .models import LoginFailure, PasswordReset, SessionRecord, User

_hasher = PasswordHasher()
# Argon2 braucht je Aufruf ~64 MiB und spürbar CPU: höchstens 4 gleichzeitig,
# damit eine Welle von Login-Versuchen den Container nicht in den OOM treibt
_hash_slots = threading.BoundedSemaphore(4)

# Berechtigungskatalog (serverseitig geprüft)
PERMISSIONS = {
    "booking.create": "Schreibtische buchen",  # tr
    "booking.others": "Für andere Personen buchen (AD-Nutzer und Externe)",  # tr
    "booking.series": "Serienbuchungen anlegen (zusätzlich zum Buchen)",  # tr
    "presence.view": "Anwesenheitsliste einsehen (nur nötig, wenn sie auf berechtigte Rollen beschränkt ist)",  # tr
    "feedback.features": "Featurewünsche einsehen, einreichen und darüber abstimmen",  # tr
    "admin.rooms": "Räume, Schreibtische und Raumeditor verwalten; alle Buchungen einsehen und stornieren",  # tr
    "admin.users": "Benutzer, Rollen und AD-Gruppen-Zuordnungen verwalten",  # tr
    "admin.settings": "Systemeinstellungen (Buchung, LDAP, E-Mail, Parameter) verwalten",  # tr
}
# Auch Systemrollen entziehbar: Zusatzfunktion, nichts anderes hängt daran
REVOCABLE_PERMS = {"booking.series", "feedback.features"}
# Zunächst bei keiner Rolle: Die Funktion ist aus, bis die Administration sie einer Rolle gibt
OPT_IN_PERMS = {"feedback.features"}


def permissions_catalog() -> dict[str, str]:
    """Bezeichnungen in der Sprache der Anfrage."""
    return {key: tr(label) for key, label in PERMISSIONS.items()}


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        with _hash_slots:
            return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


_dummy_hash: str | None = None


def burn_verify(password: str) -> None:
    """Gleich teure Prüfung gegen einen Wegwerf-Hash, wenn es kein lokales Konto
    gibt – sonst verrät die Antwortzeit, welche lokalen Konten existieren."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password(secrets.token_urlsafe(16))
    verify_password(_dummy_hash, password)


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


def token_hash(token: str) -> str:
    """Öffentlicher Zugriff auf den Token-Hash (Sessions und Reset-Tokens)."""
    return _token_hash(token)


def locked_user(db: Session, *conditions) -> User | None:
    """Konto aktuell lesen und bis zum Commit sperren. Anmeldung, Passwortwechsel und
    Rollenabgleich derselben Person laufen damit nacheinander. (key_share: Buchungen,
    die nur auf das Konto verweisen, warten nicht.)"""
    return db.scalar(select(User).where(*conditions)
                     .with_for_update(key_share=True).execution_options(populate_existing=True))


def revoke_reset_links(db: Session, user: User) -> None:
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used.is_(False))
               .values(used=True))


def revoke_credentials(db: Session, user: User, keep_token: str | None = None) -> None:
    """Nach einer Passwortänderung: alle Sessions des Benutzers außer der aktuellen
    (keep_token) beenden und offene Passwort-Reset-Links entwerten. Die Sperre lässt
    eine gleichzeitige Anmeldung erst fertig werden (deren Sitzung wird dann mit
    gelöscht) oder warten (sie sieht dann den neuen Stand)."""
    locked_user(db, User.id == user.id)
    stmt = delete(SessionRecord).where(SessionRecord.user_id == user.id)
    if keep_token:
        stmt = stmt.where(SessionRecord.token_hash != _token_hash(keep_token))
    db.execute(stmt)
    # Auch der Kalenderlink zeigt Buchungen ohne Anmeldung
    db.execute(update(User).where(User.id == user.id).values(calendar_token=None))
    revoke_reset_links(db, user)


def cleanup_expired_sessions(db: Session) -> None:
    db.execute(delete(SessionRecord).where(SessionRecord.expires_at < datetime.now()))


def cleanup_expired(db: Session) -> None:
    """Abgelaufene Sitzungen, Reset-Links und Fehlversuche (Namen, Adressen) nicht aufbewahren."""
    cleanup_expired_sessions(db)
    db.execute(delete(PasswordReset).where(PasswordReset.expires_at < datetime.now()))
    db.execute(delete(LoginFailure).where(
        LoginFailure.at < datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES * 4)))


# --- Brute-Force-Schutz -----------------------------------------------------

# Zählschlüssel:
#   ui:<name>|<ip>  Fehlversuche für einen Namen von EINER Adresse – normale Sperre
#   u:<name>        alle Fehlversuche für einen Namen – nur deutlich höhere Schwelle,
#                   damit niemand ein Konto (z. B. admin) gezielt aussperren kann,
#                   verteiltes Raten über viele Adressen aber begrenzt bleibt
#   ip:<ip>         alle Fehlversuche einer Adresse (großzügig wegen NAT)
LOGIN_MAX_FAILURES_PER_NAME = config.LOGIN_MAX_FAILURES * 10
LOGIN_MAX_FAILURES_PER_IP = config.LOGIN_MAX_FAILURES * 3


def _name_key(username: str) -> str:
    """Vereinheitlichte Schreibweise (NFKC, z. B. vollbreite Zeichen): Das AD
    behandelt solche Varianten als denselben Namen. Überlange Namen als Hash."""
    name = unicodedata.normalize("NFKC", username).strip().lower()
    return name if len(name) <= 180 else _token_hash(name)


def _failure_keys(username: str, ip: str, account: str | None = None) -> dict[str, int]:
    """account: Anmeldename des im Verzeichnis gefundenen Kontos. Damit teilen sich
    UPN und sAMAccountName die Sperre – aber nur je Adresse (ui:). Der Zähler über
    alle Adressen (u:) bleibt beim eingegebenen Namen, sonst ließe sich ein Konto
    von außen unter ALLEN seinen Namen zugleich aussperren."""
    name = _name_key(username)
    keys = {
        f"ui:{name}|{ip}": config.LOGIN_MAX_FAILURES,
        f"u:{name}": LOGIN_MAX_FAILURES_PER_NAME,
        f"ip:{ip}": LOGIN_MAX_FAILURES_PER_IP,
    }
    if account:
        keys[f"ui:{_name_key(account)}|{ip}"] = config.LOGIN_MAX_FAILURES
    return keys


def _count(db: Session, key: str) -> int:
    window_start = datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES)
    return db.scalar(
        select(func.count(LoginFailure.id)).where(LoginFailure.key == key, LoginFailure.at >= window_start)
    ) or 0


def is_login_blocked(db: Session, username: str, ip: str, account: str | None = None) -> bool:
    return any(_count(db, key) >= limit
               for key, limit in _failure_keys(username, ip, account).items())


def record_failure(db: Session, *keys: str) -> None:
    """Protokolliert Fehlversuche dauerhaft.

    Aufruf nur unmittelbar vor der Ablehnung: Ungespeicherte Änderungen der
    Request-Session werden verworfen (rollback gibt zugleich deren Verbindung
    frei), danach werden nur die Fehlversuche committet. So braucht ein Request nie
    zwei Pool-Verbindungen gleichzeitig (kein Pool-Deadlock bei vielen parallelen
    Fehlversuchen) und der anschließende Rollback der Fehlerantwort löscht die
    Zählung nicht."""
    db.rollback()
    for key in keys:
        db.add(LoginFailure(key=key))
    db.execute(
        delete(LoginFailure).where(
            LoginFailure.at < datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES * 4)
        )
    )
    db.commit()


def record_login_failure(db: Session, username: str, ip: str, account: str | None = None) -> None:
    record_failure(db, *_failure_keys(username, ip, account))


# --- Drosselung Passwortwechsel (falsches aktuelles Passwort) -----------------
PASSWORD_CHANGE_MAX_FAILURES = 10


def password_change_blocked(db: Session, user_id: int) -> bool:
    return _count(db, f"pw:{user_id}") >= PASSWORD_CHANGE_MAX_FAILURES


def record_password_change_failure(db: Session, user_id: int) -> None:
    record_failure(db, f"pw:{user_id}")


# --- Drosselung "Passwort vergessen" ------------------------------------------
# Eigene Schlüssel (reset-u:/reset-ip:), damit Reset-Anfragen NIE den Login des
# betroffenen Kontos sperren können.
RESET_MAX_PER_ACCOUNT = 5
RESET_MAX_PER_IP = 20


def reset_request_allowed(db: Session, account: str, ip: str) -> bool:
    """Zählt die Reset-Anfrage und prüft die Grenzen je Konto(-eingabe) und IP."""
    window_start = datetime.now() - timedelta(minutes=config.LOGIN_WINDOW_MINUTES)
    keys = {f"reset-u:{_name_key(account)}": RESET_MAX_PER_ACCOUNT, f"reset-ip:{ip}": RESET_MAX_PER_IP}
    allowed = True
    for key, limit in keys.items():
        count = db.scalar(
            select(func.count(LoginFailure.id)).where(LoginFailure.key == key, LoginFailure.at >= window_start)
        ) or 0
        if count >= limit:
            allowed = False
    if allowed:
        for key in keys:
            db.add(LoginFailure(key=key))
    return allowed


def clear_login_failures(db: Session, username: str, ip: str | None = None) -> None:
    """Nach erfolgreicher Anmeldung: Zähler dieses Namens von dieser Adresse
    zurücksetzen (ohne ip: alle Zähler des Namens, z. B. für Tests/Wartung).
    Der globale Namenszähler bleibt bei einer normalen Anmeldung bestehen: sonst
    würde jede Anmeldung des echten Kontos die Grenze für verteiltes Raten
    zurücksetzen."""
    name = _name_key(username)
    if ip is None:
        db.execute(delete(LoginFailure).where(
            (LoginFailure.key == f"u:{name}") | LoginFailure.key.startswith(f"ui:{name}|", autoescape=True)
        ))
    else:
        db.execute(delete(LoginFailure).where(LoginFailure.key == f"ui:{name}|{ip}"))

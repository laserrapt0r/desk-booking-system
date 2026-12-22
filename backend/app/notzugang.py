"""Notzugang für den Betrieb, wenn sich niemand mehr anmelden kann (docs/BETRIEB.md):

python -m app.notzugang passwort [BENUTZERNAME]   Passwort eines lokalen Kontos neu setzen
python -m app.notzugang http                      Secure-Flag der Sitzungs-Cookies ausschalten
"""
import getpass
import sys

from sqlalchemy import delete, select

from . import security, settings_service
from .db import SessionLocal
from .models import LoginFailure, User

MIN_LENGTH = 10  # wie in der Oberfläche


def reset_password(db, username: str, password: str) -> None:
    user = db.scalar(select(User).where(User.username == username.lower(), User.auth_source == "local"))
    if user is None:
        raise SystemExit(f"Kein lokales Konto '{username}' vorhanden.")
    if len(password) < MIN_LENGTH:
        raise SystemExit(f"Das Passwort braucht mindestens {MIN_LENGTH} Zeichen.")
    security.revoke_credentials(db, user)
    user.password_hash = security.hash_password(password)
    user.must_change_password = True
    user.is_active = True
    security.clear_login_failures(db, user.username)
    # Auch die Sperre je Adresse: Hinter einem Proxy teilen sich womöglich alle eine
    db.execute(delete(LoginFailure).where(LoginFailure.key.startswith("ip:")))


def allow_http(db) -> None:
    settings_service.set_value(db, "security.cookie_secure", False)


def main(args: list[str]) -> None:
    with SessionLocal() as db:
        if args[:1] == ["passwort"] and len(args) <= 2:
            name = args[1] if len(args) == 2 else "admin"
            password = getpass.getpass(f"Neues Passwort für '{name}': ")
            if getpass.getpass("Wiederholen: ") != password:
                raise SystemExit("Die Eingaben stimmen nicht überein.")
            reset_password(db, name, password)
            done = "Passwort gesetzt. Bei der nächsten Anmeldung ist ein eigenes zu wählen."
        elif args == ["http"]:
            allow_http(db)
            done = "Secure-Flag ausgeschaltet. Bitte neu anmelden."
        else:
            raise SystemExit(__doc__)
        db.commit()
    print(done)


if __name__ == "__main__":
    main(sys.argv[1:])

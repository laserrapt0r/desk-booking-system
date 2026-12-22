"""Wettläufe bei Anmeldung und Passwort: echte parallele Anfragen an das laufende
Backend. Läuft NUR im Backend-Container eines Wegwerf-Teststacks (tests/stack.sh test)."""
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

sys.path.insert(0, "/srv")

from sqlalchemy import delete, select  # noqa: E402

from app import security  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import PasswordReset, SessionRecord, User  # noqa: E402

BASE, NAME, ROUNDS = "http://127.0.0.1:8000", "wettlauf-test", 10


def call(path: str, body: dict | None = None, ip: str = "10.9.0.1", cookie: str = "", csrf: str = ""):
    request = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "X-Real-IP": ip,
                                              "Cookie": cookie, "X-CSRF-Token": csrf})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.load(response), response.headers
    except urllib.error.HTTPError as exc:
        return exc.code, None, exc.headers


def together(*calls):
    barrier = Barrier(len(calls))

    def run(func):
        barrier.wait()
        return func()
    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def login(password: str, ip: str):
    status, body, headers = call("/auth/login", {"username": NAME, "password": password}, ip)
    return status, headers["Set-Cookie"].split(";")[0] if status == 200 else "", (body or {}).get("csrf", "")


def check_reset_link_single_use(db, user) -> None:
    for i in range(ROUNDS):
        token = f"wettlauf-token-{i}"
        db.add(PasswordReset(user_id=user.id, token_hash=security.token_hash(token),
                             expires_at=datetime.now() + timedelta(hours=1)))
        db.commit()
        codes = sorted(status for status, *_ in together(*(
            lambda n=n: call("/auth/password-reset/confirm", {"token": token, "new_password": f"Parallel-{i}-{n}!"})
            for n in range(5))))
        assert codes == [200, 400, 400, 400, 400], codes


def check_login_during_password_change(db, user) -> None:
    for i in range(ROUNDS):
        old, new = f"Altes-Passwort-{i}!", f"Neues-Passwort-{i}!"
        user.password_hash = security.hash_password(old)
        db.commit()
        _, cookie, csrf = login(old, f"10.9.1.{i}")
        changed, *logins = together(
            lambda: call("/api/me/password", {"current_password": old, "new_password": new}, cookie=cookie, csrf=csrf),
            *(lambda n=n: login(old, f"10.9.{n + 2}.{i}") for n in range(4)))
        assert changed[0] == 200, changed[0]
        alive = [c for _, c, _ in logins if c and call("/api/me", cookie=c)[0] == 200]
        assert not alive, f"Runde {i}: {len(alive)} Sitzung(en) mit altem Passwort überlebt"
        assert call("/api/me", cookie=cookie)[0] == 200  # die eigene Sitzung bleibt


def check_long_reset_request() -> None:
    # "İ".lower() ist zwei Zeichen lang: 200 Zeichen Eingabe überschritten die Spaltenbreite
    assert call("/auth/password-reset/request", {"username_or_email": "İ" * 200})[0] == 200
    assert call("/auth/login", {"username": "İ" * 200, "password": "x"}, "10.9.9.9")[0] == 401


with SessionLocal() as session:
    person = User(username=NAME, display_name="Wettlauf", auth_source="local", password_hash="x")
    session.add(person)
    session.commit()
    try:
        check_reset_link_single_use(session, person)
        check_login_during_password_change(session, person)
        check_long_reset_request()
    finally:
        session.rollback()
        for table in (SessionRecord, PasswordReset):
            session.execute(delete(table).where(table.user_id == person.id))
        session.delete(session.scalar(select(User).where(User.username == NAME)))
        session.commit()
print("auth_race_check: alles in Ordnung")

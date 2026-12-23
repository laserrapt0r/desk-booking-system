"""Gemeinsame Fixtures der API-Testsuite.

Die Tests laufen als End-to-End-Tests gegen das laufende Docker-System
(Standard: http://localhost:8080). Start: siehe tests/README.md.
"""
import os
import subprocess
import uuid
from pathlib import Path

import pytest
import requests

BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8080")
ADMIN_USER = os.environ.get("TEST_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("TEST_ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    raise RuntimeError(
        "TEST_ADMIN_PASSWORD fehlt: bitte auf das INITIAL_ADMIN_PASSWORD des Teststacks setzen."
    )

REPO_ROOT = Path(__file__).resolve().parent.parent

# Reproduzierbare Grundeinstellungen für die Tests
BASE_SETTINGS = {
    "app.name": "Shared-Desk-Buchung",
    "booking.horizon_days": 28,
    "booking.allow_hourly": True,
    "booking.allow_daily": True,
    "booking.day_start": 6,
    "booking.day_end": 20,
    "booking.show_booker": True,
    "booking.history_enabled": False,
    # Bestands-Tests buchen mehrfach am selben Tag: Limits fuer die Suite aus
    "booking.limit_self_per_day": 0,
    "booking.limit_others_per_day": 0,
}


class Client:
    """requests.Session-Wrapper mit automatischem CSRF-Header."""

    MUTATING = {"POST", "PUT", "PATCH", "DELETE"}

    def __init__(self):
        self.session = requests.Session()
        self.csrf = None

    def login(self, username: str, password: str) -> requests.Response:
        response = self.session.post(
            f"{BASE}/auth/login", json={"username": username, "password": password}, timeout=10
        )
        if response.ok:
            self.csrf = response.json()["csrf"]
        return response

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        headers = kwargs.pop("headers", {})
        if method in self.MUTATING and self.csrf and "X-CSRF-Token" not in headers:
            headers["X-CSRF-Token"] = self.csrf
        kwargs.setdefault("timeout", 15)
        return self.session.request(method, BASE + path, headers=headers, **kwargs)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)


def clear_login_failures() -> None:
    """Entsperrt Login-Fehlversuche direkt in der DB (best effort, für Wiederholläufe)."""
    for prefix in (["docker"], ["sudo", "-n", "docker"]):
        try:
            result = subprocess.run(
                prefix + ["compose", "exec", "-T", "db", "psql", "-U", "deskbooking",
                          "-d", "deskbooking", "-c", "DELETE FROM login_failures"],
                cwd=REPO_ROOT, capture_output=True, timeout=30,
            )
            if result.returncode == 0:
                return
        except Exception:  # noqa: BLE001
            continue


@pytest.fixture(scope="session", autouse=True)
def unlock_logins():
    clear_login_failures()
    yield
    clear_login_failures()


@pytest.fixture(scope="session")
def admin(unlock_logins) -> Client:
    client = Client()
    response = client.login(ADMIN_USER, ADMIN_PASSWORD)
    assert response.status_code == 200, f"Admin-Login fehlgeschlagen: {response.text}"
    if response.json()["user"]["must_change_password"]:
        # Frische Installation: Das Startkonto muss sein Passwort ändern. Für
        # reproduzierbare Läufe einmal auf ein Zwischenpasswort und zurück
        # wechseln (der Pflichtwechsel selbst wird dabei mitgetestet).
        assert client.get("/api/rooms").json()["detail"] == "PASSWORT_AENDERN"
        temp = ADMIN_PASSWORD + "-Zwischen1!"
        for old, new in ((ADMIN_PASSWORD, temp), (temp, ADMIN_PASSWORD)):
            changed = client.post("/api/me/password",
                                  json={"current_password": old, "new_password": new})
            assert changed.status_code == 200, changed.text
    assert client.put("/api/admin/settings", json=BASE_SETTINGS).status_code == 200
    # Featurewünsche sind ab Werk aus (geprüft in jobs_check.py und test_admin.py): für die Suite einschalten
    for role in client.get("/api/admin/roles").json()["roles"]:
        if role["name"] in ("Administrator", "Benutzer"):
            assert client.put(f"/api/admin/roles/{role['id']}", json={"grant": ["feedback.features"]}).status_code == 200
    return client


@pytest.fixture()
def suffix() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture()
def normal_user(admin, suffix):
    """Legt einen frischen Benutzer mit Rolle 'Benutzer' an und meldet ihn an."""
    roles = admin.get("/api/admin/roles").json()["roles"]
    role_id = next(r["id"] for r in roles if r["name"] == "Benutzer")
    password = f"Test-{suffix}-Pw1!"
    created = admin.post(
        "/api/admin/users",
        json={
            "username": f"testuser-{suffix}",
            "display_name": f"Testuser {suffix}",
            "email": f"test-{suffix}@example.com",
            "password": password,
            "role_ids": [role_id],
        },
    ).json()
    client = Client()
    assert client.login(created["username"], password).status_code == 200
    yield {"client": client, "user": created, "password": password}
    admin.delete(f"/api/admin/users/{created['id']}")


@pytest.fixture()
def test_room(admin, suffix):
    """Eigener Raum mit zwei Schreibtischen; räumt Buchungen und Raum wieder ab."""
    room = admin.post(
        "/api/admin/rooms",
        json={"name": f"Testraum {suffix}", "room_number": f"T-{suffix}", "description": "Test"},
    ).json()
    layout = {
        "width": 800, "height": 500,
        "elements": [
            {"id": "w1", "type": "wall", "x": 0, "y": 0, "w": 800, "h": 10, "rotation": 0, "text": "", "color": "#4b5563"},
            {"id": "t1", "type": "door", "x": 10, "y": 200, "w": 12, "h": 80, "rotation": 0, "text": "", "color": "#b45309"},
            # Zimmer, in dem alle Test-Schreibtische liegen (Platzierungsregel)
            {"id": "z1", "type": "room", "x": 40, "y": 40, "w": 700, "h": 400,
             "rotation": 0, "text": f"Zimmer T-{suffix}", "color": "#f8fafc",
             "room_number": f"R{suffix[:4]}.1"},
        ],
    }
    desks = [
        {"id": None, "name": f"T-{suffix}-01", "x": 100, "y": 100, "w": 140, "h": 80,
         "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}},
        {"id": None, "name": f"T-{suffix}-02", "x": 300, "y": 100, "w": 140, "h": 80,
         "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}},
    ]
    saved = admin.put(
        f"/api/admin/rooms/{room['id']}/layout",
        json={"layout": layout, "desks": desks, "room_params": {}},
    ).json()
    yield saved
    # Aufräumen: alle aktiven Buchungen des Raums stornieren, dann löschen
    mine = admin.get("/api/bookings/mine?include_past=true").json()["bookings"]
    for booking in mine:
        if booking["room_number"] == room["room_number"]:
            admin.delete(f"/api/bookings/{booking['id']}")
    admin.delete(f"/api/admin/rooms/{room['id']}")

"""Client-Teil von tests/upgrade.sh (nur Standardbibliothek):
"anlegen" füllt die alte Version, "pruefen" kontrolliert nach dem Upgrade."""
import http.cookiejar
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

BASE, PASSWORD = os.environ["BASE"], os.environ["PASSWORD"]
USER_PASSWORD = "Altes-Passwort-123!"
DAY = (date.today() + timedelta(days=5)).isoformat()


class Client:
    def __init__(self, username: str, password: str):
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = ""
        self.csrf = self.call("POST", "/auth/login", {"username": username, "password": password})["csrf"]

    def call(self, method: str, path: str, body=None):
        request = urllib.request.Request(
            BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "X-CSRF-Token": self.csrf})
        try:
            with self.opener.open(request, timeout=20) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"{method} {path}: {exc.code} {exc.read().decode()[:300]}") from exc


def anlegen() -> None:
    admin = Client("admin", PASSWORD)
    if admin.call("GET", "/api/me")["user"].get("must_change_password"):  # ab 0.16.0
        for old, new in ((PASSWORD, PASSWORD + "-Zw1!"), (PASSWORD + "-Zw1!", PASSWORD)):
            admin.call("POST", "/api/me/password", {"current_password": old, "new_password": new})
            admin = Client("admin", new)
    role = admin.call("POST", "/api/admin/roles", {
        "name": "Altrolle", "permissions": ["booking.create", "admin.rooms"]})
    ids = [admin.call("POST", "/api/admin/users", {
        "username": name, "display_name": name.title(), "password": USER_PASSWORD,
        "role_ids": [role["id"]]})["id"] for name in ("altnutzer", "altinaktiv")]
    user = Client("altnutzer", USER_PASSWORD)
    Client("altinaktiv", USER_PASSWORD)  # hinterlässt eine Sitzung
    admin.call("PUT", f"/api/admin/users/{ids[1]}", {"is_active": False})
    desk = user.call("GET", "/api/rooms")[0]["desks"][3]
    user.call("POST", "/api/bookings", {"desk_id": desk["id"], "date": DAY, "full_day": True})
    # Horizont über der heutigen Obergrenze (bis 0.15.2 möglich): muss danach weiter speicherbar sein
    try:
        admin.call("PUT", "/api/admin/settings", {"app.name": "Altbestand", "booking.horizon_days": 3650})
    except SystemExit:
        admin.call("PUT", "/api/admin/settings", {"app.name": "Altbestand", "booking.horizon_days": 365})


def pruefen() -> None:
    admin, user = Client("admin", PASSWORD), Client("altnutzer", USER_PASSWORD)
    me = user.call("GET", "/api/me")["user"]
    assert set(me["permissions"]) == {"booking.create", "booking.series", "admin.rooms"}, me
    bookings = user.call("GET", "/api/bookings/mine")["bookings"]
    assert [b["start"][:10] for b in bookings] == [DAY], bookings
    rooms = user.call("GET", "/api/rooms")
    assert [len(r["desks"]) for r in rooms] == [42, 42], [len(r["desks"]) for r in rooms]
    settings = admin.call("GET", "/api/admin/settings")
    assert settings["app.name"] == "Altbestand" and settings["booking.horizon_days"] == 365
    own = admin.call("GET", "/api/me")["user"]["permissions"]
    assert "presence.view" in own  # 0.21.0
    assert "feedback.features" not in own  # 0.28.0: Featurewünsche sind aus, bis eine Rolle sie bekommt
    # 0.22.0: bisherige Feiertage bleiben, neu hinzugekommene sind aus
    names = {h["name"] for h in user.call("GET", "/api/holidays?start=2026-01-01&end=2026-12-31")}
    assert len(names) == 16 and "Augsburger Friedensfest" in names and "Reformationstag" not in names, names
    # 0.23.0: bleibt für alle deutsch, auch mit englischem Browser
    assert settings["app.language"] == "de" and user.call("GET", "/api/me")["user"]["language"] == ""
    assert user.call("GET", "/auth/language")["language"] == "de"
    form = {k: v for k, v in settings.items() if k.startswith(("app.", "booking."))}
    admin.call("PUT", "/api/admin/settings", form)
    # Seed-Plan der alten Version erfüllt die Regeln und lässt sich unverändert veröffentlichen
    room = admin.call("GET", f"/api/admin/rooms/{rooms[0]['id']}")
    admin.call("PUT", f"/api/admin/rooms/{room['id']}/layout", {
        "layout": room["layout"], "desks": room["desks"], "room_params": {}})


{"anlegen": anlegen, "pruefen": pruefen}[sys.argv[1]]()
print(f"upgrade_check {sys.argv[1]}: in Ordnung")

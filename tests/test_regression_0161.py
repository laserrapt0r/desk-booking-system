"""Tests: Korrekturen 0.16.1 (Anforderungsabgleich) und Zugriffsschutz-Lücken der Suite.

Hintergrundjobs und Zeitlagen (Tagesende, Vortagsreste, Erinnerungstext) prüft
tests/jobs_check.py direkt im Backend-Container."""
import copy
import io
import json
from datetime import date, timedelta

import pytest
import requests

from conftest import BASE, BASE_SETTINGS, Client

PASSWORD = "Passwort-123!"


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


@pytest.fixture()
def make_user(admin, suffix):
    """Legt Benutzer mit eigener Rolle (Rechteliste) an: make_user(name, rechte)."""
    users, roles = [], []

    def make(name: str, perms: list[str]):
        role = admin.post("/api/admin/roles", json={"name": f"{name}-{suffix}", "permissions": perms}).json()
        roles.append(role)
        created = admin.post("/api/admin/users", json={
            "username": f"{name}-{suffix}", "display_name": f"{name} {suffix}", "password": PASSWORD,
            "role_ids": [role["id"]]})
        assert created.status_code == 201, created.text
        users.append(created.json())
        client = Client()
        assert client.login(created.json()["username"], PASSWORD).status_code == 200
        return client, created.json(), role

    yield make
    for user in users:
        admin.delete(f"/api/admin/users/{user['id']}")
    for role in roles:
        admin.delete(f"/api/admin/roles/{role['id']}")


def _publish(admin, room, desks, layout=None, **extra):
    return admin.put(f"/api/admin/rooms/{room['id']}/layout", json={
        "layout": layout or room["layout"], "desks": desks, "room_params": {}, **extra})


def _export_of(admin, room) -> dict:
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == room["room_number"]]
    return export


def _import(admin, data):
    return admin.post("/api/admin/import", files={
        "file": ("r.json", io.BytesIO(json.dumps(data).encode()), "application/json")})


def _status(admin, booking_id: int) -> str:
    data = admin.get(f"/api/admin/bookings?start={in_days(0)}&end={in_days(28)}").json()
    return next(b for b in data["bookings"] if b["id"] == booking_id)["status"]


# --- Platzierung ----------------------------------------------------------------------

def test_rotated_desks_are_checked_exactly(admin, test_room):
    """Zwei um 45° gedrehte, parallele Tische mit 30 cm Abstand: Die Hüllrechtecke
    überlappen sich, die Tische nicht."""
    desks = [dict(d, w=160, h=80, rotation=45) for d in test_room["desks"]]
    desks[0].update(x=300, y=100)
    desks[1].update(x=222, y=178)
    assert _publish(admin, test_room, desks).status_code == 200
    desks[1].update(x=250, y=150)  # Abstand der Achsen 71 cm < Tiefe 80 cm
    response = _publish(admin, test_room, desks)
    assert response.status_code == 422 and "überlappt" in response.json()["detail"]


def test_flush_desks_are_allowed(admin, test_room):
    desks = [dict(d, w=140, h=80, rotation=0) for d in test_room["desks"]]
    desks[0].update(x=100, y=100)
    desks[1].update(x=240, y=100)
    assert _publish(admin, test_room, desks).status_code == 200


# --- Import ---------------------------------------------------------------------------

def test_import_reports_placement_problems(admin, test_room):
    data = _export_of(admin, test_room)
    clean = _import(admin, data)
    assert clean.status_code == 200 and clean.json()["warnings"] == []
    data["rooms"][0]["desks"][0].update(x=5000, y=5000)
    result = _import(admin, data)
    assert result.status_code == 200, result.text
    assert any(test_room["room_number"] in w and "außerhalb" in w for w in result.json()["warnings"])


def test_import_rejects_unknown_and_inactive_assignees(admin, test_room, make_user, suffix):
    _, user, _ = make_user("inaktiv", ["booking.create"])
    admin.put(f"/api/admin/users/{user['id']}", json={"is_active": False})
    data = _export_of(admin, test_room)
    data["rooms"][0]["name"] = "darf nicht gespeichert werden"
    for name in (f"gibtsnicht-{suffix}", user["username"]):
        data["rooms"][0]["desks"][0]["assigned_username"] = name
        response = _import(admin, data)
        assert response.status_code == 422
        assert name in response.json()["detail"]
    assert admin.get(f"/api/admin/rooms/{test_room['id']}").json()["name"] == test_room["name"]


def test_editor_rejects_new_but_keeps_existing_inactive_assignee(admin, test_room, make_user):
    _, user, _ = make_user("fest", ["booking.create"])
    desks = copy.deepcopy(test_room["desks"])
    desks[0]["assigned_username"] = user["username"]
    assert _publish(admin, test_room, desks).status_code == 200
    admin.put(f"/api/admin/users/{user['id']}", json={"is_active": False})
    assert _publish(admin, test_room, desks).status_code == 200
    desks[1]["assigned_username"] = user["username"]
    assert _publish(admin, test_room, desks).status_code == 422


def test_import_with_inactive_or_missing_desk_cancels_bookings(admin, test_room):
    first, second = test_room["desks"]
    ids = [admin.post("/api/bookings", json={"desk_id": d["id"], "date": in_days(9)}).json()["id"]
           for d in (first, second)]
    data = _export_of(admin, test_room)
    data["rooms"][0]["desks"] = [dict(d, is_active=False) for d in data["rooms"][0]["desks"]
                                 if d["name"] == first["name"]]
    assert _import(admin, data).status_code == 200
    assert [_status(admin, i) for i in ids] == ["cancelled", "cancelled"]


# --- Einstellungen --------------------------------------------------------------------

@pytest.mark.parametrize("key,ok,too_much", [
    ("booking.horizon_days", 365, 366),
    ("booking.limit_self_per_day", 100, 101),
    ("booking.limit_others_per_day", 100, 101),
])
def test_server_enforces_ranges_of_the_form(admin, key, ok, too_much):
    try:
        assert admin.put("/api/admin/settings", json={key: ok}).status_code == 200
        assert admin.put("/api/admin/settings", json={key: too_much}).status_code == 422
    finally:
        admin.put("/api/admin/settings", json={key: BASE_SETTINGS[key]})


def test_daily_and_hourly_cannot_both_be_disabled(admin):
    try:
        response = admin.put("/api/admin/settings",
                             json={"booking.allow_daily": False, "booking.allow_hourly": False})
        assert response.status_code == 422
        assert admin.put("/api/admin/settings", json={"booking.allow_daily": False}).status_code == 200
        assert admin.put("/api/admin/settings", json={"booking.allow_hourly": False}).status_code == 422
    finally:
        admin.put("/api/admin/settings", json={"booking.allow_daily": True, "booking.allow_hourly": True})


def test_holidays_cover_past_and_full_horizon(admin):
    response = admin.get(f"/api/holidays?start={in_days(-365)}&end={in_days(372)}")
    assert response.status_code == 200
    days = [h["date"] for h in response.json()]
    assert min(days) < in_days(0) < max(days)


# --- Buchungen ------------------------------------------------------------------------

def test_auto_presence_hour_must_be_before_end(admin, test_room):
    payload = {"desk_id": test_room["desks"][0]["id"], "date": in_days(3), "full_day": False,
               "start_hour": 6, "end_hour": 10, "auto_presence": True}
    assert admin.post("/api/bookings", json={**payload, "auto_presence_hour": 10}).status_code == 422
    assert admin.post("/api/bookings", json={**payload, "auto_presence_hour": 9}).status_code == 201


def test_running_booking_can_be_cancelled(admin, normal_user, test_room):
    client = normal_user["client"]
    desk = test_room["desks"][0]["id"]
    booking = client.post("/api/bookings", json={"desk_id": desk, "date": in_days(0)}).json()
    entry = client.get(f"/api/availability?date={in_days(0)}").json()["bookings"][str(desk)][0]
    assert entry["can_cancel"] is True
    assert client.delete(f"/api/bookings/{booking['id']}").status_code == 200


def test_fixed_desk_name_hidden_without_show_booker(admin, normal_user, test_room):
    desks = copy.deepcopy(test_room["desks"])
    desks[0]["assigned_username"] = normal_user["user"]["username"]
    assert _publish(admin, test_room, desks).status_code == 200

    def assigned(client):
        room = next(r for r in client.get("/api/rooms").json() if r["id"] == test_room["id"])
        desk = next(d for d in room["desks"] if d["id"] == desks[0]["id"])
        assert desk["is_assigned"] is True
        return desk["assigned_to"]
    name = normal_user["user"]["display_name"]
    try:
        assert assigned(normal_user["client"]) == name
        assert admin.put("/api/admin/settings", json={"booking.show_booker": False}).status_code == 200
        assert assigned(normal_user["client"]) is None
        assert assigned(admin) == name
    finally:
        admin.put("/api/admin/settings", json={"booking.show_booker": True})


# --- Benutzer und Rollen --------------------------------------------------------------

def test_deactivation_ends_sessions_and_bookings(admin, normal_user, test_room):
    client, user = normal_user["client"], normal_user["user"]
    booking = client.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(5)}).json()
    url = f"/api/admin/users/{user['id']}"
    assert admin.put(url, json={"is_active": False}).status_code == 200
    assert client.get("/api/me").status_code == 401
    assert _status(admin, booking["id"]) == "cancelled"
    # Für ein deaktiviertes Konto lässt sich nicht buchen
    assert admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(5),
        "for_username": user["username"]}).status_code == 422
    assert admin.put(url, json={"is_active": True}).status_code == 200
    assert client.get("/api/me").status_code == 401, "alte Sitzung darf nicht wieder aufleben"
    assert Client().login(user["username"], normal_user["password"]).status_code == 200


def test_role_removal_affects_existing_session(admin, make_user):
    client, user, _ = make_user("entzug", ["admin.rooms"])
    assert client.get("/api/admin/rooms").status_code == 200
    assert admin.put(f"/api/admin/users/{user['id']}", json={"role_ids": []}).status_code == 200
    assert client.get("/api/admin/rooms").status_code == 403


def test_user_admin_limits(admin, make_user, suffix):
    client, user, _ = make_user("nurbenutzer", ["admin.users"])
    _, _, foreign = make_user("fremd", ["admin.settings"])
    me = admin.get("/api/me").json()["user"]
    admin_role = next(r for r in admin.get("/api/admin/roles").json()["roles"] if r["name"] == "Administrator")
    mapping = admin.post("/api/admin/ad-mappings", json={
        "group_dn": f"CN=Admins-{suffix}", "role_id": admin_role["id"]}).json()
    try:
        calls = [
            client.delete(f"/api/admin/users/{me['id']}"),
            client.post("/api/admin/users", json={
                "username": f"neu-{suffix}", "display_name": "Neu", "password": PASSWORD,
                "role_ids": [admin_role["id"]]}),
            client.delete(f"/api/admin/roles/{foreign['id']}"),
            client.put(f"/api/admin/roles/{foreign['id']}",
                       json={"name": foreign["name"], "permissions": []}),
            client.delete(f"/api/admin/ad-mappings/{mapping['id']}"),
        ]
        assert [r.status_code for r in calls] == [403] * len(calls)
    finally:
        admin.delete(f"/api/admin/ad-mappings/{mapping['id']}")


def test_settings_admin_limits(admin, make_user):
    client, _, _ = make_user("nursystem", ["admin.settings"])
    for key, value in (("mail.host", "boese.example"), ("mail.port", 2525), ("mail.security", "none"),
                       ("mail.username", "x"), ("mail.password", "x"), ("mail.use_client_cert", True)):
        assert client.put("/api/admin/settings", json={key: value}).status_code == 403, key
    assert client.post("/api/admin/kerberos/keytab",
                       files={"file": ("k.keytab", b"\x05\x02x")}).status_code == 403
    for path in (f"bookings?start={in_days(0)}&end={in_days(1)}", "rooms", "export"):
        assert client.get(f"/api/admin/{path}").status_code == 403, path
    # Das Changelog nennt Betriebsdetails: nur für Volladministratoren
    assert "changelog" not in {d["key"] for d in client.get("/api/help/docs").json()}
    assert client.get("/api/help/docs/changelog").status_code == 404
    assert admin.get("/api/help/docs/changelog").status_code == 200


def test_room_admin_limits(make_user):
    client, _, _ = make_user("nurraum", ["admin.rooms"])
    for path in ("bugreports", "users", "settings"):
        assert client.get(f"/api/admin/{path}").status_code == 403, path


def test_area_code_messages(admin, test_room):
    response = admin.post("/api/admin/rooms", json={"name": "X", "room_number": test_room["room_number"]})
    assert response.status_code == 409 and "Kennung" in response.json()["detail"]


def test_api_still_requires_login():
    assert requests.get(f"{BASE}/api/presence", timeout=10).status_code == 401

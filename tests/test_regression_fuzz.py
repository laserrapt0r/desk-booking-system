"""Tests: Funde des Fuzzings (0.16.1) – unspeicherbare Zeichen, Wettläufe, Randwerte.

Wettläufe laufen mit echten parallelen Anfragen über mehrere Runden. Datenbankausfall
und Erinnerungsjob prüft tests/jobs_check.py im Backend-Container."""
import io
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests

from conftest import ADMIN_PASSWORD, ADMIN_USER, Client
from test_regression_0161 import (  # noqa: F401 - make_user ist eine Fixture
    PASSWORD, _export_of, _import, _publish, _status, in_days, make_user)

FULL = ["admin.rooms", "admin.users", "admin.settings"]
HIGH, NUL = chr(0xD800), chr(0)


def clone(client: Client) -> Client:
    """Gleiche Sitzung, eigene Verbindung (requests.Session ist nicht threadfest)."""
    other = Client()
    other.csrf = client.csrf
    other.session.cookies.update(client.session.cookies)
    return other


def parallel(*calls) -> list[requests.Response]:
    """Führt die Aufrufe gleichzeitig aus (gemeinsamer Start)."""
    barrier = threading.Barrier(len(calls))

    def run(call):
        barrier.wait()
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def codes(responses) -> list[int]:
    return sorted(r.status_code for r in responses)


def _import_settings(client, raw: bytes):
    return client.post("/api/admin/settings/import", files={
        "file": ("s.json", io.BytesIO(raw), "application/json")})


def _settings_file(values: dict) -> bytes:
    return json.dumps({"format": "shared-desk-buchung/settings", "version": 1,
                       "settings": values}).encode()


@pytest.fixture()
def area(admin, suffix):
    """area(n): Bereich mit n Tischen."""
    created = []

    def make(desks=1):
        number = f"F-{suffix}-{len(created)}"
        room = admin.post("/api/admin/rooms", json={"name": number, "room_number": number}).json()
        created.append(room["id"])
        saved = admin.put(f"/api/admin/rooms/{room['id']}/layout", json={
            "layout": {"width": 2000, "height": 600, "elements": [
                {"id": "z", "type": "room", "x": 0, "y": 0, "w": 1900, "h": 500, "text": "Z"}]},
            "desks": [{"name": f"{number}-{i}", "x": 10 + 200 * i, "y": 10} for i in range(desks)],
            "room_params": {}})
        assert saved.status_code == 200, saved.text
        return saved.json()

    yield make
    for room_id in created:
        admin.put(f"/api/admin/rooms/{room_id}", json={
            "name": "weg", "room_number": f"weg-{room_id}", "is_active": False, "cancel_bookings": True})
        admin.delete(f"/api/admin/rooms/{room_id}")


# --- 1: nicht speicherbare Zeichen ----------------------------------------------------

@pytest.mark.parametrize("bad", [HIGH, NUL])
def test_unsafe_characters_are_rejected_everywhere(admin, bad):
    before = admin.get("/api/admin/settings").json()
    requests_ = [
        admin.put("/api/admin/settings", json={"app.name": f"A{bad}"}),
        admin.put("/api/admin/settings", json={f"app.name{bad}": "A"}),
        admin.put("/api/admin/settings", json={"mail.password": bad}),
        admin.put("/api/admin/settings", json={"editor.label_style": {"color": bad}}),
        _import_settings(admin, _settings_file({"app.name": f"A{bad}"})),
        admin.post("/api/features", json={"title": f"Titel{bad}", "description": "x"}),
        admin.post("/api/admin/rooms", json={"name": "x", "room_number": "x", "description": bad}),
        _import(admin, {"format": "shared-desk-buchung/rooms", "version": 2, "rooms": [], bad: 1}),
    ]
    assert codes(requests_) == [422] * len(requests_), [(r.status_code, r.text) for r in requests_]
    # Unverschlüsselt als (ungültiges) UTF-8 bzw. in UTF-16
    for body in (b'{"app.name": "\xed\xa0\x80"}', '{"app.name": "\\ud800"}'.encode("utf-16")):
        response = admin.put("/api/admin/settings", data=body, headers={
            "Content-Type": "application/json", "X-CSRF-Token": admin.csrf})
        assert 400 <= response.status_code < 500
    assert _import_settings(admin, _settings_file({f"x{HIGH}": 1})).status_code == 422
    assert admin.get("/api/admin/settings").json() == before
    assert Client().login(ADMIN_USER, ADMIN_PASSWORD).status_code == 200


def test_valid_unicode_is_kept(admin):
    title = "Größe 𝒳 😀 – „ok“"
    feature = admin.post("/api/features", json={"title": title, "description": "Zeile 1\nZeile 2\t!"})
    assert feature.status_code == 201 and feature.json()["title"] == title
    assert feature.json()["description"] == "Zeile 1\nZeile 2\t!"
    admin.delete(f"/api/admin/features/{feature.json()['id']}")


def test_control_characters_in_single_line_names(admin, test_room, suffix):
    bad = f"Zeile\nBcc: {suffix}"
    desks = [dict(test_room["desks"][0], name=bad), test_room["desks"][1]]
    data = _export_of(admin, test_room)
    data["rooms"][0]["desks"][0]["name"] = bad
    room = {"name": bad, "room_number": f"x-{suffix}"}
    responses = [
        admin.put("/api/admin/settings", json={"app.name": bad}),
        _publish(admin, test_room, desks), _import(admin, data),
        admin.post("/api/admin/rooms", json=room),
        admin.post("/api/admin/locations", json={"name": bad}),
        admin.post("/api/admin/roles", json={"name": bad}),
        admin.post("/api/features", json={"title": bad}),
    ]
    assert codes(responses) == [422] * len(responses), [(r.status_code, r.text) for r in responses]


# --- 2: letzter Volladministrator -----------------------------------------------------

@pytest.fixture()
def only_admins(admin, make_user):  # noqa: F811
    """Zwei eigene Volladmins, während das Startkonto vorübergehend keiner ist."""
    first, second = make_user("voll-a", FULL), make_user("voll-b", FULL)
    me = next(u for u in admin.get("/api/admin/users").json() if u["username"] == ADMIN_USER)
    url, role_ids = f"/api/admin/users/{me['id']}", [r["id"] for r in me["roles"]]
    assert first[0].put(url, json={"role_ids": []}).status_code == 200
    yield first, second
    # Mindestens einer der beiden ist nach jedem Test noch Volladmin
    restored = [c.put(url, json={"role_ids": role_ids}).status_code for c, _, _ in (first, second)]
    assert 200 in restored, restored


def test_last_full_admin_cannot_vanish(only_admins):
    (first, user_a, role_a), (second, user_b, role_b) = only_admins
    assert second.put(f"/api/admin/users/{user_b['id']}", json={"role_ids": []}).status_code == 200
    # Das Recht ist sofort weg, nicht erst bei der nächsten Anmeldung
    assert second.post("/api/admin/roles", json={"name": "x"}).status_code == 403
    for response in (
        first.put(f"/api/admin/users/{user_a['id']}", json={"role_ids": []}),
        first.put(f"/api/admin/roles/{role_a['id']}", json={"name": role_a["name"], "permissions": FULL[:2]}),
        first.delete(f"/api/admin/roles/{role_a['id']}"),
    ):
        assert response.status_code == 409 and "Volladministrator" in response.json()["detail"]
    # Unverändert handlungsfähig; Unverfängliches bleibt erlaubt
    renamed = {"display_name": "Neu", "role_ids": [role_a["id"]]}
    assert first.put(f"/api/admin/users/{user_a['id']}", json=renamed).status_code == 200
    assert first.put(f"/api/admin/users/{user_b['id']}", json={"role_ids": [role_b["id"]]}).status_code == 200


def test_two_admins_cannot_remove_each_other(only_admins):
    (first, user_a, role_a), (second, user_b, role_b) = only_admins
    for _ in range(6):
        result = parallel(
            lambda: first.put(f"/api/admin/users/{user_b['id']}", json={"role_ids": []}),
            lambda: second.put(f"/api/admin/users/{user_a['id']}", json={"role_ids": []}))
        assert codes(result) == [200, 403], [r.text for r in result]
        winner, loser, role = (first, user_b, role_b) if result[0].ok else (second, user_a, role_a)
        assert winner.put(f"/api/admin/users/{loser['id']}", json={"role_ids": [role["id"]]}).status_code == 200


# --- 3: Datenbankfehler, gleichzeitige Schreibzugriffe --------------------------------

def test_parallel_writes_never_fail_with_500(admin, make_user):  # noqa: F811
    client, _, _ = make_user("anwesend", ["booking.create"])
    for i in range(4):
        client.post("/api/presence", json={"present": False})
        result = parallel(*[lambda c=clone(client): c.post("/api/presence", json={"present": True})
                            for _ in range(8)])
        assert codes(result) == [200] * 8
        result = parallel(*[lambda c=clone(admin), n=n: c.put(
            "/api/admin/settings", json={"mail.from": f"a{i}-{n}@example.org"}) for n in range(8)])
        assert codes(result) == [200] * 8
    client.post("/api/presence", json={"present": False})
    admin.put("/api/admin/settings", json={"mail.from": ""})


def test_conflicts_at_commit_become_409(admin, suffix):
    seen = set()
    for _ in range(8):
        url = f"/api/admin/locations/{admin.post('/api/admin/locations', json={'name': suffix}).json()['id']}"
        result = parallel(
            lambda c=clone(admin): c.delete(url),
            *[lambda c=clone(admin), n=n: c.put(url, json={"name": f"{suffix}{n}"}) for n in range(5)])
        seen |= {r.status_code for r in result}
        assert all("DENY" in r.headers["X-Frame-Options"] for r in result), [r.headers for r in result]
        admin.delete(url)
    assert seen <= {200, 404, 409}, seen


@pytest.mark.parametrize("value", [2**31, -2**31 - 1, 10**30])
def test_sort_order_range(admin, test_room, value):
    location = {"name": "x", "sort_order": value}
    room = {"name": "x", "room_number": "x", "sort_order": value}
    data = _export_of(admin, test_room)
    data["rooms"][0]["sort_order"] = value
    responses = [admin.post("/api/admin/locations", json=location), admin.post("/api/admin/rooms", json=room),
                 admin.post("/api/admin/floors", json={**location, "location_id": 1}), _import(admin, data)]
    assert codes(responses) == [422] * 4


# --- 4, 5, 7: Buchen gegen Löschen und Deaktivieren -----------------------------------

def test_delete_room_never_loses_a_confirmed_booking(admin, area):
    for _ in range(8):
        room = area()
        booked, deleted = parallel(
            lambda: clone(admin).post("/api/bookings", json={"desk_id": room["desks"][0]["id"], "date": in_days(6)}),
            lambda: clone(admin).delete(f"/api/admin/rooms/{room['id']}"))
        assert (booked.status_code, deleted.status_code) in {(201, 409), (404, 200)}, (booked.text, deleted.text)


def test_saving_a_draft_while_the_room_is_deleted(admin, area):
    for _ in range(8):
        room = area()
        saved, deleted = parallel(
            lambda: clone(admin).put(f"/api/admin/rooms/{room['id']}/draft", json={"layout": {}, "desks": []}),
            lambda: clone(admin).delete(f"/api/admin/rooms/{room['id']}"))
        assert deleted.status_code == 200, deleted.text
        assert saved.status_code in (200, 404), saved.text


def test_delete_user_leaves_no_orphaned_booking(admin, area, suffix):
    for i in range(8):
        name, desk = f"weg-{suffix}-{i}", area()["desks"][0]["id"]
        user = admin.post("/api/admin/users", json={
            "username": name, "display_name": name, "password": PASSWORD}).json()
        booked, deleted = parallel(
            lambda: clone(admin).post("/api/bookings", json={
                "desk_id": desk, "date": in_days(6), "for_username": name}),
            lambda: clone(admin).delete(f"/api/admin/users/{user['id']}"))
        assert deleted.status_code == 200, deleted.text
        assert booked.status_code in (201, 404), booked.text
        if booked.status_code == 201:
            assert _status(admin, booked.json()["id"]) == "cancelled"


def test_deactivating_user_cancels_parallel_booking(admin, area, make_user):  # noqa: F811
    _, user, _ = make_user("aus", ["booking.create"])
    url = f"/api/admin/users/{user['id']}"
    for _ in range(6):
        desk = area()["desks"][0]["id"]
        admin.put(url, json={"is_active": True})
        booked, changed = parallel(
            lambda: clone(admin).post("/api/bookings", json={
                "desk_id": desk, "date": in_days(6), "for_username": user["username"]}),
            lambda: clone(admin).put(url, json={"is_active": False}))
        assert changed.status_code == 200
        assert booked.status_code in (201, 404, 422), booked.text
        if booked.status_code == 201:
            assert _status(admin, booked.json()["id"]) == "cancelled"


def test_people_booking_for_each_other_do_not_deadlock(admin, area, make_user):  # noqa: F811
    perms = ["booking.create", "booking.others"]
    (a, user_a, _), (b, user_b, _) = make_user("kreuz-a", perms), make_user("kreuz-b", perms)
    for _ in range(6):
        desks = [d["id"] for d in area(2)["desks"]]
        result = parallel(
            lambda: a.post("/api/bookings", json={"desk_id": desks[0], "date": in_days(6),
                                                  "for_username": user_b["username"]}),
            lambda: b.post("/api/bookings", json={"desk_id": desks[1], "date": in_days(6),
                                                  "for_username": user_a["username"]}))
        assert codes(result) == [201, 201], [r.text for r in result]


def test_deactivating_room_asks_and_cancels(admin, area):
    room = area()
    booking = admin.post("/api/bookings", json={"desk_id": room["desks"][0]["id"], "date": in_days(6)}).json()["id"]
    url = f"/api/admin/rooms/{room['id']}"
    payload = {"name": room["name"], "room_number": room["room_number"], "is_active": False}
    refused = admin.put(url, json=payload)
    assert refused.status_code == 409 and refused.json()["future_bookings"] == 1
    assert refused.json()["detail"].startswith("BESTAETIGUNG_ERFORDERLICH: ")
    assert admin.get(url).json()["is_active"] is True and _status(admin, booking) == "active"
    done = admin.put(url, json={**payload, "cancel_bookings": True})
    assert done.status_code == 200 and done.json()["cancelled_bookings"] == 1
    assert _status(admin, booking) == "cancelled"
    assert admin.put(url, json=payload).status_code == 200  # nichts mehr zu bestätigen


def test_deactivating_room_races_with_booking(admin, area):
    for _ in range(6):
        room = area()
        booked, changed = parallel(
            lambda: clone(admin).post("/api/bookings", json={"desk_id": room["desks"][0]["id"], "date": in_days(6)}),
            lambda: clone(admin).put(f"/api/admin/rooms/{room['id']}", json={
                "name": room["name"], "room_number": room["room_number"],
                "is_active": False, "cancel_bookings": True}))
        assert changed.status_code == 200 and booked.status_code in (201, 404), (booked.text, changed.text)
        if booked.status_code == 201:
            assert _status(admin, booked.json()["id"]) == "cancelled"


def test_import_of_inactive_room_cancels_and_reports(admin, area):
    room = area()
    booking = admin.post("/api/bookings", json={"desk_id": room["desks"][0]["id"], "date": in_days(6)}).json()["id"]
    data = _export_of(admin, room)
    data["rooms"][0]["is_active"] = False
    result = _import(admin, data)
    assert result.status_code == 200, result.text
    assert any(room["room_number"] in w and "1 künftige" in w for w in result.json()["warnings"])
    assert _status(admin, booking) == "cancelled"


# --- 6, 10: feldübergreifende Regeln und Import unter Last ----------------------------

def test_parallel_day_limits_stay_consistent(admin):
    try:
        for _ in range(8):
            admin.put("/api/admin/settings", json={"booking.day_start": 6, "booking.day_end": 20})
            result = parallel(
                lambda: clone(admin).put("/api/admin/settings", json={"booking.day_start": 15}),
                lambda: clone(admin).put("/api/admin/settings", json={"booking.day_end": 10}))
            assert codes(result) == [200, 422]
            values = admin.get("/api/admin/settings").json()
            assert values["booking.day_start"] < values["booking.day_end"]
    finally:
        admin.put("/api/admin/settings", json={"booking.day_start": 6, "booking.day_end": 20})


def test_parallel_imports_create_one_location(admin, test_room, suffix):
    data = _export_of(admin, test_room)
    for i in range(3):
        name = f"Ort-{suffix}-{i}"
        data["rooms"][0].update(location=name, floor="EG")
        result = parallel(*[lambda: _import(clone(admin), data) for _ in range(5)])
        assert codes(result) == [200] * 5, [r.text for r in result]
        found = [loc for loc in admin.get("/api/admin/locations").json() if loc["name"] == name]
        assert len(found) == 1 and len(found[0]["floors"]) == 1


# --- 8, 11: Randwerte -----------------------------------------------------------------

def test_extreme_values_are_rejected(admin, test_room):
    assert admin.get("/api/admin/bookings?start=2026-01-01&end=9999-12-31").status_code == 422
    assert admin.get("/api/admin/bookings?start=2026-01-01&end=9999-12-30").status_code == 200
    nested = b"[" * 200_000 + b"]" * 200_000
    assert _import_settings(admin, nested).status_code == 422
    assert admin.post("/api/admin/import", files={"file": ("r.json", nested)}).status_code == 422
    # 1e999 wird beim Lesen unendlich: ungültige Maße fallen auf den Standard zurück
    response = admin.put("/api/admin/settings", headers={"Content-Type": "application/json"},
                         data='{"editor.object_sizes": {"desk": {"w": 1e999, "h": 80}}}')
    assert response.status_code == 200, response.text
    sizes = admin.get("/api/admin/settings").json()["editor.object_sizes"]
    assert sizes["desk"] == {"w": 140, "h": 80}
    data = _export_of(admin, test_room)
    data["version"] = 1
    data["rooms"][0]["layout"]["elements"] = []
    for box in ({"y": -5000}, {"x": 50000, "w": 50000}):
        data["rooms"][0]["desks"] = [{"name": "x", **box}]
        response = _import(admin, data)
        assert response.status_code == 422 and test_room["room_number"] in response.json()["detail"]


def test_blank_names_are_rejected(admin, make_user, suffix):  # noqa: F811
    _, user, _ = make_user("leer", ["booking.create"])
    blank = "     "
    responses = [
        admin.post("/api/features", json={"title": blank}),
        admin.post("/api/bugreports", data={"title": blank}),
        admin.put(f"/api/admin/users/{user['id']}", json={"display_name": blank}),
        admin.post("/api/admin/users", json={"username": f"b-{suffix}", "display_name": blank, "password": PASSWORD}),
        admin.post("/api/admin/roles", json={"name": blank}),
        admin.post("/api/admin/rooms", json={"name": blank, "room_number": f"b-{suffix}"}),
        admin.post("/api/admin/locations", json={"name": blank}),
    ]
    assert codes(responses) == [422] * len(responses), [(r.status_code, r.text) for r in responses]



"""Tests: Fehlerkorrekturen 0.16 (Buchungsfolgen bei Benutzer-/Tischänderungen,
Validierungen, Import, Feedback-Uploads)."""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from conftest import Client


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _status(admin, booking_id: int) -> str:
    data = admin.get(f"/api/admin/bookings?start={in_days(0)}&end={in_days(20)}").json()
    return next(b for b in data["bookings"] if b["id"] == booking_id)["status"]


def test_external_name_must_not_be_blank(admin, test_room):
    response = admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(3), "full_day": True,
        "external_name": "   ",
    })
    assert response.status_code == 422


def test_deleting_user_cancels_future_bookings(admin, test_room, suffix):
    user = admin.post("/api/admin/users", json={
        "username": f"weg-{suffix}", "display_name": "Weg", "password": "Passwort-123!",
        "role_ids": [],
    }).json()
    booking = admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(6), "full_day": True,
        "for_username": user["username"],
    })
    assert booking.status_code == 201, booking.text
    assert admin.delete(f"/api/admin/users/{user['id']}").status_code == 200
    assert _status(admin, booking.json()["id"]) == "cancelled"


def test_deactivating_desk_cancels_bookings(admin, test_room):
    desk = test_room["desks"][1]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(7), "full_day": True,
    }).json()
    desks = [dict(d) for d in test_room["desks"]]
    desks[1]["is_active"] = False
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    assert any("storniert" in n for n in saved.json()["notices"])
    assert _status(admin, booking["id"]) == "cancelled"


def test_fixed_assignment_cancels_bookings_of_others(admin, normal_user, test_room):
    desk = test_room["desks"][0]
    other = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(8), "full_day": True,
    }).json()
    desks = [dict(d) for d in test_room["desks"]]
    desks[0]["assigned_username"] = normal_user["user"]["username"]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    assert _status(admin, other["id"]) == "cancelled"


def test_import_rejects_duplicate_desk_names(admin, suffix):
    data = {
        "format": "shared-desk-buchung/rooms", "version": 2, "parameters": [],
        "rooms": [{
            "name": "Dup", "room_number": f"DUP-{suffix}",
            "layout": {"width": 800, "height": 500, "elements": [
                {"id": "z", "type": "room", "x": 0, "y": 0, "w": 700, "h": 400}]},
            "desks": [{"name": "A", "x": 10, "y": 10}, {"name": "A", "x": 300, "y": 10}],
        }],
    }
    response = admin.post("/api/admin/import", files={
        "file": ("dup.json", io.BytesIO(json.dumps(data).encode()), "application/json")})
    assert response.status_code == 422
    assert "doppelte" in response.json()["detail"]


def test_import_rejects_invalid_desk_color(admin, suffix):
    data = {
        "format": "shared-desk-buchung/rooms", "version": 2, "parameters": [],
        "rooms": [{"name": "Farbe", "room_number": f"COL-{suffix}",
                   "desks": [{"name": "A", "color": "red;background:url(x)"}]}],
    }
    response = admin.post("/api/admin/import", files={
        "file": ("c.json", io.BytesIO(json.dumps(data).encode()), "application/json")})
    assert response.status_code == 422


def test_layout_rejects_invalid_element_color(admin, test_room):
    layout = json.loads(json.dumps(test_room["layout"]))
    layout["elements"][0]["color"] = "url(javascript:x)"
    response = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": test_room["desks"], "room_params": {},
    })
    assert response.status_code == 422


def test_bugreport_invalid_file_creates_nothing(normal_user, suffix):
    client = normal_user["client"]
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d494844520000000100000001080600000"
        "01f15c4890000000d49444154789c626001000000ffff030000060005"
        "57bfabd40000000049454e44ae426082")
    response = client.post("/api/bugreports", data={"title": f"Teil {suffix}"}, files=[
        ("files", ("ok.png", io.BytesIO(png), "image/png")),
        ("files", ("evil.html", io.BytesIO(b"<script>"), "text/html")),
    ])
    assert response.status_code == 422
    assert not any(r["title"] == f"Teil {suffix}" for r in client.get("/api/bugreports/mine").json())


def test_vote_twice_counts_once(admin, normal_user, suffix):
    feature = admin.post("/api/features", json={"title": f"Wunsch {suffix}"}).json()
    client = normal_user["client"]
    for _ in range(2):
        result = client.post(f"/api/features/{feature['id']}/vote")
        assert result.status_code == 200
    assert result.json()["votes"] == 1
    assert result.json()["my_vote"] is True
    admin.delete(f"/api/admin/features/{feature['id']}")


def test_api_403_has_security_headers(normal_user):
    response = normal_user["client"].get("/api/admin/users")
    assert response.status_code == 403
    assert "nosniff" in response.headers["X-Content-Type-Options"]
    # auch die CSRF-Ablehnung trägt die Header
    bare = Client()
    bare.session.cookies.update(normal_user["client"].session.cookies)
    bare.csrf = None
    response = bare.post("/api/presence", json={"present": False})
    assert response.status_code == 403
    assert "DENY" in response.headers["X-Frame-Options"]


# --- Zweite Prüfrunde 0.16 ---------------------------------------------------------

def test_role_add_permission_keeps_existing(admin, suffix):
    role = admin.post("/api/admin/roles", json={
        "name": f"Wachsend-{suffix}", "permissions": ["booking.create"]}).json()
    response = admin.put(f"/api/admin/roles/{role['id']}", json={
        "name": role["name"], "permissions": ["booking.create", "booking.others"]})
    assert response.status_code == 200, response.text
    assert response.json()["permissions"] == ["booking.create", "booking.others"]
    admin.delete(f"/api/admin/roles/{role['id']}")


def test_layout_swap_desk_names(admin, test_room):
    desks = [dict(d) for d in test_room["desks"]]
    first, second = desks[0]["name"], desks[1]["name"]
    desks[0]["name"], desks[1]["name"] = second, first
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {}})
    assert saved.status_code == 200, saved.text
    by_id = {d["id"]: d["name"] for d in saved.json()["desks"]}
    assert by_id[desks[0]["id"]] == second and by_id[desks[1]["id"]] == first
    desks[1]["name"] = desks[0]["name"]
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {}}).status_code == 422


def _clone(client: Client) -> Client:
    """Eigene HTTP-Session mit denselben Cookies (requests.Session ist nicht threadsicher)."""
    other = Client()
    other.session.cookies.update(client.session.cookies)
    other.csrf = client.csrf
    return other


def test_parallel_requests_complete(admin):
    """Viele gleichzeitige Requests (lesend und mit CSRF-Prüfung) laufen durch."""
    def call(i):
        client = _clone(admin)
        if i % 2:
            return client.get("/api/me").status_code
        return client.post("/api/presence", json={"present": False}).status_code
    with ThreadPoolExecutor(max_workers=50) as pool:
        codes = list(pool.map(call, range(100)))
    assert codes.count(200) == 100, codes


def test_cross_bookings_in_parallel_no_deadlock(admin, test_room, suffix):
    """A bucht für B und gleichzeitig B für A – darf nicht verklemmen (500)."""
    role = admin.post("/api/admin/roles", json={
        "name": f"Fremdbucher-{suffix}", "permissions": ["booking.create", "booking.others"]}).json()
    users, clients = [], []
    for name in ("a", "b"):
        user = admin.post("/api/admin/users", json={
            "username": f"kreuz{name}-{suffix}", "display_name": name, "password": "Passwort-123!",
            "role_ids": [role["id"]]}).json()
        client = Client()
        assert client.login(user["username"], "Passwort-123!").status_code == 200
        users.append(user)
        clients.append(client)
    desk_a, desk_b = (d["id"] for d in test_room["desks"])
    try:
        def book(args):
            day, who = args
            client = _clone(clients[who])
            return client.post("/api/bookings", json={
                "desk_id": desk_a if who == 0 else desk_b, "date": in_days(day), "full_day": True,
                "for_username": users[1 - who]["username"]}).status_code
        jobs = [(day, who) for day in range(1, 11) for who in (0, 1)]
        with ThreadPoolExecutor(max_workers=20) as pool:
            codes = list(pool.map(book, jobs))
        assert codes.count(201) == len(jobs), codes
    finally:
        for user in users:
            admin.delete(f"/api/admin/users/{user['id']}")
        admin.delete(f"/api/admin/roles/{role['id']}")


def test_deactivation_and_booking_in_parallel(admin, normal_user, test_room):
    """Deaktivieren und gleichzeitiges Buchen: Danach gibt es nie eine aktive
    Buchung am deaktivierten Tisch (Stornierung und Buchung überholen sich nicht)."""
    desks = [dict(d) for d in test_room["desks"]]
    url = f"/api/admin/rooms/{test_room['id']}/layout"

    def publish(active: bool) -> int:
        payload = [dict(d, is_active=active) if d["id"] == desks[0]["id"] else d for d in desks]
        return _clone(admin).put(url, json={
            "layout": test_room["layout"], "desks": payload, "room_params": {}}).status_code

    for day in (9, 10, 11):
        assert publish(True) == 200
        def book():
            return _clone(normal_user["client"]).post("/api/bookings", json={
                "desk_id": desks[0]["id"], "date": in_days(day), "full_day": True}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            booked, published = pool.submit(book), pool.submit(publish, False)
            assert published.result() == 200
            assert booked.result() in (201, 404)
        data = admin.get(f"/api/admin/bookings?start={in_days(0)}&end={in_days(20)}").json()
        assert not [b for b in data["bookings"]
                    if b["desk_name"] == desks[0]["name"] and b["status"] == "active"]
    assert publish(True) == 200


def test_import_assignment_cancels_and_clears_draft(admin, normal_user, test_room):
    booking = admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(12), "full_day": True}).json()
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/draft", json={
        "layout": test_room["layout"], "desks": test_room["desks"], "room_params": {}}).status_code == 200
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == test_room["room_number"]]
    desk = next(d for d in export["rooms"][0]["desks"] if d["name"] == test_room["desks"][0]["name"])
    desk["assigned_username"] = normal_user["user"]["username"]
    result = admin.post("/api/admin/import", files={
        "file": ("r.json", io.BytesIO(json.dumps(export).encode()), "application/json")})
    assert result.status_code == 200, result.text
    assert _status(admin, booking["id"]) == "cancelled"
    assert admin.get(f"/api/admin/rooms/{test_room['id']}").json()["has_draft"] is False


def test_editor_config_for_room_admins(admin, suffix):
    role = admin.post("/api/admin/roles", json={
        "name": f"Raumadmin-{suffix}", "permissions": ["admin.rooms"]}).json()
    user = admin.post("/api/admin/users", json={
        "username": f"raum-{suffix}", "display_name": "Raum", "password": "Passwort-123!",
        "role_ids": [role["id"]]}).json()
    client = Client()
    try:
        assert client.login(user["username"], "Passwort-123!").status_code == 200
        assert client.get("/api/admin/settings").status_code == 403
        data = client.get("/api/admin/editor-config").json()
        assert any(p["name"] == "Webcam" for p in data["parameters"])
        assert set(data["settings"]) == {"editor.object_sizes", "editor.label_style",
                                         "editor.room_text_styles", "editor.object_hover"}
    finally:
        admin.delete(f"/api/admin/users/{user['id']}")
        admin.delete(f"/api/admin/roles/{role['id']}")

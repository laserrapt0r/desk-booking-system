"""Tests: Härtung nach der Sicherheitsprüfung (0.16) – sicherheitskritische
Einstellungen nur für Volladmins, Passwortwechsel, Rollen, Geometrie-Grenzen,
Eingabegrenzen und Drosselungen."""
import io
import json
from datetime import date, timedelta

from conftest import Client, clear_login_failures


def _role_user(admin, suffix, name, perms):
    role = admin.post("/api/admin/roles", json={"name": f"{name}-{suffix}", "permissions": perms})
    assert role.status_code == 201, role.text
    role = role.json()
    user = admin.post("/api/admin/users", json={
        "username": f"{name.lower()}-{suffix}", "display_name": name,
        "password": "Passwort-123!", "role_ids": [role["id"]],
    })
    assert user.status_code == 201, user.text
    client = Client()
    assert client.login(f"{name.lower()}-{suffix}", "Passwort-123!").status_code == 200
    return role, user.json(), client


def _cleanup(admin, role, user):
    admin.delete(f"/api/admin/users/{user['id']}")
    admin.delete(f"/api/admin/roles/{role['id']}")


# --- H1/H2: sicherheitskritische Einstellungen ------------------------------------

def test_settings_admin_cannot_change_security_critical_settings(admin, suffix):
    role, user, client = _role_user(admin, suffix, "Einstellungen", ["admin.settings"])
    try:
        current = client.get("/api/admin/settings").json()
        for change in (
            {"ldap.host": "angreifer.example"},
            {"ldap.enabled": not current["ldap.enabled"]},
            {"kerberos.realm": "ANGREIFER.EXAMPLE"},
            {"mail.host": "smtp.angreifer.example"},
            {"mail.port": 2525 if current["mail.port"] != 2525 else 2526},
            {"app.base_url": "https://angreifer.example"},
            {"security.cookie_secure": not current["security.cookie_secure"]},
        ):
            response = client.put("/api/admin/settings", json=change)
            assert response.status_code == 403, (change, response.text)
            assert "Volladministrator" in response.json()["detail"]
        # Unveränderte Werte im Payload sind erlaubt, unkritische Änderungen auch
        unchanged = {k: current[k] for k in ("ldap.host", "mail.host", "app.base_url",
                                            "security.cookie_secure")}
        response = client.put("/api/admin/settings", json={**unchanged, "booking.horizon_days": 28})
        assert response.status_code == 200, response.text
        # Import gilt genauso
        export = client.get("/api/admin/settings/export").json()
        export["settings"]["ldap.host"] = "angreifer.example"
        response = client.post("/api/admin/settings/import", files={
            "file": ("s.json", io.BytesIO(json.dumps(export).encode()), "application/json")})
        assert response.status_code == 403
        # Verbindungstests und Zertifikate/Keytab nur für Volladmins
        assert client.post("/api/admin/ldap/test", json={}).status_code == 403
        assert client.post("/api/admin/mail/test", json={"to": "a@example.com"}).status_code == 403
        assert client.delete("/api/admin/kerberos/keytab").status_code == 403
        assert client.delete("/api/admin/mail/cert").status_code == 403
        assert client.post("/api/admin/mail/cert", files={
            "cert": ("c.pem", io.BytesIO(b"x"), "application/x-pem-file"),
            "key": ("k.pem", io.BytesIO(b"x"), "application/x-pem-file")}).status_code == 403
        assert admin.get("/api/admin/settings").json()["ldap.host"] == current["ldap.host"]
    finally:
        _cleanup(admin, role, user)


def test_connection_tests_hide_raw_network_errors(admin):
    response = admin.post("/api/admin/ldap/test", json={
        "ldap.host": "127.0.0.1", "ldap.port": 1, "ldap.bind_password": "neu"})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert "127.0.0.1" not in body["message"] and "Errno" not in body["message"]


# --- M1: Passwortwechsel -----------------------------------------------------------

def test_password_change_requires_different_password(normal_user):
    password = normal_user["password"]
    response = normal_user["client"].post("/api/me/password", json={
        "current_password": password, "new_password": password})
    assert response.status_code == 422
    assert "unterscheiden" in response.json()["detail"]


def test_password_change_failures_are_throttled(normal_user):
    client = normal_user["client"]
    for _ in range(10):
        assert client.post("/api/me/password", json={
            "current_password": "falsch-falsch", "new_password": "Neues-Passwort-1!"}).status_code == 403
    response = client.post("/api/me/password", json={
        "current_password": normal_user["password"], "new_password": "Neues-Passwort-1!"})
    assert response.status_code == 429


# --- M2: Sperre je Name und Adresse ------------------------------------------------

def test_lockout_of_one_name_does_not_block_other_names(normal_user, suffix):
    clear_login_failures()
    try:
        for _ in range(10):
            assert Client().login(f"gibtsnicht-{suffix}", "falsch").status_code == 401
        assert Client().login(f"gibtsnicht-{suffix}", "falsch").status_code == 429
        assert Client().login(normal_user["user"]["username"], normal_user["password"]).status_code == 200
    finally:
        clear_login_failures()


# --- M3: Rollen ---------------------------------------------------------------------

def test_role_rename_requires_its_admin_rights(admin, suffix):
    rooms_role = admin.post("/api/admin/roles", json={
        "name": f"Raumrolle-{suffix}", "permissions": ["admin.rooms"]}).json()
    plain_role = admin.post("/api/admin/roles", json={
        "name": f"Schlicht-{suffix}", "permissions": ["booking.create"]}).json()
    role, user, client = _role_user(admin, suffix, "Benutzerverw", ["admin.users"])
    try:
        response = client.put(f"/api/admin/roles/{rooms_role['id']}", json={
            "name": f"Umbenannt-{suffix}", "permissions": ["admin.rooms"]})
        assert response.status_code == 403
        response = client.put(f"/api/admin/roles/{plain_role['id']}", json={
            "name": f"Schlicht2-{suffix}", "permissions": ["booking.create"]})
        assert response.status_code == 200, response.text
    finally:
        _cleanup(admin, role, user)
        admin.delete(f"/api/admin/roles/{rooms_role['id']}")
        admin.delete(f"/api/admin/roles/{plain_role['id']}")


def test_default_role_cannot_be_deleted_or_renamed(admin, suffix):
    role = admin.post("/api/admin/roles", json={
        "name": f"Standard-{suffix}", "permissions": ["booking.create"]}).json()
    assert admin.put("/api/admin/settings", json={"ldap.default_role": role["name"]}).status_code == 200
    try:
        response = admin.put(f"/api/admin/roles/{role['id']}", json={
            "name": f"Anders-{suffix}", "permissions": ["booking.create"]})
        assert response.status_code == 409
        assert admin.delete(f"/api/admin/roles/{role['id']}").status_code == 409
    finally:
        admin.put("/api/admin/settings", json={"ldap.default_role": "Benutzer"})
        assert admin.delete(f"/api/admin/roles/{role['id']}").status_code == 200


# --- M6: Geometrie-Grenzen ------------------------------------------------------------

def _layout_payload(test_room):
    return {
        "layout": json.loads(json.dumps(test_room["layout"])),
        "desks": json.loads(json.dumps(test_room["desks"])),
        "room_params": {},
    }


def test_layout_rejects_non_finite_and_huge_values(admin, test_room):
    url = f"/api/admin/rooms/{test_room['id']}/layout"
    for mutate in (
        lambda p: p["desks"][0].update(x=float("nan")),
        lambda p: p["desks"][0].update(w=float("inf")),
        lambda p: p["desks"][0].update(rotation=1e12),
        lambda p: p["layout"]["elements"][0].update(x=float("-inf")),
        lambda p: p["layout"]["elements"][0].update(w=1e9),
        lambda p: p["layout"]["elements"].extend([{"type": "zone"}] * 5001),
    ):
        payload = _layout_payload(test_room)
        mutate(payload)
        # json.dumps schreibt NaN/Infinity als JS-Literale (so wie ein Angreifer)
        response = admin.put(url, data=json.dumps(payload),
                             headers={"Content-Type": "application/json"})
        assert response.status_code == 422, response.text[:200]
        draft = admin.put(f"/api/admin/rooms/{test_room['id']}/draft", data=json.dumps(payload),
                          headers={"Content-Type": "application/json"})
        assert draft.status_code == 422
    # Der Raum bleibt für alle lesbar
    assert admin.get("/api/rooms").status_code == 200


def test_import_rejects_non_finite_values(admin, suffix):
    for desk in ({"name": "A", "x": "inf"}, {"name": "A", "y": "NaN"}, {"name": "A", "w": -5}):
        data = {
            "format": "shared-desk-buchung/rooms", "version": 2, "parameters": [],
            "rooms": [{"name": "Inf", "room_number": f"INF-{suffix}", "desks": [desk]}],
        }
        response = admin.post("/api/admin/import", files={
            "file": ("i.json", io.BytesIO(json.dumps(data).encode()), "application/json")})
        assert response.status_code == 422, (desk, response.text[:200])


# --- Niedrig: Eingabegrenzen, Rechte, Drosselungen ----------------------------------

def test_login_and_reset_reject_overlong_or_nul_names():
    assert Client().login("x" * 201, "egal").status_code == 422
    assert Client().login("ad\x00min", "egal").status_code == 422
    client = Client()
    assert client.post("/auth/password-reset/request",
                       json={"username_or_email": "a\x00b"}).status_code == 422
    assert client.post("/auth/password-reset/request",
                       json={"username_or_email": "x" * 201}).status_code == 422


def test_booking_admin_rights_need_admin_rooms(admin, suffix, test_room):
    role, user, client = _role_user(admin, suffix, "Nureinst", ["admin.settings", "booking.create"])
    desk = test_room["desks"][0]
    day = (date.today() + timedelta(days=9)).isoformat()
    booking = admin.post("/api/bookings", json={"desk_id": desk["id"], "date": day, "full_day": True})
    assert booking.status_code in (200, 201), booking.text
    booking_id = booking.json()["id"]
    try:
        assert admin.put("/api/admin/settings", json={"booking.show_booker": False}).status_code == 200
        data = client.get(f"/api/availability?date={day}&room_id={test_room['id']}").json()
        entry = data["bookings"][str(desk["id"])][0]
        assert entry["booked_for"] is None and entry["can_cancel"] is False
        assert client.delete(f"/api/bookings/{booking_id}").status_code == 403
    finally:
        admin.put("/api/admin/settings", json={"booking.show_booker": True})
        admin.delete(f"/api/bookings/{booking_id}")
        _cleanup(admin, role, user)


def test_bugreports_are_limited_per_day(admin, normal_user):
    client = normal_user["client"]
    created = []
    try:
        for i in range(20):
            response = client.post("/api/bugreports", data={"title": f"Meldung {i}"})
            assert response.status_code == 201, response.text
            created.append(response.json()["id"])
        response = client.post("/api/bugreports", data={"title": "Eine zu viel"})
        assert response.status_code == 429
    finally:
        for report_id in created:
            admin.delete(f"/api/admin/bugreports/{report_id}")

"""Tests: Anmeldung, Sitzung, CSRF, Passwortänderung, Brute-Force-Schutz."""
import requests

from conftest import BASE, Client, clear_login_failures


def test_health():
    data = requests.get(f"{BASE}/api/health", timeout=10).json()
    assert data["status"] == "ok"
    assert data["app"] == "Shared-Desk-Buchung"


def test_auth_methods_public():
    data = requests.get(f"{BASE}/auth/methods", timeout=10).json()
    assert "ldap" in data and "kerberos" in data
    assert data["app_name"] == "Shared-Desk-Buchung"


def test_login_wrong_password():
    client = Client()
    response = client.login("admin", "definitiv-falsch")
    assert response.status_code == 401
    # Neutrale Fehlermeldung (keine User-Enumeration)
    assert "Benutzername und Passwort" in response.json()["detail"]


def test_login_unknown_user_same_message():
    client = Client()
    r1 = client.login("gibtesnicht-xyz", "x")
    r2 = client.login("admin", "falsch")
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"]


def test_me_requires_session():
    assert requests.get(f"{BASE}/api/me", timeout=10).status_code == 401


def test_login_logout_flow(admin):
    client = Client()
    response = client.login("admin", __import__("conftest").ADMIN_PASSWORD)
    assert response.status_code == 200
    payload = response.json()
    assert payload["user"]["username"] == "admin"
    assert payload["user"]["is_admin"] is True
    assert payload["csrf"]
    me = client.get("/api/me")
    assert me.status_code == 200
    assert 12 * 3600 - 120 < me.json()["session_seconds"] <= 12 * 3600  # für den Hinweis auf das Sitzungsende
    assert client.post("/auth/logout").status_code == 200
    # Session ist serverseitig invalidiert
    assert client.get("/api/me").status_code == 401


def test_session_cookie_flags():
    client = Client()
    response = client.login("admin", __import__("conftest").ADMIN_PASSWORD)
    set_cookie = response.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie or "SameSite=Lax" in set_cookie
    client.post("/auth/logout")


def test_csrf_required_for_mutations(admin, test_room):
    desk = test_room["desks"][0]
    bare = requests.Session()
    bare.cookies.update(admin.session.cookies)
    response = bare.post(
        f"{BASE}/api/bookings",
        json={"desk_id": desk["id"], "date": "2099-01-01", "full_day": True},
        timeout=10,
    )
    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]


def test_password_change_own(normal_user):
    client = normal_user["client"]
    username = normal_user["user"]["username"]
    old = normal_user["password"]
    new = old + "Neu9!"

    # Falsches aktuelles Passwort wird abgelehnt
    response = client.post(
        "/api/me/password", json={"current_password": "falsch-falsch", "new_password": new}
    )
    assert response.status_code == 403

    assert client.post(
        "/api/me/password", json={"current_password": old, "new_password": new}
    ).status_code == 200

    # Altes Passwort ungültig, neues gültig
    assert Client().login(username, old).status_code == 401
    assert Client().login(username, new).status_code == 200


def test_password_min_length(normal_user):
    response = normal_user["client"].post(
        "/api/me/password",
        json={"current_password": normal_user["password"], "new_password": "kurz"},
    )
    assert response.status_code == 422


def test_admin_can_reset_user_password(admin, normal_user):
    user = normal_user["user"]
    new_password = "VomAdminGesetzt1!"
    response = admin.put(f"/api/admin/users/{user['id']}", json={"password": new_password})
    assert response.status_code == 200
    assert Client().login(user["username"], new_password).status_code == 200


def test_bruteforce_lockout():
    clear_login_failures()
    for _ in range(10):
        assert Client().login("brute-test-user", "falsch").status_code == 401
    response = Client().login("brute-test-user", "falsch")
    assert response.status_code == 429
    assert "Fehlversuche" in response.json()["detail"]
    clear_login_failures()

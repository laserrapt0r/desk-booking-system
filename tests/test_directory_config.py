"""Tests: LDAP-/SSO-Konfiguration ohne echtes Verzeichnis (mit: tests/integration/)."""
import io
from datetime import date, timedelta

import requests
from conftest import BASE


def test_unknown_default_role_rejected(admin):
    for name in ("Gibt-es-nicht", ""):
        response = admin.put("/api/admin/settings", json={"ldap.default_role": name})
        assert response.status_code == 422, name
    assert admin.get("/api/admin/settings").json()["ldap.default_role"] == "Benutzer"


def test_invalid_keytab_rejected(admin):
    response = admin.post("/api/admin/kerberos/keytab", files={"file": ("k", io.BytesIO(b"keine Keytab"))})
    assert response.status_code == 422
    assert admin.get("/api/admin/settings").json()["kerberos.keytab_present"] is False


def test_sso_error_page_links_to_login():
    response = requests.get(f"{BASE}/auth/sso", timeout=10)
    assert response.status_code == 404
    assert response.headers["Content-Type"].startswith("text/html")
    assert 'href="/login.html"' in response.text and "<script" not in response.text


def test_inactive_account_not_bookable(admin, normal_user, test_room):
    """Deaktivierte Konten: keine Buchung, keine neue feste Zuweisung – eine
    bestehende Zuweisung blockiert das Speichern des Bereichs aber nicht."""
    user, (first, second) = normal_user["user"], test_room["desks"]

    def save(*assigned):
        desks = [{**desk, "assigned_username": name} for desk, name in zip((first, second), assigned)]
        return admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
            "layout": test_room["layout"], "desks": desks, "room_params": {}})
    assert save(user["username"], "").status_code == 200
    assert admin.put(f"/api/admin/users/{user['id']}", json={"is_active": False}).status_code == 200
    assert save(user["username"], "").status_code == 200
    assert save(user["username"], user["username"]).status_code == 409
    response = admin.post("/api/bookings", json={
        "desk_id": second["id"], "date": (date.today() + timedelta(days=3)).isoformat(),
        "for_username": user["username"]})
    assert response.status_code == 409, response.text
    assert save("", "").status_code == 200

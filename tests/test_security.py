"""Tests: Sicherheitskorrekturen 0.16 (Sitzungen, Rechte-Eskalation, LDAP-Test,
Einstellungsvalidierung, Passwort-Reset ohne Basis-URL)."""
import io
import json
from concurrent.futures import ThreadPoolExecutor

import requests

from conftest import BASE, Client


def _create_user(admin, suffix, name, role_ids, password="Passwort-123!"):
    created = admin.post("/api/admin/users", json={
        "username": f"{name}-{suffix}", "display_name": name, "password": password,
        "role_ids": role_ids,
    })
    assert created.status_code == 201, created.text
    return created.json()


# --- Sitzungen nach Passwortwechsel --------------------------------------------------

def test_password_change_revokes_other_sessions(normal_user):
    username = normal_user["user"]["username"]
    old = normal_user["password"]
    other = Client()
    assert other.login(username, old).status_code == 200
    current = normal_user["client"]
    new = old + "Neu9!"
    assert current.post("/api/me/password",
                        json={"current_password": old, "new_password": new}).status_code == 200
    # Die aktuelle Sitzung bleibt, die andere ist beendet
    assert current.get("/api/me").status_code == 200
    assert other.get("/api/me").status_code == 401


def test_admin_password_reset_revokes_sessions(admin, normal_user):
    client = normal_user["client"]
    assert client.get("/api/me").status_code == 200
    user_id = normal_user["user"]["id"]
    assert admin.put(f"/api/admin/users/{user_id}",
                     json={"password": "VomAdminGesetzt1!"}).status_code == 200
    assert client.get("/api/me").status_code == 401
    # Der Admin selbst bleibt angemeldet
    assert admin.get("/api/me").status_code == 200


# --- Rechte-Eskalation -----------------------------------------------------------------

def test_user_admin_cannot_escalate(admin, suffix):
    role = admin.post("/api/admin/roles", json={
        "name": f"Benutzerverwaltung-{suffix}", "permissions": ["admin.users"],
    }).json()
    user = _create_user(admin, suffix, "uadmin", [role["id"]])
    client = Client()
    assert client.login(user["username"], "Passwort-123!").status_code == 200
    try:
        # Rolle mit Rechten, die der Handelnde nicht hat → 403
        assert client.post("/api/admin/roles", json={
            "name": f"Mehr-{suffix}", "permissions": ["admin.settings"],
        }).status_code == 403
        # Eigene Rechte dürfen vergeben werden
        own = client.post("/api/admin/roles", json={
            "name": f"Gleich-{suffix}", "permissions": ["admin.users"],
        })
        assert own.status_code == 201
        # Bestehende Rolle nicht um fremde Rechte erweitern
        assert client.put(f"/api/admin/roles/{own.json()['id']}", json={
            "name": f"Gleich-{suffix}", "permissions": ["admin.users", "admin.rooms"],
        }).status_code == 403
        # Sich selbst die Administrator-Rolle zuweisen → 403
        roles = admin.get("/api/admin/roles").json()["roles"]
        admin_role = next(r for r in roles if r["name"] == "Administrator")
        assert client.put(f"/api/admin/users/{user['id']}", json={
            "role_ids": [role["id"], admin_role["id"]],
        }).status_code == 403
        # Passwort eines Volladmins zurücksetzen → 403
        me = admin.get("/api/me").json()["user"]
        assert client.put(f"/api/admin/users/{me['id']}",
                          json={"password": "Uebernahme-123!"}).status_code == 403
        # AD-Gruppe auf die Administrator-Rolle abbilden → 403
        assert client.post("/api/admin/ad-mappings", json={
            "group_dn": f"CN=X-{suffix}", "role_id": admin_role["id"],
        }).status_code == 403
        admin.delete(f"/api/admin/roles/{own.json()['id']}")
    finally:
        admin.delete(f"/api/admin/users/{user['id']}")
        admin.delete(f"/api/admin/roles/{role['id']}")


def test_system_roles_not_renamed_or_reduced(admin):
    roles = admin.get("/api/admin/roles").json()["roles"]
    role = next(r for r in roles if r["name"] == "Benutzer")
    assert admin.put(f"/api/admin/roles/{role['id']}", json={
        "name": "Umbenannt", "description": role["description"], "permissions": role["permissions"],
    }).status_code == 400
    assert admin.put(f"/api/admin/roles/{role['id']}", json={
        "name": role["name"], "description": role["description"], "permissions": [],
    }).status_code == 400
    # Beschreibung ändern bleibt erlaubt
    assert admin.put(f"/api/admin/roles/{role['id']}", json={
        "name": role["name"], "description": role["description"], "permissions": role["permissions"],
    }).status_code == 200


# --- LDAP-Test darf gespeichertes Passwort nicht an fremde Server senden -------------

def test_ldap_test_requires_password_for_changed_target(admin):
    assert admin.put("/api/admin/settings", json={
        "ldap.host": "ldap.intern.example", "ldap.bind_password": "geheim123",
    }).status_code == 200
    try:
        response = admin.post("/api/admin/ldap/test", json={"ldap.host": "angreifer.example"})
        assert response.status_code == 422
        assert "Bind-Passwort" in response.json()["detail"]
        assert admin.post("/api/admin/ldap/test", json={
            "ldap.host": "ldap.intern.example", "ldap.use_ssl": False,
        }).status_code == 200
        # Mit neu eingegebenem Passwort ist der Test erlaubt (scheitert nur an der Verbindung)
        response = admin.post("/api/admin/ldap/test", json={
            "ldap.host": "127.0.0.1", "ldap.port": 1, "ldap.bind_password": "neu",
        })
        assert response.status_code == 200
        assert response.json()["ok"] is False
    finally:
        admin.put("/api/admin/settings", json={"ldap.host": ""})


# --- Einstellungen: Typen und Wertebereiche ----------------------------------------------

def test_settings_validation(admin):
    try:
        # Strings werden als Wahrheitswert geparst (bool("false") wäre True)
        assert admin.put("/api/admin/settings", json={"booking.show_booker": "false"}).status_code == 200
        assert admin.get("/api/admin/settings").json()["booking.show_booker"] is False
        assert admin.put("/api/admin/settings", json={"booking.show_booker": "vielleicht"}).status_code == 422
        assert admin.put("/api/admin/settings", json={"booking.horizon_days": 0}).status_code == 422
        assert admin.put("/api/admin/settings", json={"booking.limit_self_per_day": -1}).status_code == 422
        assert admin.put("/api/admin/settings", json={"mail.security": "tls-bitte"}).status_code == 422
        assert admin.put("/api/admin/settings", json={
            "booking.day_start": 18, "booking.day_end": 8,
        }).status_code == 422
        assert admin.get("/api/admin/settings").json()["booking.day_start"] == 6
        # Farben nur als #rrggbb
        admin.put("/api/admin/settings", json={"editor.label_style": {"color": "red;x"}})
        assert admin.get("/api/admin/settings").json()["editor.label_style"]["color"].startswith("#")
        # Basis-URL nur als http(s)-URL
        assert admin.put("/api/admin/settings", json={"app.base_url": "javascript:alert(1)"}).status_code == 422
        assert admin.put("/api/admin/settings", json={"app.base_url": "https://buchung.example"}).status_code == 200
    finally:
        admin.put("/api/admin/settings", json={
            "booking.show_booker": True, "app.base_url": "",
            "editor.label_style": {"color": "#334155"},
        })


def test_settings_import_rejects_non_object(admin):
    for payload in ([1, 2], {"format": "shared-desk-buchung/settings", "settings": [1]}):
        upload = io.BytesIO(json.dumps(payload).encode())
        response = admin.post("/api/admin/settings/import",
                              files={"file": ("x.json", upload, "application/json")})
        assert response.status_code == 422, response.text


def test_password_reset_without_base_url_is_generic(admin, suffix):
    """Ohne konfigurierte Basis-URL wird kein Link versendet; die Antwort bleibt
    generisch. Ein gefälschter Origin-Header hat keinen Einfluss."""
    user = _create_user(admin, suffix, "reset", [])
    admin.put(f"/api/admin/users/{user['id']}", json={"email": f"reset-{suffix}@example.com"})
    try:
        response = requests.post(f"{BASE}/auth/password-reset/request",
                                 json={"username_or_email": user["username"]},
                                 headers={"Origin": "https://angreifer.example"}, timeout=10)
        assert response.status_code == 200
        assert "Falls ein passendes" in response.json()["message"]
    finally:
        admin.delete(f"/api/admin/users/{user['id']}")


# --- Zweite Prüfrunde 0.16 ---------------------------------------------------------

def test_saving_new_target_requires_password(admin):
    """Gespeicherte Passwörter werden nicht an ein per PUT/Import geändertes Ziel übertragen."""
    assert admin.put("/api/admin/settings", json={
        "ldap.host": "ldap.intern.example", "ldap.bind_password": "geheim123",
        "mail.host": "smtp.intern.example", "mail.password": "mailgeheim",
    }).status_code == 200
    try:
        response = admin.put("/api/admin/settings", json={"ldap.host": "angreifer.example"})
        assert response.status_code == 422
        assert "erneut eingeben" in response.json()["detail"]
        assert admin.put("/api/admin/settings", json={"ldap.use_ssl": True}).status_code == 422
        assert admin.put("/api/admin/settings", json={"mail.host": "angreifer.example"}).status_code == 422
        assert admin.put("/api/admin/settings", json={"mail.security": "none"}).status_code == 422
        export = admin.get("/api/admin/settings/export").json()
        export["settings"]["mail.host"] = "angreifer.example"
        response = admin.post("/api/admin/settings/import", files={
            "file": ("e.json", io.BytesIO(json.dumps(export).encode()), "application/json")})
        # Der Import gelingt, das gespeicherte Passwort ist danach aber gelöscht
        assert response.status_code == 200 and response.json()["cleared"] == ["Passwort des Mailservers"]
        stand = admin.get("/api/admin/settings").json()
        assert not stand["mail.password.is_set"] and stand["ldap.bind_password.is_set"]
        # Mit neu eingegebenem Passwort erlaubt; unveränderte Werte ebenfalls
        assert admin.put("/api/admin/settings", json={
            "mail.host": "smtp2.intern.example", "mail.password": "neu"}).status_code == 200
        assert admin.put("/api/admin/settings", json={
            "ldap.host": "ldap.intern.example", "ldap.port": 389}).status_code == 200
    finally:
        assert admin.put("/api/admin/settings", json={"ldap.host": "", "mail.host": ""}).status_code == 200


def test_default_role_requires_own_rights(admin, suffix):
    role = admin.post("/api/admin/roles", json={
        "name": f"Einstellungen-{suffix}", "permissions": ["admin.settings"]}).json()
    user = _create_user(admin, suffix, "einst", [role["id"]])
    client = Client()
    try:
        assert client.login(user["username"], "Passwort-123!").status_code == 200
        # ldap.* ist sicherheitskritisch: nur Volladmins dürfen die Standardrolle ändern
        assert client.put("/api/admin/settings",
                          json={"ldap.default_role": "Administrator"}).status_code == 403
        assert client.put("/api/admin/settings",
                          json={"ldap.default_role": "Buchungsverwalter"}).status_code == 403
        assert admin.put("/api/admin/settings",
                         json={"ldap.default_role": "Buchungsverwalter"}).status_code == 200
    finally:
        admin.put("/api/admin/settings", json={"ldap.default_role": "Benutzer"})
        admin.delete(f"/api/admin/users/{user['id']}")
        admin.delete(f"/api/admin/roles/{role['id']}")


def test_user_admin_can_manage_plain_users(admin, suffix):
    """Reine Benutzerverwalter dürfen normale Benutzer verwalten und 'Benutzer' vergeben."""
    role = admin.post("/api/admin/roles", json={
        "name": f"Nurbenutzer-{suffix}", "permissions": ["admin.users"]}).json()
    manager = _create_user(admin, suffix, "verw", [role["id"]])
    client = Client()
    try:
        assert client.login(manager["username"], "Passwort-123!").status_code == 200
        roles = admin.get("/api/admin/roles").json()["roles"]
        plain_role = next(r for r in roles if r["name"] == "Benutzer")
        created = client.post("/api/admin/users", json={
            "username": f"plain-{suffix}", "display_name": "Plain", "password": "Passwort-123!",
            "role_ids": [plain_role["id"]]})
        assert created.status_code == 201, created.text
        assert client.put(f"/api/admin/users/{created.json()['id']}",
                          json={"password": "Neues-Pw-123!"}).status_code == 200
        assert client.delete(f"/api/admin/users/{created.json()['id']}").status_code == 200
    finally:
        admin.delete(f"/api/admin/users/{manager['id']}")
        admin.delete(f"/api/admin/roles/{role['id']}")


def test_reset_requests_do_not_lock_login(normal_user):
    """Reset-Anfragen werden gedrosselt, sperren aber nie den Login des Kontos."""
    username = normal_user["user"]["username"]
    messages = set()
    for _ in range(12):
        response = requests.post(f"{BASE}/auth/password-reset/request",
                                 json={"username_or_email": username}, timeout=10)
        assert response.status_code == 200
        messages.add(response.json()["message"])
    assert len(messages) == 1
    assert Client().login(username, normal_user["password"]).status_code == 200


def test_zz_parallel_failed_logins_do_not_hang():
    """Viele gleichzeitige Fehl-Logins dürfen den Verbindungspool nicht blockieren.
    Läuft bewusst zuletzt (Name), weil die IP-Zählung danach ausgeschöpft sein kann."""
    def attempt(i):
        return Client().login(f"parallel-falsch-{i}", "falsch").status_code
    with ThreadPoolExecutor(max_workers=25) as pool:
        codes = list(pool.map(attempt, range(25)))
    assert set(codes) <= {401, 429}, codes
    assert requests.get(f"{BASE}/api/health", timeout=10).status_code == 200

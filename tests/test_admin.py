"""Tests: Benutzer-, Rollen-, Mapping-, Parameter- und Einstellungs-Verwaltung."""
from conftest import Client


def test_admin_requires_permission(normal_user):
    client = normal_user["client"]
    for path in ("/api/admin/users", "/api/admin/roles", "/api/admin/rooms",
                 "/api/admin/parameters", "/api/admin/settings", "/api/admin/ad-mappings"):
        assert client.get(path).status_code == 403, path


def test_user_crud(admin, suffix):
    # Anlegen
    created = admin.post("/api/admin/users", json={
        "username": f"crud-{suffix}", "display_name": "CRUD Test",
        "password": "Passwort-123!", "role_ids": [],
    })
    assert created.status_code == 201
    user = created.json()
    # Doppelter Benutzername
    assert admin.post("/api/admin/users", json={
        "username": f"crud-{suffix}", "display_name": "X", "password": "Passwort-123!",
    }).status_code == 409
    # Zu kurzes Passwort
    assert admin.post("/api/admin/users", json={
        "username": f"crud2-{suffix}", "display_name": "X", "password": "kurz",
    }).status_code == 422
    # Bearbeiten: deaktivieren
    updated = admin.put(f"/api/admin/users/{user['id']}", json={"is_active": False}).json()
    assert updated["is_active"] is False
    assert Client().login(f"crud-{suffix}", "Passwort-123!").status_code == 401
    # Löschen
    assert admin.delete(f"/api/admin/users/{user['id']}").status_code == 200
    assert admin.delete(f"/api/admin/users/{user['id']}").status_code == 404


def test_admin_cannot_delete_or_deactivate_self(admin):
    me = admin.get("/api/me").json()["user"]
    assert admin.delete(f"/api/admin/users/{me['id']}").status_code == 400
    assert admin.put(f"/api/admin/users/{me['id']}", json={"is_active": False}).status_code == 400


def test_role_crud_and_permission_enforcement(admin, suffix):
    data = admin.get("/api/admin/roles").json()
    assert "booking.create" in data["catalog"]

    created = admin.post("/api/admin/roles", json={
        "name": f"Testrolle-{suffix}", "description": "Nur buchen",
        "permissions": ["booking.create"],
    })
    assert created.status_code == 201
    role = created.json()

    # Unbekannte Berechtigung wird abgelehnt
    assert admin.post("/api/admin/roles", json={
        "name": f"Kaputt-{suffix}", "permissions": ["gibtes.nicht"],
    }).status_code == 422

    # Benutzer mit dieser Rolle darf buchen, aber nicht administrieren
    user = admin.post("/api/admin/users", json={
        "username": f"rolle-{suffix}", "display_name": "Rollentest",
        "password": "Passwort-123!", "role_ids": [role["id"]],
    }).json()
    client = Client()
    assert client.login(user["username"], "Passwort-123!").status_code == 200
    assert client.get("/api/rooms").status_code == 200
    assert client.get("/api/admin/users").status_code == 403

    # Rolle ändern: Berechtigung entziehen
    assert admin.put(f"/api/admin/roles/{role['id']}", json={
        "name": role["name"], "description": "", "permissions": [],
    }).status_code == 200
    client2 = Client()
    client2.login(user["username"], "Passwort-123!")
    me = client2.get("/api/me").json()["user"]
    assert me["permissions"] == []

    admin.delete(f"/api/admin/users/{user['id']}")
    assert admin.delete(f"/api/admin/roles/{role['id']}").status_code == 200


def test_system_roles_protected(admin):
    roles = admin.get("/api/admin/roles").json()["roles"]
    system_role = next(r for r in roles if r["is_system"])
    assert admin.delete(f"/api/admin/roles/{system_role['id']}").status_code == 400


def test_ad_mapping_crud(admin, suffix):
    roles = admin.get("/api/admin/roles").json()["roles"]
    role_id = next(r["id"] for r in roles if r["name"] == "Benutzer")
    dn = f"CN=Gruppe-{suffix},OU=Test,DC=example,DC=de"
    created = admin.post("/api/admin/ad-mappings", json={"group_dn": dn, "role_id": role_id})
    assert created.status_code == 201
    mapping_id = created.json()["id"]
    assert any(m["group_dn"] == dn for m in admin.get("/api/admin/ad-mappings").json())
    # Ungültige Rolle
    assert admin.post("/api/admin/ad-mappings", json={"group_dn": dn, "role_id": 999999}).status_code == 404
    assert admin.delete(f"/api/admin/ad-mappings/{mapping_id}").status_code == 200


def test_parameter_crud(admin, suffix):
    created = admin.post("/api/admin/parameters", json={
        "name": f"Testparam-{suffix}", "applies_to": "desk", "value_type": "int",
    })
    assert created.status_code == 201
    param_id = created.json()["id"]
    # Duplikat
    assert admin.post("/api/admin/parameters", json={
        "name": f"Testparam-{suffix}", "applies_to": "desk", "value_type": "int",
    }).status_code == 409
    # Ungültiger Typ
    assert admin.post("/api/admin/parameters", json={
        "name": f"Anders-{suffix}", "applies_to": "desk", "value_type": "float",
    }).status_code == 422
    assert admin.delete(f"/api/admin/parameters/{param_id}").status_code == 200


def test_settings_roundtrip_and_masking(admin):
    settings = admin.get("/api/admin/settings").json()
    assert settings["booking.horizon_days"] == 28
    # Geheimnisse werden maskiert ausgeliefert
    assert settings["ldap.bind_password"] == ""
    assert "ldap.bind_password.is_set" in settings

    assert admin.put("/api/admin/settings", json={"booking.horizon_days": 45}).status_code == 200
    assert admin.get("/api/admin/settings").json()["booking.horizon_days"] == 45
    admin.put("/api/admin/settings", json={"booking.horizon_days": 28})

    # Unbekannter Schlüssel wird abgelehnt
    assert admin.put("/api/admin/settings", json={"boese.einstellung": 1}).status_code == 422


def test_secret_setting_keep_on_empty(admin):
    assert admin.put("/api/admin/settings", json={"ldap.bind_password": "geheim123"}).status_code == 200
    assert admin.get("/api/admin/settings").json()["ldap.bind_password.is_set"] is True
    # Leerer Wert = unverändert lassen
    assert admin.put("/api/admin/settings", json={"ldap.bind_password": ""}).status_code == 200
    assert admin.get("/api/admin/settings").json()["ldap.bind_password.is_set"] is True


def test_ldap_and_mail_test_endpoints(admin):
    result = admin.post("/api/admin/ldap/test", json={}).json()
    assert result["ok"] is False  # kein LDAP-Server konfiguriert
    result = admin.post("/api/admin/mail/test", json={"to": "test@example.com"}).json()
    assert result["ok"] is False  # kein Mailserver konfiguriert
    assert admin.post("/api/admin/mail/test", json={"to": "keine-mail"}).status_code == 422


def test_stats(admin):
    stats = admin.get("/api/admin/stats").json()
    assert stats["users"] >= 1
    assert stats["rooms"] >= 2
    assert stats["desks"] >= 16
    assert "permissions_catalog" in stats


def test_rolle_gibt_sprache_vor(admin):
    rollen, konto = [], None

    def rolle(name, sprache_):
        antwort = admin.post("/api/admin/roles", json={"name": name, "permissions": [], "language": sprache_})
        assert antwort.status_code == 201 and antwort.json()["language"] == sprache_, antwort.text
        rollen.append(antwort.json()["id"])
        return antwort.json()["id"]

    try:
        a, b = rolle("AA Sprachrolle", "fr"), rolle("ZZ Sprachrolle", "es")
        assert admin.post("/api/admin/roles", json={"name": "Falsch", "language": "nl"}).status_code == 422
        konto = admin.post("/api/admin/users", json={"username": "sprachrolle", "display_name": "Sprach Rolle",
                                                     "password": "Sprachrolle-2026!", "role_ids": [b]}).json()["id"]
        client = Client()
        assert client.login("sprachrolle", "Sprachrolle-2026!").status_code == 200
        assert client.session.cookies.get_dict()["sdb_lang"] == "es"
        assert client.get("/api/me").json()["user"]["forced_language"] == "es"
        abgelehnt = client.put("/api/me/language", json={"language": "en"})
        assert abgelehnt.status_code == 403 and "rol" in abgelehnt.json()["detail"]
        # Mehrere Vorgaben: alphabetisch erste Rolle; Name und Rechte lassen sich ohne Sprachangabe ändern
        assert admin.put(f"/api/admin/users/{konto}", json={"role_ids": [a, b]}).status_code == 200
        assert client.get("/auth/language").json()["language"] == "fr"
        unveraendert = admin.put(f"/api/admin/roles/{a}", json={"name": "AA Sprachrolle", "description": "x"}).json()
        assert unveraendert["language"] == "fr"
        # Ohne Vorgabe gilt der Browser, und das Konto darf selbst wählen
        for kennung, name in ((a, "AA Sprachrolle"), (b, "ZZ Sprachrolle")):
            assert admin.put(f"/api/admin/roles/{kennung}", json={"name": name, "language": ""}).status_code == 200
        assert client.get("/auth/language", headers={"Accept-Language": "it"}).json()["language"] == "it"
        assert client.put("/api/me/language", json={"language": "en"}).status_code == 200
        assert client.get("/auth/language").json()["language"] == "en"
    finally:
        if konto:
            admin.delete(f"/api/admin/users/{konto}")
        for kennung in rollen:
            admin.delete(f"/api/admin/roles/{kennung}")


def test_rolle_aendert_nur_mitgeschicktes(admin, suffix):
    rolle = admin.post("/api/admin/roles", json={
        "name": f"Teil {suffix}", "description": "Alt", "permissions": ["booking.create", "booking.others"]}).json()
    pfad = f"/api/admin/roles/{rolle['id']}"
    try:
        neu = admin.put(pfad, json={"revoke": ["booking.others"], "grant": ["presence.view"]}).json()
        assert (neu["name"], neu["description"], neu["permissions"]) == (
            rolle["name"], "Alt", ["booking.create", "presence.view"])
        assert admin.put(pfad, json={"description": "Neu"}).json()["permissions"] == neu["permissions"]
        assert admin.put(pfad, json={"permissions": []}).json()["permissions"] == []
        for falsch in ({"grant": ["gibt.es.nicht"]}, {"name": ""}):
            assert admin.put(pfad, json=falsch).status_code in (400, 422), falsch
    finally:
        admin.delete(pfad)


def test_featurewuensche_nur_mit_recht(admin, suffix):
    """Ohne das Recht feedback.features ist die Funktion aus, auch über die API; Systemrollen können es verlieren."""
    rolle = admin.post("/api/admin/roles", json={"name": f"Ohne {suffix}", "permissions": ["booking.create", "admin.settings"]}).json()
    konto = admin.post("/api/admin/users", json={"username": f"fw-{suffix}", "display_name": "FW", "password": "Test-Kennwort-1!",
                                                 "role_ids": [rolle["id"]]}).json()
    wunsch = admin.post("/api/features", json={"title": f"Wunsch {suffix}"}).json()
    client = Client()
    assert client.login(konto["username"], "Test-Kennwort-1!").ok
    aufrufe = (("GET", "/api/features", None), ("POST", "/api/features", {"title": "Neuer Wunsch"}),
               ("POST", f"/api/features/{wunsch['id']}/vote", None), ("DELETE", f"/api/features/{wunsch['id']}/vote", None))
    try:
        assert [client.request(m, p, json=j).status_code for m, p, j in aufrufe] == [403] * 4
        assert client.get("/api/bugreports/mine").status_code == 200  # Fehler melden geht weiter
        assert admin.put(f"/api/admin/roles/{rolle['id']}", json={"grant": ["feedback.features"]}).ok
        assert [client.request(m, p, json=j).status_code for m, p, j in aufrufe] == [200, 201, 200, 200]
        system = next(r for r in admin.get("/api/admin/roles").json()["roles"] if r["name"] == "Buchungsverwalter")
        for aenderung in ({"grant": ["feedback.features"]}, {"revoke": ["feedback.features"]}):
            assert admin.put(f"/api/admin/roles/{system['id']}", json=aenderung).status_code == 200
    finally:
        for f in admin.get("/api/features").json():
            if f["id"] == wunsch["id"] or f["title"] == "Neuer Wunsch":
                admin.delete(f"/api/admin/features/{f['id']}")
        admin.delete(f"/api/admin/users/{konto['id']}")
        admin.delete(f"/api/admin/roles/{rolle['id']}")

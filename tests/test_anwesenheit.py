"""Sichtbarkeit der Anwesenheitsliste (presence.visibility: all, permission, off)."""
import pytest

from test_bookings import in_days


@pytest.fixture()
def sichtbarkeit(admin):
    def setze(wert, status=200):
        r = admin.put("/api/admin/settings", json={"presence.visibility": wert})
        assert r.status_code == status, r.text
    yield setze
    setze("all")


def liste(client):
    return client.get("/api/presence").json()


def eintragen(client, da=True):
    return client.post("/api/presence", json={"present": da}).status_code


def test_nur_berechtigte_rollen(admin, normal_user, suffix, sichtbarkeit):
    person, name = normal_user["client"], normal_user["user"]["display_name"]
    assert eintragen(person) == 200
    assert liste(person)["can_view"] and name in str(liste(person)["present"])
    sichtbarkeit("permission")  # engerer Kreis: Einträge bleiben
    sicht = liste(person)
    assert sicht["me"]["present"] and not sicht["can_view"] and sicht["present"] == []
    assert sicht["audience"] == ["Administrator"]
    assert name in str(liste(admin)["present"])
    rolle = admin.post("/api/admin/roles", json={
        "name": f"Empfang {suffix}", "permissions": ["presence.view"]}).json()
    try:
        # Die neue Rolle war beim Eintragen nicht genannt: neue Entscheidung nötig
        assert not liste(person)["me"]["present"] and eintragen(person) == 200
        ids = [r["id"] for r in admin.get("/api/admin/roles").json()["roles"] if r["name"] == "Benutzer"]
        admin.put(f"/api/admin/users/{normal_user['user']['id']}", json={"role_ids": [*ids, rolle["id"]]})
        sicht = liste(person)
        assert sicht["can_view"] and name in str(sicht["present"]) and f"Empfang {suffix}" in sicht["audience"]
        assert person.get("/api/admin/settings").status_code == 403  # kein Administrationsrecht
    finally:
        admin.delete(f"/api/admin/roles/{rolle['id']}")
    sichtbarkeit("permission")  # unverändert gespeichert: nichts wird gelöscht
    assert liste(person)["me"]["present"]
    sichtbarkeit("all")  # größerer Kreis: neue Entscheidung nötig
    assert not liste(person)["me"]["present"] and name not in str(liste(admin)["present"])


def test_recht_nachtraeglich_vergeben_leert_die_liste(admin, normal_user, suffix, sichtbarkeit):
    sichtbarkeit("permission")
    person = normal_user["client"]
    assert eintragen(person) == 200
    rolle = {"name": f"Empfang {suffix}", "permissions": ["booking.create"]}
    kennung = admin.post("/api/admin/roles", json=rolle).json()["id"]
    try:
        admin.put(f"/api/admin/roles/{kennung}", json={**rolle, "description": "neu"})
        assert liste(person)["me"]["present"]
        r = admin.put(f"/api/admin/roles/{kennung}", json={**rolle, "permissions": ["booking.create", "presence.view"]})
        assert r.status_code == 200 and not liste(person)["me"]["present"]
    finally:
        admin.delete(f"/api/admin/roles/{kennung}")


def test_ausgeschaltet(normal_user, test_room, sichtbarkeit):
    person = normal_user["client"]
    assert eintragen(person) == 200
    sichtbarkeit("off")
    assert person.get("/api/me").json()["settings"]["presence_visibility"] == "off"
    assert eintragen(person) == 409 and eintragen(person, da=False) == 200
    assert liste(person)["present"] == [] and not liste(person)["me"]["present"]
    # Eine noch offene Buchungsseite schickt die Option womöglich mit: buchen, aber nicht anzeigen
    r = person.post("/api/bookings", json={
        "desk_id": test_room["desks"][0]["id"], "date": in_days(1), "auto_presence": True})
    assert r.status_code == 201, r.text
    sichtbarkeit("all")
    assert not liste(person)["me"]["present"]
    sichtbarkeit("jeder", status=422)

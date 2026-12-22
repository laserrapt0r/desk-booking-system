"""Prüfrunden 0.21.0: Fehler, die über die API nachstellbar sind (weitere: jobs_check.py)."""
import io
import json

import requests

from conftest import BASE
from test_bookings import in_days


def test_import_mit_doppelter_bereichskennung(admin, test_room):
    datei = admin.get("/api/admin/export").json()
    bereich = next(r for r in datei["rooms"] if r["room_number"] == test_room["room_number"])
    datei["rooms"] = [bereich, {**bereich, "desks": []}]
    r = admin.post("/api/admin/import", files={"file": ("k.json", io.BytesIO(json.dumps(datei).encode()))})
    assert r.status_code == 422 and test_room["room_number"] in r.text and "mehrfach" in r.text
    tische = admin.get(f"/api/admin/rooms/{test_room['id']}").json()["desks"]
    assert all(d["is_active"] for d in tische)


def test_geloeschter_tisch_beim_ueberschreiben(admin, test_room):
    """Hat jemand anderes einen Tisch gelöscht, legt "Überschreiben" ihn neu an."""
    pfad = f"/api/admin/rooms/{test_room['id']}"
    plan = {"layout": test_room["layout"], "desks": test_room["desks"], "room_params": {}}
    assert admin.put(f"{pfad}/layout", json={**plan, "desks": plan["desks"][:1]}).ok
    r = admin.put(f"{pfad}/layout", json=plan)
    assert r.ok, r.text
    assert sorted(d["name"] for d in r.json()["desks"]) == sorted(d["name"] for d in plan["desks"])


def test_wiederherstellen_verwirft_keinen_fremden_entwurf(admin, test_room):
    pfad = f"/api/admin/rooms/{test_room['id']}"
    plan = {"layout": test_room["layout"], "desks": test_room["desks"], "room_params": {}}
    assert admin.put(f"{pfad}/draft", json=plan).ok
    r = admin.delete(f"{pfad}/draft?base_revision={test_room['revision']}")
    assert r.status_code == 409 and r.json()["detail"].startswith("BEREICH_GEAENDERT")
    assert admin.get(pfad).json()["draft"]
    assert admin.delete(f"{pfad}/draft").ok and admin.get(pfad).json()["draft"] is None


def test_weiterleitung_ohne_adresse():
    r = requests.get(f"{BASE}/admin", allow_redirects=False, timeout=10)
    assert r.status_code == 301 and r.headers["Location"] == "/admin/"


def test_nur_mitgeschickte_felder_aendern(admin, test_room, suffix):
    """Veraltete Formulare: Was nicht mitgeschickt wird, bleibt, wie es inzwischen ist."""
    pfad = f"/api/admin/rooms/{test_room['id']}"
    assert admin.put(pfad, json={"is_active": False}).ok
    r = admin.put(pfad, json={"description": "neu"})
    assert r.ok and not r.json()["is_active"] and r.json()["name"] == test_room["name"]
    assert admin.put(pfad, json={"name": None}).status_code == 422
    assert admin.put(pfad, json={"is_active": True}).ok
    ort = admin.post("/api/admin/locations", json={"name": f"Ort {suffix}", "address": "Weg 1"}).json()["id"]
    stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "EG"}).json()["id"]
    try:
        assert admin.put(f"/api/admin/locations/{ort}", json={"sort_order": 7}).ok
        assert admin.put(f"/api/admin/floors/{stock}", json={"sort_order": 3}).ok
        assert admin.put(f"/api/admin/floors/{stock}", json={"location_id": None}).status_code == 404
        eintrag = next(o for o in admin.get("/api/admin/locations").json() if o["id"] == ort)
        assert (eintrag["name"], eintrag["address"], eintrag["floors"][0]["name"]) == (f"Ort {suffix}", "Weg 1", "EG")
    finally:
        admin.delete(f"/api/admin/locations/{ort}")


def test_anwesenheit_nur_fuer_angezeigten_kreis(admin, normal_user, test_room):
    person = normal_user["client"]
    alle = {"visibility": "all", "audience": []}
    buchung = {"desk_id": test_room["desks"][0]["id"], "date": in_days(1), "auto_presence": True}
    try:
        assert admin.put("/api/admin/settings", json={"presence.visibility": "permission"}).ok
        assert person.post("/api/presence", json={"present": True, "shown": alle}).status_code == 409
        assert person.post("/api/bookings", json={**buchung, "presence_shown": alle}).status_code == 409
        jetzt = person.get("/api/presence").json()
        kreis = {"visibility": jetzt["visibility"], "audience": jetzt["audience"]}
        assert person.post("/api/presence", json={"present": True, "shown": kreis}).ok
        assert person.post("/api/bookings", json={**buchung, "presence_shown": kreis}).status_code == 201
        # Ohne die Anzeige spielt der Personenkreis keine Rolle
        assert person.post("/api/bookings", json={
            **buchung, "date": in_days(2), "auto_presence": False, "presence_shown": alle}).status_code == 201
    finally:
        admin.put("/api/admin/settings", json={"presence.visibility": "all"})


def test_import_mit_anderem_server_loescht_passwort(admin):
    vorher = admin.get("/api/admin/settings/export").json()
    try:
        assert admin.put("/api/admin/settings", json={"mail.host": "alt.example.org", "mail.password": "geheim"}).ok
        datei = admin.get("/api/admin/settings/export").json()
        datei["settings"]["mail.host"] = "neu.example.org"
        r = admin.post("/api/admin/settings/import", files={"file": ("e.json", io.BytesIO(json.dumps(datei).encode()))})
        assert r.ok and r.json()["cleared"] == ["Passwort des Mailservers"], r.text
        stand = admin.get("/api/admin/settings").json()
        assert stand["mail.host"] == "neu.example.org" and not stand["mail.password.is_set"]
        # Von Hand bleibt die Neueingabe Pflicht
        assert admin.put("/api/admin/settings", json={"mail.password": "geheim"}).ok
        assert admin.put("/api/admin/settings", json={"mail.host": "x.example.org"}).status_code == 422
    finally:
        admin.put("/api/admin/settings", json={"mail.host": vorher["settings"]["mail.host"], "mail.password": "x"})

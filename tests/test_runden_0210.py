"""Prüfrunden 0.21.0: Fehler, die über die API nachstellbar sind (weitere: jobs_check.py)."""
import io
import json

import requests

from conftest import BASE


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

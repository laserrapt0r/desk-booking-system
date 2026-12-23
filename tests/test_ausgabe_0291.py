"""Version 0.29.1: Befunde der drei weiteren Prüfrunden."""
import json

import pytest

ORT = "/api/admin/locations"


@pytest.fixture()
def zwillinge(admin, suffix):
    """Zwei Standorte gleichen Namens mit je einem Bereich im EG."""
    name, orte = f"Zwilling {suffix}", []
    for nr, adresse in enumerate(("Nord", "Süd")):
        ort = admin.post(ORT, json={"name": name, "address": adresse}).json()["id"]
        stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "EG"}).json()["id"]
        bereich = admin.post("/api/admin/rooms", json={"name": "Z", "room_number": f"Y{nr}-{suffix}", "floor_id": stock}).json()
        orte.append({"ort": ort, "stock": stock, "bereich": bereich["id"], "nummer": bereich["room_number"]})
    yield name, orte
    for raum in admin.get("/api/admin/rooms").json():
        if raum["room_number"].endswith(suffix):
            admin.delete(f"/api/admin/rooms/{raum['id']}")
    for ort in admin.get(ORT).json():
        if ort["name"] == name:
            admin.delete(f"{ORT}/{ort['id']}")


def _sicherung(admin, suffix):
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"].endswith(suffix)]
    return export


def _einspielen(admin, export):
    antwort = admin.post("/api/admin/import", files={"file": ("e.json", json.dumps(export))})
    assert antwort.ok, antwort.text


def _stock(admin, nummer):
    return next(r["floor_id"] for r in admin.get("/api/admin/rooms").json() if r["room_number"] == nummer)


def test_verschobener_bereich_kommt_zurueck(admin, suffix, zwillinge):
    _, (nord, sued) = zwillinge
    export = _sicherung(admin, suffix)
    assert admin.put(f"/api/admin/rooms/{sued['bereich']}", json={"floor_id": nord["stock"]}).ok
    assert _stock(admin, sued["nummer"]) == nord["stock"]
    _einspielen(admin, export)
    assert _stock(admin, sued["nummer"]) == sued["stock"]


def test_geaenderte_adresse_legt_nichts_an(admin, suffix, zwillinge):
    name, orte = zwillinge
    export = _sicherung(admin, suffix)
    assert admin.put(f"{ORT}/{orte[0]['ort']}", json={"name": name, "address": "Nordstraße 1"}).ok
    _einspielen(admin, export)
    assert sum(o["name"] == name for o in admin.get(ORT).json()) == 2
    assert [_stock(admin, o["nummer"]) for o in orte] == [o["stock"] for o in orte]

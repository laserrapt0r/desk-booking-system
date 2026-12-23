"""Version 0.29.1: Befunde der drei weiteren Prüfrunden."""
import json
from datetime import date, timedelta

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


def test_verbliebener_standort_behaelt_seine_bereiche(admin, suffix, zwillinge):
    """Nord ist weg, Süd hat eine neue Adresse: Süd gehört zum zweiten Eintrag, nicht zum ersten."""
    name, (nord, sued) = zwillinge
    export = _sicherung(admin, suffix)
    assert admin.delete(f"/api/admin/rooms/{nord['bereich']}").ok and admin.delete(f"{ORT}/{nord['ort']}").ok
    assert admin.put(f"{ORT}/{sued['ort']}", json={"name": name, "address": "Südring 2"}).ok
    _einspielen(admin, export)
    assert _stock(admin, sued["nummer"]) == sued["stock"]
    neu = next(o for o in admin.get(ORT).json() if o["name"] == name and o["id"] != sued["ort"])
    assert neu["address"] == "Nord" and _stock(admin, nord["nummer"]) in {f["id"] for f in neu["floors"]}


def test_getauschte_reihenfolge_tauscht_keine_bereiche(admin, suffix, zwillinge):
    name, orte = zwillinge
    for o in orte:
        assert admin.put(f"{ORT}/{o['ort']}", json={"name": name, "address": ""}).ok
    export = _sicherung(admin, suffix)
    for o, stelle in zip(orte, (9, 8)):
        assert admin.put(f"{ORT}/{o['ort']}", json={"name": name, "address": "", "sort_order": stelle}).ok
    _einspielen(admin, export)
    assert [_stock(admin, o["nummer"]) for o in orte] == [o["stock"] for o in orte]


def _import_mit(admin, suffix, **bereich):
    vorlage = admin.get("/api/admin/export").json()
    datei = {"format": vorlage["format"], "version": vorlage["version"], "rooms": [
        {"name": "I", "room_number": f"IM-{suffix}", "desks": [{"name": "T", "x": 100, "y": 100}], **bereich}]}
    return admin.post("/api/admin/import", files={"file": ("i.json", json.dumps(datei))}, headers={"Accept-Language": "de"})


@pytest.mark.parametrize("feld", ["location", "floor"])
def test_import_ueberlanger_ort(admin, suffix, feld):
    antwort = _import_mit(admin, suffix, **{feld: "x" * 256})
    assert antwort.status_code in (400, 422) and "rooms.0" in antwort.text and "255" in antwort.text


def test_importfehler_nennt_die_stelle(admin, suffix):
    antwort = _import_mit(admin, suffix, desks=[{"name": "T", "x": 1, "y": 1, "w": 0}])
    assert antwort.status_code in (400, 422) and "rooms.0.desks.0.w: Muss größer" in antwort.text
    antwort = _import_mit(admin, suffix, name=" ")
    assert "rooms.0.name: " in antwort.text
    antwort = _import_mit(admin, suffix, layout={"elements": [{"id": "a", "type": "gibtsnicht", "x": 1, "y": 1, "w": 9, "h": 9}]})
    assert antwort.status_code in (400, 422) and "literal" not in antwort.text and "elements.0.type: " in antwort.text
    antwort = _import_mit(admin, suffix, params={"Notiz": "x" * 256})
    assert antwort.status_code in (400, 422) and "255" in antwort.text


def test_freie_zimmer_verdrehtes_zeitfenster(admin):
    tag = (date.today() + timedelta(days=1)).isoformat()
    for fenster in ({"start_hour": 15, "end_hour": 10}, {"start_hour": 15}, {"end_hour": 10}):
        assert admin.get("/api/free-rooms", params={"date": tag, **fenster}).status_code == 422
    assert admin.get("/api/free-rooms", params={"date": tag, "start_hour": 10, "end_hour": 15}).ok


def test_filter_mit_gleichheitszeichen(admin, suffix):
    namen = [f"Notiz {suffix}", f"A=B {suffix}"]
    ids = [admin.post("/api/admin/parameters", json={"name": n, "applies_to": "desk", "value_type": "text"}).json()["id"] for n in namen]
    tag = (date.today() + timedelta(days=1)).isoformat()
    try:
        for filter_ in (f"{namen[0]}=a=b", f"{namen[1]}=x", namen[1]):
            assert admin.get("/api/free-rooms", params={"date": tag, "filter": filter_}).ok, filter_
        assert admin.get("/api/free-rooms", params={"date": tag, "filter": f"Fehlt {suffix}=1"}).status_code == 422
    finally:
        for i in ids:
            admin.delete(f"/api/admin/parameters/{i}")


def test_gleiche_angaben_nach_verschieben(admin, suffix, zwillinge):
    """Beide Standorte ohne Adresse: Ein nach Süd verschobener Bereich kommt zurück, die übrigen bleiben."""
    name, (nord, sued) = zwillinge
    for o in (nord, sued):
        assert admin.put(f"{ORT}/{o['ort']}", json={"name": name, "address": ""}).ok
    zweiter = admin.post("/api/admin/rooms", json={"name": "Z", "room_number": f"Y2-{suffix}", "floor_id": sued["stock"]}).json()
    export = _sicherung(admin, suffix)
    assert admin.put(f"/api/admin/rooms/{nord['bereich']}", json={"floor_id": sued["stock"]}).ok
    _einspielen(admin, export)
    assert _stock(admin, nord["nummer"]) == nord["stock"]
    assert _stock(admin, sued["nummer"]) == _stock(admin, zweiter["room_number"]) == sued["stock"]


def test_stockwerke_je_standort_eindeutig(admin, suffix, zwillinge):
    _, (nord, sued) = zwillinge
    floors = "/api/admin/floors"
    assert admin.post(floors, json={"location_id": nord["ort"], "name": "EG"}).status_code == 409
    og = admin.post(floors, json={"location_id": nord["ort"], "name": "OG"}).json()["id"]
    assert admin.put(f"{floors}/{og}", json={"name": "EG"}).status_code == 409
    assert admin.put(f"{floors}/{og}", json={"name": "OG", "sort_order": 3}).ok
    assert admin.put(f"{floors}/{nord['stock']}", json={"location_id": sued["ort"]}).status_code == 409
    export = _sicherung(admin, suffix)
    ort = next(o for o in export["locations"] if o["name"].endswith(suffix))
    ort["floors"].append({"name": "EG"})
    antwort = admin.post("/api/admin/import", files={"file": ("e.json", json.dumps(export))})
    assert antwort.ok and any("EG" in w and suffix in w for w in antwort.json()["warnings"])

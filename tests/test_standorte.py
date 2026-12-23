"""Land, Region und Zeitzone je Standort: Auswahl, Prüfung, Feiertage, Ortszeit, Im- und Export."""
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

ORT = "/api/admin/locations"


@pytest.fixture()
def standort(admin, suffix):
    """Standort mit Stockwerk, der am Ende samt Bereichen verschwindet."""
    location = admin.post(ORT, json={"name": f"Ort {suffix}"}).json()["id"]
    floor = admin.post("/api/admin/floors", json={"location_id": location, "name": "EG"}).json()["id"]
    yield {"id": location, "floor": floor, "name": f"Ort {suffix}"}
    for room in admin.get("/api/admin/rooms").json():
        if room["floor_id"] == floor:
            admin.delete(f"/api/admin/rooms/{room['id']}")
    admin.delete(f"{ORT}/{location}")


def feiertage(client, standort=None, jahr=2026, sprache="de"):
    ort = f"&location_id={standort['id']}" if standort else ""
    antwort = client.get(f"/api/holidays?start={jahr}-01-01&end={jahr}-12-31{ort}", headers={"Accept-Language": sprache})
    assert antwort.ok, antwort.text
    return {f["date"][5:]: f["name"] for f in antwort.json()}


def test_auswahl(admin):
    orte = admin.get("/api/admin/places").json()
    assert {"DE", "FR", "ES", "US", "JP"} <= set(orte["countries"]) and len(orte["countries"]) > 200
    assert orte["zones"]["FR"] == ["Europe/Paris"] and orte["zones"]["ES"][0] == "Europe/Madrid"
    assert orte["default_timezone"] == "Europe/Berlin"
    assert {"UTC", "Europe/Berlin", "America/New_York"} <= set(orte["timezones"])

    def regionen(land):
        return {r["code"]: r["name"] for r in admin.get(f"/api/admin/places/{land}").json()}
    assert regionen("FR")["57"] == "Moselle" and "Zone A" not in regionen("FR")
    assert regionen("CH")["UR"] == "Uri" and orte["zones"]["AU"][0] == "Australia/Sydney"
    assert regionen("ES")["CT"] == "Cataluña" and regionen("DE")["BY"] == "Bayern"
    assert admin.get("/api/admin/places/XX").status_code == 404
    # Jedes angebotene Land liefert Regionen und Feiertage ohne Fehler
    for land in orte["countries"]:
        assert admin.get(f"/api/admin/places/{land}").ok, land


def test_pruefung(admin, standort):
    pfad = f"{ORT}/{standort['id']}"
    for falsch in ({"country": "XX"}, {"country": "FR", "region": "BY"}, {"region": "BY"}, {"country": "fr"},
                   {"timezone": "Europe/Atlantis"}, {"timezone": "../etc/passwd"}, {"timezone": "localtime"}, {"country": None}):
        assert admin.put(pfad, json=falsch).status_code == 422, falsch
        assert admin.post(ORT, json={"name": "X", **falsch}).status_code == 422, falsch
    assert admin.put(pfad, json={"country": "FR", "region": "57", "timezone": "Europe/Paris"}).ok
    # Umsortieren oder Umbenennen lässt die Angaben stehen; das Land allein passt nicht zur Region
    assert admin.put(pfad, json={"sort_order": 7}).ok
    assert admin.put(pfad, json={"country": "ES"}).status_code == 422
    ort = next(o for o in admin.get(ORT).json() if o["id"] == standort["id"])
    assert (ort["country"], ort["region"], ort["region_name"], ort["timezone"], ort["sort_order"]) == (
        "FR", "57", "Moselle", "Europe/Paris", 7)


def test_feiertage_je_standort(admin, standort):
    def setze(**felder):
        assert admin.put(f"{ORT}/{standort['id']}", json={"country": "", "region": "", **felder}).ok

    voreinstellung = feiertage(admin)
    assert feiertage(admin, standort) == voreinstellung and "10-03" in voreinstellung
    setze(country="FR")
    assert feiertage(admin, standort, sprache="fr")["07-14"] == "Fête nationale"
    assert feiertage(admin, standort)["07-14"] == "National Day"  # nicht auf Deutsch verfügbar
    assert "12-26" not in feiertage(admin, standort)
    setze(country="FR", region="57")
    assert "12-26" in feiertage(admin, standort)
    setze(country="ES", region="CT")
    assert feiertage(admin, standort, sprache="es")["09-11"] == "Fiesta Nacional de Cataluña"
    setze(country="AT")
    assert feiertage(admin, standort)["10-26"] == "Nationalfeiertag"
    setze(country="DE", region="BY")
    assert feiertage(admin, standort)["01-06"] == "Heilige Drei Könige"
    assert feiertage(admin) == voreinstellung
    # Eigene freie Tage gelten überall; weit entfernte Jahre scheitern nicht
    setze(country="US", region="NY")
    try:
        assert admin.put("/api/admin/settings", json={"holidays.custom": [
            {"name": "Betriebsfest", "start": "2026-06-10"}]}).ok
        assert feiertage(admin, standort)["06-10"] == "Betriebsfest"
        assert feiertage(admin, standort, 9999) == {} and feiertage(admin, standort, 1000) == {}
    finally:
        assert admin.put("/api/admin/settings", json={"holidays.custom": []}).ok


def test_jedes_land_hat_feiertage(admin, standort):
    leer = []
    for land in admin.get("/api/admin/places").json()["countries"]:
        assert admin.put(f"{ORT}/{standort['id']}", json={"country": land, "region": ""}).ok, land
        if not feiertage(admin, standort):
            leer.append(land)
    assert len(leer) <= 5, leer


def test_land_der_installation(admin, standort):
    def setze(**werte):
        return admin.put("/api/admin/settings", json={f"holidays.{k}": v for k, v in werte.items()})
    try:
        assert setze(country="FR", region="57").ok
        assert "12-26" in feiertage(admin) and "10-03" not in feiertage(admin)
        assert feiertage(admin, standort) == feiertage(admin)
        for falsch in ({"country": "XX"}, {"country": ""}, {"country": "ES"}, {"region": "BY"}):
            assert setze(**falsch).status_code == 422, falsch
    finally:
        assert setze(country="DE", region="").ok


def _bereich(admin, standort, suffix):
    export = admin.get("/api/admin/export").json()
    raum = next(r for r in export["rooms"] if r["room_number"] == "G1")
    raum |= {"name": f"Fern {suffix}", "room_number": f"F{suffix}", "location": standort["name"], "floor": "EG"}
    antwort = admin.post("/api/admin/import", files={"file": ("r.json", json.dumps({**export, "rooms": [raum]}))})
    assert antwort.ok, antwort.text
    return next(r for r in admin.get("/api/rooms").json() if r["room_number"] == f"F{suffix}")


@pytest.mark.parametrize("zone", ["Pacific/Kiritimati", "Pacific/Pago_Pago"])
def test_ortszeit(admin, standort, suffix, zone):
    """UTC+14 und UTC−11 liegen immer auf verschiedenen Tagen; dazwischen Berlin."""
    assert admin.put(f"{ORT}/{standort['id']}", json={"timezone": zone}).ok
    raum = _bereich(admin, standort, suffix)
    assert (raum["location_id"], raum["timezone"]) == (standort["id"], zone)
    jetzt = datetime.now(timezone.utc).astimezone(ZoneInfo(zone))
    heute, tisch = jetzt.date(), raum["desks"][0]["id"]

    def buche(tag, **felder):
        return admin.post("/api/bookings", json={"desk_id": tisch, "date": tag.isoformat(), **felder})

    assert buche(heute - timedelta(days=1)).status_code == 422
    assert buche(heute + timedelta(days=29)).status_code == 422
    for tag in (heute, heute + timedelta(days=28)):
        antwort = buche(tag)
        assert antwort.status_code == 201, antwort.text
        buchung = antwort.json()
        assert buchung["start"][:10] == tag.isoformat() and buchung["timezone"] == zone and buchung["can_cancel"]
        plan = admin.get(f"/api/availability?date={tag}&room_id={raum['id']}")
        assert plan.ok and plan.json()["bookings"][str(tisch)][0]["can_cancel"]
        assert buchung["id"] in [b["id"] for b in admin.get("/api/bookings/mine").json()["bookings"]]
        alle = admin.get(f"/api/admin/bookings?start={tag}&end={tag}").json()["bookings"]
        assert [(b["timezone"], b["can_cancel"]) for b in alle if b["id"] == buchung["id"]] == [(zone, True)]
        assert admin.delete(f"/api/bookings/{buchung['id']}").ok
    gestern = heute - timedelta(days=1)
    assert admin.get(f"/api/availability?date={gestern}&room_id={raum['id']}").status_code == 422
    # Freie Räume: nur Standorte, an denen der Tag noch buchbar ist
    for tag, dabei in ((heute, True), (gestern, False)):
        antwort = admin.get(f"/api/free-rooms?date={tag}")
        if antwort.ok:
            assert (raum["id"] in [r["area_id"] for r in antwort.json()["rooms"]]) == dabei
        else:
            assert not dabei


def test_export_und_import(admin, standort, suffix):
    felder = {"address": "Rue 1", "country": "FR", "region": "57", "timezone": "Europe/Paris"}
    assert admin.put(f"{ORT}/{standort['id']}", json=felder).ok
    raum = _bereich(admin, standort, suffix)
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == raum["room_number"]]
    exportiert = next(o for o in export["locations"] if o["name"] == standort["name"])
    assert {k: exportiert[k] for k in felder} == felder

    def importiere(daten):
        return admin.post("/api/admin/import", files={"file": ("r.json", json.dumps(daten))})

    neu = json.loads(json.dumps(export).replace(standort["name"], f"Neu {suffix}"))
    falsch = {"country": "FR", "region": "BY"}
    antwort = importiere({**neu, "locations": [{"name": f"Neu {suffix}", **falsch}]})
    assert antwort.status_code == 422 and "BY" in antwort.text
    neu["locations"].append({"name": "Unbenutzt", **falsch})  # nur ein Hinweis
    try:
        erster = importiere(neu)
        assert erster.ok and any("Unbenutzt" in w and "BY" in w for w in erster.json()["warnings"])
        assert not any("Neu" in w for w in erster.json()["warnings"])
        ort = next(o for o in admin.get(ORT).json() if o["name"] == f"Neu {suffix}")
        assert {k: ort[k] for k in felder} == felder
        # Vorhandene Standorte überschreibt der Import nicht; ältere Dateien ohne Angaben gehen weiterhin
        assert admin.put(f"{ORT}/{ort['id']}", json={"timezone": "Europe/London"}).ok
        assert any(f"Neu {suffix}" in w and "behält" in w for w in importiere(neu).json()["warnings"])
        del neu["locations"]
        assert importiere(neu).ok
        assert next(o for o in admin.get(ORT).json() if o["id"] == ort["id"])["timezone"] == "Europe/London"
    finally:
        for r in admin.get("/api/admin/rooms").json():
            if r["room_number"] == raum["room_number"]:
                admin.delete(f"/api/admin/rooms/{r['id']}")
        for o in admin.get(ORT).json():
            if o["name"] == f"Neu {suffix}":
                admin.delete(f"{ORT}/{o['id']}")


def test_eigener_export_aendert_nichts(admin, suffix):
    """Gleichnamige Standorte bleiben auseinander; Standorte ohne Bereiche kommen wieder."""
    name, orte = f"Haus {suffix}", []
    for zone in ("Europe/Berlin", "America/New_York"):
        ort = admin.post(ORT, json={"name": name, "timezone": zone}).json()["id"]
        stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "EG"}).json()["id"]
        raum = admin.post("/api/admin/rooms", json={"name": "B", "room_number": f"H{len(orte)}-{suffix}", "floor_id": stock}).json()["id"]
        orte.append((ort, stock, raum))
    leer = admin.post(ORT, json={"name": f"Leer {suffix}", "country": "AT", "timezone": "Europe/Vienna"}).json()["id"]
    try:
        export = admin.get("/api/admin/export").json()
        export["rooms"] = [r for r in export["rooms"] if r["room_number"].endswith(suffix)]
        assert len(export["rooms"]) == 2
        admin.delete(f"{ORT}/{leer}")
        antwort = admin.post("/api/admin/import", files={"file": ("r.json", json.dumps(export))})
        assert antwort.ok and not [w for w in antwort.json()["warnings"] if name in w], antwort.text
        stand = {r["id"]: r["floor_id"] for r in admin.get("/api/admin/rooms").json()}
        assert [stand[raum] for _, _, raum in orte] == [stock for _, stock, _ in orte]
        neu = next(o for o in admin.get(ORT).json() if o["name"] == f"Leer {suffix}")
        assert (neu["country"], neu["timezone"]) == ("AT", "Europe/Vienna")
        leer = neu["id"]
    finally:
        for ort, _, raum in orte:
            admin.delete(f"/api/admin/rooms/{raum}")
            admin.delete(f"{ORT}/{ort}")
        admin.delete(f"{ORT}/{leer}")


def test_import_behaelt_reihenfolge_und_leere_stockwerke(admin, standort, suffix):
    for name in ("EG", "1. OG"):
        assert admin.post("/api/admin/floors", json={"location_id": standort["id"], "name": name}).ok
    def stockwerke(name):
        return [f["name"] for f in next(o for o in admin.get(ORT).json() if o["name"] == name)["floors"]]
    vorher = stockwerke(standort["name"])
    export = admin.get("/api/admin/export").json()
    export["rooms"] = []
    export["locations"] = [{**o, "name": f"Neu {suffix}"} for o in export["locations"] if o["name"] == standort["name"]]
    try:
        assert admin.post("/api/admin/import", files={"file": ("r.json", json.dumps(export))}).ok
        assert stockwerke(f"Neu {suffix}") == vorher and vorher.index("EG") < vorher.index("1. OG")
    finally:
        for o in admin.get(ORT).json():
            if o["name"] == f"Neu {suffix}":
                admin.delete(f"{ORT}/{o['id']}")

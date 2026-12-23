"""Standorte mit Land und Zeitzone: Formular, Feiertags- und Ortszeithinweis beim Buchen."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from hilfen import pruefe_seite


@pytest.fixture()
def aufraeumen(admin, suffix):
    yield
    for raum in admin.get("/api/admin/rooms").json():
        if raum["room_number"] == f"F{suffix}":
            admin.delete(f"/api/admin/rooms/{raum['id']}")
    # Die Standorte bleiben: Verschwindet einer, scheitert ein gleichzeitig laufendes Umsortieren


def test_standort_mit_land_und_zeitzone(oeffne, admin, suffix, aufraeumen):
    page = oeffne(admin, "/admin/standorte.html")
    form = page.locator("#location-form")
    form.get_by_label("Name").fill(f"Tokio {suffix}")
    assert form.get_by_label("Region").is_hidden()
    form.get_by_label("Land").select_option(label="Japan")
    assert form.get_by_label("Zeitzone").input_value() == "Asia/Tokyo"
    form.get_by_label("Land").select_option("AT")
    form.get_by_label("Region").select_option(label="Wien")
    assert form.get_by_label("Zeitzone").input_value() == "Europe/Vienna"
    form.get_by_label("Land").select_option("JP")
    form.get_by_role("button", name="Standort anlegen").click()
    karte = page.locator("#locations .card", has_text=f"Tokio {suffix}")
    karte.get_by_text("(Asia/Tokyo)").wait_for()
    assert "Japan" in karte.inner_text()
    assert form.get_by_label("Land").input_value() == "" and form.get_by_label("Zeitzone").input_value() == ""

    karte.get_by_role("button", name="Bearbeiten").click()
    dialog = page.locator("#location-dialog[open]")
    dialog.wait_for()
    assert dialog.get_by_label("Zeitzone").input_value() == "Asia/Tokyo"
    dialog.get_by_label("Land").select_option("")  # verstellt die Zeitzone nicht
    assert dialog.get_by_label("Zeitzone").input_value() == "Asia/Tokyo"
    dialog.get_by_label("Land").select_option("ES")
    assert dialog.get_by_label("Zeitzone").input_value() == "Europe/Madrid"
    dialog.get_by_label("Region").select_option("CT")
    dialog.get_by_label("Zeitzone").select_option("Atlantic/Canary")
    pruefe_seite(page)
    dialog.get_by_role("button", name="Speichern").click()
    karte.get_by_text("(Atlantic/Canary)").wait_for()
    assert "Spanien, Cataluña" in karte.inner_text()
    ort = next(o for o in admin.get("/api/admin/locations").json() if suffix in o["name"])
    assert (ort["country"], ort["region"], ort["timezone"]) == ("ES", "CT", "Atlantic/Canary")
    # Erneutes Bearbeiten zeigt den gespeicherten Stand, Abbrechen ändert nichts
    karte.get_by_role("button", name="Bearbeiten").click()
    assert dialog.get_by_label("Region").input_value() == "CT"
    dialog.get_by_label("Land").select_option("")
    dialog.get_by_role("button", name="Abbrechen").click()
    assert "Atlantic/Canary" in karte.inner_text()
    pruefe_seite(page)


def test_langsame_regionen(oeffne, admin, suffix, aufraeumen):
    """Zwei Standorte rasch nacheinander bearbeiten: gespeichert wird der angezeigte. Solange die
    Regionen laden, bleibt keine des vorigen Landes stehen; Fehler erscheinen im Dialog."""
    ids = [admin.post("/api/admin/locations", json={"name": f"{n}{suffix}", "sort_order": 50, **felder}).json()["id"]
           for n, felder in (("A", {"country": "DE", "region": "BE"}), ("B", {"timezone": "America/Los_Angeles"}))]
    page = oeffne(admin, "/admin/standorte.html")
    offen = []
    page.route("**/api/admin/places/DE", offen.append)
    for i in ids:
        page.click(f"[data-loc-edit='{i}']")
    dialog = page.locator("#location-dialog[open]")
    dialog.wait_for()
    offen[0].continue_()
    page.wait_for_load_state("networkidle")
    assert dialog.get_by_label("Name").input_value() == f"B{suffix}"
    dialog.get_by_label("Land").select_option("US")
    assert dialog.get_by_label("Zeitzone").input_value() == "America/Los_Angeles"
    page.route("**/api/admin/places/CH", lambda r: r.fulfill(status=503, json={"detail": "gestört"}))
    page.erlaubt.add(503)
    dialog.get_by_label("Land").select_option("CH")
    dialog.get_by_text("gestört").wait_for()
    assert dialog.locator("[name=region]").input_value() == ""
    dialog.get_by_role("button", name="Speichern").click()
    dialog.wait_for(state="detached")
    orte = {o["id"]: o for o in admin.get("/api/admin/locations").json()}
    assert [(orte[i]["name"], orte[i]["country"], orte[i]["region"]) for i in ids] == [
        (f"A{suffix}", "DE", "BE"), (f"B{suffix}", "CH", "")]


def test_regionen_nur_einmal(oeffne, admin):
    """Dasselbe Land zweimal gewählt, während seine Regionen noch laden."""
    page = oeffne(admin, "/admin/standorte.html")
    offen = []
    page.route("**/api/admin/places/FR", offen.append)
    form = page.locator("#location-form")
    for land in ("FR", "", "FR"):
        form.get_by_label("Land").select_option(land)
    page.wait_for_timeout(100)
    offen[0].continue_()
    form.get_by_label("Region").wait_for()
    assert form.locator("[name=region] option[value='57']").count() == 1


@pytest.mark.parametrize("zone", ["Pacific/Kiritimati", "Pacific/Pago_Pago"])
def test_buchen_in_ortszeit(oeffne, admin, suffix, aufraeumen, zone):
    ort = admin.post("/api/admin/locations", json={"name": f"Fern {suffix}", "country": "FR", "timezone": zone,
                                                       "sort_order": 99}).json()["id"]
    export = admin.get("/api/admin/export").json()
    raum = next(r for r in export["rooms"] if r["room_number"] == "G1")
    raum |= {"name": "Fern", "room_number": f"F{suffix}", "location": f"Fern {suffix}", "floor": "EG"}
    assert admin.post("/api/admin/import", files={"file": ("r.json", json.dumps({**export, "rooms": [raum]}))}).ok
    page = oeffne(admin, "/", timezone_id="Europe/Berlin")
    assert page.inner_text("#zone-hint") == ""
    # Ein Abstecher zum fernen Standort (dort ist schon morgen oder noch gestern) verstellt den Tag nicht
    for grenze in ("min", "max"):
        tag = page.locator("#booking-date").get_attribute(grenze)
        page.fill("#booking-date", tag)
        for ziel in (f"F{suffix}", "(G1)"):
            page.locator("#room-tabs button", has_text=ziel).click()
        assert page.input_value("#booking-date") == tag
    page.locator("#room-tabs button", has_text=f"F{suffix}").click()
    page.locator("#zone-hint", has_text="Ortszeit").wait_for()
    heute = datetime.now(ZoneInfo(zone)).date().isoformat()
    datum = page.locator("#booking-date")
    assert datum.get_attribute("min") == heute
    datum.fill(heute)
    page.wait_for_load_state("networkidle")
    page.locator("#plan-svg .desk-shape[role=button]").first.click()
    assert "Ortszeit" in page.inner_text("#dialog-body")
    page.select_option("#booking-mode", "hours")
    if datetime.now(ZoneInfo(zone)).hour < 19:
        page.select_option("#hour-from", "19")
        page.select_option("#hour-to", "20")
        page.click("#dialog-book")
        page.locator("#today-bookings li", has_text="19:00–20:00 Uhr, Ortszeit").wait_for()
        page.locator("#today-bookings li button").click()
        page.locator("#page-status", has_text="freigegeben").wait_for()
    else:
        page.click("#dialog-close")
    # Feiertage des Landes, nicht die der Voreinstellung
    page.evaluate("document.getElementById('booking-date').max = ''")
    page.erlaubt.add(422)
    page.fill("#booking-date", "2027-07-14")
    page.locator("#holiday-hint", has_text="Feiertag: National Day").wait_for()
    page.locator("#room-tabs button", has_text="(G1)").click()
    page.wait_for_function("document.getElementById('holiday-hint').textContent === ''")
    assert page.inner_text("#zone-hint") == ""
    assert ort


def test_land_der_installation(oeffne, admin, feiertage_allein):
    page = oeffne(admin, "/admin/einstellungen.html")
    def speichern():
        page.get_by_role("button", name="Einstellungen speichern").click()
        page.locator("#page-status.success").wait_for()
    try:
        assert page.locator("#holiday-country").input_value() == "DE" and page.locator("#holiday-state").is_visible()
        page.select_option("#holiday-country", "FR")
        page.locator("#holiday-state").wait_for(state="hidden")
        page.select_option("#holiday-region", "57")
        speichern()
        page.reload(wait_until="networkidle")
        assert page.input_value("#holiday-region") == "57"
        werte = admin.get("/api/admin/settings").json()
        assert (werte["holidays.country"], werte["holidays.region"]) == ("FR", "57")
        page.select_option("#holiday-country", "DE")
        page.locator("#holiday-state").wait_for()
        assert page.locator("#holiday-region").is_hidden()
        speichern()
        assert admin.get("/api/admin/settings").json()["holidays.region"] == ""
    finally:
        admin.put("/api/admin/settings", json={"holidays.country": "DE", "holidays.region": ""})

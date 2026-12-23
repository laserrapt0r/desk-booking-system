"""Buchungsseite: Buchen, Stornieren, Liste, Plan-Bedienung, Feiertage."""
import json
from datetime import date, timedelta

from hilfen import anmelden, pruefe_seite, tisch, zimmer


def zum_bereich(page, bereich, tag=None):
    if tag:
        page.fill("#booking-date", tag)
    page.locator("#room-tabs button", has_text=f"({bereich['room_number']})").click()
    page.locator("#room-info", has_text=f"(Kennung {bereich['room_number']})").wait_for()
    page.wait_for_load_state("networkidle")


def morgen():
    """Für Zeitspannen: heute könnten die Uhrzeiten schon vorbei sein."""
    return (date.today() + timedelta(days=1)).isoformat()


def tischform(page, name):
    return page.locator(f'#plan-svg [role=button][aria-label^="Schreibtisch {name},"]')


def test_buchen_und_stornieren(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a, b = f"A{suffix}", f"B{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100), tisch(b, 400, 100)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    zum_bereich(page, bereich, morgen())

    # Ganzer Tag, per Tastatur aus dem Plan
    tischform(page, a).focus()
    page.keyboard.press("Enter")
    page.locator("#desk-dialog[open]").wait_for()
    assert page.locator("#for-whom-box").is_hidden()
    page.click("#dialog-book")
    page.get_by_text(f"Buchung für Schreibtisch {a} wurde angelegt.").wait_for()
    # Zeitspanne, aus der Liste
    page.click("#view-list")
    page.locator("#desk-table tr", has_text=b).get_by_role("button", name="Details / Buchen").click()
    page.select_option("#booking-mode", "hours")
    page.select_option("#hour-from", "9")
    page.select_option("#hour-to", "11")
    page.click("#dialog-book")
    page.get_by_text(f"Buchung für Schreibtisch {b} wurde angelegt.").wait_for()
    assert "ganztägig belegt" in page.locator("#desk-table tr", has_text=a).inner_text()
    assert "teilweise belegt" in page.locator("#desk-table tr", has_text=b).inner_text()

    # Andere Person: sieht die Belegung, kann aber nicht stornieren
    andere = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    zum_bereich(andere, bereich, morgen())
    assert tischform(andere, a).count() == 0  # ganztägig fremd belegt: nicht anwählbar
    tischform(andere, b).click()
    andere.locator("#dialog-body", has_text="09:00–11:00 Uhr").wait_for()
    assert andere.locator("[data-cancel]").count() == 0

    # Stornieren im Dialog (Plan) und unter "Meine Buchungen"
    page.click("#view-plan")
    tischform(page, a).click()
    page.locator("[data-cancel]").click()
    page.get_by_text("Keine Buchungen an diesem Tag.").wait_for()
    page.goto("/meine-buchungen.html", wait_until="networkidle")
    zeile = page.locator("#bookings-body tr", has_text=b)
    assert "09:00–11:00 Uhr" in zeile.inner_text()
    zeile.get_by_role("button").click()
    page.get_by_text("Die Buchung wurde storniert.").wait_for()
    zeile.wait_for(state="detached")  # die Liste lädt erst nach der Meldung neu
    assert page.locator("#bookings-body tr").count() == 0
    pruefe_seite(page)


def test_stornieren_nur_laut_server(oeffne, admin, neuer_bereich, suffix):
    """can_cancel=false des Servers blendet jeden Stornieren-Knopf aus."""
    bereich = neuer_bereich(None, [tisch(f"T{suffix}", 100, 100)])
    page = oeffne(admin, pfad=None)
    heute = date.today().isoformat()
    buchung = {"id": 1, "start": f"{heute}T00:00:00", "end": "2099-01-01T00:00:00", "is_full_day": True,
               "booked_for": "X", "booked_by": "X", "mine": True, "for_me": True, "can_cancel": False,
               "desk_name": "D", "zimmer": "", "room_name": "R", "room_number": "N", "status": "active",
               "area_name": "R", "area_number": "N"}
    page.route("**/api/bookings/mine*", lambda r: r.fulfill(json={"history_enabled": False, "bookings": [buchung]}))
    page.route("**/api/admin/bookings*", lambda r: r.fulfill(
        json={"retention_days": 30, "earliest": heute, "bookings": [buchung]}))
    page.route("**/api/availability*", lambda r: r.fulfill(
        json={"date": heute, "bookings": {str(d["id"]): [buchung] for d in bereich["desks"]}}))
    page.goto("/", wait_until="networkidle")
    page.locator("#today-bookings li").wait_for()
    assert page.get_by_role("button", name="Freigeben").count() == 0
    zum_bereich(page, bereich)
    tischform(page, f"T{suffix}").click()
    page.locator("#dialog-body li", has_text="eigene").wait_for()
    assert page.locator("[data-cancel]").count() == 0
    for pfad in ("/meine-buchungen.html", "/admin/buchungen.html"):
        page.goto(pfad, wait_until="networkidle")
        assert page.locator("#bookings-body tr").count() == 1
        assert page.locator("#bookings-body button").count() == 0


def test_liste_trennt_gleichnamige_zimmer(oeffne, admin, neuer_bereich, suffix):
    """Zwei Zimmer mit gleicher Nummer sind zwei Gruppen (Einzelbüro, Beamer je Zimmer)."""
    bereich = neuer_bereich(
        [zimmer("a", 40, 40, 400, 300, room_number="N1", beamer=True),
         zimmer("b", 500, 40, 400, 300, room_number="N1"),
         zimmer("c", 960, 40, 400, 300, room_number="", text="")],
        [tisch(f"{k}{suffix}", x, 100) for k, x in (("A", 100), ("B", 600), ("C", 1000))])
    page = oeffne(admin)
    zum_bereich(page, bereich)
    page.click("#view-list")
    gruppen = page.locator("#desk-table tr.desk-group:visible")
    assert gruppen.all_inner_texts() == ["Raum N1", "Raum N1", "Raum –"]
    zeilen = page.locator("#desk-table tbody tr:not(.desk-group):visible")
    page.check("#filter-single")
    assert zeilen.count() == 3
    page.check("#filter-beamer")
    assert zeilen.count() == 1 and gruppen.count() == 1
    assert f"A{suffix}" in zeilen.inner_text()


def test_plan_mausrad_und_screenreader(oeffne, admin, neuer_bereich, suffix):
    bereich = neuer_bereich(None, [tisch(f"T{suffix}", 100, 100)])
    page = oeffne(admin)
    zum_bereich(page, bereich)
    # Der Plan ist eine beschriftete Gruppe, seine Tische sind als Schaltflächen erreichbar
    gruppe = page.get_by_role("group", name=f"Raumplan {bereich['name']}")
    assert gruppe.get_by_role("button", name=f"Schreibtisch T{suffix}").count() == 1

    page.locator("#plan-svg").hover()
    zoom = page.locator("#zoom-level")
    vorher, oben = zoom.inner_text(), page.evaluate("scrollY")
    page.mouse.wheel(0, 200)
    page.wait_for_function("(y) => scrollY > y", arg=oben)
    assert zoom.inner_text() == vorher
    page.locator("#plan-svg").hover()
    oben = page.evaluate("scrollY")
    page.keyboard.down("Control")
    page.mouse.wheel(0, -200)
    page.keyboard.up("Control")
    page.wait_for_function("(v) => document.getElementById('zoom-level').textContent !== v", arg=vorher)
    assert page.evaluate("scrollY") == oben


def test_feiertage_auswaehlen(oeffne, admin, feiertage_allein):
    """Bundesland setzt die Häkchen, einzelne lassen sich ändern; gespeichert wird nur Geändertes."""
    vorher = admin.get("/api/admin/settings").json()["holidays.active"]
    page = oeffne(admin, "/admin/einstellungen.html")
    an = lambda: set(page.locator("[data-option]:checked").evaluate_all("(n) => n.map((e) => e.dataset.option)"))  # noqa: E731
    try:
        assert an() == {k for k, v in vorher.items() if v} and page.locator("[data-option]").count() == 20
        page.select_option("#holiday-state", "SN")
        assert len(an()) == 11 and {"buss_und_bettag", "reformationstag"} <= an()
        assert "Fronleichnam (einzelne Gemeinden)" in page.inner_text("#holiday-state-hint")
        page.check("#holiday-fronleichnam")
        for erwartet in (["holidays.active"], []):
            with page.expect_request(lambda r: r.method == "PUT") as anfrage:
                page.click("#settings-form button[type=submit]")
            page.get_by_text("Einstellungen gespeichert.").wait_for()
            page.wait_for_load_state("networkidle")
            assert list(anfrage.value.post_data_json) == erwartet
        page.reload(wait_until="networkidle")
        assert len(an()) == 12 and "fronleichnam" in an()
        page.goto("/", wait_until="networkidle")
        assert {"Buß- und Bettag", "Fronleichnam"} <= {h["name"] for h in admin.get("/api/holidays").json()}
    finally:
        assert admin.put("/api/admin/settings", json={"holidays.active": vorher}).ok


def test_eigene_feiertage(oeffne, admin, feiertage_allein):
    tag = date(date.today().year + 1, 1, 1)
    page = oeffne(admin, "/admin/einstellungen.html")

    def speichern():
        page.click("#settings-form button[type=submit]")
        page.get_by_text("Einstellungen gespeichert.").wait_for()
        page.wait_for_load_state("networkidle")

    try:
        page.click("#holiday-add")
        zeile = page.locator(".holiday-row").last
        zeile.get_by_label("Bezeichnung").fill("Haus <b>zu</b>")
        zeile.get_by_label("Von").fill(tag.isoformat())
        zeile.get_by_label("jährlich").check()
        speichern()
        page.goto("/", wait_until="networkidle")
        page.evaluate("(t) => { const d = document.getElementById('booking-date'); d.max = ''; d.value = t; d.dispatchEvent(new Event('change')); }",
                      tag.isoformat())
        page.locator("#holiday-hint", has_text="Haus <b>zu</b>, Neujahr").wait_for()
        page.goto("/admin/einstellungen.html", wait_until="networkidle")
        page.get_by_role("button", name="Haus <b>zu</b> entfernen").click()
        speichern()
        assert admin.get("/api/admin/settings").json()["holidays.custom"] == []
    finally:
        admin.put("/api/admin/settings", json={"holidays.custom": []})


def test_feiertage_auch_vergangen(oeffne, admin, feiertage_allein):
    page = oeffne(admin, pfad=None)

    def me(route):
        daten = route.fetch().json()
        daten["settings"]["history_enabled"] = True
        route.fulfill(json=daten)

    page.route("**/api/me", me)
    page.route("**/api/availability*", lambda r: r.fulfill(json={"date": "", "bookings": {}}))
    page.goto("/", wait_until="networkidle")
    jahr = date.today().year
    for tag, text in ((f"{jahr - 3}-12-25", "Feiertag: "), (f"{jahr - 1}-01-01", "Feiertag: Neujahr")):
        page.fill("#booking-date", tag)
        page.locator("#holiday-hint", has_text=text).wait_for()
        assert "trotzdem möglich" not in page.locator("#holiday-hint").inner_text()
    page.fill("#booking-date", f"{jahr - 1}-01-03")
    page.wait_for_function("document.getElementById('holiday-hint').textContent === ''")


def test_import_hinweise(oeffne, admin):
    """Warnungen der Import-Antwort erscheinen als Text (Feld fehlt: nur Erfolgsmeldung)."""
    page = oeffne(admin, "/admin/raeume.html")
    stats = {k: 1 for k in ("rooms_created", "rooms_updated", "desks_created", "desks_updated",
                            "desks_deactivated", "parameters_created")}
    datei = {"name": "import.json", "mimeType": "application/json", "buffer": json.dumps({}).encode()}
    for zusatz, anzahl in (({"warnings": ["Hinweis 1", "<img src=x onerror=alert(1)>"]}, 2), ({}, 0)):
        page.unroute("**/api/admin/import")
        antwort = {"ok": True, "stats": stats, **zusatz}
        page.route("**/api/admin/import", lambda r: r.fulfill(json=antwort))
        page.set_input_files("#import-file", datei)
        page.click("#import-form button[type=submit]")
        page.locator(f"#import-result.{'warning' if anzahl else 'success'}").wait_for()
        assert page.locator("#import-result li").count() == anzahl
        assert page.locator("#import-result img").count() == 0
    pruefe_seite(page)


def test_anwesenheit_vor_buchungsende(oeffne, neuer_benutzer, neuer_bereich, suffix):
    """Uhrzeit der automatischen Anwesenheit liegt immer vor dem Buchungsende."""
    bereich = neuer_bereich(None, [tisch(f"T{suffix}", 100, 100)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    zum_bereich(page, bereich, morgen())
    tischform(page, f"T{suffix}").click()
    page.check("#auto-presence")
    zeit = page.locator("#auto-presence-time")
    assert zeit.input_value() == "8" and zeit.locator("option").count() == 24
    page.select_option("#booking-mode", "hours")
    page.select_option("#hour-from", "6")
    page.select_option("#hour-to", "8")
    assert zeit.input_value() == "6" and zeit.locator("option").count() == 8
    page.click("#dialog-book")
    page.get_by_text(f"Buchung für Schreibtisch T{suffix} wurde angelegt.").wait_for()
    pruefe_seite(page)


def test_bereich_deaktivieren(oeffne, admin, neuer_benutzer, neuer_bereich, suffix):
    """Deaktivieren mit künftigen Buchungen fragt nach und storniert erst dann."""
    bereich = neuer_bereich(None, [tisch(f"T{suffix}", 100, 100)])
    client = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    antwort = client.post("/api/bookings", json={
        "desk_id": bereich["desks"][0]["id"], "date": morgen(), "full_day": True})
    assert antwort.status_code == 201, antwort.text

    page = oeffne(admin, "/admin/raeume.html", dialoge=False)
    page.erlaubt = {409}
    fragen = []

    def beantworten(dialog):
        fragen.append(dialog.message)
        dialog.accept() if len(fragen) > 1 else dialog.dismiss()

    page.on("dialog", beantworten)
    zeile = page.locator("#rooms-body tr", has_text=bereich["room_number"])
    zeile.get_by_role("button", name="Bearbeiten").click()
    page.uncheck("#room-active")
    with page.expect_event("dialog"):
        page.click("#room-submit")
    assert len(fragen) == 1 and "1 künftige Buchung" in fragen[0] and "BESTAETIGUNG" not in fragen[0]
    assert len(client.get("/api/bookings/mine").json()["bookings"]) == 1
    page.click("#room-submit")
    page.get_by_text("Bereich gespeichert. 1 künftige Buchung(en) wurden storniert.").wait_for()
    zeile.get_by_text("inaktiv").wait_for()
    assert client.get("/api/bookings/mine").json()["bookings"] == []
    pruefe_seite(page)


def test_buchungsuebersicht_in_abschnitten(oeffne, admin):
    zeile = {"start": "2099-01-01T00:00:00", "end": "2099-01-02T00:00:00", "is_full_day": True, "status": "active",
             "desk_name": "T", "area_name": "B", "area_number": "1", "zimmer": "", "booked_for": "P", "booked_by": "P"}
    page = oeffne(admin, None)
    page.route("**/api/admin/bookings?*", lambda route: route.fulfill(json={
        "earliest": "2026-01-01", "retention_days": 30, "bookings": [{**zeile, "id": i} for i in range(1200)]}))
    page.goto("/admin/buchungen.html")
    zeilen, mehr = page.locator("#bookings-body tr"), page.locator("#bookings-more")
    for anzahl in (500, 1000):
        page.get_by_text(f"Weitere anzeigen ({anzahl} von 1200)").wait_for()
        assert zeilen.count() == anzahl
        mehr.click()
    assert zeilen.count() == 1200 and mehr.is_hidden()


def test_anwesenheit_je_sichtbarkeit(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich(None, [tisch("Anw", 100, 100)])
    antwort = {"me": {"present": False, "room_number": ""}, "present": []}
    for sicht, darf, rollen, text in (("all", True, [], "alle angemeldeten"), ("permission", False, ["Empfang"], "Empfang"),
                                      ("off", False, [], "")):
        page = oeffne(admin, None)
        daten = {**antwort, "visibility": sicht, "can_view": darf, "audience": rollen}
        page.route("**/api/presence", lambda r, _anfrage, daten=daten: r.fulfill(json=daten))
        with page.expect_response("**/api/presence"):
            page.goto("/", wait_until="networkidle")
        assert page.locator("#presence-card").is_visible() == (sicht != "off")
        assert page.locator("#presence-details").is_visible() == darf
        assert text in page.locator("#presence-audience").inner_text() or sicht == "off"
        zum_bereich(page, bereich)
        page.get_by_role("button", name="Schreibtisch Anw").click()
        page.locator("#desk-dialog").wait_for()
        assert page.locator("#auto-presence-box").is_visible() == (sicht != "off")

"""Serie im Buchungsdialog, Storno ab einem Termin, Kalender-Abo im Profil, Auslastung, Rollenrecht."""
from hilfen import anmelden, pruefe_seite


def oeffne_tisch(page):
    page.locator('#plan-svg .desk-shape[role=button][aria-label*="frei"], #plan-svg .desk-shape[role=button]').first.click()
    page.locator("#desk-dialog[open]").wait_for()


def test_serie_buchen(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create", "booking.series"])), "/")
    page.locator("#room-tabs button", has_text="(G2)").click()
    page.wait_for_load_state("networkidle")
    oeffne_tisch(page)
    assert page.locator("#series-options").is_hidden() and page.inner_text("#dialog-book") == "Buchen"
    page.get_by_label("Termin wiederholen").check()
    assert page.inner_text("#dialog-book") == "Serie buchen"
    assert page.locator("#series-days input:checked").count() == 1  # Wochentag des gewählten Datums
    page.locator("#series-preview strong", has_text="Terminen buchbar").wait_for()
    termine = page.locator("#series-preview li").count()
    assert termine >= 3
    page.locator("#series-skip").uncheck()
    page.wait_for_load_state("networkidle")
    pruefe_seite(page)
    # Ohne Wochentag: Hinweis statt Anfrage
    gewaehlt = page.locator("#series-days input:checked")
    wert = gewaehlt.get_attribute("value")
    gewaehlt.uncheck()
    page.click("#dialog-book")
    assert "Wochentag" in page.inner_text("#dialog-status")
    page.check(f"#series-days input[value='{wert}']")
    page.click("#dialog-book")
    page.locator("#page-status.success", has_text="Terminen gebucht").wait_for()

    page.goto("/meine-buchungen.html", wait_until="networkidle")
    zeilen = page.locator("#bookings-body tr")
    anzahl = zeilen.count()
    assert anzahl >= 3 and zeilen.first.get_by_text("Serie", exact=True).is_visible()
    with page.expect_download() as laden:
        zeilen.first.get_by_role("link").click()
    assert laden.value.suggested_filename.endswith(".ics")
    zeilen.nth(1).get_by_role("button", name="Serie").click()
    page.locator("#page-status", has_text=f"Stornierte Buchungen: {anzahl - 1}").wait_for()
    zeilen.nth(1).wait_for(state="detached")  # die Meldung erscheint vor der neu geladenen Liste
    assert zeilen.count() == 1
    assert zeilen.first.locator("button").count() == 1  # kein späterer Termin mehr
    zeilen.first.locator("button").click()
    page.locator("#empty-hint").wait_for()
    pruefe_seite(page)


def test_ohne_recht_keine_serie(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])), "/")
    oeffne_tisch(page)
    assert page.locator("#series-box").is_hidden() and page.locator("#dialog-book").is_visible()


def test_kalender_abo(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])), "/profil.html")
    assert page.locator("#calendar-delete").is_hidden()
    page.get_by_role("button", name="Link erzeugen").click()
    link = page.locator("#calendar-link")
    link.wait_for()
    adresse = link.input_value()
    assert "/api/calendar/" in adresse
    antwort = page.request.get(adresse)
    assert antwort.ok and antwort.text().startswith("BEGIN:VCALENDAR")
    page.reload(wait_until="networkidle")
    assert link.is_hidden() and page.get_by_role("button", name="Neuen Link erzeugen").is_visible()
    page.get_by_role("button", name="Abo abschalten").click()
    page.get_by_text("Es ist kein Kalenderlink eingerichtet.").wait_for()
    assert page.request.get(adresse).status == 404
    pruefe_seite(page)


def test_auslastung(oeffne, admin):
    page = oeffne(admin, "/admin/buchungen.html")
    zeile = page.locator("#occupancy-body tr", has_text="(G1)")
    zeile.wait_for()
    assert page.locator("#occupancy-head th").count() == 9 and "%" in zeile.inner_text()
    pruefe_seite(page)


def test_neue_rolle_darf_serien(oeffne, admin):
    page = oeffne(admin, "/admin/rollen.html")
    assert page.locator("#role-perms input:checked").evaluate_all("(f) => f.map((x) => x.value)") == ["booking.series"]
    page.locator("tr", has_text="Darf Schreibtische buchen").get_by_role("button", name="Bearbeiten").click()
    assert page.locator("[id='perm-booking.series']").is_enabled() and page.locator("[id='perm-booking.create']").is_disabled()

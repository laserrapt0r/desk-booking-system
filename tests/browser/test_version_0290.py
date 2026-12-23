"""Version 0.29.0: Logo, Impressum/Datenschutz, eigene Objektarten und Piktogramme in der Oberfläche."""
from hilfen import BASE, pruefe_seite, tisch, zimmer
from test_editor import oeffne_editor

SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100" onload="window.boese=1"><script>window.boese=1</script>
<rect width="200" height="100" fill="#cc2200"/><circle cx="100" cy="50" r="30" fill="#ffffff"/></svg>"""


def datei(inhalt=SVG, name="bild.svg", art="image/svg+xml"):
    return {"name": name, "mimeType": art, "buffer": inhalt}


def ohne_abgewehrtes(page):
    """Chromium meldet das unterbundene onload der Test-SVG und die eigene Fehlerseite für defektes XML."""
    assert not page.evaluate("window.boese")
    page.fehler[:] = [f for f in page.fehler if "inline event handler" not in f and "Applying inline style" not in f]


def test_objektart_von_der_verwaltung_bis_zum_plan(oeffne, admin, normal_user, neuer_bereich, suffix):
    name = f'Kicker <b>"{suffix}'
    page = oeffne(admin, "/admin/objektmasse.html")
    page.fill("#own-name", name)
    page.fill("#own-w", "160")
    page.fill("#own-h", "80")
    page.set_input_files("#own-file", datei())
    page.click("#own-form button[type=submit]")
    zeile = page.locator("#own-body tr", has_text=suffix)
    zeile.wait_for()
    assert zeile.locator("th").inner_text() == name
    page.wait_for_function("[...document.querySelectorAll('#own-body img')].every((i) => i.naturalWidth === 512)")
    # Unlesbares Bild: Meldung, Formular und Art bleiben
    zeile.locator("[data-own-edit]").click()
    assert page.input_value("#own-w") == "160" and page.locator("#own-preview").is_visible()
    page.set_input_files("#own-file", datei(b"<svg", "kaputt.svg"))
    page.click("#own-form button[type=submit]")
    page.locator(".alert.error", has_text="SVG").wait_for()
    page.click("#own-reset")
    assert page.input_value("#own-name") == ""
    ohne_abgewehrtes(page)
    pruefe_seite(page)

    try:
        bereich = neuer_bereich([zimmer(suffix)], [tisch(f"T-{suffix}", 100, 100)])
        key = next(o["key"] for o in admin.get("/api/object-types").json() if o["name"] == name)
        editor = oeffne_editor(oeffne, admin, bereich)
        editor.click(f'#palette-own [data-add="{key}"]')
        editor.locator("#prop-delete").wait_for()
        assert editor.input_value("#prop-w") == "1.6" and editor.input_value("#prop-h") == "0.8"
        for zeichen in ("fire_alarm", "wc_women", "escape_route_left"):
            editor.click(f'[data-add="{zeichen}"]')
            editor.locator("#prop-delete").wait_for()
        editor.click("#publish-btn")
        editor.locator(".alert.success").first.wait_for()
        pruefe_seite(editor)

        plan = oeffne(normal_user["client"])
        plan.locator("#room-tabs button", has_text=f"({bereich['room_number']})").click()
        plan.locator(f'image[href*="{key}"], image[href*="{key.replace(":", "%3A")}"]').first.wait_for()
        legende = plan.locator("#symbol-legend")
        legende.wait_for()
        for eintrag in (name, "Brandmelder", "Damen", "Fluchtweg"):
            assert eintrag in legende.inner_text()
        pruefe_seite(plan)

        # Neue Arten erscheinen nach dem Speichern ohne Neuladen; Flächen ohne Bild tragen ihren Namen
        neu = admin.post("/api/admin/object-types", json={"name": f"Podest {suffix}", "w": 30, "h": 30}).json()["key"]
        editor.click("#draft-btn")
        editor.locator(f'#palette-own [data-add="{neu}"]').click()
        editor.locator("#prop-delete").wait_for()
        editor.click("#publish-btn")
        editor.locator(".alert.success", has_text="veröffentlicht –").wait_for()
        plan.reload(wait_until="networkidle")
        plan.locator("#room-tabs button", has_text=f"({bereich['room_number']})").click()
        plan.locator(f'#plan-svg [role=img][aria-label="Podest {suffix}"]').wait_for()
        assert editor.locator(f'#palette-own [data-add="{neu}"]').count() == 1
    finally:
        for art in admin.get("/api/object-types").json():
            admin.delete(f"/api/admin/object-types/{art['key']}")


def test_palette_merkt_sich_die_gruppen(oeffne, admin, neuer_bereich, suffix):
    bereich = neuer_bereich([zimmer(suffix)], [tisch(f"T-{suffix}", 100, 100)])
    page = oeffne(admin, f"/admin/editor.html?id={bereich['id']}", palette_offen=False)
    offen = "[...document.querySelectorAll('details[data-palette]')].filter((d) => d.open && !d.hidden).map((d) => d.dataset.palette)"
    assert page.evaluate(offen) [:2] == ["raeume", "moebel"]
    page.click('[data-palette="piktogramme"] summary')
    page.click('[data-palette="raeume"] summary')
    page.wait_for_function("(localStorage.getItem('sdb_palette') || '').includes('raeume')")
    page.reload(wait_until="networkidle")
    assert page.evaluate(offen) [:2] == ["moebel", "piktogramme"]
    pruefe_seite(page)


def test_logo_und_rechtstexte(oeffne, admin, normal_user):
    page = oeffne(admin, "/admin/einstellungen.html")
    try:
        page.set_input_files("#logo-file", datei())
        page.click("#logo-upload")
        page.locator("header.site .brand-logo").wait_for()
        ohne_abgewehrtes(page)
        page.select_option("#logo-position", "right")
        page.fill("#logo-alt", "Musterfirma")
        page.select_option("#imprint-mode", "link")
        page.fill("#imprint-url", "https://www.example.com/impressum")
        page.select_option("#privacy-mode", "text")
        page.select_option("#privacy-language", "de")
        page.fill("#privacy-text", "## Wer wir sind\n\nMuster <img src=x onerror=alert(1)> GmbH")
        page.select_option("#privacy-language", "en")
        page.fill("#privacy-text", "## Who we are\n\nExample Ltd")
        page.click("#settings-form button[type=submit]")
        page.locator("header.site .site-logo").wait_for()
        links = page.locator("footer.site a")
        assert links.all_inner_texts() == ["Impressum", "Datenschutzerklärung"]
        assert page.locator("header.site .brand-logo").count() == 0
        pruefe_seite(page)
        # Eine verborgene, unfertige Adresse hält das Speichern nicht auf
        page.fill("#imprint-url", "www.example.com")
        page.set_input_files("#logo-file", datei())  # ausgewählt, aber nicht eigens hochgeladen
        page.select_option("#imprint-mode", "off")
        page.click("#settings-form button[type=submit]")
        page.wait_for_function("() => document.querySelectorAll('footer.site a').length === 1")
        page.wait_for_function("() => !document.getElementById('logo-file').files.length")
        ohne_abgewehrtes(page)
        page.select_option("#imprint-mode", "link")
        assert page.input_value("#imprint-url") == "https://www.example.com/impressum"
        page.click("#settings-form button[type=submit]")
        page.wait_for_function("() => document.querySelectorAll('footer.site a').length === 2")

        login = oeffne(None, "/login.html")
        assert login.get_by_role("img", name="Musterfirma").count() == 1
        login.locator("footer.site a", has_text="Datenschutzerklärung").click()
        login.locator("main h2, main h3", has_text="Wer wir sind").wait_for()
        assert login.locator("main img").count() == 0
        pruefe_seite(login)
        nutzer = oeffne(normal_user["client"], "/rechtliches.html?seite=datenschutz")
        nutzer.locator("main", has_text="GmbH").wait_for()
        pruefe_seite(nutzer)

        page.click("#logo-remove")
        page.locator("header.site .site-logo").wait_for(state="detached")
        pruefe_seite(page)
    finally:
        admin.delete("/api/admin/logo")
        leer = dict.fromkeys(("de", "en", "fr", "es", "it", "pt"), "")
        assert admin.put("/api/admin/settings", json={
            "app.logo_position": "left", "app.logo_alt": "", "legal.imprint_mode": "off", "legal.imprint_url": "",
            "legal.privacy_mode": "off", "legal.privacy_text": leer}).ok


def test_name_folgt_der_sprache(oeffne):
    page = oeffne(None, None)
    for sprache, name in (("de", "Shared-Desk-Buchung"), ("fr", "Réservation de bureaux partagés"), ("pt", "Reserva de Mesas")):
        page.context.add_cookies([{"name": "sdb_lang", "value": sprache, "url": BASE}])
        page.goto("/login.html", wait_until="networkidle")
        assert name in page.locator("body").inner_text() and name in page.title()

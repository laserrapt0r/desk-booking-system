"""Prüfrunden 0.21.0: veraltete Anzeigen, Neuanmeldung in anderem Tab, Tastatur."""
import json

from hilfen import anmelden, tisch, zimmer
from test_editor import waehle
from test_editor_feinheiten import element
from test_editor_gruppe import druecke, objekt
from test_editor_raeume import editor_im_bild, griffe, stand, ziehe
from test_buchen import morgen, tischform, zum_bereich


def test_plan_gesperrt_bis_antwort_und_unbekannt_bei_fehler(oeffne, admin, neuer_bereich, suffix):
    bereich = neuer_bereich(None, [tisch(f"P{suffix}", 100, 100)])
    page = oeffne(admin)
    zum_bereich(page, bereich, morgen())
    offen = []
    page.route("**/api/availability*", lambda r: offen.append(r))
    page.locator("#room-tabs button", has_text=f"({bereich['room_number']})").focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.querySelector('.plan-wrap').inert")
    # Der Reiter behält den Tastaturfokus
    assert bereich["room_number"] in page.evaluate("document.activeElement.textContent")
    page.erlaubt.add(500)
    offen.pop().fulfill(status=500, json={"detail": "Kaputt"})
    page.get_by_text("Kaputt").wait_for()
    assert not page.evaluate("document.querySelector('.plan-wrap').inert")
    assert tischform(page, f"P{suffix}").count() == 0
    assert "Belegung unbekannt" in page.locator("#plan-svg").inner_html()
    page.unroute("**/api/availability*")
    page.fill("#booking-date", "")
    page.get_by_text("Bitte ein Datum wählen.").wait_for()
    page.fill("#booking-date", morgen())
    tischform(page, f"P{suffix}").wait_for()


def test_inzwischen_vergeben_und_fokus(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a, b = f"A{suffix}", f"B{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100), tisch(b, 400, 100)])
    andere = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    zum_bereich(page, bereich, morgen())
    tischform(page, a).click()
    kennung = next(d["id"] for d in bereich["desks"] if d["name"] == a)
    assert andere.post("/api/bookings", json={"desk_id": kennung, "date": morgen()}).status_code == 201
    page.erlaubt.add(409)
    page.click("#dialog-book")
    page.locator("#dialog-status", has_text="bereits gebucht").wait_for()
    page.locator("#dialog-bookings li").wait_for()
    assert page.locator("#dialog-book").is_disabled()
    page.click("#dialog-close")
    assert tischform(page, a).count() == 0
    # Nach der Buchung per Tastatur liegt der Fokus wieder auf dem Tisch
    tischform(page, b).focus()
    page.keyboard.press("Enter")
    page.locator("#dialog-book").press("Enter")
    page.get_by_text(f"Buchung für Schreibtisch {b} wurde angelegt.").wait_for()
    assert b in page.evaluate("document.activeElement.getAttribute('aria-label') || ''")


def test_neu_angemeldet_in_anderem_tab(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a = f"N{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100)])
    konto = neuer_benutzer(rechte=["booking.create"])
    page = oeffne(anmelden(*konto))
    zum_bereich(page, bereich, morgen())

    def neue_sitzung(benutzer, passwort):
        r = page.request.post("/auth/login", data=json.dumps({"username": benutzer["username"], "password": passwort}),
                              headers={"Content-Type": "application/json"})
        assert r.ok, r.text()

    page.erlaubt.add(403)
    neue_sitzung(*konto)
    tischform(page, a).click()
    page.click("#dialog-book")
    page.get_by_text(f"Buchung für Schreibtisch {a} wurde angelegt.").wait_for()
    neue_sitzung(*neuer_benutzer(rechte=["booking.create"]))  # anderes Konto: nicht unbemerkt speichern
    page.click("#presence-in")
    page.get_by_text("ein anderes Konto angemeldet").wait_for()


def test_raumnummer_per_tastatur(oeffne, admin):
    page = oeffne(admin, None)
    page.route("**/api/room-numbers", lambda r: r.fulfill(json=["1.01", "1.02", "2.01"]))
    page.route("**/api/presence", lambda r: r.fulfill(json={
        "visibility": "all", "can_view": True, "audience": [], "me": {"present": False, "room_number": ""}, "present": []}))
    page.goto("/", wait_until="networkidle")
    feld, liste = page.locator("#presence-room"), page.locator("#room-ac-list")
    feld.focus()
    for taste in ("ArrowDown", "ArrowDown", "Enter"):
        page.keyboard.press(taste)
    assert feld.input_value() == "1.02" and liste.is_hidden()
    feld.fill("2")
    assert liste.is_visible()
    page.keyboard.press("Tab")
    assert liste.is_hidden()


def test_formulare_nach_import(oeffne, admin):
    page = oeffne(admin, None)
    page.route("**/api/admin/settings/import", lambda r: r.fulfill(json={"imported": 1, "skipped": []}))
    page.goto("/admin/einstellungen.html", wait_until="networkidle")
    stand = admin.get("/api/admin/settings").json()
    page.route("**/api/admin/settings", lambda r: r.fulfill(json={**stand, "booking.horizon_days": 77}))
    page.set_input_files("#settings-import-file", {"name": "e.json", "mimeType": "application/json", "buffer": b"{}"})
    page.locator("#settings-import-form button").click()
    page.wait_for_function("() => document.getElementById('horizon').value === '77'")
    # Bereich mit inzwischen anderswo angelegtem Stockwerk: Zuordnung bleibt
    page.route("**/api/admin/locations", lambda r: r.fulfill(json=[]))
    page.goto("/admin/raeume.html", wait_until="networkidle")
    page.locator("#rooms-body tr", has_text="G1").first.get_by_role("button", name="Bearbeiten").click()
    assert page.locator("#room-floor").input_value() != ""


def test_buchungsuebersicht_nur_letzte_antwort(oeffne, admin):
    page = oeffne(admin, None)
    page.goto("/admin/buchungen.html", wait_until="networkidle")
    offen = []
    page.route("**/api/admin/bookings?*", lambda r: offen.append(r))
    page.click("#range-apply")
    page.click("#range-apply")
    page.wait_for_timeout(200)
    assert len(offen) == 2
    antwort = {"earliest": "2026-01-01", "retention_days": 30, "bookings": []}
    offen[1].fulfill(json={**antwort, "retention_days": 2})
    page.locator("#retention-hint", has_text="werden 2 Tage").wait_for()
    offen[0].fulfill(json={**antwort, "retention_days": 1})
    page.wait_for_timeout(200)
    assert "werden 2 Tage" in page.locator("#retention-hint").inner_text()


def test_wechselpflicht_bleibt_beim_bearbeiten(oeffne, admin, neuer_benutzer):
    benutzer, _ = neuer_benutzer(rechte=["booking.create"], must_change_password=True)
    page = oeffne(admin, "/admin/benutzer.html")
    page.locator("tr", has_text=benutzer["username"]).get_by_role("button", name="Bearbeiten").click()
    page.fill("#edit-display", "Neuer Name")
    page.locator("#edit-form button[type=submit]").click()
    page.get_by_text("Änderungen gespeichert.").wait_for()
    neu = next(b for b in admin.get("/api/admin/users").json() if b["id"] == benutzer["id"])
    assert neu["display_name"] == "Neuer Name" and neu["must_change_password"]


def test_gemeinsame_tuer_und_geloeste_ueberlappung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([
        zimmer("b", 40, 40, 400, 300), zimmer("a", 440, 40, 400, 300), objekt("t", "door", 395, 180, 90, 12, rotation=90),
        objekt("s", "cabinet", 600, 100, 80, 40), objekt("frei", "cabinet", 600, 400, 80, 40)]))
    waehle(page, "Zimmer Zimmer a")
    ziehe(page, (500, 280), (500, 580))  # der Schrank landet auf dem freien
    assert element(page, "t")["x"] == 395  # Tür der gemeinsamen Wand bleibt beim zuerst angelegten Zimmer
    assert page.locator("#editor-svg .invalid-marker").count() == 1
    page.evaluate("""async () => { const { state } = await import("/js/editor/state.js");
      const { render } = await import("/js/editor/render.js");
      state.layout.elements = state.layout.elements.filter((e) => e.id !== "frei"); render(); }""")
    assert page.locator("#editor-svg .invalid-marker").count() == 0


def test_eckzug_mit_festem_winkel_ohne_ueberschneidung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 200, 300, 400, 300, corner_angles={"0": 90})]))
    waehle(page, "Zimmer Zimmer a")
    vorher = stand(page)["l"]
    ziehe(page, (600, 300), (300, 550))
    page.get_by_text("fest vorgegebenen Winkeln").wait_for()
    assert stand(page)["l"] == vorher


def test_griff_an_hochkanter_beschriftung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 100, 40, 120, 500, text="Besprechung Nord")]))
    waehle(page, "Zimmer Besprechung Nord")
    mitte = """() => { const b = document.querySelector("#editor-svg .text-block").getBoundingClientRect();
      return [b.x + b.width / 2, b.y + b.height / 2]; }"""
    vor = page.evaluate(mitte)
    griff = page.locator("#editor-svg .label-handle").bounding_box()
    x, y = griff["x"] + griff["width"] / 2, griff["y"] + griff["height"] / 2
    assert abs(y - vor[1]) < 60
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 12, steps=3)
    page.mouse.up()
    nach = page.evaluate(mitte)
    assert abs(nach[0] - vor[0]) < 4 and 6 < nach[1] - vor[1] < 18

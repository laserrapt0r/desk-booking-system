"""Version 0.29.1: Befunde der drei weiteren Prüfrunden in der Oberfläche."""
from datetime import date, timedelta

from hilfen import Client, tisch, zimmer
from test_editor_drehung import BILDWECHSEL, auswahl_aufheben, bild, editor, griff, klick


def test_buendiges_paar_um_45_grad(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", 100, 100, 900, 700)], [tisch("T1", 400, 400), tisch("T2", 400, 480, rotation=180)])
    page = editor(oeffne, admin, bereich)
    auswahl_aufheben(page)
    page.evaluate("""async () => {
      const { selectMany } = await import("/js/editor/selection.js");
      selectMany(T.state.desks.map((ref) => ({ kind: "desk", ref })));
    }""")
    page.fill("#turn-angle", "45")
    page.click("#turn-right")
    assert page.evaluate("T.state.desks.map((d) => d.rotation)") == [45, 225]
    with page.expect_response(lambda r: r.request.method == "PUT" and "/layout" in r.url) as antwort:
        page.click("#publish-btn")
    assert antwort.value.status == 200


def test_wandfeld_schliesst_bei_neuer_ecke(oeffne, admin, neuer_bereich):
    page = editor(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 600, 400)]))
    klick(page, 400, 450)
    page.evaluate("""async () => {
      const { showWallEditor } = await import("/js/editor/popups.js");
      T.state.selectedWallIndex = 2;
      showWallEditor(T.state.layout.elements.find((e) => e.id === "z-a"), 2);
    }""")
    page.locator("#wall-editor-input").wait_for()
    page.evaluate("document.getElementById('prop-corners').open = true")
    page.locator("#prop-corner-0-insert").dispatch_event("click")
    assert page.locator("#wall-editor").is_hidden() and page.evaluate("T.state.selectedWallIndex") is None


def test_winkelfeld_bleibt_beim_tippen(oeffne, admin, neuer_bereich):
    page = editor(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 600, 400)]))
    klick(page, 400, 450)
    page.mouse.move(*griff(page, "corner", 700, 500))
    page.locator("#corner-editor-input").wait_for()
    page.locator("#corner-editor-input").click()
    page.keyboard.press("Control+A")
    page.keyboard.type("8")
    page.mouse.move(*bild(page, 400, 300))
    page.wait_for_timeout(600)
    page.mouse.move(*griff(page, "corner", 100, 100))  # eine andere Ecke übernimmt das Feld nicht
    page.evaluate(BILDWECHSEL)
    assert page.locator("#corner-editor-input").is_visible()
    assert page.input_value("#corner-editor-input") == "8" and page.locator("#corner-editor-nr").inner_text() == "3"
    page.mouse.move(*bild(page, 400, 300))
    page.evaluate("document.activeElement.blur()")
    page.locator("#corner-editor").wait_for(state="hidden")


def test_vergangener_tag_ohne_buchen(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich(None, [tisch("T1", 150, 150)])
    assert admin.put("/api/admin/settings", json={"booking.history_enabled": True}).ok
    try:
        page = oeffne(admin, "/")
        for tag, buchbar in ((-1, False), (1, True)):
            page.fill("#booking-date", (date.today() + timedelta(days=tag)).isoformat())
            page.locator("#booking-date").dispatch_event("change")
            page.wait_for_load_state("networkidle")
            page.evaluate("""async (raum) => {
              const { state } = await import("/js/booking/state.js");
              const { openDialog } = await import("/js/booking/dialog.js");
              state.currentRoom = state.rooms.find((r) => r.id === raum);
              openDialog(state.currentRoom.desks[0]);
            }""", bereich["id"])
            assert page.locator("#timeframe-box").is_visible() is buchbar
            assert page.locator("#for-whom-box").is_visible() is buchbar
            assert ("vorbei" in page.locator("#dialog-status").inner_text()) is not buchbar
            page.click("#dialog-close")
    finally:
        admin.put("/api/admin/settings", json={"booking.history_enabled": False})


def test_zurueck_nach_abmelden(oeffne, neuer_benutzer):
    """Aus dem Speicher geholte Seite: nur für dasselbe Konto sichtbar, sonst neu laden."""
    konto, passwort = neuer_benutzer([])
    client = Client()
    assert client.login(konto["username"], passwort).ok
    page = oeffne(client, "/hilfe.html")
    holen = "() => { window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); }"
    page.evaluate(holen)
    page.wait_for_function("() => document.documentElement.style.visibility === ''")
    assert "/hilfe.html" in page.url
    page.context.clear_cookies()
    page.evaluate(holen)
    page.wait_for_url("**/login.html*")
    page.fehler.clear()  # die erwartete 401


def test_lange_namen_bleiben_auf_dem_tisch(oeffne, admin, neuer_bereich):
    lang = "Arbeitsplatz am Fenster Nordseite 12"
    raum = zimmer("a", 100, 100, 300, 400, text="Besprechungsraum Geschäftsführung", room_number="")
    bereich = neuer_bereich([raum], [tisch(lang, 180, 112), tisch("T2", 180, 300)])
    page = oeffne(admin, "/")
    page.evaluate("""async (raum) => {
      const { state } = await import("/js/booking/state.js");
      const { renderPlan, fitPlanView } = await import("/js/booking/plan.js");
      state.currentRoom = state.rooms.find((r) => r.id === raum);
      fitPlanView();
      renderPlan();
    }""", bereich["id"])
    masse = page.evaluate("""() => {
      const kasten = (n) => { const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
      return {
        tische: [...document.querySelectorAll("#plan-svg .desk-rect")].map(kasten),
        texte: [...document.querySelectorAll("#plan-svg .desk-label, #plan-svg .desk-state")].map(kasten),
        raum: [...document.querySelectorAll("#plan-svg text")].filter((n) => n.textContent.startsWith("Besprechungsraum")).map(kasten),
      };
    }""")
    assert len(masse["texte"]) == 4 and len(masse["raum"]) == 1
    for links, _, rechts, _ in masse["texte"]:
        assert masse["tische"][0][0] - 1 <= links and rechts <= masse["tische"][0][2] + 1
    a = masse["raum"][0]
    for b in masse["tische"]:  # die Zimmerbeschriftung weicht aus
        assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] + 1 or b[3] <= a[1] + 1, (a, b)


def test_masse_auf_dem_handy_lesbar(oeffne, admin):
    page = oeffne(admin, "/admin/objektmasse.html")
    for breite in (360, 768):
        page.set_viewport_size({"width": breite, "height": 800})
        assert page.locator("#obj-w-desk").evaluate("(e) => e.getBoundingClientRect().width") > 85
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_kontrollkaestchen_schluckt_keine_tasten(oeffne, admin, neuer_bereich):
    page = editor(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 600, 400)], [tisch("T1", 200, 200)]))
    klick(page, 600, 450)
    page.locator("#prop-beamer").check()
    page.keyboard.press("Control+z")
    assert not page.evaluate("T.state.layout.elements.find((e) => e.id === 'z-a').beamer")


def test_wandfeld_scrollt_mit(oeffne, admin, neuer_bereich):
    page = editor(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 600, 400)]))
    klick(page, 400, 450)
    page.evaluate("""async () => {
      const { showWallEditor } = await import("/js/editor/popups.js");
      showWallEditor(T.state.layout.elements.find((e) => e.id === "z-a"), 0);
    }""")
    abstand = """() => document.getElementById("wall-editor").getBoundingClientRect().top
      - document.getElementById("editor-svg").getBoundingClientRect().top"""
    vorher = page.evaluate(abstand)
    page.evaluate("window.scrollBy({ top: 120, behavior: 'instant' })")
    page.evaluate(BILDWECHSEL)
    assert page.locator("#wall-editor").is_visible() and abs(page.evaluate(abstand) - vorher) < 1


def test_zurueck_zeigt_aktuellen_stand(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich(None, [tisch("T1", 150, 150)])
    tag = (date.today() + timedelta(days=2)).isoformat()
    page = oeffne(admin, "/meine-buchungen.html")
    zeile = page.locator("#bookings-body tr", has_text=bereich["name"])
    assert zeile.count() == 0
    assert admin.post("/api/bookings", json={"desk_id": bereich["desks"][0]["id"], "date": tag, "full_day": True}).ok
    page.evaluate("() => { window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); }")
    zeile.wait_for()

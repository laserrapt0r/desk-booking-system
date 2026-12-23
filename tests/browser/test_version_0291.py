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

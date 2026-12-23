"""Regressionen aus dem Code-Audit zu 0.27.0: Raumeditor, Buchungsdialog, Sitzung und Formulare."""
import json

import pytest
from hilfen import anmelden, tisch, zimmer
from test_editor import waehle
from test_editor_drehung import editor, el, element, griff, klick, ziehe_bild
from test_editor_raeume import editor_im_bild, feld

RAUM = zimmer("a", 100, 100, 800, 600)


# ---------- Raumeditor ----------

@pytest.mark.parametrize("winkel", [90, 270, 30])
def test_gedrehte_wand_wandert_beim_langsamen_ziehen_nicht(oeffne, admin, neuer_bereich, winkel):
    """Viele kleine Schritte: Das andere Wandende muss stehen bleiben."""
    wand = element("wall", "w", 400, 396, 200, 8, color="#334155", rotation=winkel)
    page = editor(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 800, 700), wand], []))
    klick(page, 500, 400)
    ecke = """() => {
      const w = T.state.layout.elements.find((e) => e.id === "w");
      const r = w.rotation * Math.PI / 180, cx = w.x + w.w / 2, cy = w.y + w.h / 2;
      return [cx - w.w / 2 * Math.cos(r) + w.h / 2 * Math.sin(r), cy - w.w / 2 * Math.sin(r) - w.h / 2 * Math.cos(r)];
    }"""
    vorher = page.evaluate(ecke)
    ende = page.evaluate("""() => {
      const w = T.state.layout.elements.find((e) => e.id === "w"), r = w.rotation * Math.PI / 180;
      return [w.x + w.w / 2 + w.w / 2 * Math.cos(r), w.y + w.h / 2 + w.w / 2 * Math.sin(r), Math.cos(r), Math.sin(r)];
    }""")
    von = griff(page, "resize", ende[0], ende[1])
    ziehe_bild(page, von, (von[0] + 60 * ende[2], von[1] + 60 * ende[3]), schritte=60)
    assert el(page, "w", "w")["w"] > 230
    assert page.evaluate(ecke) == pytest.approx(vorher, abs=1)


def test_gangbreite_bei_dreieck(oeffne, admin, neuer_bereich):
    gang = element("corridor", "g", 1000, 100, 400, 200, color="#e5e7eb", corners=[
        {"x": 1000, "y": 100}, {"x": 1000, "y": 100}, {"x": 1400, "y": 300}, {"x": 1000, "y": 300}])
    page = editor(oeffne, admin, neuer_bereich([RAUM, gang], []))
    breite = page.evaluate("""async () => {
      const { setCorridorWidth, corridorWidth } = await import("/js/editor/corridors.js");
      const g = T.state.layout.elements.find((e) => e.id === "g");
      setCorridorWidth(g, 150);
      return [corridorWidth(g), g.w, g.h];
    }""")
    assert breite[0] == pytest.approx(150, abs=1.5) and breite[1] == 400 and breite[2] > 50


def test_laengenfeld_schliesst_beim_veroeffentlichen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], []))
    waehle(page, "Zimmer Zimmer a")
    page.evaluate("""async () => {
      const { showWallEditor } = await import("/js/editor/popups.js");
      const { state } = await import("/js/editor/state.js");
      showWallEditor(state.selected.ref, 0);
    }""")
    laenge = page.locator("#wall-editor-input")
    laenge.wait_for()
    page.route("**/api/admin/rooms/*/layout", lambda route: (page.wait_for_timeout(300), route.continue_()))
    page.evaluate("async () => { (await import('/js/editor/persistence.js')).publish(); }")
    assert not laenge.is_visible()
    page.locator("#page-status.success").wait_for()


def test_begonnene_eingabe_warnt_beim_verlassen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 150, 200)]))
    frage = """() => {
      const e = new Event("beforeunload", { cancelable: true });
      window.dispatchEvent(e);
      return e.defaultPrevented;
    }"""
    waehle(page, "Schreibtisch A")
    assert page.evaluate(frage) is False
    page.locator("#prop-x").press_sequentially("1")
    assert page.evaluate(frage) is True
    feld(page, "prop-x", 3)


# ---------- Buchungsdialog ----------

def _dialog(page):
    page.locator("#room-tabs button", has_text="(G2)").click()
    page.wait_for_load_state("networkidle")
    page.locator('#plan-svg .desk-shape[role=button][aria-label*="frei"]').first.click()
    page.locator("#desk-dialog[open]").wait_for()


def test_buchen_nach_abgewaehlter_serie(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create", "booking.series"])), "/")
    _dialog(page)
    serie = page.get_by_label("Termin wiederholen")
    serie.check()
    page.fill("#series-until", "2099-01-01")  # hinter dem Buchungshorizont
    serie.uncheck()
    page.click("#dialog-book")
    page.locator("#page-status.success").wait_for()


def test_neue_suche_hebt_auswahl_auf(oeffne, neuer_benutzer):
    """Sonst buchte Enter für die vorher gewählte Person."""
    anna, _ = neuer_benutzer(rechte=["booking.create"])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create", "booking.others"])), "/")
    _dialog(page)
    page.check('input[name="for-whom"][value="user"]')
    page.fill("#user-search", anna["username"])
    page.locator("#user-results button").first.click()
    assert anna["username"] in page.inner_text("#user-selected")
    page.fill("#user-search", "bernd")
    assert page.inner_text("#user-selected") == ""
    page.press("#user-search", "Enter")
    page.locator("#dialog-status", has_text="Bitte zuerst einen Benutzer auswählen").wait_for()


# ---------- Sitzung und Formulare ----------

@pytest.mark.parametrize("sprache", ["it", "pt"])
def test_erneut_speichern_nach_neuer_anmeldung(oeffne, neuer_benutzer, sprache):
    """Die Oberfläche erkannte den Fehler am Wortanfang „CSRF“, der in diesen Sprachen anders lautet."""
    konto = neuer_benutzer(rechte=["booking.create", "feedback.features"])
    client = anmelden(*konto)
    assert client.put("/api/me/language", json={"language": sprache}).ok
    page = oeffne(client, "/feedback.html")
    page.erlaubt |= {401, 403}
    page.fill("#feature-title", "Mein langer Wunsch")
    client.post("/auth/logout")
    knopf = page.locator("#feature-form button[type=submit]")
    knopf.click()
    page.locator("#page-status.error").wait_for()
    assert page.request.post("/auth/login", data=json.dumps({"username": konto[0]["username"], "password": konto[1]}),
                             headers={"Content-Type": "application/json"}).ok
    knopf.click()
    page.wait_for_function("() => document.getElementById('feature-title').value === ''")


def test_gescheitertes_abmelden_wird_gemeldet(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])), "/", dialoge=False)
    page.erlaubt.add(502)
    page.route("**/auth/logout", lambda route: route.fulfill(status=502, body=""))
    meldungen = []
    page.on("dialog", lambda d: (meldungen.append(d.message), d.accept()))
    page.click("#logout-btn")
    page.wait_for_timeout(200)
    assert "nicht erreichbar" in meldungen[0] and "login" not in page.url
    page.unroute("**/auth/logout")
    page.click("#logout-btn")
    page.wait_for_url("**/login.html*")


def test_text_bleibt_wenn_die_seite_nicht_fertig_laedt(oeffne, neuer_benutzer):
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])), None)
    page.erlaubt.add(503)
    page.route("**/api/bugreports/mine", lambda route: route.fulfill(status=503, body="{}"))
    page.goto("/feedback.html", wait_until="networkidle")
    page.fill("#bug-title", "Test 0270")
    page.fill("#bug-desc", "x")
    with page.expect_response(lambda r: r.url.endswith("/api/bugreports")) as antwort:
        page.locator("#bug-form button[type=submit]").click()
    assert antwort.value.status == 201


def test_status_springt_nach_fehler_zurueck(oeffne, admin, suffix):
    meldung = admin.post("/api/bugreports", data={"title": f"Status {suffix}", "description": "x"}).json()["id"]
    page = oeffne(admin, "/admin/fehlermeldungen.html")
    page.erlaubt.add(503)
    page.route(f"**/api/admin/bugreports/{meldung}", lambda route: route.fulfill(status=503, body="{}"))
    wahl = page.locator(f"#status-{meldung}")
    wahl.select_option("resolved")
    page.locator("#page-status.error").wait_for()
    assert wahl.input_value() == "new"

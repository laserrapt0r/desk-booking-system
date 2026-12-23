"""Regressionen aus den Prüfrunden zu 0.25.0: Raumeditor (Klick, Bezugsobjekt, Speichern) und Bedienung."""
from datetime import date, timedelta
import re

import pytest
from hilfen import anmelden, tisch, zimmer
from test_ausrichten import knopf, markiere, tische
from test_editor import waehle
from test_editor_raeume import editor_im_bild, feld, griffe, schirm, speichere_entwurf, stand, ziehe

RAUM = zimmer("a", 100, 100, 800, 600)
AUSWAHL = """async () => {
  const { state } = await import("/js/editor/state.js");
  const name = (e) => e.ref.name || e.ref.type;
  return [state.selected && name(state.selected), state.multiSelection.map(name)];
}"""


def drei_tische():
    return [tisch("A", 150, 200), tisch("B", 400, 260), tisch("C", 650, 330)]


# ---------- Raumeditor ----------

@pytest.mark.parametrize("eingabe", ["#turn-angle", "#rotate-level"])
def test_klick_in_den_plan_beendet_die_eingabe(oeffne, admin, neuer_bereich, eingabe):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 150, 200), tisch("B", 400, 260)]))
    page.locator(eingabe).fill("0" if eingabe == "#rotate-level" else "30")
    page.mouse.click(*schirm(page, 220, 240))
    page.keyboard.press("ArrowRight")
    assert tische(page)["A"]["x"] == 160
    page.keyboard.press("Delete")
    assert list(tische(page)) == ["B"]


def test_bezugsobjekt_nach_abwaehlen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], drei_tische()))
    waehle(page, "Schreibtisch A")
    markiere(page, (470, 300), (720, 370), (720, 370))  # C wieder abwählen
    assert page.evaluate(AUSWAHL) == ["B", ["A", "B"]]
    assert page.locator(".sel-reference").count() == 1
    markiere(page, (200, 650))  # ein Zimmer kann kein Bezugsobjekt sein: B bleibt es
    rahmen = page.locator(".sel-reference")
    assert rahmen.count() == 1 and rahmen.get_attribute("x") == "400"
    knopf(page, "Oberkanten auf gleiche Höhe")
    assert {n: d["y"] for n, d in tische(page).items()} == {"A": 260, "B": 260, "C": 330}
    # Strg+Klick auf das einzige gewählte Objekt wählt es ab
    waehle(page, "Schreibtisch A")
    markiere(page, (220, 300))
    assert page.evaluate(AUSWAHL) == [None, []]


def test_zittern_beim_klicken_verschiebt_nichts(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 2500, 1600)],
                                                       [tisch("A", 300, 300), tisch("B", 800, 312)]))
    x, y = schirm(page, 870, 350)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 1, y + 1)
    page.wait_for_timeout(50)
    page.mouse.up()
    assert (tische(page)["B"]["x"], tische(page)["B"]["y"]) == (800, 312)
    assert page.locator("#undo-btn").is_disabled()


def test_tastenbefehle_ruhen_waehrend_des_ziehens(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 150, 200), tisch("B", 150, 400)]))
    waehle(page, "Schreibtisch A")
    markiere(page, (220, 440))
    page.mouse.move(*schirm(page, 220, 440))
    page.mouse.down()
    x, y = schirm(page, 260, 470)
    page.mouse.move(x, y)
    page.wait_for_timeout(50)
    page.keyboard.press("Control+d")
    page.mouse.move(x + 5, y)
    page.wait_for_timeout(50)
    page.mouse.up()
    d = tische(page)
    assert list(d) == ["A", "B"] and d["B"]["y"] - d["A"]["y"] == 200 and d["A"]["x"] > 150
    page.keyboard.press("Control+d")  # nach dem Zug wieder frei
    assert len(tische(page)) == 4


def test_abgelehntes_speichern_zeigt_richtige_lage(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 600, 500, 800, 600)],
                                                       [tisch("A", 700, 600), tisch("B", 1000, 600)]))
    page.erlaubt.add(422)
    waehle(page, "Zimmer Zimmer a")
    feld(page, "prop-wall-0", 3)  # B liegt jetzt außerhalb
    waehle(page, "Schreibtisch A")
    assert "gespeichert" not in speichere_entwurf(page)
    assert float(page.input_value("#prop-x")) == tische(page)["A"]["x"] / 100 != 7


@pytest.mark.parametrize("winkel", [0, 30])
def test_rueckgaengig_und_einfuegen_nach_dem_speichern(oeffne, admin, neuer_bereich, winkel):
    """Speichern schiebt den Plan an den Rand: Das Bild muss danach auch beim Rückgängigmachen stehen bleiben."""
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 600, 500, 800, 600)], [tisch("A", 700, 600)]))
    feld(page, "rotate-level", winkel)
    ecke = lambda: stand(page)["l"]["elements"][0]  # noqa: E731
    waehle(page, "Schreibtisch A")
    page.keyboard.press("Control+c")
    page.keyboard.press("ArrowRight")
    page.locator("#draft-btn").scroll_into_view_if_needed()
    vorher = schirm(page, ecke()["x"], ecke()["y"])
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    assert ecke()["x"] != 600
    page.click("#undo-btn")
    assert schirm(page, ecke()["x"], ecke()["y"]) == pytest.approx(vorher, abs=1)
    assert tische(page)["A"]["x"] - ecke()["x"] == 100
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    page.keyboard.press("Control+v")
    kopie = next(d for n, d in tische(page).items() if n != "A")
    assert (kopie["x"] - ecke()["x"], kopie["y"] - ecke()["y"]) == (240, 100)  # rechts neben dem Original


def test_leere_beschriftung_bleibt_greifbar(oeffne, admin, neuer_bereich):
    schild = {"id": "l", "type": "label", "x": 300, "y": 300, "w": 160, "h": 30, "rotation": 0, "text": "", "color": "#334155"}
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM, schild], []))
    page.mouse.click(*schirm(page, 380, 315))
    assert page.evaluate(AUSWAHL)[0] == "label"
    page.fill("#prop-text", "Druckerraum")
    assert page.locator(".empty-label").count() == 0


def test_standardlaenge_fuer_gangabschnitte(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], []))
    page.evaluate("""async () => {
      const { state } = await import("/js/editor/state.js");
      state.adminSettings["editor.object_sizes"] = { ...state.adminSettings["editor.object_sizes"], corridor: { w: 600, h: 200 } };
    }""")
    page.click('[data-add="corridor"]')
    gang = stand(page)["l"]["elements"][-1]
    assert (gang["w"], gang["h"]) == (600, 200)


def test_gruppe_mit_bauteil_bleibt_im_raster(oeffne, admin, neuer_bereich):
    wand = {"id": "w", "type": "wall", "x": 1000, "y": 200, "w": 200, "h": 8, "rotation": 0, "text": "", "color": "#334155"}
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM, wand], [
        tisch("B", 420, 400, rotation=30), tisch("C", 600, 250, rotation=30)]))
    waehle(page, "Schreibtisch B")
    markiere(page, (1100, 204))
    ziehe(page, (490, 440), (503, 441))
    w = stand(page)["l"]["elements"][1]
    assert w["x"] == int(w["x"]) != 1000 and w["y"] == int(w["y"])


def test_drehung_angleichen_ohne_wand_und_rahmen_beim_zoomen(oeffne, admin, neuer_bereich):
    schrank = {"id": "k", "type": "cabinet", "x": 300, "y": 300, "w": 120, "h": 45, "rotation": 20, "text": "", "color": "#a16207"}
    page = editor_im_bild(oeffne, admin, neuer_bereich([schrank], []))
    waehle(page, "Schrank")
    knopf(page, "Drehung angleichen")
    assert "keine Wand" in page.locator("#page-status").inner_text()
    page.keyboard.down("Shift")
    page.mouse.move(*schirm(page, 280, 280))
    page.mouse.down()
    page.mouse.move(*schirm(page, 330, 320))
    page.mouse.wheel(0, -100)
    page.wait_for_timeout(50)
    page.mouse.move(*schirm(page, 440, 380))
    assert page.locator(".marquee").count() == 1
    page.mouse.up()
    page.keyboard.up("Shift")
    assert page.locator(".marquee").count() == 0


def innenwinkel(page):
    return page.evaluate("""async () => {
      const { state } = await import("/js/editor/state.js");
      const { cornerInteriorAngle, roomCorners } = await import("/js/geometry.js");
      const corners = roomCorners(state.layout.elements[0]);
      return corners.map((_, i) => cornerInteriorAngle(corners, i));
    }""")


def setze_winkel(page, ecke, wert):
    x, y, _ = griffe(page, "corner")[ecke]
    page.mouse.move(x, y)
    page.locator("#corner-editor-input").fill(str(wert))
    page.locator("#corner-editor-input").press("Enter")
    return page.locator("#corner-editor-state").inner_text()


def test_benachbarte_feste_winkel(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 200, 200, 700, 500)]))
    waehle(page, "Zimmer Zimmer a")
    assert setze_winkel(page, 2, 90) == "fest"  # der schon angezeigte Wert
    page.click("#corner-editor-auto")
    assert setze_winkel(page, 0, 80) == "fest" and setze_winkel(page, 1, 100) == "fest"
    assert innenwinkel(page)[:2] == pytest.approx([80, 100], abs=0.3)
    # Drei Winkel eines Vierecks legen den vierten fest: Er lässt sich nicht mehr frei wählen
    setze_winkel(page, 2, 60)
    page.get_by_text("Winkel anderer Ecken fest vorgegeben").wait_for()
    assert innenwinkel(page)[:2] == pytest.approx([80, 100], abs=0.3)
    # Ecke 4 entfernen: Die Vorgabe der Nachbarecke 1 entfällt, die von Ecke 2 bleibt
    x, y, _ = griffe(page, "corner")[3]
    page.mouse.click(x, y, button="right")
    assert stand(page)["l"]["elements"][0]["corner_angles"] == {"1": 100}
    assert innenwinkel(page)[1] == pytest.approx(100, abs=0.3)
    assert page.locator("#corner-editor").is_hidden()


def test_wandfeld_schliesst_beim_klick_in_den_plan(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], []))
    waehle(page, "Zimmer Zimmer a")
    page.mouse.click(*schirm(page, 500, 700))
    page.locator("#wall-editor-input").fill("7")
    page.mouse.click(*schirm(page, 400, 600))
    assert page.locator("#wall-editor").is_hidden()
    raum = stand(page)["l"]["elements"][0]
    assert raum["w"] == 700
    page.keyboard.press("ArrowRight")
    assert stand(page)["l"]["elements"][0]["x"] == raum["x"] + 10


def test_eckpunkt_nicht_auf_vorhandener_ecke(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 150, 200)]))
    eintrag = page.get_by_role("menuitem", name="Eckpunkt hinzufügen")
    page.mouse.click(*schirm(page, 98, 98), button="right")
    assert page.locator("#editor-context-menu").is_visible() and eintrag.count() == 0
    # Ein Klick in den Plan schließt das Menü
    x, y = schirm(page, 170, 270)
    page.mouse.click(*schirm(page, 860, 98), button="right")
    assert eintrag.is_visible()
    page.mouse.click(x, y)
    assert page.locator("#editor-context-menu").is_hidden()


def test_griff_nach_getippter_gangbreite(oeffne, admin, neuer_bereich):
    ecken = [(100, 100), (400, 100), (400, 250), (100, 250)]
    gang = {"id": "g", "type": "corridor", "x": 100, "y": 100, "w": 300, "h": 150, "rotation": 0, "text": "",
            "color": "#e5e7eb", "corners": [{"x": x, "y": y} for x, y in ecken]}
    page = editor_im_bild(oeffne, admin, neuer_bereich([gang], []))
    page.mouse.click(*schirm(page, 150, 215))
    page.fill("#prop-h", "2.5")
    ziehe(page, (400, 175), (460, 175))  # rechte Kante, ohne das Feld vorher zu verlassen
    p = stand(page)["l"]["elements"][0]["corners"]
    assert p[0]["x"] == p[3]["x"] == 100 and p[1]["x"] == p[2]["x"] > 440
    assert p[0]["y"] == p[1]["y"] and p[2]["y"] == p[3]["y"] and p[3]["y"] - p[0]["y"] == 250


def test_einfuegen_nach_wiederherstellen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 150, 200)]))
    page.click("#publish-btn")
    page.locator("#page-status.success").wait_for()
    original = tische(page)["A"]
    waehle(page, "Schreibtisch A")
    page.keyboard.press("Control+c")
    waehle(page, "Zimmer Zimmer a")
    feld(page, "prop-x", -3)
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    page.click("#restore-btn")
    page.locator("#page-status", has_text="wiederhergestellt").wait_for()
    page.click("#paste-btn")
    d = tische(page)
    kopie = next(t for n, t in d.items() if n != "A")
    assert d["A"] == original and (kopie["x"] - original["x"], kopie["y"]) == (140, original["y"])


def test_panel_zeigt_uebernommene_werte(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([RAUM], [tisch("A", 300, 300, rotation=90)]))
    waehle(page, "Schreibtisch A")
    feld(page, "prop-w", 2)
    d = tische(page)["A"]
    assert (float(page.input_value("#prop-x")), float(page.input_value("#prop-y"))) == (d["x"] / 100, d["y"] / 100)
    feld(page, "prop-h", 0.01)
    assert float(page.input_value("#prop-h")) == 0.1
    feld(page, "prop-name", "")
    assert page.input_value("#prop-name") == "A"


# ---------- Buchen, Profil, Verwaltung ----------

SERIE = ["booking.create", "booking.series", "booking.others"]


def zum_bereich(page, bereich):
    page.get_by_role("tab", name=re.compile(re.escape(bereich["room_number"]))).click()
    page.locator(f'#plan-svg[aria-label*="{bereich["room_number"]}"]').wait_for()  # der Plan dieses Bereichs
    page.wait_for_load_state("networkidle")


def test_serie_an_belegtem_tag(oeffne, neuer_bereich, neuer_benutzer):
    """Am gewählten Tag ist der Tisch belegt – die übrigen Termine lassen sich trotzdem buchen."""
    bereich = neuer_bereich(None, [tisch("A", 100, 100)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=SERIE)), "/")
    tag = page.input_value("#booking-date")
    andere = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    assert andere.post("/api/bookings", json={"desk_id": bereich["desks"][0]["id"], "date": tag, "full_day": True}).ok
    page.reload(wait_until="networkidle")
    zum_bereich(page, bereich)
    page.click("#view-list")  # im Plan ist ein ganztägig belegter Tisch nicht anwählbar
    page.locator("#desk-table").get_by_role("button", name="Details / Buchen").first.click()
    buchen = page.locator("#dialog-book")
    assert buchen.is_disabled()
    page.check("#series-on")
    page.locator("#series-preview strong").wait_for()
    assert buchen.is_enabled()
    page.uncheck("#series-on")
    assert buchen.is_disabled()


def test_serienvorschau_nennt_fehlende_person(oeffne, neuer_bereich, neuer_benutzer):
    bereich = neuer_bereich(None, [tisch("A", 100, 100), tisch("B", 400, 100)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=SERIE)), "/")
    zum_bereich(page, bereich)
    tisch_a, tisch_b = (page.locator("#plan-svg .desk-shape").nth(i) for i in (0, 1))
    tisch_a.press("Enter")
    page.check("#series-on")
    page.locator("#series-preview strong").wait_for()
    page.check("#for-user")
    assert page.inner_text("#series-preview").strip()
    page.check("#for-extern")
    page.locator("#extern-name").press_sequentially("Eva")
    page.locator("#series-preview strong").wait_for()  # ohne das Feld zu verlassen
    # Eine noch laufende Suche gehört nicht in den nächsten Dialog
    page.check("#for-user")
    page.locator("#user-search").press_sequentially("admin")
    page.click("#dialog-close")
    tisch_b.press("Enter")
    page.wait_for_timeout(600)
    page.check("#for-user")
    assert page.locator("#user-results button").count() == 0


def test_storno_im_dialog_behaelt_eingaben(oeffne, neuer_bereich, neuer_benutzer):
    bereich = neuer_bereich(None, [tisch("A", 100, 100)])
    client = anmelden(*neuer_benutzer(rechte=SERIE))
    tag = (date.today() + timedelta(days=1)).isoformat()  # heute wären die Stunden abends schon vorbei
    assert client.post("/api/bookings", json={"desk_id": bereich["desks"][0]["id"], "date": tag,
                                              "full_day": False, "start_hour": 16, "end_hour": 17}).ok
    page = oeffne(client, "/")
    page.fill("#booking-date", tag)
    page.wait_for_load_state("networkidle")
    zum_bereich(page, bereich)
    page.locator("#plan-svg .desk-shape").first.press("Enter")
    page.select_option("#booking-mode", "hours")
    page.select_option("#hour-from", "9")
    page.locator("[data-cancel]").press("Enter")
    page.locator("[data-cancel]").wait_for(state="detached")
    assert page.input_value("#booking-mode") == "hours" and page.input_value("#hour-from") == "9"
    assert page.evaluate("document.activeElement.id") == "dialog-close"


def test_kalenderlink_nach_passwortwechsel(oeffne, neuer_benutzer):
    benutzer, passwort = neuer_benutzer(rechte=["booking.create"])
    page = oeffne(anmelden(benutzer, passwort), "/profil.html")
    page.click("#calendar-create")
    page.locator("#calendar-link").wait_for()
    page.fill("#current-password", passwort)
    for kennung in ("#new-password", "#new-password2"):
        page.fill(kennung, "Ganz-Neu!8812x")
    page.click("#password-form button")
    page.locator("#page-status.success").wait_for()
    assert page.locator("#calendar-link").is_hidden() and page.locator("#calendar-delete").is_hidden()


def test_verwaltung_raeumt_auf(oeffne, admin, neuer_benutzer):
    assert admin.post("/api/admin/roles", json={"name": "Wird gelöscht", "permissions": []}).ok
    page = oeffne(admin, "/admin/rollen.html")
    titel = page.inner_text("#role-form-title")
    zeile = page.locator("#roles-body tr", has_text="Wird gelöscht")
    zeile.get_by_role("button", name="Bearbeiten").click()
    assert page.inner_text("#role-form-title") != titel
    zeile.get_by_role("button", name="Löschen").click()
    zeile.wait_for(state="detached")
    assert page.inner_text("#role-form-title") == titel
    # Meldung zu einem falschen Zeitraum verschwindet mit der Korrektur
    page.goto("/admin/buchungen.html", wait_until="networkidle")
    page.erlaubt |= {400, 422}
    ende = page.input_value("#occupancy-end")
    feld(page, "occupancy-end", "2020-01-01")
    page.locator("#page-status.error").wait_for()
    feld(page, "occupancy-end", ende)
    page.locator("#page-status.error").wait_for(state="detached")
    # Lange Fehlermeldungen sind vollständig zu lesen
    client = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    assert client.post("/api/bugreports", data={"title": "Lang", "description": "Zeile\n" * 60 + "Ende"}).ok
    page = oeffne(client, "/feedback.html")
    page.locator(".report-toggle").first.click()
    page.wait_for_timeout(500)
    hoehe, inhalt = page.locator(".report-detail-body.open").evaluate("(n) => [n.clientHeight, n.scrollHeight]")
    assert hoehe >= inhalt


def test_veraltete_formulare_rolle_und_standort(oeffne, admin, neuer_bereich):
    """Gesendet wird nur Geändertes: Was andere inzwischen geändert haben, bleibt."""
    rolle = admin.post("/api/admin/roles", json={"name": "Veraltet", "permissions": ["booking.create", "booking.others"]}).json()
    zuordnung = admin.post("/api/admin/ad-mappings", json={"group_dn": "CN=Veraltet", "role_id": rolle["id"]}).json()
    ort = admin.post("/api/admin/locations", json={"name": "Alter Ort", "timezone": "Europe/Berlin", "sort_order": 900}).json()["id"]
    stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "EG"}).json()["id"]
    bereich = neuer_bereich(floor_id=stock)
    try:
        page = oeffne(admin, "/admin/rollen.html")
        page.locator("#roles-body tr", has_text="Veraltet").get_by_role("button", name="Bearbeiten").click()
        assert admin.put(f"/api/admin/roles/{rolle['id']}", json={"revoke": ["booking.others"], "language": "en"}).ok
        page.fill("#role-name", "Umbenannt")
        page.click("#role-submit")
        page.locator("#mappings-body tr", has_text="CN=Veraltet").get_by_text("Umbenannt").wait_for()
        neu = next(r for r in admin.get("/api/admin/roles").json()["roles"] if r["id"] == rolle["id"])
        assert (neu["name"], neu["permissions"], neu["language"]) == ("Umbenannt", ["booking.create"], "en")
        page.locator("#roles-body tr", has_text="Umbenannt").get_by_role("button", name="Bearbeiten").click()
        page.click("#role-reset")
        assert page.evaluate("document.activeElement.id") == "role-name"

        page.goto("/admin/standorte.html", wait_until="networkidle")
        page.erlaubt.add(409)
        karte = page.locator("#locations .card", has_text="Alter Ort")
        karte.locator("[data-loc-edit]").click()
        page.locator("#location-dialog[open]").wait_for()
        assert admin.put(f"/api/admin/locations/{ort}", json={"timezone": "America/New_York"}).ok
        page.fill("#location-edit-address", "Weg 1")
        page.locator("#location-edit-form button[type=submit]").click()
        karte.get_by_text("America/New_York").wait_for()
        neu = next(o for o in admin.get("/api/admin/locations").json() if o["id"] == ort)
        assert (neu["address"], neu["timezone"]) == ("Weg 1", "America/New_York")
        # Eine alte Fehlermeldung verschwindet mit der nächsten Aktion
        karte.locator("[data-loc-del]").click()
        page.locator("#page-status.error").wait_for()
        karte.locator("form input").fill("OG")
        karte.locator("form input").press("Enter")
        karte.locator("li", has_text="OG").wait_for()
        assert page.locator("#page-status.error").count() == 0
        page.wait_for_function("document.activeElement.closest('[data-floor-form]') !== null")
    finally:
        admin.delete(f"/api/admin/ad-mappings/{zuordnung['id']}")
        admin.delete(f"/api/admin/roles/{rolle['id']}")
        admin.delete(f"/api/admin/rooms/{bereich['id']}")
        admin.delete(f"/api/admin/locations/{ort}")


def test_reset_link_im_offenen_tab(oeffne):
    page = oeffne(None, "/passwort-reset.html")
    assert page.locator("#request-form").is_visible()
    page.evaluate("location.hash = '#token=abcdefabcdefabcdef'")
    page.locator("#confirm-form").wait_for()
    assert "token" not in page.url


def test_anderswo_storniert(oeffne, admin, neuer_bereich, neuer_benutzer):
    bereich = neuer_bereich(None, [tisch("A", 100, 100)])
    client = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    page = oeffne(client, "/")
    tag = page.input_value("#booking-date")
    assert client.post("/api/bookings", json={"desk_id": bereich["desks"][0]["id"], "date": tag, "full_day": True}).ok
    page.goto("/meine-buchungen.html", wait_until="networkidle")
    verwaltung = oeffne(admin, "/admin/buchungen.html")
    for p in (page, verwaltung):
        p.erlaubt.add(404)
    kennung = client.get("/api/bookings/mine").json()["bookings"][0]["id"]
    assert client.delete(f"/api/bookings/{kennung}").ok
    page.locator("#bookings-body button").first.click()
    page.locator("#empty-hint").wait_for()
    assert "nicht gefunden" in page.locator("#page-status.error").inner_text()
    zeile = verwaltung.locator("#bookings-body tr", has_text=bereich["room_number"])
    zeile.get_by_role("button").click()
    zeile.get_by_text("storniert").wait_for()


def test_hilfe_ohne_tote_verweise(admin):
    for dokument in admin.get("/api/help/docs").json():
        html = admin.get(f"/api/help/docs/{dokument['key']}").json()["html"]
        tot = [z for z in re.findall(r'href="([^"]*)"', html) if not re.match(r"https?:|mailto:|[#/]", z)]
        assert not tot, (dokument["key"], tot)


def test_alle_sprachen_als_voreinstellung(oeffne, admin):
    page = oeffne(admin, "/admin/einstellungen.html")
    werte = page.locator("#app-language option").evaluate_all("(n) => n.map((o) => o.value)")
    page.goto("/admin/rollen.html", wait_until="networkidle")
    rollen = page.locator("#role-language option").evaluate_all("(n) => n.map((o) => o.value).filter(Boolean)")
    assert set(werte) - {"auto"} == set(rollen)


def test_fester_arbeitsplatz_ohne_namen(oeffne, neuer_benutzer, neuer_bereich, suffix):
    """Bei ausgeblendeten Namen liefert der Server nur, dass der Tisch vergeben ist (hier nachgestellt, weil die
    Einstellung für alle gleichzeitig laufenden Tests gilt)."""
    bereich = neuer_bereich(None, [tisch(f"F{suffix}", 300, 300)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])), None)

    def ohne_namen(route):
        antwort = route.fetch()
        bereiche = antwort.json()
        for b in bereiche:
            if b["id"] == bereich["id"]:
                b["desks"][0].update(is_assigned=True, assigned_to=None)
        route.fulfill(response=antwort, json=bereiche)
    page.route("**/api/rooms", ohne_namen)
    page.goto("/", wait_until="networkidle")
    page.get_by_role("tab", name=re.compile(bereich["room_number"])).click()
    page.locator("#plan-svg [role=img]", has_text=f"F{suffix}").filter(has_text="fester Arbeitsplatz").wait_for()
    page.click("#view-list")
    zeile = page.locator("tr", has_text=f"F{suffix}")
    assert "fester Arbeitsplatz" in zeile.inner_text()
    zeile.get_by_role("button", name="Details / Buchen").click()
    page.locator("#dialog-status", has_text="Fester Arbeitsplatz – nicht frei buchbar.").wait_for()

"""Raumeditor: Zimmerinhalt wandert mit, Hinweise und Prüfungen, Einrasten von Wänden,
Beschriftung in schmalen Zimmern, Einfügen ohne Stapeln."""
from hilfen import tisch, zimmer
from test_editor import waehle
from test_editor_gruppe import buero, druecke, objekt
from test_editor_raeume import editor_im_bild, feld, griffe, schirm, speichere_entwurf, stand, ziehe


def element(page, kennung):
    return next(e for e in stand(page)["l"]["elements"] if e["id"] == kennung)


def test_zimmer_nimmt_einrichtung_mit(oeffne, admin, neuer_bereich):
    raeume, tische = buero()
    raeume += [objekt("w", "wall", 300, 60, 100, 8), objekt("fremd", "cabinet", 700, 60, 80, 40)]
    page = editor_im_bild(oeffne, admin, neuer_bereich(raeume, tische))

    def lage():
        return [(element(page, k)["x"], element(page, k)["y"]) for k in ("z-a", "s", "t", "w")] + [
            (d["x"], d["y"]) for d in stand(page)["d"]]
    vorher = lage()
    waehle(page, "Zimmer Zimmer 1")
    for bewege in (lambda: ziehe(page, (350, 250), (370, 550)), lambda: druecke(page, "ArrowDown"),
                   lambda: feld(page, "prop-x", 9)):
        davor = lage()
        bewege()
        versatz = {(a[0] - v[0], a[1] - v[1]) for a, v in zip(lage(), davor)}
        assert len(versatz) == 1 and versatz != {(0, 0)}, versatz
    assert (element(page, "fremd")["x"], element(page, "fremd")["y"]) == (700, 60)
    for _ in range(3):
        page.click("#undo-btn")
    assert lage() == vorher


def test_tisch_in_der_wand_wird_gezeigt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 40, 40, 400, 300)], [tisch("frei", 100, 200), tisch("bündig", 40, 40), tisch("Wand", 350, 100)]))
    assert page.locator("#editor-svg .overhang-marker").count() == 1
    waehle(page, "Schreibtisch Wand")
    page.locator("#desk-wall-hint").wait_for()
    waehle(page, "Schreibtisch bündig")
    assert page.locator("#desk-wall-hint").count() == 0
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_tischnamen_stehen_nie_kopfueber(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", 40, 40, 500, 400)],
                            [tisch("Nord", 100, 100), tisch("Sued", 100, 180, rotation=180)])
    winkel = """(auswahl) => [...document.querySelectorAll(auswahl)].map((t) => {
      const m = t.getScreenCTM(); return [t.textContent, Math.round(Math.abs(Math.atan2(m.b, m.a) * 180 / Math.PI))]; })"""
    page = editor_im_bild(oeffne, admin, bereich)
    assert page.evaluate(winkel, "#editor-svg .desk-name") == [["Nord", 0], ["Sued", 0]]
    page = oeffne(admin)
    page.locator("#room-tabs button", has_text=f"({bereich['room_number']})").click()
    page.locator("#plan-svg .desk-label", has_text="Sued").wait_for()
    assert sorted(page.evaluate(winkel, "#plan-svg .desk-label")) == [["Nord", 0], ["Sued", 0]]


def test_winkel_mit_ueberschneidung_wird_abgelehnt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 600, 400)]))
    waehle(page, "Zimmer Zimmer a")
    vorher = stand(page)
    page.mouse.move(*schirm(page, 40, 40))
    page.locator("#corner-editor-input").fill("300")
    page.locator("#corner-editor-input").press("Enter")
    page.get_by_text("Wände des Zimmers überschneiden").wait_for()
    assert stand(page) == vorher


def test_wand_rastet_am_nachbarn_ein(oeffne, admin, neuer_bereich):
    gang = {**objekt("g", "corridor", 40, 700, 900, 100),
            "corners": [{"x": 40, "y": 700}, {"x": 940, "y": 700}, {"x": 940, "y": 800}, {"x": 40, "y": 800}]}
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 300, 400), zimmer("b", 500, 40, 300, 500), gang]))
    waehle(page, "Zimmer Zimmer a")
    ziehe(page, (340, 240), (494, 240))  # rechte Wand: Umriss auf Umriss
    assert max(p["x"] for p in element(page, "z-a")["points"]) == 500
    ziehe(page, (270, 440), (270, 534))  # untere Wand: auf gleicher Höhe wie der Nachbar
    assert max(p["y"] for p in element(page, "z-a")["points"]) == 540
    ziehe(page, (270, 540), (270, 691))  # an den Gang: Außenrand des Wandstrichs
    assert max(p["y"] for p in element(page, "z-a")["points"]) == 696


def test_schmales_zimmer_beschriftung_passt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([
        zimmer("a", 40, 40, 100, 400, text="Technikraum Serverschrank"), zimmer("b", 300, 40, 160, 80, text="Abstellkammer Nord"),
        zimmer("c", 600, 40, 400, 300, text="Büro")]))
    for block, wand in page.evaluate("""() => [...document.querySelectorAll("#editor-svg .text-block")].map((t) => {
      const kasten = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
      return [kasten(t), kasten(t.parentNode.querySelector("rect"))]; })"""):
        assert block[0] > wand[0] and block[1] > wand[1] and block[2] < wand[2] and block[3] < wand[3]
    assert page.locator('#editor-svg .text-block[transform*="rotate(-90)"]').count() == 1


def test_beschriftung_weicht_tischen_aus(oeffne, admin, neuer_bereich):
    """Vier Tische dicht unter der oberen Wand (Beispielpläne bis 0.21.0): Text und Tische überdecken sich nicht."""
    def vier(x, y, name):
        return [tisch(f"{name}{i}", x + cx - 70, y + cy - 40, rotation=r)
                for i, (cx, cy, r) in enumerate([(75, 110, 90), (75, 290, 90), (225, 110, 270), (225, 290, 270)])]
    bereich = neuer_bereich([
        zimmer("a", 40, 40, 300, 400), zimmer("b", 400, 40, 300, 400),
        zimmer("c", 760, 40, 300, 400, label_x=910, label_y=64)], [*vier(40, 40, "A"), *vier(760, 40, "C")])
    messen = """(svg) => { const kasten = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
      const tische = [...document.querySelectorAll(svg + " .desk-rect")].map(kasten);
      return [...document.querySelectorAll(svg + " .text-block")].map((t) => { const a = kasten(t);
        return [t.getAttribute("transform"), tische.some((b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3])]; }); }"""
    page = editor_im_bild(oeffne, admin, bereich)
    a, b, c = page.evaluate(messen, "#editor-svg")
    assert a[0] and not a[1]
    assert b == [None, False]
    assert c == [None, True]  # von Hand gesetzte Beschriftungen bleiben, wo sie sind


def test_eckpunkt_im_raster_und_nichts_gestapelt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 600, 400)]))
    page.mouse.click(*schirm(page, 333, 41), button="right")
    page.get_by_role("menuitem", name="Eckpunkt hinzufügen").click()
    neu = element(page, "z-a")["points"][1]
    assert neu["y"] == 40 and (neu["x"] - 40) % 10 == 0 and abs(neu["x"] - 333) <= 8
    for _ in range(3):
        page.click('[data-add="elevator"]')
    lagen = [(e["x"], e["y"]) for e in stand(page)["l"]["elements"] if e["type"] == "elevator"]
    assert len(set(lagen)) == 3
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    # Größengriff eines um 90° gedrehten Aufzugs zeigt die andere Diagonale
    assert griffe(page, "resize")
    vorher = page.locator(".handle.resize").evaluate("(g) => g.style.cursor")
    page.click("#turn-right")
    assert {vorher, page.locator(".handle.resize").evaluate("(g) => g.style.cursor")} == {"nwse-resize", "nesw-resize"}

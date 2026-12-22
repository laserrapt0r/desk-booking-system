"""Raumeditor: Zimmer und Gruppen duplizieren, kopieren, drehen; Wandlängen ohne schiefe
Zimmer; lesbare Beschriftung in gedrehter Ansicht."""
import pytest
from hilfen import tisch, zimmer
from test_editor import waehle
from test_editor_raeume import L_FORM, editor_im_bild, feld, schirm, speichere_entwurf, stand, vieleck


def objekt(kennung, art, x, y, w, h, **felder):
    return {"id": kennung, "type": art, "x": x, "y": y, "w": w, "h": h, "rotation": 0, "text": "",
            "color": "#9ca3af", **felder}


def buero():
    """Zimmer mit zwei Tischen (einer fest vergeben), Schrank und Tür in der unteren Wand."""
    return ([zimmer("a", 40, 40, 400, 300, text="Zimmer 1"), objekt("s", "cabinet", 60, 60, 80, 40),
             objekt("t", "door", 200, 336, 90, 8)],
            [tisch("A1", 60, 150), tisch("A2", 60, 230, assigned_username="admin")])


def druecke(page, taste):
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press(taste)


def rechtecke(page):
    s = stand(page)
    return sorted((o.get("type", "tisch"), o["x"], o["y"], o["w"], o["h"], o["rotation"])
                  for o in s["l"]["elements"] + s["d"])


def test_zimmer_duplizieren(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich(*buero()))
    vorher = stand(page)
    waehle(page, "Zimmer Zimmer 1")
    page.click("#duplicate-btn")
    druecke(page, "Control+d")  # die Kopie ist ausgewählt: das dritte Zimmer schließt an
    neu = stand(page)
    raeume = [e for e in neu["l"]["elements"] if e["type"] == "room"]
    assert [(r["x"], r["y"], r["w"], r["h"]) for r in raeume] == [(40, 40, 400, 300), (440, 40, 400, 300), (840, 40, 400, 300)]
    assert [r["text"] for r in raeume] == ["Zimmer 1", "Zimmer 2", "Zimmer 3"]
    assert [r["room_number"] for r in raeume] == ["R-a", "", ""]
    assert [e["x"] for e in neu["l"]["elements"] if e["type"] == "door"] == [200, 600, 1000]
    assert [(d["x"], d["y"]) for d in neu["d"]] == [(x + 400 * i, y) for i in range(3) for x, y in ((60, 150), (60, 230))]
    assert len({d["name"] for d in neu["d"]}) == 6
    assert [d["assigned_username"] for d in neu["d"]] == ["", "admin", "", "", "", ""]
    assert len({e["id"] for e in neu["l"]["elements"]}) == 9
    assert page.locator("#editor-svg .invalid-marker").count() == 0
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    for _ in range(2):
        page.click("#undo-btn")
    assert stand(page)["d"] == vorher["d"] and len(stand(page)["l"]["elements"]) == 3


def test_tische_kopieren_und_einfuegen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 40, 40, 700, 300), zimmer("b", 900, 40, 500, 300)], [tisch("A1", 100, 100), tisch("A2", 100, 180)]))
    assert page.locator("#paste-btn").is_disabled() and page.locator("#duplicate-btn").is_disabled()
    waehle(page, "Schreibtisch A1")
    page.keyboard.down("Control")
    page.mouse.click(*schirm(page, 170, 220))
    page.keyboard.up("Control")
    druecke(page, "Control+c")
    druecke(page, "Control+v")
    assert [(d["x"], d["y"]) for d in stand(page)["d"]][2:] == [(240, 100), (240, 180)]
    # Rechtsklick: Kopie an der Stelle, im anderen Zimmer; außerhalb wird abgelehnt
    page.mouse.click(*schirm(page, 1200, 180), button="right")
    page.click("text=Kopie hier einfügen")
    a, b = [(d["x"], d["y"]) for d in stand(page)["d"]][4:]
    assert abs(a[0] - 1130) <= 3 and abs(a[1] - 100) <= 3 and b == (a[0], a[1] + 80)
    page.mouse.click(*schirm(page, 820, 180), button="right")
    page.click("text=Kopie hier einfügen")
    page.get_by_text("An dieser Stelle nicht möglich").wait_for()
    assert len(stand(page)["d"]) == 6
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_volles_zimmer_meldet_platzmangel(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 160, 100)], [tisch("A1", 50, 50)]))
    waehle(page, "Schreibtisch A1")
    page.click("#duplicate-btn")
    page.get_by_text("Kein freier Platz für die Kopie").wait_for()
    assert len(stand(page)["d"]) == 1 and page.locator("#undo-btn").is_disabled()


def test_zimmer_mit_inhalt_drehen(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich(*buero()))
    vorher = rechtecke(page)
    waehle(page, "Zimmer Zimmer 1")
    page.click("#turn-right")
    raum = next(e for e in stand(page)["l"]["elements"] if e["type"] == "room")
    assert (raum["w"], raum["h"]) == (300, 400) and not raum.get("points")
    assert {d["rotation"] for d in stand(page)["d"]} == {90}
    for _ in range(3):
        page.click("#turn-right")
    assert rechtecke(page) == vorher  # volle Umdrehung ohne Abweichung
    page.fill("#turn-angle", "30")
    page.click("#turn-left")
    schraeg = stand(page)
    raum = next(e for e in schraeg["l"]["elements"] if e["type"] == "room")
    assert len(raum["points"]) == 4 and raum["label_rotation"] == 330
    assert {d["rotation"] for d in schraeg["d"]} == {330}
    assert page.locator("#editor-svg .invalid-marker").count() == 0
    page.click("#duplicate-btn")  # schräge Zimmer schließen bündig aneinander an
    raeume = [e for e in stand(page)["l"]["elements"] if e["type"] == "room"]
    (a, b), (c, d) = [raeume[0]["points"][i] for i in (1, 2)], [raeume[1]["points"][i] for i in (0, 3)]
    assert max(abs(a["x"] - c["x"]), abs(a["y"] - c["y"]), abs(b["x"] - d["x"]), abs(b["y"] - d["y"])) <= 2
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_drehen_mit_ueberlappung_wird_abgelehnt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a")], [tisch("A1", 100, 200), tisch("A2", 100, 280)]))
    vorher = stand(page)
    waehle(page, "Schreibtisch A1")
    page.click("#turn-right")
    page.get_by_text("Drehen hier nicht möglich").wait_for()
    assert stand(page) == vorher


@pytest.mark.parametrize("wand, laenge, soll", [
    (0, 7, [(40, 40), (740, 40), (740, 340), (340, 340), (340, 640), (40, 640)]),
    (1, 2, [(40, 40), (640, 40), (640, 240), (340, 240), (340, 640), (40, 640)]),
    (5, 7, [(40, -60), (640, -60), (640, 340), (340, 340), (340, 640), (40, 640)]),  # auch die letzte Wand
    (0, 2, None),  # Wand 3 würde umklappen
])
def test_wandlaenge_haelt_die_winkel(oeffne, admin, neuer_bereich, wand, laenge, soll):
    page = editor_im_bild(oeffne, admin, neuer_bereich([vieleck("L", L_FORM)]))
    vorher = stand(page)
    waehle(page, "Zimmer Zimmer L")
    feld(page, f"prop-wall-{wand}", laenge)
    if soll is None:
        page.get_by_text("ginge die Zimmerform nicht auf").wait_for()
        assert stand(page) == vorher
        assert page.locator(f"#prop-wall-{wand}").input_value() == "6"
    else:
        assert [(p["x"], p["y"]) for p in stand(page)["l"]["elements"][0]["points"]] == soll


def test_wandlaenge_rechteck_bleibt_rechteck(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 400, 300)]))
    waehle(page, "Zimmer Zimmer a")
    feld(page, "prop-wall-0", 5)
    feld(page, "prop-wall-1", 4)
    raum = stand(page)["l"]["elements"][0]
    assert (raum["x"], raum["y"], raum["w"], raum["h"]) == (40, 40, 500, 400) and not raum.get("points")


def test_beschriftung_bleibt_lesbar(oeffne, admin, neuer_bereich):
    """In jeder Ansicht steht kein Text auf dem Kopf, und die Blöcke bleiben an ihrem Platz."""
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 40, 40, 400, 300), objekt("l", "label", 600, 100, 100, 30, text="Empfang", rotation=90),
         objekt("k", "copier", 600, 300, 100, 80, text="Druck")]))
    lagen = """() => [...document.querySelectorAll("#editor-svg text")].map((t) => {
      const m = t.getScreenCTM(), g = (t.closest(".text-block") || t), b = g.getBBox();
      const c = new DOMPoint(b.x + b.width / 2, b.y + b.height / 2).matrixTransform(g.getCTM());
      const w = document.querySelector("#editor-svg > g").getCTM().inverse();
      const p = c.matrixTransform(w);
      return [t.textContent, Math.atan2(m.b, m.a) * 180 / Math.PI, p.x, p.y];
    })"""
    anfang = page.evaluate(lagen)
    assert len(anfang) == 5
    for grad in (90, 135, 180, 225, 270):
        page.fill("#rotate-level", str(grad))
        page.press("#rotate-level", "Enter")
        for (text, winkel, x, y), (_, _, x0, y0) in zip(page.evaluate(lagen), anfang):
            assert abs(winkel) <= 91, (grad, text, winkel)
            assert abs(x - x0) < 5 and abs(y - y0) < 5, (grad, text)

"""Raumeditor: Hilfslinien beim Ziehen, Ausrichten, Verteilen, Drehung angleichen und Auswahlrahmen –
auch in schräg stehenden Zimmern und bei gedrehter Ansicht."""
import math

import pytest
from hilfen import tisch, zimmer
from test_editor import waehle
from test_editor_raeume import editor_im_bild, schirm, speichere_entwurf, stand, vieleck, ziehe


def tische(page):
    return {d["name"]: {k: d.get(k) or 0 for k in ("x", "y", "w", "h", "rotation")} for d in stand(page)["d"]}


def ecken(d):
    """Ecken eines gedrehten Tischs."""
    w = math.radians(d["rotation"])
    mx, my = d["x"] + d["w"] / 2, d["y"] + d["h"] / 2
    return [(mx + a * math.cos(w) - b * math.sin(w), my + a * math.sin(w) + b * math.cos(w))
            for a in (-d["w"] / 2, d["w"] / 2) for b in (-d["h"] / 2, d["h"] / 2)]


def spanne(d, grad, quer=False):
    """(kleinste, größte) Koordinate längs einer um `grad` gedrehten Achse."""
    w = math.radians(grad + (90 if quer else 0))
    werte = [x * math.cos(w) + y * math.sin(w) for x, y in ecken(d)]
    return min(werte), max(werte)


def drehe(punkt, grad, um=(500, 500)):
    w = math.radians(grad)
    x, y = punkt[0] - um[0], punkt[1] - um[1]
    return um[0] + x * math.cos(w) - y * math.sin(w), um[1] + x * math.sin(w) + y * math.cos(w)


def schraeg(name, x, y, grad, **felder):
    """Tisch, dessen Mitte mit dem Zimmer um (500, 500) gedreht wurde."""
    mx, my = drehe((x + 70, y + 40), grad)
    return tisch(name, mx - 70, my - 40, rotation=grad, **felder)


def markiere(page, *punkte):
    page.locator("#editor-svg").evaluate("(n) => n.scrollIntoView({ block: 'center' })")
    page.keyboard.down("Control")
    for punkt in punkte:
        page.mouse.click(*schirm(page, *punkt))
    page.keyboard.up("Control")


def knopf(page, name):
    page.get_by_role("button", name=name, exact=True).click()


@pytest.mark.parametrize("grad", [0, 30])
def test_ziehen_rastet_auf_gleicher_hoehe(oeffne, admin, neuer_bereich, grad):
    raum = vieleck("a", [drehe(p, grad) for p in ((100, 100), (900, 100), (900, 900), (100, 900))])
    page = editor_im_bild(oeffne, admin, neuer_bereich([raum], [schraeg("A", 200, 300, grad), schraeg("B", 600, 500, grad)]))
    von = drehe((670, 540), grad)
    ziel = drehe((650, 344), grad)  # 4 cm neben der Höhe von A
    page.mouse.move(*schirm(page, *von))
    page.mouse.down()
    for i in range(1, 7):
        page.mouse.move(*schirm(page, von[0] + (ziel[0] - von[0]) * i / 6, von[1] + (ziel[1] - von[1]) * i / 6))
        page.wait_for_timeout(25)
    assert page.locator("#editor-svg .align-guide").count() >= 1
    page.mouse.up()
    assert page.locator("#editor-svg .align-guide").count() == 0
    d = tische(page)
    assert spanne(d["B"], grad, quer=True) == pytest.approx(spanne(d["A"], grad, quer=True), abs=0.05)
    # Umschalt schaltet den Magneten ab
    page.keyboard.down("Shift")
    mitte = (d["B"]["x"] + 70, d["B"]["y"] + 40)
    ziehe(page, mitte, (mitte[0] + 5, mitte[1] + 6))
    page.keyboard.up("Shift")
    assert spanne(tische(page)["B"], grad, quer=True)[0] != pytest.approx(spanne(d["A"], grad, quer=True)[0], abs=0.5)
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_ziehen_rastet_an_der_wand(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 800, 600)], [tisch("A", 400, 400)]))
    ziehe(page, (470, 440), (178, 147))
    d = tische(page)["A"]
    assert (d["x"], d["y"]) == (104, 104)  # Innenkante des 8 cm starken Wandstrichs


@pytest.mark.parametrize("grad", [0, 30])
def test_ziehen_rastet_in_der_zimmermitte(oeffne, admin, neuer_bereich, grad):
    raum = vieleck("a", [drehe(p, grad) for p in ((100, 100), (900, 100), (900, 900), (100, 900))])
    page = editor_im_bild(oeffne, admin, neuer_bereich([raum], [schraeg("A", 200, 300, grad)]))
    ziehe(page, drehe((270, 340), grad), drehe((503, 496), grad))
    d = tische(page)["A"]
    assert (d["x"] + 70, d["y"] + 40) == pytest.approx((500, 500), abs=0.8)  # Ecken liegen auf ganzen Zentimetern


@pytest.mark.parametrize("grad, ansicht", [(0, 0), (30, 0), (30, -30), (0, 90)])
def test_ausrichten_und_verteilen(oeffne, admin, neuer_bereich, grad, ansicht):
    raum = vieleck("a", [drehe(p, grad) for p in ((50, 50), (950, 50), (950, 950), (50, 950))])
    page = editor_im_bild(oeffne, admin, neuer_bereich([raum], [
        schraeg("A", 100, 300, grad), schraeg("B", 330, 317, grad), schraeg("C", 700, 280, grad)]))
    if ansicht:
        page.fill("#rotate-level", str(ansicht))
        page.press("#rotate-level", "Tab")
    # Oben, unten, links und rechts gelten auf dem Bildschirm
    gekippt = round((grad + ansicht) / 90) % 2 == 1
    waehle(page, "Schreibtisch A")
    assert page.locator("[data-align]").first.is_disabled()
    mitten = [drehe((d[0] + 70, d[1] + 40), grad) for d in ((330, 317), (700, 280), (100, 300))]
    markiere(page, *mitten[:2])
    assert page.locator("#editor-svg .sel-outline").count() == 3 and page.locator("#editor-svg .sel-reference").count() == 1
    vorher = tische(page)
    knopf(page, "Rechte Kanten auf eine Linie" if gekippt and ansicht == 90 else "Oberkanten auf gleiche Höhe")
    d = tische(page)
    # Bezug ist der zuletzt gewählte Tisch C, er bleibt stehen
    assert (d["C"]["x"], d["C"]["y"]) == (vorher["C"]["x"], vorher["C"]["y"])
    for name in "AB":
        assert spanne(d[name], grad, quer=True) == pytest.approx(spanne(d["C"], grad, quer=True), abs=0.05)
        assert spanne(d[name], grad) == pytest.approx(spanne(vorher[name], grad), abs=0.05)
    knopf(page, "Abstand ↕" if gekippt else "Abstand ↔")
    d = tische(page)
    a, b, c = (spanne(d[name], grad) for name in "ABC")
    assert b[0] - a[1] == pytest.approx(c[0] - b[1], abs=0.05)
    # Untereinander würden sie sich überlappen: abgelehnt, nichts verändert
    knopf(page, "Mitten auf gleiche Höhe" if gekippt else "Mitten untereinander")
    assert "überlappen" in page.inner_text("#page-status") and tische(page) == d
    for _ in range(2):
        page.click("#undo-btn")
    assert tische(page) == vorher
    # Krumme Koordinaten lassen sich speichern (dabei kann der ganze Plan verschoben werden)
    waehle(page, "Schreibtisch A")
    markiere(page, *mitten[:2])
    knopf(page, "Rechte Kanten auf eine Linie" if gekippt and ansicht == 90 else "Oberkanten auf gleiche Höhe")
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_drehung_angleichen(oeffne, admin, neuer_bereich):
    grad = 20
    raum = vieleck("a", [drehe(p, grad) for p in ((50, 50), (950, 50), (950, 950), (50, 950))])
    page = editor_im_bild(oeffne, admin, neuer_bereich([raum], [
        tisch("A", 300, 400), tisch("B", 600, 400, rotation=185)]))
    waehle(page, "Schreibtisch A")
    knopf(page, "Drehung angleichen")
    assert tische(page)["A"]["rotation"] == pytest.approx(20, abs=0.2)  # parallel zur nächsten Wand
    waehle(page, "Schreibtisch B")
    markiere(page, (370, 440))
    knopf(page, "Drehung angleichen")
    d = tische(page)
    assert d["B"]["rotation"] == pytest.approx(200, abs=0.2) and d["A"]["rotation"] == pytest.approx(20, abs=0.2)
    assert (d["B"]["x"], d["B"]["y"]) == (600, 400)


@pytest.mark.parametrize("ansicht", [0, 40])
def test_auswahlrahmen(oeffne, admin, neuer_bereich, ansicht):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 100, 100, 800, 600)], [
        tisch("A", 200, 200), tisch("B", 500, 200), tisch("C", 500, 500)]))
    if ansicht:
        page.fill("#rotate-level", str(ansicht))
        page.press("#rotate-level", "Tab")
        page.click("#zoom-reset")
    # Rahmen auf dem Bildschirm um alles: beginnt auf freier Fläche außerhalb des Zimmers
    punkte = [schirm(page, x, y) for x, y in ((90, 90), (910, 90), (910, 710), (90, 710))]
    xs, ys = [p[0] for p in punkte], [p[1] for p in punkte]
    page.keyboard.down("Shift")
    ziehe(page, (min(xs) - 3, min(ys) - 3), (max(xs) + 3, max(ys) + 3), welt=False)
    page.keyboard.up("Shift")
    assert page.locator("#editor-svg .marquee").count() == 0
    assert page.locator("#editor-svg .sel-outline").count() == 4  # drei Tische und das Zimmer
    if ansicht:
        return
    # Klick auf ein Objekt der Auswahl macht es zum Bezug, Ziehen bewegt alle
    page.mouse.click(*schirm(page, 570, 540))
    assert page.locator("#editor-svg .sel-outline").count() == 4
    assert page.input_value("#prop-name") == "C"
    vorher = tische(page)
    ziehe(page, (570, 540), (600, 560))
    d = tische(page)
    assert {n: (d[n]["x"] - vorher[n]["x"], d[n]["y"] - vorher[n]["y"]) for n in d} == dict.fromkeys("ABC", (30, 20))

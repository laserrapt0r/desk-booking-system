"""Raumeditor bei gedrehter Ansicht: Zeiger, Griffe, Einfügen und Navigation.

Grundsatz: Dieselbe Handlung – in Weltkoordinaten beschrieben und über die Kamera in
Bildschirmpunkte umgerechnet – muss bei jedem Ansichtswinkel dieselben Weltdaten
ergeben. Geprüft wird mit echten Mausbewegungen.
"""
import math

from hilfen import tisch, zimmer
from test_editor import STAND, oeffne_editor

# Kamera und Zustand des Editors (gleiche Modulinstanz wie die Seite) als window.T
EINRICHTEN = """async () => {
  const cam = await import("/js/editor/camera.js");
  const { state } = await import("/js/editor/state.js");
  window.T = { cam, state };
  document.getElementById("editor-svg").scrollIntoView({ block: "center", behavior: "instant" });
  // Rollen der Seite schließt das Kontextmenü: erst danach weitermachen
  await new Promise((fertig) => requestAnimationFrame(() => requestAnimationFrame(fertig)));
}"""
BILD = "([x, y]) => T.cam.worldToScreen({ x, y })"
ELEMENT = "(id) => JSON.parse(JSON.stringify(T.state.layout.elements.find((e) => e.id === id)))"
TISCH = "(name) => JSON.parse(JSON.stringify(T.state.desks.find((d) => d.name === name)))"
# Bildschirm-Mittelpunkte aller Griffe einer Klasse
GRIFFE = """(klasse) => [...document.querySelectorAll("#editor-svg .handle." + klasse)].map((g) => {
  const r = g.getBoundingClientRect();
  return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
})"""
BILDWECHSEL = "() => new Promise((fertig) => requestAnimationFrame(() => requestAnimationFrame(fertig)))"


def element(typ, kennung, x, y, w, h, **felder):
    return {"id": kennung, "type": typ, "x": x, "y": y, "w": w, "h": h, "rotation": 0,
            "text": "", "color": "#94a3b8", **felder}


def editor(oeffne, admin, bereich):
    page = oeffne_editor(oeffne, admin, bereich)
    page.evaluate(EINRICHTEN)
    return page


def winkel(page, grad):
    """Ansicht auf den Winkel drehen (Zahlenfeld der Werkzeugleiste)."""
    feld = page.locator("#rotate-level")
    feld.fill(str(grad))
    feld.dispatch_event("change")
    page.evaluate("document.activeElement.blur()")
    page.evaluate(EINRICHTEN)


def druecke(page, knopf):
    """Schaltfläche der Werkzeugleiste; danach liegt die Zeichenfläche wieder im Fenster."""
    page.click(knopf)
    page.evaluate(EINRICHTEN)


def bild(page, x, y):
    p = page.evaluate(BILD, [x, y])
    return p["x"], p["y"]


def griff(page, klasse, x, y):
    """Bildschirmpunkt des Griffs der Klasse, der dem Weltpunkt am nächsten liegt."""
    ziel = bild(page, x, y)
    punkte = page.evaluate(GRIFFE, klasse)
    assert punkte, f"kein Griff .{klasse}"
    naechster = min(punkte, key=lambda p: math.hypot(p["x"] - ziel[0], p["y"] - ziel[1]))
    return naechster["x"], naechster["y"]


def ziehe_bild(page, von, nach, taste=None, schritte=6):
    """Echter Mauszug zwischen zwei Bildschirmpunkten."""
    page.mouse.move(*von)
    if taste:
        page.keyboard.down(taste)
    page.mouse.down()
    for i in range(1, schritte + 1):
        page.mouse.move(von[0] + (nach[0] - von[0]) * i / schritte, von[1] + (nach[1] - von[1]) * i / schritte)
        page.evaluate(BILDWECHSEL)
    page.mouse.up()
    if taste:
        page.keyboard.up(taste)
    page.evaluate(BILDWECHSEL)


def ziehe(page, von, nach, **optionen):
    """Mauszug zwischen zwei Weltpunkten (beim aktuellen Ansichtswinkel)."""
    ziehe_bild(page, bild(page, *von), bild(page, *nach), **optionen)


def klick(page, x, y):
    page.mouse.click(*bild(page, x, y))
    page.evaluate(BILDWECHSEL)


def szene():
    """Zwei Zimmer (eines schief), Gang, Wand, Schrank, Spind und zwei Tische."""
    return ([
        zimmer("a", 100, 100, 500, 400),
        zimmer("b", 700, 100, 500, 400, points=[{"x": 700, "y": 100}, {"x": 1200, "y": 140},
                                                 {"x": 1200, "y": 500}, {"x": 700, "y": 500}]),
        element("corridor", "g1", 100, 560, 800, 150, color="#e5e7eb", corners=[
            {"x": 100, "y": 560}, {"x": 900, "y": 560}, {"x": 900, "y": 710}, {"x": 100, "y": 710}]),
        element("wall", "w1", 1000, 640, 300, 8, color="#334155"),
        element("cabinet", "s1", 1300, 200, 120, 45),
        element("locker", "l1", 1300, 350, 120, 50, text="Spinde"),
    ], [tisch("T1", 150, 180), tisch("T2", 350, 300)])


def gedreht(oeffne, admin, neuer_bereich, grad, elemente=None, tische=None):
    """Editor mit der Szene, auf den Winkel gedreht und eingepasst."""
    page = editor(oeffne, admin, neuer_bereich(*(szene() if elemente is None else (elemente, tische or []))))
    winkel(page, grad)
    druecke(page, "#zoom-reset")
    return page


def el(page, kennung, *felder):
    daten = page.evaluate(ELEMENT, kennung)
    return {f: daten.get(f) for f in felder} if felder else daten


def welt(page, x, y):
    """Weltpunkt unter einem Bildschirmpunkt."""
    p = page.evaluate("([x, y]) => T.cam.svgPoint({ clientX: x, clientY: y })", [x, y])
    return p["x"], p["y"]


def abstand(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def auswahl_aufheben(page):
    page.evaluate('async () => (await import("/js/editor/selection.js")).select(null)')


# --- Zeiger und Griffe: gleiche Handlung, gleiche Weltdaten -------------------------

def _schrank_ziehen(page):
    ziehe(page, (1360, 222), (1490, 292))
    return el(page, "s1", "x", "y")


def _zimmer_mit_tisch_ziehen(page):
    ziehe(page, (300, 420), (263, 473), taste="Shift")
    return el(page, "z-a", "x", "y"), page.evaluate(TISCH, "T1")["x"]


def _mehrfachauswahl_ziehen(page):
    page.keyboard.down("Control")
    klick(page, 1360, 222)
    klick(page, 1360, 390)
    page.keyboard.up("Control")
    ziehe(page, (1360, 222), (1390, 262))
    return el(page, "s1", "x", "y"), el(page, "l1", "x", "y")


def _groesse(page):
    klick(page, 1360, 222)
    ziehe_bild(page, griff(page, "resize", 1420, 245), bild(page, 1480, 275))
    return el(page, "s1", "x", "y", "w", "h")


def _drehen(page):
    klick(page, 1360, 222)
    ziel = (1360 + 88 * math.sin(math.radians(45)), 222.5 - 88 * math.cos(math.radians(45)))
    ziehe_bild(page, griff(page, "rotate", 1360, 222.5 - 88), bild(page, *ziel))
    return el(page, "s1", "rotation")


def _zimmerwand(page):
    klick(page, 300, 420)
    ziehe_bild(page, griff(page, "edge", 600, 300), bild(page, 680, 300), taste="Shift")
    return el(page, "z-a", "points")


def _zimmerecke(page):
    klick(page, 300, 420)
    ziehe_bild(page, griff(page, "corner", 600, 500), bild(page, 650, 530), taste="Shift")
    return el(page, "z-a", "points")


def _zimmerecke_rastet(page):
    klick(page, 300, 420)
    ziehe_bild(page, griff(page, "corner", 600, 500), bild(page, 650, 505))
    return el(page, "z-a", "points")


def _beschriftung(page):
    klick(page, 300, 420)
    # um eine feste Strecke ziehen: der Abstand des Griffs zum Text hängt vom Zoom ab
    von, a, b = griff(page, "label-handle", 350, 106), bild(page, 350, 106), bild(page, 300, 250)
    ziehe_bild(page, von, (von[0] + b[0] - a[0], von[1] + b[1] - a[1]))
    return el(page, "z-a", "label_x", "label_y")


def _gangecke(page):
    klick(page, 500, 635)
    ziehe_bild(page, griff(page, "vertex", 900, 710), bild(page, 930, 730), taste="Shift")
    return el(page, "g1", "corners")


def _gangecke_rastet(page):
    klick(page, 500, 635)
    ziehe_bild(page, griff(page, "vertex", 900, 710), bild(page, 940, 716))
    return el(page, "g1", "corners")


def _gangkante_rastet(page):
    klick(page, 500, 600)
    ziehe_bild(page, griff(page, "edge", 500, 560), bild(page, 500, 510))
    return el(page, "g1", "corners")


def _wandlaenge(page):
    klick(page, 1100, 644)
    ziehe_bild(page, griff(page, "resize", 1300, 644), bild(page, 1350, 644))
    return el(page, "w1", "x", "y", "w", "h")


HANDLUNGEN = [_schrank_ziehen, _zimmer_mit_tisch_ziehen, _mehrfachauswahl_ziehen, _groesse, _drehen,
              _zimmerwand, _zimmerecke, _zimmerecke_rastet, _beschriftung, _gangecke, _gangecke_rastet, _gangkante_rastet,
              _wandlaenge]


def test_gleiche_handlung_gleiche_daten(oeffne, admin, neuer_bereich):
    """Verschieben, Griffe, Einrasten und Mehrfachauswahl: bei jedem Ansichtswinkel
    (auch verkleinert und verschoben) entstehen dieselben Weltdaten wie bei 0°."""
    page = editor(oeffne, admin, neuer_bereich(*szene()))
    anfang, soll = page.evaluate(STAND), None
    for grad in (0, 30, 137, 270):
        winkel(page, grad)
        druecke(page, "#zoom-reset")
        if grad == 30:
            page.mouse.move(*bild(page, 760, 400))
            page.mouse.wheel(0, 200)
            page.mouse.down(button="middle")
            page.mouse.move(*bild(page, 700, 430), steps=3)
            page.mouse.up(button="middle")
        ergebnis = {}
        for handlung in HANDLUNGEN:
            ergebnis[handlung.__name__] = handlung(page)
            for _ in range(6):
                if page.evaluate(STAND) == anfang:
                    break
                page.keyboard.press("Control+z")
            assert page.evaluate(STAND) == anfang, handlung.__name__
            auswahl_aufheben(page)
        soll = soll or ergebnis
        assert ergebnis == soll, f"Ansicht {grad}°"
    # Magnet: linke Kante an der rechten des Spinds (1420), Oberkante auf der Unterkante von T1 (260)
    assert soll["_schrank_ziehen"] == {"x": 1420, "y": 260} and soll["_drehen"] == {"rotation": 45}
    assert soll["_zimmerecke_rastet"]["points"][2] == {"x": 650, "y": 500}
    # Die Gangecke folgt dem Zeiger (kein Hängenbleiben an der eigenen alten Lage) …
    assert soll["_gangecke"]["corners"][2] == {"x": 930, "y": 730}
    # … und rastet ohne Shift auf die Flucht der Nachbarecke
    assert soll["_gangecke_rastet"]["corners"][2] == {"x": 940, "y": 710}


def test_pfeiltasten_und_felder(oeffne, admin, neuer_bereich):
    """Pfeiltasten folgen der Bildschirmrichtung; Wand- und Eckfeld liegen am Element."""
    page = gedreht(oeffne, admin, neuer_bereich, 137)
    klick(page, 1360, 222)
    start = el(page, "s1", "x", "y")
    for taste, richtung in (("ArrowRight", (1, 0)), ("ArrowUp", (0, -1))):
        vor = bild(page, 1360, 222)
        a = el(page, "s1", "x", "y")
        page.keyboard.press(taste)
        b = el(page, "s1", "x", "y")
        nach = bild(page, 1360 + b["x"] - a["x"], 222 + b["y"] - a["y"])
        weg = (nach[0] - vor[0], nach[1] - vor[1])
        assert 9 <= math.hypot(b["x"] - a["x"], b["y"] - a["y"]) <= 11
        assert (weg[0] * richtung[0] + weg[1] * richtung[1]) / math.hypot(*weg) > 0.99, taste
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowDown")
    assert el(page, "s1", "x", "y") == start
    page.keyboard.press("Control+z")

    klick(page, 300, 420)
    page.mouse.click(*griff(page, "edge", 600, 300))
    feld = page.locator("#wall-editor").bounding_box()
    assert abstand((feld["x"], feld["y"]), bild(page, 600, 300)) < 30
    assert page.locator("#wall-editor-input").input_value() == "4"
    page.keyboard.press("Escape")
    page.mouse.move(*griff(page, "corner", 600, 500))
    feld = page.locator("#corner-editor").bounding_box()
    assert abstand((feld["x"], feld["y"]), bild(page, 600, 500)) < 30
    assert page.locator("#corner-editor-input").input_value() == "90"


# --- Navigation ------------------------------------------------------------------------

MASSSTAB = "() => document.getElementById('editor-svg').getScreenCTM().a"
SVG = """() => { const r = document.getElementById("editor-svg").getBoundingClientRect();
  return { x: r.x, y: r.y, w: r.width, h: r.height }; }"""


def test_hoher_ausschnitt(oeffne, admin, neuer_bereich):
    """Nach Drehen um 90° ist der eingepasste Ausschnitt höher als die Zeichenfläche:
    den Maßstab bestimmt dann die Höhe. Zoomanzeige, Verschieben und Fangradius
    müssen damit rechnen; auch die leeren Ränder verschieben und wählen ab."""
    page = editor(oeffne, admin, neuer_bereich(*szene()))
    winkel(page, 90)
    gedreht_massstab, anzeige = page.evaluate(MASSSTAB), page.locator("#zoom-level").inner_text()
    druecke(page, "#zoom-reset")
    assert page.locator("#zoom-level").inner_text() == "100 %"
    # Drehen allein ändert die Vergrößerung nicht – die Anzeige nennt sie relativ zu „Einpassen“
    assert abs(int(anzeige.split()[0]) - 100 * gedreht_massstab / page.evaluate(MASSSTAB)) <= 1

    # Freie Fläche zwischen Zimmern und Gang ziehen: der Plan folgt dem Zeiger
    start = bild(page, 650, 530)
    ziel = (start[0] + 90, start[1] + 60)
    unter_zeiger = welt(page, *start)
    ziehe_bild(page, start, ziel)
    assert abstand(welt(page, *ziel), unter_zeiger) < 1.5

    # Mausrad: der Weltpunkt unter dem Zeiger bleibt stehen
    unter_zeiger = welt(page, *ziel)
    page.mouse.wheel(0, -300)
    page.evaluate(BILDWECHSEL)
    assert abstand(welt(page, *ziel), unter_zeiger) < 1.5
    druecke(page, "#zoom-reset")

    # Magnet: 20 cm vor dem Nachbarzimmer sind hier 9 Bildschirm-px – innerhalb der 14 px Fangweite
    ziehe(page, (300, 420), (380, 420))
    assert el(page, "z-a", "x") == {"x": 200}

    # Leerer Rand neben der Grundfläche: Klick wählt ab, Ziehen verschiebt die Ansicht
    svg = page.evaluate(SVG)
    rand = (svg["x"] + 12, svg["y"] + 12)
    assert page.evaluate("([x, y]) => document.elementFromPoint(x, y).id", list(rand)) == "editor-svg"
    page.mouse.click(*rand)
    assert page.evaluate("() => T.state.selected") is None
    unter_zeiger = welt(page, *rand)
    ziehe_bild(page, rand, (rand[0] + 80, rand[1] + 50))
    assert abstand(welt(page, rand[0] + 80, rand[1] + 50), unter_zeiger) < 1.5


def test_zuruecksetzen_behaelt_bildmitte(oeffne, admin, neuer_bereich):
    """„Zurücksetzen“ dreht um die Bildmitte zurück (wie die Eingabe von 0°): die Stelle, an
    der gearbeitet wird, bleibt im Bild; ein offenes Wandfeld bleibt nicht verwaist stehen."""
    page = gedreht(oeffne, admin, neuer_bereich, 90)
    klick(page, 300, 420)
    page.mouse.move(*bild(page, 600, 300))
    page.mouse.wheel(0, -300)
    page.mouse.wheel(0, -300)
    page.evaluate(BILDWECHSEL)
    page.mouse.click(*griff(page, "edge", 600, 300))
    page.locator("#wall-editor").wait_for()

    def bildmitte():
        svg = page.evaluate(SVG)
        return welt(page, svg["x"] + svg["w"] / 2, svg["y"] + svg["h"] / 2)

    vorher = bildmitte()
    druecke(page, "#rotate-reset")
    assert page.locator("#rotate-level").input_value() == "0"
    assert abstand(bildmitte(), vorher) < 1.5
    assert page.locator("#wall-editor").is_hidden()


# --- Einfügen ---------------------------------------------------------------------------

NEU = """async () => {
  const { placementValid } = await import("/js/editor/placement.js");
  const { rotatedCorners } = await import("/js/geometry.js");
  const { kind, ref } = T.state.selected;
  const svg = document.getElementById("editor-svg").getBoundingClientRect();
  const ecken = (ref.corners?.length ? ref.corners : ref.points?.length ? ref.points : rotatedCorners(ref))
    .map((p) => T.cam.worldToScreen(p));
  // größte Abweichung einer Kante von den Bildschirmachsen in Grad
  const schief = Math.max(...ecken.map((p, i) => {
    const q = ecken[(i + 1) % ecken.length];
    const grad = Math.abs(Math.atan2(q.y - p.y, q.x - p.x) * 180 / Math.PI) % 90;
    return Math.min(grad, 90 - grad);
  }));
  return { gueltig: placementValid(ref, kind, ref), schief,
           sichtbar: ecken.every((p) => p.x >= svg.x && p.x <= svg.right && p.y >= svg.y && p.y <= svg.bottom) };
}"""


def test_einfuegen_in_gedrehter_ansicht(oeffne, admin, neuer_bereich):
    """Neue Objekte erscheinen bildschirmgerade im Bild – und so, dass der Plan gespeichert
    werden kann: die Platzsuche muss die gedrehte Lage prüfen, nicht die ungedrehte."""
    page = gedreht(oeffne, admin, neuer_bereich, 15)
    for typ in ("desk", "desk", "desk", "meeting", "cabinet", "cabinet", "locker", "room", "corridor", "stairs"):
        druecke(page, f'[data-add="{typ}"]')
        neu = page.evaluate(NEU)
        assert neu["gueltig"] and neu["sichtbar"] and neu["schief"] < 1, (typ, neu)
    # Rechtsklick: Tisch wird an der Klickstelle in seiner gedrehten Lage geprüft
    tische = len(page.evaluate("() => T.state.desks"))
    page.mouse.click(*bild(page, 950, 250), button="right")
    page.locator("#editor-context-menu").get_by_role("menuitem", name="Schreibtisch", exact=True).click()
    assert len(page.evaluate("() => T.state.desks")) == tische + 1 and page.evaluate(NEU)["gueltig"]
    page.click("#draft-btn")
    page.locator("#page-status.success").wait_for()


INNENWINKEL = """async () => {
  const { cornerInteriorAngle } = await import("/js/geometry.js");
  const p = T.state.selected.ref.points;
  return p.map((_, i) => cornerInteriorAngle(p, i));
}"""


def test_eckzug_in_gedrehter_ansicht(oeffne, admin, neuer_bereich):
    """Ein in der gedrehten Ansicht gezeichnetes Zimmer rastet beim Eckzug wie ein
    ungedrehtes bei 0° auf die Flucht der Nachbarecke (rechter Winkel bleibt)."""
    page = gedreht(oeffne, admin, neuer_bereich, 30, [zimmer("a", 100, 100, 500, 400)])
    druecke(page, '[data-add="room"]')
    assert page.evaluate("() => T.state.selected.ref.label_rotation") == 330
    ecken = page.evaluate("() => T.state.selected.ref.points.map((p) => T.cam.worldToScreen(p))")
    unten_rechts = max(ecken, key=lambda p: p["x"] + p["y"])
    # nach rechts gezogen, 4 px zu tief losgelassen
    ziehe_bild(page, (unten_rechts["x"], unten_rechts["y"]), (unten_rechts["x"] + 60, unten_rechts["y"] + 4))
    innen = page.evaluate(INNENWINKEL)
    unten_links = ecken.index(max(ecken, key=lambda p: p["y"] - p["x"]))
    assert abs(innen[unten_links] - 90) < 0.2, innen
    assert abs(innen[ecken.index(unten_rechts)] - 90) > 5  # die Ecke selbst wurde verzogen

    # Zurück zum Rechteck: die mitgedrehte Beschriftung steht wieder gerade
    page.click("#prop-rectify")
    assert not page.evaluate("() => T.state.selected.ref.label_rotation")


# --- Speichern --------------------------------------------------------------------------

def test_speichern_behaelt_ansicht(oeffne, admin, neuer_bereich):
    """Speichern rückt den Plan in den positiven Bereich; das Bild bleibt dabei stehen.
    Veröffentlichen behält Drehung, Zoom und Ausschnitt. Die Daten hängen nicht vom Winkel ab."""
    gespeichert = {}
    for grad in (0, 30):
        page = gedreht(oeffne, admin, neuer_bereich, grad)
        page.mouse.move(*bild(page, 760, 400))
        page.mouse.wheel(0, 100)
        # Schrank nach links oben an den Ursprung: Speichern verschiebt danach alles um 40 cm
        ziehe(page, (1360, 222), (60, 22))
        assert el(page, "s1", "x", "y") == {"x": 0, "y": 0}
        vorher, zoom = bild(page, 60, 22), page.locator("#zoom-level").inner_text()
        for knopf in ("#draft-btn", "#publish-btn"):
            page.click(knopf)
            page.locator("#page-status.success").wait_for()
            page.locator("#editor-card:not([inert])").wait_for()
            page.evaluate(EINRICHTEN)
            assert el(page, "s1", "x", "y") == {"x": 40, "y": 40}
            assert abstand(bild(page, 100, 62), vorher) < 1.5, knopf
            assert page.locator("#rotate-level").input_value() == str(grad)
            assert page.locator("#zoom-level").inner_text() == zoom
        gespeichert[grad] = (page.evaluate("() => JSON.stringify(T.state.layout)"),
                             page.evaluate("() => T.state.desks.map((d) => [d.name, d.x, d.y, d.rotation])"))
    assert gespeichert[30] == gespeichert[0]


def test_pfeiltasten_ohne_aufsummierte_rundung(oeffne, admin, neuer_bereich):
    """Bei jedem Winkel liegt das Objekt nach vielen Schritten auf der exakten Linie; auch mit
    Pausen zwischen den Schritten. Ein Zimmer nimmt seinen Inhalt unverzerrt mit."""
    page = editor(oeffne, admin, neuer_bereich(*szene()))
    for grad in (20, 45, 137, 333):
        winkel(page, grad)
        druecke(page, "#zoom-reset")
        page.mouse.click(*bild(page, 1360, 222))
        for taste, schritte, laenge in (("Shift+ArrowRight", 40, 40), ("ArrowRight", 7, 70)):
            a = el(page, "s1", "x", "y")
            for n in range(schritte):
                page.keyboard.press(taste)
                if n == 3:
                    page.wait_for_timeout(600)  # neuer Undo-Schritt, Rest bleibt
            b = el(page, "s1", "x", "y")
            rad = math.radians(-grad)
            ist = (b["x"] - a["x"], b["y"] - a["y"])
            assert all(isinstance(v, int) for v in ist)
            assert math.dist(ist, (laenge * math.cos(rad), laenge * math.sin(rad))) < 1.5, (grad, taste, ist)
            for _ in range(schritte):
                page.keyboard.press(taste.replace("Right", "Left"))
            zurueck = el(page, "s1", "x", "y")
            assert abs(zurueck["x"] - a["x"]) <= 1 and abs(zurueck["y"] - a["y"]) <= 1

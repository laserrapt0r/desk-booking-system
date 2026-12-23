"""Raumeditor mit realistischen Räumen: L-/U-Form, schräge Wände, Zimmer mit Inhalt,
große Pläne. Bedient wird mit echter Maus und den Eingabefeldern."""
import json

from hilfen import tisch, zimmer
from test_editor import STAND, oeffne_editor, waehle

L_FORM = [(40, 40), (640, 40), (640, 340), (340, 340), (340, 640), (40, 640)]
U_FORM = [(40, 40), (240, 40), (240, 440), (540, 440), (540, 40), (740, 40), (740, 640), (40, 640)]


def vieleck(kennung, punkte, **felder):
    xs, ys = [p[0] for p in punkte], [p[1] for p in punkte]
    return zimmer(kennung, min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys),
                  points=[{"x": x, "y": y} for x, y in punkte], **felder)


def stand(page):
    return json.loads(page.evaluate(STAND))


def schirm(page, x, y):
    """Weltpunkt (cm) -> Bildschirmpunkt."""
    return page.evaluate("""([x, y]) => {
      const m = document.querySelector("#editor-svg > g").getScreenCTM();
      return [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f];
    }""", [x, y])


def ziehe(page, von, nach, welt=True):
    a, b = (schirm(page, *von), schirm(page, *nach)) if welt else (von, nach)
    page.mouse.move(*a)
    page.mouse.down()
    for i in range(1, 7):
        page.mouse.move(a[0] + (b[0] - a[0]) * i / 6, a[1] + (b[1] - a[1]) * i / 6)
        page.wait_for_timeout(25)  # der Editor zeichnet einmal je Bild
    page.mouse.up()


def feld(page, kennung, wert):
    page.locator(f'[id="{kennung}"]').fill(str(wert))
    page.locator(f'[id="{kennung}"]').press("Tab")


def griffe(page, klasse):
    """Bildschirm-Mittelpunkte und -Durchmesser der Griffe einer Klasse."""
    return page.evaluate("""(klasse) => [...document.querySelectorAll("#editor-svg .handle." + klasse)].map((g) => {
      const b = g.getBoundingClientRect();
      return [b.x + b.width / 2, b.y + b.height / 2, b.width];
    })""", klasse)


def oben_liegt(page, punkt):
    """Klassen des Elements, das an dieser Bildschirmstelle den Klick bekommt."""
    return page.evaluate("([x, y]) => document.elementFromPoint(x, y).getAttribute('class') || ''", punkt[:2])


def speichere_entwurf(page):
    page.evaluate("document.getElementById('page-status').className = 'alert'")
    page.click("#draft-btn")
    page.locator("#page-status.success, #page-status.error").wait_for()
    return page.locator("#page-status").inner_text()


def ins_bild(page):
    page.evaluate("document.getElementById('editor-svg').scrollIntoView({ block: 'center' })")
    # Das Scroll-Ereignis kommt erst mit dem nächsten Bild und schlösse ein schon offenes Kontextmenü
    page.evaluate("() => new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(f)))")


def editor_im_bild(oeffne, admin, bereich):
    page = oeffne_editor(oeffne, admin, bereich)
    ins_bild(page)
    return page


def test_zimmer_per_feld_verschieben_nimmt_tische_mit(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", 40, 40, 400, 300), vieleck("L", [(x + 500, y) for x, y in L_FORM])],
                            [tisch("A1", 100, 100), tisch("L1", 600, 500)])
    page = editor_im_bild(oeffne, admin, bereich)
    vorher = stand(page)
    waehle(page, "Zimmer Zimmer a")
    feld(page, "prop-y", 9)
    waehle(page, "Zimmer Zimmer L")
    feld(page, "prop-x", 15)
    lage = {d["name"]: (d["x"], d["y"]) for d in stand(page)["d"]}
    assert lage == {"A1": (100, 960), "L1": (1560, 500)}
    assert page.locator("#editor-svg .invalid-marker").count() == 0
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    for _ in range(2):
        page.click("#undo-btn")
    jetzt = stand(page)
    assert [(d["x"] - v["x"], d["y"] - v["y"]) for d, v in zip(jetzt["d"], vorher["d"])] == [(0, 0)] * 2


def test_beschriftung_und_symbole_liegen_im_zimmer(oeffne, admin, neuer_bereich):
    """Bei L-, U- und T-Form, schräger Wand und Erker liegt die Ecke des Hüllrechtecks bzw.
    das Mittel der Ecken außerhalb des Zimmers oder auf einer Wand."""
    zeichen = {"beamer": True, "viko": True}
    formen = {
        "U": U_FORM,
        "L": [(840, 40), (1440, 40), (1440, 240), (1040, 240), (1040, 540), (840, 540)],
        "T": [(1540, 40), (2240, 40), (2240, 240), (1990, 240), (1990, 640), (1790, 640), (1790, 240), (1540, 240)],
        "Schräg": [(40, 740), (540, 840), (540, 1340), (40, 1340)],
        "Erker": [(640, 780), (940, 780), (940, 740), (1040, 740), (1040, 780), (1240, 780), (1240, 1340), (640, 1340)],
        "Nase": [(1340, 740), (1540, 740), (1540, 840), (1740, 840), (1740, 1340), (1340, 1340)],
    }
    bereich = neuer_bereich([vieleck(k, p, **zeichen) for k, p in formen.items()]
                            + [zimmer("R", 1840, 740, 400, 300, **zeichen)])
    page = editor_im_bild(oeffne, admin, bereich)
    lagen = page.evaluate("""async (namen) => {
      const g = await import("/js/geometry.js");
      const { state } = await import("/js/editor/state.js");
      return Object.fromEntries(namen.map((name) => {
        const form = document.querySelector(`#editor-svg [aria-label="Zimmer Zimmer ${name}"]`);
        const ecken = g.roomCorners(state.layout.elements.find((e) => e.text === `Zimmer ${name}`));
        const text = form.querySelector("text");
        const anker = { x: Number(text.getAttribute("x")), y: Number(text.getAttribute("y")) };
        const symbole = [...form.querySelectorAll('rect[width="18"]')].flatMap((r) => {
          const [x, y] = [Number(r.getAttribute("x")), Number(r.getAttribute("y"))];
          return [{ x, y }, { x: x + 18, y }, { x, y: y + 10 }, { x: x + 18, y: y + 10 }];
        });
        const innen = (p) => g.pointInPolygon(p.x, p.y, ecken) ? g.distanceToOutline(ecken, p) : -1;
        return [name, { anker, wandabstand: innen(anker), symbole: symbole.length, knapp: Math.min(...symbole.map(innen)) }];
      }));
    }""", [*formen, "R"])
    for name, lage in lagen.items():
        assert lage["symbole"] == 8, name                 # zwei Symbole, je vier Ecken
        assert lage["knapp"] >= 4, (name, lage)           # ganz im Zimmer, nicht auf dem Wandstrich
        assert lage["wandabstand"] >= 20, (name, lage)
    # Bewährte Lagen bleiben: Rechteck oben Mitte, einfache Vielecke im Mittel der Ecken
    assert lagen["R"]["anker"] == {"x": 2040, "y": 764}
    assert lagen["Schräg"]["anker"] == {"x": 290, "y": 1055}


def test_tisch_ausserhalb_wird_markiert(oeffne, admin, neuer_bereich):
    """Wand über einen Tisch hinweg ziehen: Der Server lehnt den Plan ab, der Editor zeigt, warum."""
    bereich = neuer_bereich([vieleck("L", L_FORM)], [tisch("T1", 100, 100), tisch("T2", 100, 500)])
    page = editor_im_bild(oeffne, admin, bereich)
    page.erlaubt = {422}
    rot = page.locator("#editor-svg .invalid-marker")
    waehle(page, "Zimmer Zimmer L")
    ziehe(page, (190, 640), (190, 450))  # untere Wand nach oben, T2 (Mitte y = 540) bleibt draußen
    assert stand(page)["l"]["elements"][0]["points"][4:] == [{"x": 340, "y": 450}, {"x": 40, "y": 450}]
    assert rot.count() == 1
    assert "'T2' liegt außerhalb eines Zimmers" in speichere_entwurf(page)
    assert rot.count() == 1
    waehle(page, "Schreibtisch T2")       # auch der gewählte Tisch bleibt markiert
    assert rot.count() == 1
    page.keyboard.press("Control+z")
    assert rot.count() == 0
    assert "Entwurf gespeichert" in speichere_entwurf(page)


def test_griffe_verdecken_sich_nicht(oeffne, admin, neuer_bereich):
    """Obere Wand eines Rechteck-Zimmers und Drehgriff eines Gangabschnitts sind greifbar."""
    bereich = neuer_bereich([zimmer("a", 40, 140, 500, 400)])
    page = editor_im_bild(oeffne, admin, bereich)
    waehle(page, "Zimmer Zimmer a")
    assert "edge" in oben_liegt(page, schirm(page, 290, 140))
    gelb = griffe(page, "label-handle")[0]
    assert "label-handle" in oben_liegt(page, gelb)
    ziehe(page, (290, 140), (290, 80))
    raum = stand(page)["l"]["elements"][0]
    assert (raum["y"], raum["h"], raum.get("label_y")) == (80, 460, None)
    # Beschriftung am gelben Griff verschieben: sie folgt dem Zeiger ohne Sprung
    gelb = griffe(page, "label-handle")[0]
    anker = page.locator('#editor-svg [aria-label="Zimmer Zimmer a"] text').first
    vorher = float(anker.get_attribute("y"))
    ziehe(page, gelb[:2], (gelb[0], gelb[1] + 100), welt=False)
    massstab = (schirm(page, 0, 100)[1] - schirm(page, 0, 0)[1]) / 100
    assert abs(float(anker.get_attribute("y")) - vorher - 100 / massstab) <= 1

    page.click('[data-add="corridor"]')
    page.locator("#prop-add-end").wait_for()
    page.wait_for_timeout(600)  # die Seite rollt weich zur Zeichenfläche
    dreh = griffe(page, "rotate")[0]
    assert "rotate" in oben_liegt(page, dreh)
    gang = stand(page)["l"]["elements"][-1]
    mitte = schirm(page, gang["x"] + gang["w"] / 2, gang["y"] + gang["h"] / 2)
    ziehe(page, dreh[:2], (mitte[0] + 80, mitte[1]), welt=False)  # von "oben" nach "rechts": 90°
    gedreht = stand(page)["l"]["elements"][-1]
    assert (gedreht["w"], gedreht["h"]) == (gang["h"], gang["w"])


def test_speichern_bleibt_im_raster_und_springt_nicht(oeffne, admin, neuer_bereich):
    """Ein schräger Tisch ragt links über alles hinaus: sein Hüllrechteck ist krumm."""
    bereich = neuer_bereich([vieleck("L", L_FORM), zimmer("R", 700, 40, 400, 300)],
                            [tisch("S1", 40, 300, rotation=30), tisch("S2", 800, 100)])
    page = editor_im_bild(oeffne, admin, bereich)
    staende = []
    for _ in range(3):
        waehle(page, "Zimmer Zimmer R")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowUp")
        assert "Entwurf gespeichert" in speichere_entwurf(page)
        staende.append(page.evaluate(STAND))
    zahlen = [d[k] for d in json.loads(staende[0])["d"] for k in ("x", "y")]
    zahlen += [p[k] for e in json.loads(staende[0])["l"]["elements"] for p in e["points"] for k in ("x", "y")]
    assert all(z == int(z) for z in zahlen), zahlen
    assert staende[0] == staende[1] == staende[2]
    # Links etwas anfügen verschiebt den gespeicherten Plan – das Bild bleibt stehen
    waehle(page, "Zimmer Zimmer R")
    feld(page, "prop-x", -6)
    ecke = stand(page)["l"]["elements"][0]["points"][0]
    page.locator("#draft-btn").scroll_into_view_if_needed()  # der Klick darauf soll die Seite nicht rollen
    vorher = schirm(page, ecke["x"], ecke["y"])
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    verschoben = stand(page)["l"]["elements"][0]["points"][0]
    assert verschoben["x"] - ecke["x"] > 500
    nachher = schirm(page, verschoben["x"], verschoben["y"])
    assert abs(nachher[0] - vorher[0]) < 1 and abs(nachher[1] - vorher[1]) < 1


def test_zu_grosser_plan_wird_erklaert(oeffne, admin, neuer_bereich):
    """Mehr als 200 m lehnt der Server ab; der Editor sagt es vorher und verständlich."""
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 600, 400)], [tisch("T1", 100, 100)]))
    waehle(page, "Zimmer Zimmer a")
    feld(page, "prop-wall-1", 250)
    meldung = speichere_entwurf(page)
    assert "zu groß" in meldung and "250 m" in meldung and "199,2 m" in meldung
    page.evaluate("document.getElementById('page-status').className = 'alert'")
    page.click("#publish-btn")
    page.locator("#page-status.error").wait_for()
    feld(page, "prop-wall-1", 199.2)  # genau die Grenze des Servers (roomio.ExportLayout)
    assert "Entwurf gespeichert" in speichere_entwurf(page)
    waehle(page, "Schreibtisch T1")
    assert page.locator("#prop-name").get_attribute("maxlength") == "255"


def test_zimmerform_ecken(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", 40, 40, 600, 400)])
    page = editor_im_bild(oeffne, admin, bereich)
    waehle(page, "Zimmer Zimmer a")
    # Ecke über die gegenüberliegende Wand ziehen: Wände überschneiden sich -> rot, beim Loslassen zurück
    page.mouse.move(*schirm(page, 640, 440))
    page.mouse.down()
    page.keyboard.down("Shift")  # ohne Magnet
    page.mouse.move(*schirm(page, 300, -200), steps=4)
    page.wait_for_timeout(60)
    assert page.locator("#editor-svg .invalid-marker").count() == 1
    page.mouse.up()
    page.keyboard.up("Shift")
    assert page.locator("#editor-svg .invalid-marker").count() == 0
    ecke = stand(page)["l"]["elements"][0]["points"][2]  # letzte gültige Lage auf dem Weg
    assert ecke["y"] > 40 and ecke != {"x": 300, "y": -200}
    page.click("#undo-btn")
    waehle(page, "Zimmer Zimmer a")
    # Fester Winkel, dann zurück zur Rechteckform: der Winkel gilt nicht weiter
    page.mouse.move(*schirm(page, 40, 40))
    page.locator("#corner-editor-input").fill("80")
    page.locator("#corner-editor-input").press("Enter")
    assert stand(page)["l"]["elements"][0]["corner_angles"] == {"0": 80}
    page.click("#prop-rectify")
    ins_bild(page)
    rechteck = stand(page)["l"]["elements"][0]
    assert not rechteck.get("points") and not rechteck.get("corner_angles")
    # Auch ein Rechteck hat vier Ecken: Rechtsklick auf den Eckgriff entfernt eine
    page.mouse.click(*griffe(page, "corner")[1][:2], button="right")
    assert len(stand(page)["l"]["elements"][0]["points"]) == 3
    page.mouse.click(*griffe(page, "corner")[0][:2], button="right")
    page.get_by_text("mindestens drei Ecken").wait_for()


def test_klick_auf_wand_laesst_rechteck(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", 40, 40, 600, 400)])
    page = editor_im_bild(oeffne, admin, bereich)
    waehle(page, "Zimmer Zimmer a")
    vorher = stand(page)
    page.mouse.click(*schirm(page, 640, 240))
    page.locator("#wall-editor-input").wait_for()
    page.mouse.click(*schirm(page, 640, 440))
    page.wait_for_timeout(100)
    assert stand(page) == vorher
    assert page.locator("#undo-btn").is_disabled()
    # Ecke genau auf die Nachbarecke: keine Wand mit 0 m
    ziehe(page, (640, 440), (640, 40))
    ecken = [(p["x"], p["y"]) for p in stand(page)["l"]["elements"][0].get("points") or []]
    assert len(set(ecken)) == len(ecken)
    assert page.locator("#editor-svg .invalid-marker").count() == 0


def test_grosser_plan_bleibt_bedienbar(oeffne, admin, neuer_bereich):
    """25 Zimmer, 225 Tische, 58 m breit: Griffe bleiben greifbar, Zeichnen bleibt flüssig."""
    elemente, tische = [], []
    for i in range(25):
        x, y = 40 + (i % 13) * 450, 40 + (i // 13) * 800
        elemente.append(zimmer(f"{i:02d}", x, y, 450, 600))
        tische += [tisch(f"T{i:02d}-{j}", x + 12 + (j % 3) * 142, y + 80 + (j // 3) * 165) for j in range(9)]
    page = editor_im_bild(oeffne, admin, neuer_bereich(elemente, tische))
    waehle(page, "Zimmer Zimmer 16")  # untere Reihe, vierte von links
    assert min(g[2] for g in griffe(page, "edge") + griffe(page, "corner")) >= 12
    unten = next(g for g in griffe(page, "edge") if g[1] == max(h[1] for h in griffe(page, "edge")))
    assert "edge" in oben_liegt(page, unten)
    ziehe(page, unten[:2], (unten[0], unten[1] + 20), welt=False)
    assert stand(page)["l"]["elements"][16]["h"] > 700
    dauer = page.evaluate("""async () => {
      const { render } = await import("/js/editor/render.js");
      // Schnellster Durchgang: misst das Zeichnen, nicht die Auslastung des Rechners
      let best = Infinity;
      for (let i = 0; i < 20; i += 1) {
        const start = performance.now();
        render();
        best = Math.min(best, performance.now() - start);
      }
      return best;
    }""")
    assert dauer < 100, dauer
    # Hineingezoomt haben die Griffe wieder ihr Maß von 9 cm
    for _ in range(12):
        page.click("#zoom-in")
    massstab = (schirm(page, 100, 0)[0] - schirm(page, 0, 0)[0]) / 100
    assert massstab > 1
    assert abs(griffe(page, "corner")[0][2] - 18 * massstab) < 1 + 2 * massstab  # Durchmesser inkl. Strich

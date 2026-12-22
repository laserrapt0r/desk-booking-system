"""Raumeditor mit zufälligen, über den Startwert wiederholbaren Bedienfolgen. Geprüft werden
Regeln, die immer gelten müssen: Was der Editor nicht als ungültig zeigt, nimmt der Server an;
"Rückgängig" führt exakt zurück; neu geladen erscheint derselbe Plan; keine JS-Fehler.

ZUFALL=von-bis wählt andere Startwerte, z. B. ZUFALL=100-160 für eine lange Suche."""
import json
import os
import random

import pytest
from hilfen import tisch, zimmer
from test_editor_drehung import editor, element
from test_editor_raeume import stand, vieleck

VON, BIS = map(int, os.environ.get("ZUFALL", "1-6").split("-"))
KNOEPFE = ["#duplicate-btn", "#copy-btn", "#paste-btn", "#turn-left", "#turn-right", "#rotate-left",
           "#rotate-right", "#rotate-reset", "#zoom-in", "#zoom-out", "#zoom-reset"]
TASTEN = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Shift+ArrowLeft", "Shift+ArrowDown",
          "Delete", "Control+d", "Control+c", "Control+v", "Escape"]
FELDER = {"prop-x": (0, 15), "prop-y": (0, 10), "prop-w": (0.1, 4), "prop-h": (0.05, 4),
          "prop-rotation": (0, 360), "prop-wall-0": (0.5, 8), "prop-wall-1": (0.5, 8)}
MARKIERT = "#editor-svg .invalid-marker, #editor-svg .invalid"


def szene():
    gang = [{"x": x, "y": y} for x, y in ((40, 400), (900, 400), (900, 520), (40, 520))]
    return ([zimmer("a", 40, 40, 400, 360), zimmer("b", 440, 40, 400, 360),
             vieleck("L", [(1000, 40), (1500, 40), (1500, 300), (1250, 300), (1250, 600), (1000, 600)]),
             element("corridor", "g", 40, 400, 860, 120, corners=gang),
             element("door", "t", 200, 394, 90, 12), element("cabinet", "s", 60, 60, 80, 40),
             element("wall", "w", 1000, 700, 300, 8), element("label", "l", 100, 700, 120, 30, text="Text")],
            [tisch("T1", 100, 150), tisch("T2", 100, 230), tisch("T3", 560, 150), tisch("T4", 1050, 100),
             tisch("T5", 1050, 180, is_active=False)])


def punkt(page, wuerfel):
    """Meist ein Objekt oder Griff im Bild, sonst eine beliebige Stelle der Zeichenfläche."""
    flaeche = page.locator("#editor-svg").bounding_box()
    ziele = page.evaluate("""() => [...document.querySelectorAll("#editor-svg .handle, #editor-svg [aria-label]")]
      .map((e) => { const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; })""")
    im_bild = [z for z in ziele if flaeche["x"] + 5 < z[0] < flaeche["x"] + flaeche["width"] - 5
               and flaeche["y"] + 5 < z[1] < flaeche["y"] + flaeche["height"] - 5]
    if im_bild and wuerfel.random() < 0.85:
        return wuerfel.choice(im_bild)
    return [flaeche["x"] + wuerfel.uniform(10, flaeche["width"] - 10), flaeche["y"] + wuerfel.uniform(10, flaeche["height"] - 10)]


def schritt(page, wuerfel):
    art = wuerfel.choices(["ziehen", "klick", "taste", "knopf", "feld", "rueckgaengig"], [8, 4, 5, 4, 4, 1])[0]
    if art in ("ziehen", "klick"):
        a = punkt(page, wuerfel)
        zusatz = wuerfel.choice([None, None, None, "Shift", "Control"])
        if zusatz:
            page.keyboard.down(zusatz)
        page.mouse.move(*a)
        page.mouse.down()
        if art == "ziehen":
            page.mouse.move(a[0] + wuerfel.randint(-150, 150), a[1] + wuerfel.randint(-150, 150), steps=3)
        page.mouse.up()
        if zusatz:
            page.keyboard.up(zusatz)
        return f"{art} {a} {zusatz}"
    if art == "taste":
        taste = wuerfel.choice(TASTEN)
        page.evaluate("document.activeElement.blur()")
        page.keyboard.press(taste)
        return taste
    if art == "knopf":
        knopf = wuerfel.choice(KNOEPFE)
        page.evaluate("(k) => document.querySelector(k).click()", knopf)
        return knopf
    if art == "feld":
        kennung = wuerfel.choice(list(FELDER))
        wert = round(wuerfel.uniform(*FELDER[kennung]), 2)
        page.evaluate("""([id, wert]) => { const f = document.getElementById(id);
          if (f && !f.disabled) { f.value = wert; f.dispatchEvent(new Event("change", { bubbles: true })); } }""",
                      [kennung, wert])
        return f"{kennung}={wert}"
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Control+z")
    return "rückgängig"


def ohne_kennungen(plan):
    """Vergleichbarer Plan: ohne interne Schlüssel, Größe der Grundfläche und Leerfelder."""
    def sauber(o):
        return {k: v for k, v in o.items() if k not in ("_key", "_invalid", "assigned_display_name") and v not in (None, "", [], {})}
    return [sauber(e) for e in plan["l"]["elements"]], [sauber(d) for d in plan["d"]]


@pytest.mark.parametrize("startwert", range(VON, BIS + 1))
def test_zufaellige_bedienung(oeffne, admin, neuer_bereich, startwert):
    wuerfel = random.Random(startwert)
    bereich = neuer_bereich(*szene())
    page = editor(oeffne, admin, bereich)
    page.erlaubt.add(422)
    anfang = stand(page)
    verlauf = []
    for nummer in range(1, 41):
        verlauf.append(schritt(page, wuerfel))
        lage = page.evaluate("JSON.stringify([T.state.layout, T.state.desks], (k, v) => "
                             "typeof v === 'number' && !Number.isFinite(v) ? 'KAPUTT' : v)")
        assert "KAPUTT" not in lage and not page.fehler, verlauf[-3:]
        if nummer % 10:
            continue
        page.wait_for_timeout(30)
        markiert = page.locator(MARKIERT).count()
        plan = page.evaluate("async () => (await import('/js/editor/persistence.js')).layoutPayload({ overwrite: true })")
        antwort = admin.put(f"/api/admin/rooms/{bereich['id']}/draft", json=plan)
        if antwort.status_code == 422 and "negativ" not in antwort.text:
            assert markiert, (antwort.text, verlauf[-10:])
        assert antwort.status_code in (200, 422), antwort.text
    # Alles rückgängig (höchstens 60 Schritte werden gemerkt): exakt der Anfang
    while page.evaluate("T.state.undoStack.length"):
        page.evaluate("document.activeElement.blur()")
        page.keyboard.press("Control+z")
    assert ohne_kennungen(stand(page)) == ohne_kennungen(anfang), json.dumps(verlauf, ensure_ascii=False)

"""Raumeditor: jede Eigenschaft jedes Objekttyps übersteht Speichern und Neuladen."""
import re

import pytest

from hilfen import FRONTEND, pruefe_seite, tisch, zimmer

TYPEN = re.findall(r'data-add="(\w+)"', (FRONTEND / "admin/editor.html").read_text())

# Zustand des Editors (gleiche Modulinstanz wie die Seite) ohne flüchtige Marker
STAND = """async () => {
  const { state } = await import("/js/editor/state.js");
  return JSON.stringify({ l: state.layout, d: state.desks, p: state.roomParams });
}"""
OFFEN = 'async () => (await import("/js/editor/state.js")).state.dirty'
# Angezeigte Werte aller Felder eines Bereichs: {id: Wert}
WERTE = """(wurzel) => Object.fromEntries(
  [...document.querySelectorAll(wurzel + " input, " + wurzel + " select")]
    .map((f) => [f.id, f.type === "checkbox" ? f.checked : f.value]))"""


def oeffne_editor(oeffne, admin, bereich):
    page = oeffne(admin, f"/admin/editor.html?id={bereich['id']}")
    page.locator("#editor-svg .desk-shape").first.wait_for()
    return page


def waehle(page, name):
    """Objekt über die Tastatur auswählen (Fokus + Enter), unabhängig von Überdeckungen."""
    form = page.locator(f'#editor-svg [role=button]:is([aria-label="{name}"], [aria-label^="{name}, "])').first
    form.focus()
    form.press("Enter")
    page.locator("#prop-delete").wait_for()
    page.evaluate("document.querySelector('#prop-corners')?.setAttribute('open', '')")


def neuer_wert(feld, durchgang, benutzer):
    """Gültiger, vom aktuellen verschiedener Wert je Feldart; None = Feld auslassen."""
    kennung, art = feld.get_attribute("id"), feld.evaluate("(f) => f.type")
    if art == "checkbox":
        return not feld.is_checked()
    if art == "select-one":
        optionen = feld.evaluate("(f) => [...f.options].map((o) => o.value)")
        return optionen[(optionen.index(feld.input_value()) + 1) % len(optionen)]
    if art == "color":
        return ["#12ab34", "#c0ffee"][durchgang]
    if art == "number":
        if kennung in ("prop-rotation", "prop-label-rotation"):
            return ["15", "47"][durchgang]
        if "size" in kennung:
            return ["21", "33"][durchgang]
        if kennung.startswith(("deskparam", "roomparam")):
            return ["2", "3"][durchgang]
        return f"{float(feld.input_value()) + [0.37, 0.23][durchgang]:.2f}".rstrip("0").rstrip(".")
    if kennung == "prop-assigned":
        return [benutzer, ""][durchgang]
    return [f'Ä <b>&"\' {kennung}', f"zweiter {kennung}"][durchgang]


def setze(feld, wert):
    if isinstance(wert, bool):
        feld.set_checked(wert)
    elif feld.evaluate("(f) => f.localName") == "select":
        feld.select_option(wert)
    else:
        feld.fill(wert)
        feld.dispatch_event("change") if feld.get_attribute("type") == "color" else feld.press("Tab")


def alle_felder_fokussieren(page, wurzel="#props-panel"):
    for feld in page.locator(f"{wurzel} :is(input, select):enabled").all():
        feld.focus()


def alles_setzen(page, wurzel, durchgang, benutzer):
    """Setzt jedes Feld einzeln und prüft die Anzeige unmittelbar danach."""
    ids = page.locator(f"{wurzel} :is(input, select):enabled").evaluate_all("(f) => f.map((x) => x.id)")
    assert ids and all(ids)
    # Felder je Ecke hängen voneinander ab: test_barrierefreiheit.py
    ids = [i for i in ids if not i.startswith("prop-corner-")]
    for kennung in ids:
        feld = page.locator(f'[id="{kennung}"]')
        wert = neuer_wert(feld, durchgang, benutzer)
        setze(feld, wert)
        gezeigt = page.evaluate(WERTE, wurzel)[kennung]
        gleich = float(gezeigt) == float(wert) if kennung == "prop-rotation" else gezeigt == wert
        assert gleich, f"{kennung}: gesetzt {wert!r}, angezeigt {gezeigt!r}"
        assert not page.locator("#page-status.error").count(), page.locator("#page-status").inner_text()


@pytest.mark.parametrize("typ", TYPEN)
def test_rundlauf(oeffne, admin, neuer_bereich, neuer_benutzer, suffix, typ):
    if typ == "room":  # Bereichs-Parameter gleich mitprüfen
        for art in ("int", "bool", "text"):
            admin.post("/api/admin/parameters", json={
                "name": f"P-{art}-{suffix}", "applies_to": "both", "value_type": art})
    benutzer = neuer_benutzer(rechte=[])[0]["username"] if typ in ("desk", "meeting") else ""
    bereich = neuer_bereich()
    page = oeffne_editor(oeffne, admin, bereich)
    page.click(f'[data-add="{typ}"]')
    page.locator("#prop-delete").wait_for()

    for durchgang, knopf in ((0, "#draft-btn"), (1, "#publish-btn")):
        if durchgang:
            waehle(page, name)
        alles_setzen(page, "#props-form", durchgang, benutzer)
        if typ == "room":
            alles_setzen(page, "#room-params", durchgang, benutzer)
        name = page.evaluate("""async () => {
          const { state } = await import("/js/editor/state.js");
          const { TYPE_LABELS } = await import("/js/object-types.js");
          const { kind, ref } = state.selected;
          return kind === "desk" ? `Schreibtisch ${ref.name}`
            : TYPE_LABELS[ref.type] + (ref.text ? " " + ref.text : "");
        }""").replace("\\", "\\\\").replace('"', '\\"')
        # Speichern verschiebt den Plan ggf. in den positiven Bereich: Vergleichswerte danach lesen
        page.click(knopf)
        page.locator("#page-status.success").wait_for()
        if durchgang:
            waehle(page, name)  # Veröffentlichen lädt neu und hebt die Auswahl auf
        gespeichert = page.evaluate(WERTE, "#props-panel")

        page.reload(wait_until="networkidle")
        waehle(page, name)
        geladen = page.evaluate(WERTE, "#props-panel")
        # Parallel laufende Tests können inzwischen weitere Parameter angelegt haben
        # Die Abzweig-Ecke ist nur eine Auswahl fürs Bearbeiten und wird nicht gespeichert
        gespeichert.pop("prop-branch-corner", None)
        assert {k: geladen.get(k) for k in gespeichert} == gespeichert

        # Öffnen, jedes Feld fokussieren und wieder verlassen ändert nichts
        vorher = page.evaluate(STAND)
        alle_felder_fokussieren(page)
        page.locator("#editor-svg .pan-surface").dispatch_event(
            "pointerdown", {"button": 0, "clientX": 1, "clientY": 1})
        page.evaluate('window.dispatchEvent(new PointerEvent("pointerup"))')
        page.locator("#props-empty").wait_for()
        assert page.evaluate(STAND) == vorher
        assert page.evaluate(OFFEN) is False
        assert page.locator("#undo-btn").is_disabled()
    pruefe_seite(page)


def test_fokus_rundet_nicht(oeffne, admin, neuer_bereich):
    """Krumme Koordinaten und Kurz-/Alpha-Farben (Import) bleiben beim bloßen Ansehen
    erhalten, auch wenn bei fokussiertem Feld ein anderes Objekt gewählt wird."""
    vieleck = zimmer("v", 40, 40, 400.4, 300.6, color="#abc", points=[
        {"x": 40, "y": 40}, {"x": 440.4, "y": 40.25}, {"x": 430.123, "y": 340.6}, {"x": 40, "y": 333.333}])
    bereich = neuer_bereich([vieleck, zimmer("w", 500, 40, 400, 300, color="#11223344")],
                            [tisch("T1", 600.4, 100.6, rotation=12.5)])
    page = oeffne_editor(oeffne, admin, bereich)
    vorher = page.evaluate(STAND)
    for name, farbe in (("Zimmer Zimmer v", "#aabbcc"), ("Zimmer Zimmer w", "#112233"), ("Schreibtisch T1", "#d9c8a9")):
        waehle(page, name)
        assert page.locator("#prop-color").input_value() == farbe
        for kennung in page.locator("#props-form :is(input, select):enabled").evaluate_all("(f) => f.map((x) => x.id)"):
            page.locator(f'[id="{kennung}"]').focus()
            # Auswahl per Zeiger: pointerdown trifft VOR dem Verlassen des Feldes ein
            page.evaluate("""async (name) => {
              const { select } = await import("/js/editor/selection.js");
              const { state } = await import("/js/editor/state.js");
              const { selected } = state;
              select(null);
              select(selected);
            }""", name)
    assert page.evaluate(STAND) == vorher
    assert page.evaluate(OFFEN) is False


def test_offene_eingabe_geht_nicht_verloren(oeffne, admin, neuer_bereich):
    """Wert eintippen und ohne Verlassen des Feldes direkt ein anderes Objekt anklicken."""
    bereich = neuer_bereich([zimmer("a", 40, 40, 400, 300), zimmer("b", 500, 40, 400, 300)])
    page = oeffne_editor(oeffne, admin, bereich)
    waehle(page, "Zimmer Zimmer a")
    page.locator("#prop-ts-name-size").press("Control+a")
    page.keyboard.type("27")
    page.locator('#editor-svg [aria-label="Zimmer Zimmer b"]').click()
    waehle(page, "Zimmer Zimmer a")
    assert page.locator("#prop-ts-name-size").input_value() == "27"


def test_loeschen_rueckgaengig_wiederherstellen(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a")], [tisch("T1", 100, 100)])
    page = oeffne_editor(oeffne, admin, bereich)
    vorher = page.evaluate(STAND)
    waehle(page, "Zimmer Zimmer a")
    page.keyboard.press("Delete")
    page.get_by_text("stehen noch Schreibtische").wait_for()
    waehle(page, "Schreibtisch T1")
    page.keyboard.press("Delete")
    assert page.locator('#editor-svg [aria-label="Schreibtisch T1"]').count() == 0
    page.keyboard.press("Control+z")
    assert page.evaluate(STAND) == vorher
    # Zimmer verschieben nimmt den Tisch mit; "Wiederherstellen" verwirft alles
    waehle(page, "Zimmer Zimmer a")
    page.keyboard.press("ArrowRight")
    tische = page.evaluate('async () => (await import("/js/editor/state.js")).state.desks.map((d) => d.x)')
    assert tische == [110]
    page.click("#restore-btn")
    page.get_by_text("Stand wurde wiederhergestellt").wait_for()
    assert page.evaluate(STAND) == vorher
    pruefe_seite(page)


def test_mausrad_zoomt(oeffne, admin, neuer_bereich):
    """Im Editor zoomt das Mausrad ohne Zusatztaste."""
    page = oeffne_editor(oeffne, admin, neuer_bereich())
    page.locator("#editor-svg").hover()
    vorher = page.locator("#zoom-level").inner_text()
    page.mouse.wheel(0, -300)
    page.wait_for_function("(v) => document.getElementById('zoom-level').textContent !== v", arg=vorher)

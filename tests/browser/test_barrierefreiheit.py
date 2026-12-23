"""Barrierefreiheit (WCAG 2.1/2.2 AA, BITV 2.0): axe-core auf allen Seiten, Umfluss, Kontraste und Tastaturbedienung.

axe-core findet nur einen Teil möglicher Barrieren; was es nicht sieht (Tastatur, Fokus, Ansagen), prüfen die
übrigen Tests. Eine Prüfung mit echten Screenreadern ersetzt beides nicht."""
from pathlib import Path

import pytest

from hilfen import anmelden, tisch, zimmer
from test_editor import oeffne_editor
from test_seiten import OHNE_ANMELDUNG, SEITEN, adresse

AXE = Path("/opt/axe.min.js")
# label-content-name-mismatch in Zeichnungen: Der Name der Form enthält den Namen des Tischs oder Zimmers,
# axe zählt auch Maße und Symbole zum sichtbaren Text
PRUEFEN = """async () => {
  const { violations } = await axe.run(document, { runOnly: { type: "tag",
    values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } });
  return violations.flatMap((v) => v.nodes.map((n) => `${v.id}: ${n.target.join(" ")}`))
    .filter((text) => !/^label-content-name-mismatch: (g|\\.desk-shape|#(plan|editor)-svg)/.test(text));
}"""
AKTIV = "() => document.activeElement.id || document.activeElement.getAttribute('aria-label') || document.activeElement.localName"
KONTRAST = """([a, b]) => {
  const stil = getComputedStyle(document.documentElement);
  const hell = (name) => { const [r, g, bl] = stil.getPropertyValue(name).trim().slice(1).match(/../g)
    .map((h) => parseInt(h, 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl; };
  const [x, y] = [hell(a), hell(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}"""


def axe(page):
    page.wait_for_load_state("networkidle")
    page.evaluate(AXE.read_text(encoding="utf-8") + ";0")
    assert not page.evaluate(PRUEFEN)


@pytest.mark.parametrize("seite", SEITEN)
def test_seite_barrierefrei(oeffne, admin, seite):
    page = oeffne(None if seite in OHNE_ANMELDUNG else admin, adresse(seite))
    axe(page)
    # 400 % Zoom auf einem 1280 px breiten Bildschirm: kein waagerechtes Scrollen (WCAG 1.4.10)
    page.set_viewport_size({"width": 320, "height": 700})
    page.wait_for_timeout(100)
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
    axe(page)


def test_zustaende_barrierefrei(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich([zimmer("a", viko=True, beamer=True)], [tisch("A1", 200, 200)])
    page = oeffne(admin, "/")
    page.get_by_role("tab", name=bereich["room_number"]).click()
    page.locator('#plan-svg [aria-label*="Beamer vorhanden"]').wait_for()
    page.locator('#plan-svg [aria-label^="Schreibtisch A1,"]').click()
    for feld in ("#series-on", "#for-user"):
        page.check(feld)
    page.fill("#user-search", "admin")
    page.locator("#user-results button").first.click()
    assert page.inner_text("#user-count").startswith("Treffer: ")
    axe(page)
    page.click("#dialog-close")
    page.click("#view-list")
    page.fill("#desk-search", "A1")
    page.locator("#desk-search-empty", has_text="Gefundene Schreibtische: 1").wait_for()
    axe(page)
    page.fill("#desk-search", "gibt es nicht")
    page.locator("#desk-search-empty", has_text="Keine Schreibtische").wait_for()
    editor = oeffne_editor(oeffne, admin, bereich)
    for beginn in ("Zimmer Zimmer a", "Schreibtisch A1"):
        editor.locator(f'#editor-svg [aria-label="{beginn}"]').focus()
        editor.keyboard.press("Enter")
        editor.evaluate("document.querySelector('#prop-corners')?.setAttribute('open', '')")
        axe(editor)
    for seite in ("/admin/benutzer.html", "/admin/rollen.html", "/admin/standorte.html"):
        page.goto(seite, wait_until="networkidle")
        page.get_by_role("button", name="Bearbeiten:").first.click()
        axe(page)


def test_kontraste(oeffne):
    """Fokusrahmen und Feldrahmen mindestens 3:1, Text mindestens 4,5:1."""
    page = oeffne(None, "/login.html")
    for a, b, mindestens in (("--focus", "--surface", 3), ("--focus", "--bg", 3), ("--control-border", "--surface", 3),
                             ("--text-muted", "--bg", 4.5), ("--danger", "--danger-bg", 4.5),
                             ("--success", "--success-bg", 4.5), ("--warning", "--warning-bg", 4.5)):
        assert page.evaluate(KONTRAST, [a, b]) >= mindestens, (a, b)


def test_anmeldung_nennt_leeres_feld(oeffne):
    page = oeffne(None, "/login.html")
    page.fill("#username", "jemand")
    page.click("#login-form button[type=submit]")
    page.locator("#login-status", has_text="Bitte das Passwort eingeben.").wait_for()
    assert page.evaluate(AKTIV) == "password"
    assert page.get_attribute("#password", "aria-invalid") == "true"
    assert page.get_attribute("#password", "aria-describedby") == "login-status"
    page.locator("#password").press_sequentially("x")
    assert page.get_attribute("#password", "aria-invalid") is None


def test_plan_mit_tastatur(oeffne, admin, neuer_bereich):
    """Reiter mit Pfeiltasten; vergrößerter Plan: angesteuerter Tisch kommt ins Bild, Knöpfe verschieben."""
    bereich = neuer_bereich([zimmer("a", w=1400)], [tisch("Links", 80, 100), tisch("Rechts", 1250, 600)])
    page = oeffne(admin, "/")
    reiter = page.get_by_role("tab", name=bereich["room_number"])
    page.locator('#room-tabs [aria-selected="true"]').focus()
    page.keyboard.press("End")
    page.keyboard.press("Home")
    assert page.evaluate("document.activeElement === document.querySelector('#room-tabs button')")
    for _ in range(page.locator("#room-tabs button").count()):
        if reiter.evaluate("(n) => n === document.activeElement"):
            break
        page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    page.locator(f'#plan-svg[aria-label*="{bereich["room_number"]}"]').wait_for()
    assert page.get_attribute("#room-panel", "aria-labelledby") == reiter.get_attribute("id")
    assert page.locator('#room-tabs [tabindex="0"]').count() == 1
    for _ in range(6):
        page.click("#zoom-in")
    vorher = page.get_attribute("#plan-svg", "viewBox")
    page.click('[data-pan="1,0"]')
    assert float(page.get_attribute("#plan-svg", "viewBox").split()[0]) > float(vorher.split()[0])
    page.get_by_role("button", name="Nach rechts").focus()
    for name in ("Links", "Rechts"):
        page.keyboard.press("Tab")
        assert page.evaluate(AKTIV).startswith(f"Schreibtisch {name}")
        lage = page.evaluate("""() => { const a = document.activeElement.getBoundingClientRect(),
          s = document.querySelector("#plan-svg").getBoundingClientRect();
          return [a.x + a.width / 2 - s.x, s.right - a.x - a.width / 2]; }""")
        assert min(lage) > 0, (name, lage)
        assert name in page.locator(".desk-tooltip").inner_text()
    page.keyboard.press("Escape")
    assert page.locator(".desk-tooltip").is_hidden()


def lage(page, art="desks"):
    return page.evaluate("""async (art) => { const { state } = await import("/js/editor/state.js");
      return (art === "desks" ? state.desks : state.layout.elements).map((e) => ({ name: e.name ?? e.text, x: e.x, y: e.y,
        w: e.w, ecken: (e.points?.length ? e.points : e.corners || []).map((p) => [p.x, p.y]), winkel: e.corner_angles, lx: e.label_x })); }""", art)


def test_editor_tastatur_auswahl(oeffne, admin, neuer_bereich):
    """Fokus bleibt beim Objekt, Tasten wirken nur auf das gewählte, Mehrfachauswahl und Rückmeldungen."""
    page = oeffne_editor(oeffne, admin, neuer_bereich(None, [tisch("A", 200, 200), tisch("B", 200, 400)]))
    a, b = (page.locator(f'#editor-svg [aria-label="Schreibtisch {n}"]') for n in "AB")
    a.focus()
    page.keyboard.press("Enter")
    assert page.evaluate(AKTIV) == "Schreibtisch A" and a.get_attribute("aria-pressed") == "true"
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert lage(page)[0]["x"] == 220 and page.evaluate(AKTIV) == "Schreibtisch A"
    page.locator("#editor-live", has_text="X 2,2 m, Y 2 m").wait_for()
    page.keyboard.press("Enter")
    assert page.evaluate(AKTIV) == "prop-name"
    page.keyboard.press("Escape")
    assert page.evaluate(AKTIV) == "Schreibtisch A"
    b.focus()  # B ist nur angesteuert: Tasten verschieben und löschen nichts
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")
    assert [(t["name"], t["x"]) for t in lage(page)] == [("A", 220), ("B", 200)]
    page.keyboard.press("Control+Enter")
    page.locator("#editor-live", has_text="2 Objekte ausgewählt").wait_for()
    assert page.locator('[data-align="u min"]').is_enabled()
    page.keyboard.press("Escape")
    assert page.locator("#props-empty").is_visible()
    b.focus()
    page.keyboard.press("Enter")
    for _ in range(14):  # B stößt oben an A und bleibt stehen
        page.keyboard.press("ArrowUp")
    assert "Hier geht es nicht weiter" in page.inner_text("#page-status")
    page.keyboard.press("ArrowDown")
    assert page.inner_text("#page-status") == ""
    page.keyboard.press("Delete")
    page.locator("#editor-live", has_text="Objekt gelöscht.").wait_for()
    assert page.evaluate(AKTIV) == "editor-svg"


def test_editor_formen_ueber_felder(oeffne, admin, neuer_bereich):
    """Was sich mit der Maus ziehen lässt, geht auch über Felder: Ecken, Winkel, Beschriftung, Gang."""
    gang = {"id": "g", "type": "corridor", "x": 40, "y": 800, "w": 400, "h": 100, "rotation": 0, "text": "", "color": "#e5e7eb",
            "corners": [{"x": 40, "y": 800}, {"x": 440, "y": 800}, {"x": 440, "y": 900}, {"x": 40, "y": 900}]}
    page = oeffne_editor(oeffne, admin, neuer_bereich([zimmer("a"), gang], [tisch("A", 200, 200)]))
    page.locator('#editor-svg [aria-label="Zimmer Zimmer a"]').focus()
    page.keyboard.press("Enter")
    page.locator("#prop-corners summary").click()
    page.fill("#prop-corner-2-x", "8")
    page.keyboard.press("Tab")
    assert lage(page, "elemente")[0]["ecken"] == [[40, 40], [740, 40], [800, 740], [40, 740]]
    assert page.evaluate("document.querySelector('#prop-corners').open")
    page.click("#prop-corner-0-insert")
    assert page.evaluate(AKTIV) == "prop-corner-1-x" and len(lage(page, "elemente")[0]["ecken"]) == 5
    page.click("#prop-corner-1-remove")
    assert len(lage(page, "elemente")[0]["ecken"]) == 4
    page.fill("#prop-corner-0-angle", "80")
    page.keyboard.press("Enter")
    page.locator("#prop-corner-0-auto").wait_for()
    assert lage(page, "elemente")[0]["winkel"] == {"0": 80}
    page.click("#prop-corner-0-auto")
    assert not lage(page, "elemente")[0]["winkel"]
    page.fill("#prop-label-x", "3")
    page.keyboard.press("Enter")
    assert lage(page, "elemente")[0]["lx"] == 300
    page.fill("#prop-wall-0", "6")
    page.keyboard.press("Tab")
    assert page.evaluate(AKTIV) == "prop-wall-1"  # das nächste Feld, nicht der Seitenanfang
    page.locator('#editor-svg [aria-label^="Gang"]').first.focus()
    page.keyboard.press("Enter")
    page.fill("#prop-length", "6")
    page.keyboard.press("Enter")
    assert lage(page, "elemente")[1]["ecken"] == [[40, 800], [640, 800], [640, 900], [40, 900]]
    page.select_option("#prop-branch-corner", "1")
    page.click("#prop-branch")
    assert len(lage(page, "elemente")) == 3


def test_editor_menue_und_ansicht(oeffne, admin, neuer_bereich):
    page = oeffne_editor(oeffne, admin, neuer_bereich(None, [tisch("A", 200, 200)]))
    form = page.locator('#editor-svg [aria-label="Schreibtisch A"]')
    form.focus()
    page.keyboard.press("Enter")
    form.evaluate("(n) => n.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: 700, clientY: 600 }))")
    menue = page.locator("#editor-context-menu")
    menue.wait_for()
    erster = page.evaluate("document.activeElement.textContent")
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.textContent") != erster and lage(page)[0]["y"] == 200
    page.keyboard.press("Escape")
    assert menue.is_hidden() and page.evaluate(AKTIV) == "Schreibtisch A"
    vorher = page.get_attribute("#editor-svg", "viewBox")
    page.click('[data-pan="0,1"]')
    assert page.get_attribute("#editor-svg", "viewBox") != vorher
    page.focus("#draft-btn")
    page.keyboard.press("Enter")
    page.locator("#page-status", has_text="Entwurf gespeichert").wait_for()
    assert page.evaluate(AKTIV) == "draft-btn"


def test_featurewuensche_ausgeblendet(oeffne, neuer_benutzer):
    for rechte, sichtbar in ((["booking.create"], False), (["feedback.features"], True)):
        page = oeffne(anmelden(*neuer_benutzer(rechte=rechte)), "/feedback.html")
        page.locator("#my-bugs tr").first.wait_for()
        assert page.locator("#feature-card").is_visible() == sichtbar
        assert page.locator("#bug-form").is_visible()

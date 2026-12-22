"""Hilfsfunktionen der Browser-Tests: Fehlersammler, Testdaten, API-Client."""
import importlib.util
import os
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend/public"

# API-Client der übrigen Testsuite (tests/conftest.py) mitbenutzen
_spec = importlib.util.spec_from_file_location("api_conftest", Path(__file__).resolve().parents[1] / "conftest.py")
_modul = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_modul)
Client = _modul.Client


def anmelden(benutzer, passwort):
    client = Client()
    antwort = client.login(benutzer["username"], passwort)
    assert antwort.status_code == 200, antwort.text
    return client


BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8080")
CHROMIUM = os.environ.get("CHROMIUM", "/usr/bin/chromium")

# Spuren beschädigter Vorlagen: Attributnamen wie "state.selected", nicht ersetzte
# Platzhalter, doppelte IDs, "undefined"/"[object Object]" im sichtbaren Text
DOM_PRUEFUNG = r"""() => {
  const fehler = [];
  const ids = new Set();
  for (const node of document.querySelectorAll("*")) {
    for (const { name, value } of node.attributes) {
      if (/[.${}<>"'`]/.test(name)) fehler.push(`Attribut ${name} an <${node.localName}>`);
      if (/\$\{|\bundefined\b|\[object |\bNaN\b/.test(value)) fehler.push(`${name}="${value.slice(0, 80)}"`);
    }
    if (node.id) {
      if (ids.has(node.id)) fehler.push(`doppelte ID ${node.id}`);
      ids.add(node.id);
    }
  }
  const text = document.body.innerText;
  for (const muster of ["undefined", "[object Object]", "NaN", "${"]) {
    if (text.includes(muster)) fehler.push(`Text enthält ${muster}`);
  }
  return fehler;
}"""


def fehler_sammeln(page):
    """Hängt den Fehlersammler an eine Seite; page.erlaubt nimmt Statuscodes aus."""
    page.fehler, page.erlaubt = [], set()
    page.on("pageerror", lambda e: page.fehler.append(f"JS-Fehler: {e}"))

    def konsole(msg):
        # "Failed to load resource" deckt der response-Handler mit Statuscode ab
        if msg.type == "error" and "Failed to load resource" not in msg.text:
            page.fehler.append(f"Konsole: {msg.text}")

    def antwort(resp):
        if resp.status >= 400 and resp.status not in page.erlaubt:
            page.fehler.append(f"HTTP {resp.status}: {resp.request.method} {resp.url}")

    page.on("console", konsole)
    page.on("response", antwort)


def pruefe_seite(page):
    """Seite fertig geladen, HTML heil, keine gesammelten Fehler."""
    page.wait_for_load_state("networkidle")
    assert not page.evaluate(DOM_PRUEFUNG)
    assert not page.fehler


def zimmer(kennung, x=40, y=40, w=700, h=700, **felder):
    return {"id": f"z-{kennung}", "type": "room", "x": x, "y": y, "w": w, "h": h, "rotation": 0,
            "text": f"Zimmer {kennung}", "room_number": f"R-{kennung}", "color": "#f8fafc", **felder}


def tisch(name, x, y, **felder):
    return {"id": None, "name": name, "x": x, "y": y, "w": 140, "h": 80, "rotation": 0,
            "color": "#d9c8a9", "is_active": True, "params": {}, **felder}

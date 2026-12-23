"""Gemeinsame Fixtures der Browser-Tests (Chromium über Playwright).

Anmeldung und Testdaten laufen über die API (Client, admin, normal_user, suffix aus
tests/conftest.py); geprüft wird, was der Browser zeigt. Jede Seite trägt einen
Fehlersammler: JS-Fehler, Konsolenfehler, HTTP-Fehler und kaputtes HTML lassen den
Test scheitern, ohne dass er selbst danach fragen muss.
"""
import fcntl
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from hilfen import BASE, CHROMIUM, fehler_sammeln, zimmer  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # Aufruf der API-Tests ohne Browser-Umgebung
    collect_ignore_glob = ["test_*.py"]

PALETTE_OFFEN = """localStorage.getItem("sdb_palette") || localStorage.setItem("sdb_palette", JSON.stringify(
  Object.fromEntries(["raeume", "moebel", "kueche", "sicherheit", "piktogramme", "eigene"].map((g) => [g, true]))))"""


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM, args=["--mute-audio", "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        yield b
        b.close()


@pytest.fixture()
def oeffne(browser):
    """oeffne(client=None, pfad="/") -> Seite im eigenen Kontext, angemeldet als client."""
    kontexte = []

    def _oeffne(client=None, pfad="/", dialoge=True, palette_offen=True, **optionen):
        kontext = browser.new_context(base_url=BASE, locale="de-DE",
                                      viewport={"width": 1400, "height": 950}, **optionen)
        kontext.set_default_timeout(10_000)
        kontexte.append(kontext)
        # Alle Gruppen der Objektpalette aufgeklappt (test_version_0290.py prüft die Voreinstellung)
        if palette_offen:
            kontext.add_init_script(PALETTE_OFFEN)
        if client:
            kontext.add_cookies([{"name": n, "value": v, "url": BASE}
                                 for n, v in client.session.cookies.get_dict().items()])
        page = kontext.new_page()
        fehler_sammeln(page)
        if dialoge:
            page.on("dialog", lambda d: d.accept())  # Rückfragen (Stornieren, Löschen) bestätigen
        if pfad:
            page.goto(pfad, wait_until="networkidle")
        return page

    yield _oeffne
    fehler = [f for k in kontexte for s in k.pages for f in s.fehler]
    for kontext in kontexte:
        kontext.close()
    assert not fehler


@pytest.fixture()
def feiertage_allein():
    """Tests, die das Feiertagsland der Installation ändern oder voraussetzen, laufen nacheinander."""
    with open("/tmp/feiertage.sperre", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        yield


@pytest.fixture()
def neuer_benutzer(admin):
    """neuer_benutzer(rechte=[…], …) -> (Benutzer, Passwort), auf Wunsch mit eigener Rolle."""
    def _neu(rechte=None, **felder):
        kennung = uuid.uuid4().hex[:8]
        rollen = []
        if rechte is not None:
            rolle = admin.post("/api/admin/roles", json={"name": f"Rolle {kennung}", "permissions": rechte})
            assert rolle.status_code == 201, rolle.text
            rollen = [rolle.json()["id"]]
        passwort = f"Test-{kennung}-Pw1!"
        antwort = admin.post("/api/admin/users", json={
            "username": f"bt-{kennung}", "display_name": f"Browsertest {kennung}",
            "password": passwort, "role_ids": rollen, **felder})
        assert antwort.status_code == 201, antwort.text
        return antwort.json(), passwort
    return _neu


@pytest.fixture()
def neuer_bereich(admin):
    """neuer_bereich(elemente, tische) -> veröffentlichter Bereich; wird danach gelöscht."""
    angelegt = []

    def _neu(elemente=None, tische=(), **felder):
        kennung = uuid.uuid4().hex[:6]
        antwort = admin.post("/api/admin/rooms", json={
            "name": f"Bereich {kennung}", "room_number": f"B{kennung}", "description": "Browsertest", **felder})
        assert antwort.status_code == 201, antwort.text
        bereich = antwort.json()
        angelegt.append(bereich["id"])
        antwort = admin.put(f"/api/admin/rooms/{bereich['id']}/layout", json={
            "layout": {"width": 1600, "height": 900, "elements": elemente or [zimmer(kennung)]},
            "desks": list(tische), "room_params": {}})
        assert antwort.status_code == 200, antwort.text
        return antwort.json()

    yield _neu
    for bereich_id in angelegt:
        admin.delete(f"/api/admin/rooms/{bereich_id}")


def pytest_collection_modifyitems(items):
    """Den mit Abstand längsten Test zuerst starten: verkürzt den parallelen Lauf."""
    items.sort(key=lambda item: item.name != "test_einrasten")

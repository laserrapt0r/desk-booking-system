"""Englische Oberfläche: keine Seite zeigt einen Text ohne Übersetzung oder einen deutschen Rest."""
import json

import pytest

from hilfen import BASE, FRONTEND, anmelden, pruefe_seite
from test_seiten import OHNE_ANMELDUNG, SEITEN, adresse

WOERTER = json.loads((FRONTEND / "lang/en.json").read_text("utf-8"))
# Deutsche Texte, die auf einer englischen Seite nirgends allein stehen dürfen
# (außer den Namen der deutsch angelegten Beispieldaten)
DEUTSCH = sorted(k for k, v in WOERTER.items() if k != v and k not in WOERTER.values() and "{" not in k and "<" not in k
                 and k not in ("Standort", "Stockwerk"))


def nur_englisch(page):
    assert page.evaluate("document.documentElement.lang") == "en"
    assert page.evaluate("[...i18nMissing]") == []
    reste = page.evaluate("""(deutsch) => {
      const bekannt = new Set(deutsch), texte = [];
      const gang = document.createTreeWalker(document.body, NodeFilter.SHOW_ALL);
      while (gang.nextNode()) {
        const n = gang.currentNode;
        if (n.nodeType === 3 && !n.parentElement.closest("script, footer, [data-no-i18n]")) texte.push(n.data);
        if (n.nodeType === 1) texte.push(...["title", "placeholder", "aria-label", "alt"].map((a) => n.getAttribute(a) ?? ""));
      }
      return texte.map((x) => x.replace(/\\s+/g, " ").trim()).filter((x) => bekannt.has(x));
    }""", DEUTSCH)
    assert reste == []


@pytest.fixture()
def englisch(oeffne):
    def _oeffne(client, pfad):
        page = oeffne(client, pfad=None)
        page.context.add_cookies([{"name": "sdb_lang", "value": "en", "url": BASE}])
        page.goto(pfad, wait_until="networkidle")
        return page
    return _oeffne


@pytest.mark.parametrize("seite", SEITEN)
def test_seite_englisch(englisch, admin, seite):
    page = englisch(None if seite in OHNE_ANMELDUNG else admin, adresse(seite))
    nur_englisch(page)
    pruefe_seite(page)


def test_buchen_englisch(englisch, neuer_benutzer):
    page = englisch(anmelden(*neuer_benutzer(rechte=["booking.create", "booking.others"])), "/")
    page.locator('#plan-svg [role=button][aria-label^="Desk "]').first.click()
    page.locator("#desk-dialog[open]").wait_for()
    nur_englisch(page)
    page.click("#dialog-book")
    page.locator("#page-status", has_text="has been booked").wait_for()
    page.click("#view-list")
    nur_englisch(page)
    page.locator("#today-bookings, #desk-table").first.wait_for()
    page.goto("/meine-buchungen.html", wait_until="networkidle")
    page.get_by_role("button", name="Cancel booking").first.click()
    page.locator("#page-status", has_text="has been cancelled").wait_for()
    nur_englisch(page)


def test_editor_englisch(englisch, admin):
    """Jede Objektart einmal auswählen: Eigenschaften und Menü erscheinen übersetzt."""
    page = englisch(admin, "/admin/editor.html?id=1")
    formen = page.locator("#editor-svg [role=button]")
    gesehen = set()
    for i in range(formen.count()):
        art = formen.nth(i).get_attribute("aria-label").split(" ")[0]
        if art in gesehen:
            continue
        gesehen.add(art)
        formen.nth(i).focus()
        formen.nth(i).press("Enter")
        nur_englisch(page)
    assert "Desk" in gesehen and "Room" in gesehen, gesehen


def test_sprachwahl(oeffne, neuer_benutzer):
    """Anmeldeseite umschalten; die Wahl bleibt nach der Anmeldung, das Profil merkt sie dauerhaft."""
    benutzer, passwort = neuer_benutzer(rechte=["booking.create"])
    page = oeffne(None, "/login.html")
    assert page.locator("h1").count() and page.get_by_label("Passwort").is_visible()
    page.get_by_role("button", name="English").click()
    page.get_by_label("Password").fill(passwort)
    page.fill("#username", benutzer["username"])
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_role("heading", name="Book a desk").wait_for()
    page.goto("/profil.html", wait_until="networkidle")
    nur_englisch(page)
    page.select_option("#language", "de")
    page.get_by_role("heading", name="Mein Profil").wait_for()
    page.select_option("#language", "en")
    page.get_by_role("heading", name="My profile").wait_for()
    # anderer (deutscher) Browser: das Konto bestimmt die Sprache
    page = oeffne(anmelden(benutzer, passwort), "/profil.html")
    assert page.locator("h1").inner_text() == "My profile"


def test_feiertagshinweis_englisch(englisch, admin):
    page = englisch(admin, "/")
    page.erlaubt.add(422)  # Datum liegt hinter dem Buchungshorizont
    page.evaluate("document.querySelector('#booking-date').max = ''")
    page.fill("#booking-date", "2027-12-25")
    page.locator("#holiday-hint", has_text="Public holiday: Christmas Day (you can still book)").wait_for()


def test_anmeldung_bei_haengendem_server(oeffne):
    """Ohne Antwort auf die Sprachabfrage wird die Seite trotzdem bedienbar; das Formular
    gibt das Passwort auch ohne JavaScript nie in die Adresszeile."""
    page = oeffne(None, pfad=None)
    page.route("**/auth/language", lambda route: None)  # nie beantworten
    page.goto("/login.html")
    assert page.locator("#login-form").get_attribute("method") == "post"
    page.locator("#language-choice button").first.wait_for(timeout=8000)
    assert page.locator("#login-form").is_visible()
    page.unroute_all(behavior="ignoreErrors")


def test_sprache_nach_kontowechsel(oeffne, neuer_benutzer):
    page = oeffne(None, "/login.html")
    for sprache, titel in (("en", "Book a desk"), ("", "Schreibtisch buchen")):
        benutzer, passwort = neuer_benutzer(rechte=["booking.create"])
        anmelden(benutzer, passwort).put("/api/me/language", json={"language": sprache})
        page.fill("#username", benutzer["username"])
        page.fill("#password", passwort)
        page.click("#login-form button[type=submit]")
        page.get_by_role("heading", name=titel).wait_for()
        page.click("#logout-btn")
        page.get_by_label("Passwort", exact=True).wait_for()

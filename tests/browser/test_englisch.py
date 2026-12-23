"""Übersetzte Oberfläche (en, fr, es, it, pt): keine Seite zeigt einen Text ohne Übersetzung oder einen deutschen Rest."""
import json
from datetime import date

import pytest

from hilfen import BASE, FRONTEND, anmelden, pruefe_seite
from test_seiten import OHNE_ANMELDUNG, SEITEN, adresse

SPRACHEN = ("en", "fr", "es", "it", "pt")


def _deutsch(sprache):
    """Deutsche Texte, die auf einer übersetzten Seite nirgends allein stehen dürfen
    (außer den Namen der deutsch angelegten Beispieldaten)."""
    woerter = json.loads((FRONTEND / f"lang/{sprache}.json").read_text("utf-8"))
    return sorted(k for k, v in woerter.items() if k != v and k not in woerter.values() and "{" not in k and "<" not in k
                  and k not in ("Standort", "Stockwerk"))


DEUTSCH = {sprache: _deutsch(sprache) for sprache in SPRACHEN}


def nur_uebersetzt(page, sprache="en"):
    assert page.evaluate("document.documentElement.lang") == sprache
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
    }""", DEUTSCH[sprache])
    assert reste == []


@pytest.fixture()
def englisch(oeffne):
    def _oeffne(client, pfad, sprache="en"):
        page = oeffne(client, pfad=None)
        page.context.add_cookies([{"name": "sdb_lang", "value": sprache, "url": BASE}])
        page.goto(pfad, wait_until="networkidle")
        return page
    return _oeffne


@pytest.mark.parametrize("sprache", SPRACHEN)
@pytest.mark.parametrize("seite", SEITEN)
def test_seite_uebersetzt(englisch, admin, seite, sprache):
    page = englisch(None if seite in OHNE_ANMELDUNG else admin, adresse(seite), sprache)
    nur_uebersetzt(page, sprache)
    pruefe_seite(page)
    # Längere Übersetzungen: nichts ragt aus der Seite (Rechner, Handy), keine Schaltfläche schneidet Text ab
    for breite in (1280, 390):
        page.set_viewport_size({"width": breite, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth") <= breite
        assert page.evaluate("""() => [...document.querySelectorAll("button, .badge, nav a")]
          .filter((n) => n.clientWidth && n.scrollWidth > n.clientWidth + 1).map((n) => n.textContent.trim())""") == []


def test_buchen_englisch(englisch, neuer_benutzer):
    page = englisch(anmelden(*neuer_benutzer(rechte=["booking.create", "booking.others"])), "/")
    page.locator('#plan-svg [role=button][aria-label^="Desk "]', has_text="G1.02-C").click()  # eigener Tisch, siehe unten
    page.locator("#desk-dialog[open]").wait_for()
    nur_uebersetzt(page)
    page.click("#dialog-book")
    page.locator("#page-status", has_text="has been booked").wait_for()
    page.click("#view-list")
    nur_uebersetzt(page)
    page.locator("#today-bookings, #desk-table").first.wait_for()
    page.goto("/meine-buchungen.html", wait_until="networkidle")
    page.get_by_role("button", name="Cancel booking").first.click()
    page.locator("#page-status", has_text="has been cancelled").wait_for()
    nur_uebersetzt(page)


# Je Sprache ein anderer Tisch: Die Tests laufen gleichzeitig und nähmen einander sonst den Platz weg
@pytest.mark.parametrize("sprache, tisch", [
    ("fr", "G1.02-D"), ("es", "G1.03-A"), ("it", "G1.03-B"), ("pt", "G1.04-A")])
def test_buchen_weitere_sprachen(englisch, neuer_benutzer, sprache, tisch):
    page = englisch(anmelden(*neuer_benutzer(rechte=["booking.create"])), "/", sprache)
    tag = date.fromisoformat(page.input_value("#booking-date"))
    page.locator("#plan-svg .desk-shape[role=button]", has_text=tisch).click()
    page.locator("#desk-dialog[open]").wait_for()
    nur_uebersetzt(page, sprache)
    page.click("#dialog-book")
    page.locator("#page-status.success").wait_for()
    page.goto("/meine-buchungen.html", wait_until="networkidle")
    assert f"{tag:%d/%m/%Y}" in page.inner_text("#bookings-body")
    nur_uebersetzt(page, sprache)
    page.locator("#bookings-body button").first.click()
    page.locator("#page-status.success").wait_for()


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
        nur_uebersetzt(page)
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
    nur_uebersetzt(page)
    page.select_option("#language", "de")
    page.click("#language-save")
    page.get_by_role("heading", name="Mein Profil").wait_for()
    page.select_option("#language", "en")
    page.click("#language-save")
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
        page.wait_for_load_state("networkidle")  # sonst trifft das Abmelden noch laufende Anfragen
        page.click("#logout-btn")
        page.get_by_label("Passwort", exact=True).wait_for()


def test_rolle_gibt_sprache_vor(oeffne, admin, neuer_benutzer):
    benutzer, passwort = neuer_benutzer(rechte=["booking.create"])
    rolle = next(r for r in admin.get("/api/admin/roles").json()["roles"] if r["id"] == benutzer["roles"][0]["id"])
    page = oeffne(anmelden(benutzer, passwort), "/profil.html")
    assert page.locator("h1").inner_text() == "Mein Profil" and page.locator("#language").is_enabled()
    # Vorgabe in der Verwaltung setzen
    verwaltung = oeffne(admin, "/admin/rollen.html")
    zeile = verwaltung.locator("#roles-body tr", has_text=rolle["name"])
    zeile.get_by_role("button", name="Bearbeiten").click()
    verwaltung.get_by_label("Sprache", exact=True).select_option("it")
    verwaltung.click("#role-submit")
    verwaltung.locator("#roles-body tr", has_text="Sprache vorgegeben: Italiano").wait_for()
    # Die laufende Sitzung wechselt beim nächsten Seitenaufruf, die Auswahl ist gesperrt
    page.goto("/profil.html")
    page.locator("html[lang=it] #language:disabled").wait_for()
    page.wait_for_load_state("networkidle")
    assert page.input_value("#language") == "it"
    nur_uebersetzt(page, "it")
    # Ein von Hand geändertes Cookie hilft nicht
    page.context.add_cookies([{"name": "sdb_lang", "value": "de", "url": BASE}])
    page.goto("/")
    page.locator("html[lang=it] .user-box").wait_for()
    # Vorgabe aufheben: Das Konto darf wieder selbst wählen
    zeile.get_by_role("button", name="Bearbeiten").click()
    verwaltung.select_option("#role-language", "")
    verwaltung.click("#role-submit")
    verwaltung.locator("#roles-body tr", has_text=rolle["name"]).locator("text=Sprache vorgegeben").wait_for(state="detached")
    page.goto("/profil.html")
    page.locator("html[lang=de] #language:enabled").wait_for()  # wieder nach dem Browser, ohne neue Anmeldung
    page.wait_for_load_state("networkidle")
    page.select_option("#language", "en")
    page.click("#language-save")
    page.get_by_role("heading", name="My profile").wait_for()

"""HTML in nutzergelieferten Texten erscheint überall nur als Text; Fehlermeldung mit Bild."""
import base64
import uuid
from datetime import date, timedelta

from hilfen import anmelden, pruefe_seite, tisch, zimmer

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def boese(stelle):
    """Eindeutiger Text mit HTML, Attribut-Ausbruch und Skript."""
    return f"{stelle}\"'><img src=x onerror=window.xss=1><script>window.xss=1</script>"


def nur_text(page, *stellen):
    """Die Texte stehen wörtlich auf der Seite, nichts davon wurde HTML."""
    page.wait_for_load_state("networkidle")
    inhalt = page.evaluate("""() => document.body.innerText + [...document.querySelectorAll("*")]
        .flatMap((n) => [...n.attributes].map((a) => a.value)).concat(
          [...document.querySelectorAll("input, textarea, svg text, dialog, [hidden]")]
            .map((n) => n.value || n.textContent)).join("\\n")""")
    for stelle in stellen:
        assert boese(stelle) in inhalt, f"{stelle} fehlt auf {page.url}"
    assert page.evaluate("window.xss") is None
    assert page.locator('img[src="x"]').count() == 0


def test_html_nur_als_text(oeffne, admin, neuer_benutzer, neuer_bereich, suffix):
    benutzer, passwort = neuer_benutzer(rechte=["booking.create", "booking.others", "feedback.features"],
                                        display_name=boese("person"))
    client = anmelden(benutzer, passwort)
    param = admin.post("/api/admin/parameters", json={
        "name": boese(f"param{suffix}"), "applies_to": "both", "value_type": "text"})
    assert param.status_code == 201
    ort = admin.post("/api/admin/locations", json={"name": boese("ort"), "address": boese("adresse")}).json()
    stock = admin.post("/api/admin/floors", json={"location_id": ort["id"], "name": boese("stock")}).json()
    # Rollennamen erscheinen parallel in anderen Tests; dort prüft pruefe_seite nur Fehler
    admin.post("/api/admin/roles", json={"name": boese(f"rolle{suffix}"), "description": boese("rollentext"),
                                         "permissions": ["booking.create"]})
    nummer = f"<i>{suffix}</i>"
    bereich = neuer_bereich(
        [zimmer("a", text=boese("zimmer"), room_number=nummer),
         {"id": "k", "type": "kicker", "x": 400, "y": 500, "w": 140, "h": 75, "rotation": 0,
          "text": boese("objekt"), "color": "#15803d", "hover": "on"}],
        [tisch(boese("tisch"), 100, 100, params={boese(f"param{suffix}"): boese("wert")}),
         tisch("fest", 400, 100, assigned_username=benutzer["username"])],
        name=boese("bereich"), description=boese("bereichstext"), floor_id=stock["id"])
    tisch_id = next(d["id"] for d in bereich["desks"] if d["name"] != "fest")
    tag = date.today() + timedelta(days=1)
    antwort = client.post("/api/bookings", json={
        "desk_id": tisch_id, "date": tag.isoformat(), "full_day": True, "external_name": boese("extern")})
    assert antwort.status_code == 201, antwort.text
    client.post("/api/features", json={"title": boese("wunsch"), "description": boese("wunschtext")})
    client.post("/api/presence", json={"present": True, "room_number": nummer})
    antwort = client.post("/api/bugreports", data={
        "title": boese("fehler"), "description": boese("fehlertext"), "steps": boese("schritte")},
        files=[("files", (boese("datei").replace('"', "'"), PNG, "image/png"))])
    assert antwort.status_code == 201, antwort.text
    meldung = antwort.json()["id"]
    admin.post(f"/api/admin/bugreports/{meldung}/comments", json={"text": boese("kommentar")})

    # Buchungsseite: Reiter, Plan, Tooltips, Liste, Dialog, Anwesenheit
    page = oeffne(client)
    page.fill("#booking-date", tag.isoformat())
    page.locator("#room-tabs button", has_text=f"({bereich['room_number']})").click()
    page.locator("#room-info", has_text="bereichstext").wait_for()
    nur_text(page, "ort", "stock", "bereich", "bereichstext", "zimmer", "tisch", "person")
    page.locator('#plan-svg [aria-label^="Schreibtisch tisch"]').hover()
    page.locator(".desk-tooltip", has_text="extern").wait_for()
    nur_text(page, "extern")
    page.locator('#plan-svg [aria-label^="Schreibtisch fest"]').hover()
    page.locator(".desk-tooltip", has_text="person").wait_for()
    nur_text(page, "person")
    # Mouseover eines Layout-Objekts (hover="on")
    tooltips = page.evaluate("""() => [...document.querySelectorAll("#plan-svg > *")].map((g) => {
      g.dispatchEvent(new PointerEvent("pointerenter"));
      return document.querySelector(".desk-tooltip").innerText;
    })""")
    assert any(boese("objekt") in t for t in tooltips)
    nur_text(page)
    page.click("#view-list")
    nur_text(page, "wert", f"param{suffix}")
    page.locator("#desk-table tr", has_text="tisch").get_by_role("button", name="Details / Buchen").first.click()
    page.locator("#desk-dialog[open]").wait_for()
    nur_text(page, "extern", "wert", "tisch")
    page.check("#for-user")
    page.fill("#user-search", benutzer["username"])
    page.locator("#user-results button").first.click()
    nur_text(page, "person")
    pruefe_seite(page)

    seiten = [
        (client, "/meine-buchungen.html", ["tisch", "bereich", "extern", "person"]),
        (client, "/feedback.html", ["wunsch", "wunschtext", "fehler", "fehlertext", "schritte", "kommentar"]),
        (client, "/profil.html", ["person"]),
        (admin, "/feedback.html", ["wunsch"]),
        (admin, "/admin/fehlermeldungen.html", ["fehler", "fehlertext", "schritte", "kommentar"]),
        (admin, "/admin/benutzer.html", ["person", f"rolle{suffix}"]),
        (admin, "/admin/rollen.html", [f"rolle{suffix}", "rollentext"]),
        (admin, "/admin/standorte.html", ["ort", "adresse", "stock"]),
        (admin, "/admin/raeume.html", ["bereich", "ort", "stock"]),
        (admin, "/admin/buchungen.html", ["tisch", "extern", "person", "bereich"]),
        (admin, "/admin/objektmasse.html", [f"param{suffix}"]),
    ]
    for wer, pfad, stellen in seiten:
        page = oeffne(wer, pfad)
        nur_text(page, *stellen)
        pruefe_seite(page)

    # Editor: Plan, Panel des Zimmers und des Tischs
    page = oeffne(admin, f"/admin/editor.html?id={bereich['id']}")
    for beginn, stellen in (("Zimmer zimmer", ["zimmer"]), ("Tischkicker objekt", ["objekt"]),
                            ("Schreibtisch tisch", ["tisch", "wert"]), ("Schreibtisch fest", ["person"])):
        form = page.locator(f'#editor-svg [role=button][aria-label^="{beginn}"]')
        form.focus()
        form.press("Enter")
        nur_text(page, *stellen)
    pruefe_seite(page)


def test_fehlermeldung_mit_screenshot(oeffne, admin, neuer_benutzer):
    titel = f"Meldung {uuid.uuid4().hex[:8]}"
    page = oeffne(anmelden(*neuer_benutzer(rechte=[])), "/feedback.html")
    page.fill("#bug-title", titel)
    page.fill("#bug-desc", f"Text zu {titel}")
    page.set_input_files("#bug-files", {"name": "bild.png", "mimeType": "image/png", "buffer": PNG})
    page.click("#bug-form button[type=submit]")
    page.get_by_text("die Fehlermeldung wurde übermittelt").wait_for()
    page.locator("#my-bugs", has_text=titel).wait_for()
    pruefe_seite(page)

    page = oeffne(admin, "/admin/fehlermeldungen.html")
    karte = page.locator("#reports .card", has_text=titel)
    assert karte.locator("img").evaluate("(i) => i.complete && i.naturalWidth") == 1
    karte.locator("select").select_option("resolved")
    page.get_by_text("Status aktualisiert.").wait_for()
    karte.locator("textarea").fill("Danke")
    karte.get_by_role("button", name="Kommentar speichern").click()
    karte.locator("li", has_text="Danke").wait_for()
    assert karte.locator("select").input_value() == "resolved"
    pruefe_seite(page)

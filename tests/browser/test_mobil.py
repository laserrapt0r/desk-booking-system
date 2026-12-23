"""Bedienung am Handy, Lage des Plans unter dem Zeiger, ungewöhnliche Buchungszeiten."""
import re

import pytest
from hilfen import FRONTEND, anmelden, tisch, zimmer

SEITEN = ["/" + str(p.relative_to(FRONTEND)) for p in sorted(FRONTEND.rglob("*.html"))]


def weltpunkt(page, x, y):
    return page.evaluate("""([x, y]) => {
      const p = new DOMPoint(x, y).matrixTransform(document.getElementById("plan-svg").getScreenCTM().inverse());
      return [p.x, p.y];
    }""", [x, y])


def test_nichts_ragt_hinaus(oeffne, admin, neuer_benutzer, neuer_bereich, suffix):
    """Auch mit langen Texten ohne Leerzeichen (eingefügte Links, Kennungen)."""
    lang = f"https://intranet.example.org/{suffix}/" + "sehrlangerpfad" * 5
    ort = admin.post("/api/admin/locations", json={"name": lang, "address": lang}).json()
    stock = admin.post("/api/admin/floors", json={"location_id": ort["id"], "name": lang}).json()
    bereich = neuer_bereich(None, [tisch(lang, 300, 300)], name=lang, description=lang, floor_id=stock["id"])
    client = anmelden(*neuer_benutzer(rechte=["booking.create", "feedback.features"], display_name=lang))
    for person in (admin, client):
        assert person.post("/api/features", json={"title": lang, "description": lang}).status_code == 201
        meldung = person.post("/api/bugreports", data={"title": lang, "description": lang, "steps": lang})
        assert meldung.status_code == 201
    anmeldung = oeffne(None, None)
    anmeldung.set_viewport_size({"width": 320, "height": 700})
    anmeldung.goto("/login.html", wait_until="networkidle")
    assert anmeldung.evaluate("document.documentElement.scrollWidth") <= 320
    page = oeffne(admin, None)
    page.set_viewport_size({"width": 390, "height": 844})
    zu_breit = {}
    for seite in SEITEN:
        if seite == "/login.html":
            continue
        page.goto(seite + (f"?id={bereich['id']}" if "editor" in seite else ""), wait_until="networkidle")
        breite = page.evaluate("document.documentElement.scrollWidth")
        if breite > 390:
            zu_breit[seite] = breite, page.evaluate("""() => [...document.querySelectorAll("main *")]
              .filter((n) => n.getBoundingClientRect().right > 391 && !n.closest(".table-wrap, svg"))
              .slice(0, 5).map((n) => `${n.localName}#${n.id}.${n.className}`)""")
    assert not zu_breit


def test_zwei_finger_und_antippen(oeffne, admin, neuer_bereich, suffix):
    bereich = neuer_bereich(None, [tisch(f"M{suffix}", 300, 300)])
    page = oeffne(admin, "/", has_touch=True)
    page.get_by_role("tab", name=re.compile(bereich["room_number"])).click()
    svg = page.locator("#plan-svg")
    form = page.locator(".desk-shape", has_text=f"M{suffix}")
    form.wait_for()
    svg.scroll_into_view_if_needed()
    kasten = form.bounding_box()
    x, y = kasten["x"] + kasten["width"] / 2, kasten["y"] + kasten["height"] / 2
    cdp = page.context.new_cdp_session(page)

    def finger(art, *punkte):
        cdp.send("Input.dispatchTouchEvent", {
            "type": art, "touchPoints": [{"x": px, "y": py, "id": i} for i, (px, py) in enumerate(punkte)]})
    # Beide Finger setzen auf bzw. neben dem Tisch an und gehen auseinander: doppelte Größe
    vorher = weltpunkt(page, x, y)
    finger("touchStart", (x - 30, y), (x + 30, y))
    for n in range(1, 7):
        finger("touchMove", (x - 30 - 5 * n, y), (x + 30 + 5 * n, y))
    finger("touchEnd")
    assert form.bounding_box()["width"] == pytest.approx(2 * kasten["width"], rel=0.03)
    assert weltpunkt(page, x, y) == pytest.approx(vorher, abs=3)
    assert page.locator("#desk-dialog[open]").count() == 0
    # Ein Finger verschiebt, Antippen öffnet den Dialog
    finger("touchStart", (x, y))
    for n in range(1, 6):
        finger("touchMove", (x + 10 * n, y + 6 * n))
    finger("touchEnd")
    assert weltpunkt(page, x + 50, y + 30) == pytest.approx(vorher, abs=3)
    assert page.locator("#desk-dialog[open]").count() == 0
    page.wait_for_timeout(500)  # direkt nach einer Wischgeste unterdrückt Chromium das Antippen
    page.touchscreen.tap(x + 50, y + 30)
    page.locator("#desk-dialog[open]").wait_for()


def test_hoher_plan_folgt_dem_zeiger(oeffne, admin, neuer_bereich, suffix):
    """Hohe Pläne haben seitliche Ränder; der gegriffene Punkt bleibt trotzdem unter dem Zeiger."""
    r = neuer_bereich([zimmer(suffix, w=500, h=2400)], [tisch("H", 100, 100)])
    r = admin.put(f"/api/admin/rooms/{r['id']}/layout", json={
        "layout": {**r["layout"], "width": 600, "height": 2500}, "desks": r["desks"], "room_params": {}}).json()
    page = oeffne(admin)
    page.get_by_role("tab", name=re.compile(r["room_number"])).click()
    page.locator(".desk-shape").first.wait_for()
    svg = page.locator("#plan-svg")
    svg.scroll_into_view_if_needed()
    k = svg.bounding_box()
    x, y = k["x"] + k["width"] / 2, k["y"] + k["height"] * 0.7
    vorher = weltpunkt(page, x, y)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 90, y - 70, steps=5)
    page.mouse.up()
    assert weltpunkt(page, x + 90, y - 70) == pytest.approx(vorher, abs=3)


@pytest.mark.parametrize("beginn, ende, von, bis", [(18, 22, "18", "19"), (5, 8, "7", "8"), (0, 24, "8", "17")])
def test_ungewoehnliche_buchungszeiten(oeffne, admin, neuer_bereich, suffix, beginn, ende, von, bis):
    """Die vorgeschlagene Zeitspanne liegt immer im buchbaren Fenster."""
    neuer_bereich(None, [tisch(f"Z{suffix}", 300, 300)])
    page = oeffne(admin, None)

    def me(route):  # nur für diese Seite, andere Tests laufen parallel
        antwort = route.fetch()
        daten = antwort.json()
        daten["settings"] |= {"day_start": beginn, "day_end": ende}
        route.fulfill(response=antwort, json=daten)
    page.route("**/api/me", me)
    page.goto("/", wait_until="networkidle")
    page.locator(".desk-shape").first.press("Enter")
    page.select_option("#booking-mode", "hours")
    assert (page.input_value("#hour-from"), page.input_value("#hour-to")) == (von, bis)
    assert page.input_value("#auto-presence-time") != ""

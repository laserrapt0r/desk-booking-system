"""Prüfrunden 0.21.0: veraltete Anzeigen, Neuanmeldung in anderem Tab, Tastatur."""
import json

from hilfen import anmelden, tisch, zimmer
from test_editor import waehle
from test_editor_feinheiten import element
from test_editor_gruppe import druecke, objekt
from test_editor_raeume import editor_im_bild, griffe, stand, ziehe
from test_buchen import morgen, tischform, zum_bereich


def test_plan_gesperrt_bis_antwort_und_unbekannt_bei_fehler(oeffne, admin, neuer_bereich, suffix):
    bereich = neuer_bereich(None, [tisch(f"P{suffix}", 100, 100)])
    page = oeffne(admin)
    zum_bereich(page, bereich, morgen())
    offen = []
    page.route("**/api/availability*", lambda r: offen.append(r))
    page.locator("#room-tabs button", has_text=f"({bereich['room_number']})").focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.querySelector('.plan-wrap').inert")
    # Der Reiter behält den Tastaturfokus
    assert bereich["room_number"] in page.evaluate("document.activeElement.textContent")
    page.erlaubt.add(500)
    offen.pop().fulfill(status=500, json={"detail": "Kaputt"})
    page.get_by_text("Kaputt").wait_for()
    assert not page.evaluate("document.querySelector('.plan-wrap').inert")
    assert tischform(page, f"P{suffix}").count() == 0
    assert "Belegung unbekannt" in page.locator("#plan-svg").inner_html()
    page.unroute("**/api/availability*")
    page.fill("#booking-date", "")
    page.get_by_text("Bitte ein Datum wählen.").wait_for()
    page.fill("#booking-date", morgen())
    tischform(page, f"P{suffix}").wait_for()


def test_inzwischen_vergeben_und_fokus(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a, b = f"A{suffix}", f"B{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100), tisch(b, 400, 100)])
    andere = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    zum_bereich(page, bereich, morgen())
    tischform(page, a).click()
    kennung = next(d["id"] for d in bereich["desks"] if d["name"] == a)
    assert andere.post("/api/bookings", json={"desk_id": kennung, "date": morgen()}).status_code == 201
    page.erlaubt.add(409)
    page.click("#dialog-book")
    page.locator("#dialog-status", has_text="bereits gebucht").wait_for()
    page.locator("#dialog-bookings li").wait_for()
    assert page.locator("#dialog-book").is_disabled()
    page.click("#dialog-close")
    assert tischform(page, a).count() == 0
    # Nach der Buchung per Tastatur liegt der Fokus wieder auf dem Tisch
    tischform(page, b).focus()
    page.keyboard.press("Enter")
    page.locator("#dialog-book").press("Enter")
    page.get_by_text(f"Buchung für Schreibtisch {b} wurde angelegt.").wait_for()
    assert b in page.evaluate("document.activeElement.getAttribute('aria-label') || ''")


def test_neu_angemeldet_in_anderem_tab(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a = f"N{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100)])
    konto = neuer_benutzer(rechte=["booking.create"])
    page = oeffne(anmelden(*konto))
    zum_bereich(page, bereich, morgen())

    def neue_sitzung(benutzer, passwort):
        r = page.request.post("/auth/login", data=json.dumps({"username": benutzer["username"], "password": passwort}),
                              headers={"Content-Type": "application/json"})
        assert r.ok, r.text()

    page.erlaubt.add(403)
    neue_sitzung(*konto)
    tischform(page, a).click()
    page.click("#dialog-book")
    page.get_by_text(f"Buchung für Schreibtisch {a} wurde angelegt.").wait_for()
    neue_sitzung(*neuer_benutzer(rechte=["booking.create"]))  # anderes Konto: nicht unbemerkt speichern
    page.click("#presence-in")
    page.get_by_text("ein anderes Konto angemeldet").wait_for()


def test_raumnummer_per_tastatur(oeffne, admin):
    page = oeffne(admin, None)
    page.route("**/api/room-numbers", lambda r: r.fulfill(json=["1.01", "1.02", "2.01"]))
    page.route("**/api/presence", lambda r: r.fulfill(json={
        "visibility": "all", "can_view": True, "audience": [], "me": {"present": False, "room_number": ""}, "present": []}))
    page.goto("/", wait_until="networkidle")
    feld, liste = page.locator("#presence-room"), page.locator("#room-ac-list")
    feld.focus()
    for taste in ("ArrowDown", "ArrowDown", "Enter"):
        page.keyboard.press(taste)
    assert feld.input_value() == "1.02" and liste.is_hidden()
    feld.fill("2")
    assert liste.is_visible()
    page.keyboard.press("Tab")
    assert liste.is_hidden()


def test_formulare_nach_import(oeffne, admin):
    page = oeffne(admin, None)
    page.route("**/api/admin/settings/import", lambda r: r.fulfill(json={"imported": 1, "skipped": []}))
    page.goto("/admin/einstellungen.html", wait_until="networkidle")
    stand = admin.get("/api/admin/settings").json()
    page.route("**/api/admin/settings", lambda r: r.fulfill(json={**stand, "booking.horizon_days": 77}))
    page.set_input_files("#settings-import-file", {"name": "e.json", "mimeType": "application/json", "buffer": b"{}"})
    page.locator("#settings-import-form button").click()
    page.wait_for_function("() => document.getElementById('horizon').value === '77'")
    # Bereich mit inzwischen anderswo angelegtem Stockwerk: Zuordnung bleibt
    page.route("**/api/admin/locations", lambda r: r.fulfill(json=[]))
    page.goto("/admin/raeume.html", wait_until="networkidle")
    page.locator("#rooms-body tr", has_text="G1").first.get_by_role("button", name="Bearbeiten").click()
    assert page.locator("#room-floor").input_value() != ""


def test_buchungsuebersicht_nur_letzte_antwort(oeffne, admin):
    page = oeffne(admin, None)
    page.goto("/admin/buchungen.html", wait_until="networkidle")
    offen = []
    page.route("**/api/admin/bookings?*", lambda r: offen.append(r))
    page.click("#range-apply")
    page.click("#range-apply")
    page.wait_for_timeout(200)
    assert len(offen) == 2
    antwort = {"earliest": "2026-01-01", "retention_days": 30, "bookings": []}
    offen[1].fulfill(json={**antwort, "retention_days": 2})
    page.locator("#retention-hint", has_text="werden 2 Tage").wait_for()
    offen[0].fulfill(json={**antwort, "retention_days": 1})
    page.wait_for_timeout(200)
    assert "werden 2 Tage" in page.locator("#retention-hint").inner_text()


def test_wechselpflicht_bleibt_beim_bearbeiten(oeffne, admin, neuer_benutzer):
    benutzer, _ = neuer_benutzer(rechte=["booking.create"], must_change_password=True)
    page = oeffne(admin, "/admin/benutzer.html")
    page.locator("tr", has_text=benutzer["username"]).get_by_role("button", name="Bearbeiten").click()
    page.fill("#edit-display", "Neuer Name")
    page.locator("#edit-form button[type=submit]").click()
    page.get_by_text("Änderungen gespeichert.").wait_for()
    neu = next(b for b in admin.get("/api/admin/users").json() if b["id"] == benutzer["id"])
    assert neu["display_name"] == "Neuer Name" and neu["must_change_password"]


def test_gemeinsame_tuer_und_geloeste_ueberlappung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([
        zimmer("b", 40, 40, 400, 300), zimmer("a", 440, 40, 400, 300), objekt("t", "door", 395, 180, 90, 12, rotation=90),
        objekt("s", "cabinet", 600, 100, 80, 40), objekt("frei", "cabinet", 600, 400, 80, 40)]))
    waehle(page, "Zimmer Zimmer a")
    ziehe(page, (500, 280), (500, 580))  # der Schrank landet auf dem freien
    assert element(page, "t")["x"] == 395  # Tür der gemeinsamen Wand bleibt beim zuerst angelegten Zimmer
    assert page.locator("#editor-svg .invalid-marker").count() == 1
    page.evaluate("""async () => { const { state } = await import("/js/editor/state.js");
      const { render } = await import("/js/editor/render.js");
      state.layout.elements = state.layout.elements.filter((e) => e.id !== "frei"); render(); }""")
    assert page.locator("#editor-svg .invalid-marker").count() == 0


def test_eckzug_mit_festem_winkel_ohne_ueberschneidung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 200, 300, 400, 300, corner_angles={"0": 90})]))
    waehle(page, "Zimmer Zimmer a")
    vorher = stand(page)["l"]
    ziehe(page, (600, 300), (300, 550))
    page.get_by_text("fest vorgegebenen Winkeln").wait_for()
    assert stand(page)["l"] == vorher


def test_griff_an_hochkanter_beschriftung(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 100, 40, 120, 500, text="Besprechung Nord")]))
    waehle(page, "Zimmer Besprechung Nord")
    mitte = """() => { const b = document.querySelector("#editor-svg .text-block").getBoundingClientRect();
      return [b.x + b.width / 2, b.y + b.height / 2]; }"""
    vor = page.evaluate(mitte)
    griff = page.locator("#editor-svg .label-handle").bounding_box()
    x, y = griff["x"] + griff["width"] / 2, griff["y"] + griff["height"] / 2
    assert abs(y - vor[1]) < 60
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 12, steps=3)
    page.mouse.up()
    nach = page.evaluate(mitte)
    assert abs(nach[0] - vor[0]) < 4 and 6 < nach[1] - vor[1] < 18


def test_anderes_konto_auch_beim_zweiten_versuch(oeffne, neuer_benutzer, neuer_bereich):
    neuer_bereich()
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    anderer, passwort = neuer_benutzer(rechte=["booking.create"])
    assert page.request.post("/auth/login", data=json.dumps({"username": anderer["username"], "password": passwort}),
                             headers={"Content-Type": "application/json"}).ok
    page.erlaubt.add(403)
    for _ in range(2):
        with page.expect_response(lambda r: r.url.endswith("/api/me")):
            page.click("#presence-in")
        page.get_by_text("ein anderes Konto angemeldet").wait_for()
    assert not anmelden(anderer, passwort).get("/api/presence").json()["me"]["present"]


def test_tisch_inzwischen_fest_vergeben_oder_geloescht(oeffne, admin, neuer_benutzer, neuer_bereich, suffix):
    a, b, c = f"A{suffix}", f"B{suffix}", f"C{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100), tisch(b, 400, 100), tisch(c, 100, 400)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    page.erlaubt |= {404, 409}
    zum_bereich(page, bereich, morgen())
    tischform(page, a).focus()
    page.keyboard.press("Enter")
    tische = {d["name"]: d for d in bereich["desks"]}
    r = admin.put(f"/api/admin/rooms/{bereich['id']}/layout", json={
        "layout": bereich["layout"], "room_params": {},
        "desks": [{**tische[a], "assigned_username": "admin"}, tische[c]]})
    assert r.ok, r.text
    page.click("#dialog-book")
    page.locator("#dialog-status", has_text="fester Arbeitsplatz").wait_for()
    assert page.locator("#dialog-book").is_disabled()
    page.click("#dialog-close")
    assert tischform(page, b).count() == 0  # der Plan zeigt den neuen Stand
    # Tisch verschwindet, während der Dialog offen ist
    tischform(page, c).click()
    assert admin.put(f"/api/admin/rooms/{bereich['id']}/layout", json={
        "layout": bereich["layout"], "room_params": {}, "desks": [r.json()["desks"][0]]}).ok
    page.click("#dialog-book")
    page.locator("#page-status", has_text=f"Schreibtisch {c}").wait_for()
    assert not page.evaluate("document.getElementById('desk-dialog').open")


def test_spaete_antwort_trifft_nicht_den_falschen_dialog(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a, b = f"A{suffix}", f"B{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100), tisch(b, 400, 100)])
    page = oeffne(anmelden(*neuer_benutzer(rechte=["booking.create"])))
    page.erlaubt.add(409)
    zum_bereich(page, bereich, morgen())
    offen = []
    page.route("**/api/bookings", lambda r: offen.append(r))
    tischform(page, a).click()
    page.click("#dialog-book")
    page.wait_for_timeout(100)
    page.click("#dialog-close")
    tischform(page, b).click()
    offen.pop().fulfill(status=409, json={"detail": "Schon vergeben"})
    page.locator("#page-status", has_text=f"Schreibtisch {a}: Schon vergeben").wait_for(state="attached")
    assert b in page.locator("#dialog-title").inner_text()
    assert page.locator("#dialog-status").inner_text() == ""
    assert page.locator("#dialog-book").is_enabled()


def test_fokus_nach_storno_im_dialog(oeffne, neuer_benutzer, neuer_bereich, suffix):
    a = f"A{suffix}"
    bereich = neuer_bereich(None, [tisch(a, 100, 100)])
    person = anmelden(*neuer_benutzer(rechte=["booking.create"]))
    assert person.post("/api/bookings", json={"desk_id": bereich["desks"][0]["id"], "date": morgen(),
                                              "full_day": False, "start_hour": 9, "end_hour": 11}).status_code == 201
    page = oeffne(person)
    zum_bereich(page, bereich, morgen())
    form = page.locator(f'#plan-svg [data-focus-key="plan-{bereich["desks"][0]["id"]}"]')
    form.focus()
    page.keyboard.press("Enter")
    page.locator("[data-cancel]").press("Enter")
    page.get_by_text("Keine Buchungen an diesem Tag.").wait_for()
    page.click("#dialog-close")
    page.wait_for_function("(k) => document.activeElement.dataset?.focusKey === k", arg=f"plan-{bereich['desks'][0]['id']}")


def test_neues_konto_mit_wechselpflicht(oeffne, admin, suffix):
    page = oeffne(admin, "/admin/benutzer.html")
    name = f"neu-{suffix}".lower()
    page.fill("#new-username", name)
    page.fill("#new-display", "Neu Person")
    page.fill("#new-password", "Start-Passwort-1")
    assert page.locator("#new-must-change").is_checked()
    page.locator("#create-form button[type=submit]").click()
    page.get_by_text("Benutzer wurde angelegt.").wait_for()
    konto = next(b for b in admin.get("/api/admin/users").json() if b["username"] == name)
    admin.delete(f"/api/admin/users/{konto['id']}")
    assert konto["must_change_password"]


def test_buendige_tische_drehen(oeffne, admin, neuer_bereich):
    """Bündige Tische bleiben bei jedem Winkel bündig, und zurück kommt die alte Lage heraus."""
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 40, 40, 1000, 800)],
        [tisch(f"T{i}{j}", 200 + 140 * i, 200 + 80 * j) for i in range(3) for j in range(2)]))
    waehle(page, "Zimmer Zimmer a")
    vorher = stand(page)["d"]
    page.fill("#turn-angle", "15")
    for knopf in ["#turn-right"] * 5 + ["#turn-left"] * 5:
        page.click(knopf)
        assert "nicht möglich" not in page.locator("#page-status").inner_text()
    nachher = stand(page)["d"]
    assert all(abs(n["x"] - v["x"]) <= 1 and abs(n["y"] - v["y"]) <= 1 and n["rotation"] == v["rotation"]
               for n, v in zip(nachher, vorher))
    page.click("#turn-right")
    page.click("#draft-btn")
    page.get_by_text("Entwurf gespeichert").wait_for()


def test_felder_leer_deaktivierter_tisch_und_wandtiefe(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 40, 40, 400, 300), objekt("w", "wall", 600, 100, 200, 8)],
        [tisch("A1", 100, 100), tisch("A2", 100, 100, is_active=False)]))
    vorher = stand(page)
    waehle(page, "Schreibtisch A1")
    for kennung in ("prop-x", "prop-w", "prop-rotation"):
        alt = page.locator(f"#{kennung}").input_value()
        page.fill(f"#{kennung}", "")
        page.locator(f"#{kennung}").press("Tab")
        assert page.locator(f"#{kennung}").input_value() == alt
    assert stand(page) == vorher
    # Auf einem deaktivierten Tisch darf ein anderer stehen, und umgekehrt
    waehle(page, "Schreibtisch A2")
    page.fill("#prop-x", "1.1")
    page.locator("#prop-x").press("Tab")
    assert stand(page)["d"][1]["x"] == 110
    waehle(page, "Wand")
    page.fill("#prop-h", "0.05")
    page.locator("#prop-h").press("Tab")
    assert element(page, "w")["h"] == 5


def test_klick_ohne_ziehen_ist_kein_undo_schritt(oeffne, admin, neuer_bereich):
    page = editor_im_bild(oeffne, admin, neuer_bereich([zimmer("a", 40, 40, 400, 300)], [tisch("A1", 100, 100)]))
    for _ in range(2):
        waehle(page, "Schreibtisch A1")
    assert page.locator("#undo-btn").is_disabled()


def test_polygon_eckzug_mit_festem_winkel_zurueckgenommen(oeffne, admin, neuer_bereich):
    ecken = [{"x": x, "y": y} for x, y in ((200, 300), (600, 300), (600, 600), (200, 600))]
    page = editor_im_bild(oeffne, admin, neuer_bereich(
        [zimmer("a", 200, 300, 400, 300, points=ecken, corner_angles={"0": 90})]))
    waehle(page, "Zimmer Zimmer a")
    ziehe(page, (600, 300), (300, 550))
    page.get_by_text("fest vorgegebenen Winkeln").wait_for()
    assert stand(page)["l"]["elements"][0]["points"] == ecken
    assert page.locator("#undo-btn").is_disabled()


def test_ankoppeln_ueber_eck_abgelehnt(oeffne, admin, neuer_bereich):
    def gang(kennung, x, y, w, h):
        return objekt(kennung, "corridor", x, y, w, h,
                      corners=[{"x": a, "y": b} for a, b in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))])
    page = editor_im_bild(oeffne, admin, neuer_bereich([gang("a", 100, 100, 200, 100), gang("b", 500, 400, 200, 100)]))
    vorher = stand(page)
    page.evaluate("""async () => { const { state } = await import("/js/editor/state.js");
      const { select } = await import("/js/editor/selection.js"); select({ kind: "element", ref: state.layout.elements[0] }); }""")
    page.click("#prop-couple")
    page.get_by_text("nur über Eck").wait_for()
    assert stand(page) == vorher


def test_wiederherstellen_fragt_bei_fremdem_entwurf(oeffne, admin, neuer_bereich):
    bereich = neuer_bereich(None, [tisch("A", 100, 100)])
    page = oeffne(admin, f"/admin/editor.html?id={bereich['id']}", dialoge=False)
    antworten, fragen = [True, False, True, True], []
    page.on("dialog", lambda d: (fragen.append(d.message), d.accept() if antworten.pop(0) else d.dismiss()))
    page.erlaubt.add(409)
    pfad = f"/api/admin/rooms/{bereich['id']}"
    assert admin.put(f"{pfad}/draft", json={"layout": bereich["layout"], "desks": [], "room_params": {}}).ok
    page.click("#restore-btn")
    page.locator("#page-status", has_text="zwischenzeitlich").wait_for()
    assert "gespeicherter Entwurf geht verloren" in fragen[-1] and admin.get(pfad).json()["draft"]
    page.click("#restore-btn")
    page.get_by_text("Stand wurde wiederhergestellt").wait_for()
    assert admin.get(pfad).json()["draft"] is None


def test_klick_loescht_ueberlappungsmarkierung_nicht(oeffne, admin, neuer_bereich):
    """Gefunden vom Zufallstest: Der Server lehnte ab, ohne dass etwas markiert war."""
    page = editor_im_bild(oeffne, admin, neuer_bereich([
        zimmer("a", 40, 40, 400, 300), zimmer("b", 40, 440, 400, 300)], [tisch("A1", 100, 100), tisch("B1", 100, 500)]))
    waehle(page, "Zimmer Zimmer a")
    ziehe(page, (380, 280), (380, 660))
    markiert = page.locator("#editor-svg .invalid-marker")
    assert markiert.count() >= 1
    waehle(page, "Schreibtisch A1")
    waehle(page, "Zimmer Zimmer b")
    assert markiert.count() >= 1


def test_veraltete_formulare_schreiben_nichts_zurueck(oeffne, admin, neuer_benutzer, neuer_bereich):
    benutzer, _ = neuer_benutzer(rechte=["booking.create"])
    bereich = neuer_bereich()
    # Benutzer: inzwischen deaktiviert
    page = oeffne(admin, "/admin/benutzer.html")
    page.locator("tr", has_text=benutzer["username"]).get_by_role("button", name="Bearbeiten").click()
    assert admin.put(f"/api/admin/users/{benutzer['id']}", json={"is_active": False, "role_ids": []}).ok
    page.fill("#edit-email", "neu@example.org")
    page.locator("#edit-form button[type=submit]").click()
    page.get_by_text("Änderungen gespeichert.").wait_for()
    page.wait_for_function("(id) => document.activeElement.dataset.edit === id", arg=str(benutzer["id"]))
    neu = next(b for b in admin.get("/api/admin/users").json() if b["id"] == benutzer["id"])
    assert neu["email"] == "neu@example.org" and not neu["is_active"] and not neu["roles"]
    # Bereich: inzwischen deaktiviert
    page.goto("/admin/raeume.html", wait_until="networkidle")
    page.locator("#rooms-body tr", has_text=bereich["room_number"]).get_by_role("button", name="Bearbeiten").click()
    assert admin.put(f"/api/admin/rooms/{bereich['id']}", json={"is_active": False}).ok
    page.fill("#room-desc", "Geändert")
    page.click("#room-submit")
    page.get_by_text("Bereich gespeichert.").wait_for()
    stand = admin.get(f"/api/admin/rooms/{bereich['id']}").json()
    assert stand["description"] == "Geändert" and not stand["is_active"]


def test_einstellungen_nur_geaendertes(oeffne, admin):
    """Gesendet wird nur Geändertes; danach zeigt das Formular auch fremde Änderungen."""
    page = oeffne(admin, None)
    gesendet = []
    anfang = admin.get("/api/admin/settings").json()
    stand = [anfang]

    def antwort(r):
        if r.request.method == "PUT":
            gesendet.append(r.request.post_data_json)
            r.fulfill(json={"ok": True})
        else:
            r.fulfill(json=stand[0])
    page.route("**/api/admin/settings", antwort)
    page.goto("/admin/einstellungen.html", wait_until="networkidle")
    stand[0] = {**anfang, "booking.limit_self_per_day": 7, "booking.horizon_days": 33}
    page.fill("#horizon", "33")
    page.locator("#settings-form button[type=submit]").click()
    page.wait_for_function("() => document.getElementById('limit-self').value === '7'")
    assert gesendet == [{"booking.horizon_days": 33}]
    page.fill("#limit-self", "")  # geleert ist nicht "unbegrenzt"
    page.locator("#settings-form button[type=submit]").click()
    page.wait_for_timeout(100)
    assert len(gesendet) == 1


def test_abgelaufene_sitzung_behaelt_eingaben(oeffne, neuer_benutzer):
    konto = neuer_benutzer(rechte=["booking.create", "feedback.features"])
    client = anmelden(*konto)
    page = oeffne(client, "/feedback.html")
    page.erlaubt |= {401, 403}
    feld = page.locator("#feature-title")
    feld.fill("Mein langer Wunsch")
    client.post("/auth/logout")
    page.locator("form", has=feld).locator("button[type=submit]").click()
    page.get_by_text("Ihre Sitzung ist abgelaufen").wait_for()
    assert feld.input_value() == "Mein langer Wunsch"
    fremd, passwort = neuer_benutzer(rechte=["booking.create"])
    for (benutzer, kennwort), meldung in (((fremd, passwort), "ein anderes Konto angemeldet"), (konto, None)):
        assert page.request.post("/auth/login", data=json.dumps({"username": benutzer["username"], "password": kennwort}),
                                 headers={"Content-Type": "application/json"}).ok
        page.locator("form", has=feld).locator("button[type=submit]").click()
        if meldung:
            page.get_by_text(meldung).wait_for()
    page.wait_for_function("() => document.getElementById('feature-title').value === ''")


def test_kommentarentwurf_und_standortfokus(oeffne, admin, suffix):
    for nummer in (1, 2):
        r = admin.post("/api/bugreports", data={"title": f"Fehler {nummer} {suffix}", "description": "x"})
        assert r.status_code == 201, r.text
    orte = [admin.post("/api/admin/locations", json={"name": f"Ort{i} {suffix}", "sort_order": 900 + i}).json()["id"] for i in (1, 2)]
    page = oeffne(admin, "/admin/fehlermeldungen.html")
    karten = [page.locator(".card", has_text=f"Fehler {n} {suffix}") for n in (1, 2)]
    karten[0].locator("textarea").fill("Entwurf")
    karten[1].locator("textarea").fill("Fertig")
    karten[1].get_by_role("button", name="Kommentar speichern").click()
    page.get_by_text("Kommentar gespeichert.").wait_for()
    karten[1].locator("li", has_text="Fertig").wait_for()
    assert karten[0].locator("textarea").input_value() == "Entwurf"
    assert karten[1].locator("textarea").input_value() == ""
    for karte in karten:
        karte.get_by_role("button", name="Löschen").click()
        karte.wait_for(state="detached")
    page.goto("/admin/standorte.html", wait_until="networkidle")
    karte = page.locator("#locations .card", has_text=f"Ort2 {suffix}")
    karte.get_by_role("button", name="Standort nach oben").focus()
    page.keyboard.press("Enter")
    page.wait_for_function("""(s) => { const n = [...document.querySelectorAll("#locations .loc-title")].map((e) => e.textContent);
      return n.indexOf(`Ort2 ${s}`) < n.indexOf(`Ort1 ${s}`)
        && document.activeElement.closest(".card")?.textContent.includes(`Ort2 ${s}`); }""", arg=suffix)
    for ort in orte:
        admin.delete(f"/api/admin/locations/{ort}")

"""Version 0.29.0: Name je Sprache, Logo, Impressum/Datenschutz, eigene Objektarten, Befunde der fünf Audits."""
import base64
import json
import struct
import zlib
from html import unescape

import pytest
import requests
from conftest import BASE, Client
from test_regression_fuzz import parallel

LOGO = "/api/admin/logo"
ARTEN = "/api/admin/object-types"
NAMEN = {"de": "Shared-Desk-Buchung", "en": "Shared Desk Booking", "fr": "Réservation de bureaux partagés",
         "es": "Reserva de escritorios compartidos", "it": "Prenotazione scrivanie condivise", "pt": "Reserva de Mesas"}


def png(breite=40, hoehe=20, zusatz=b""):
    def block(art, daten):
        return struct.pack("!L", len(daten)) + art + daten + struct.pack("!L", zlib.crc32(art + daten))
    zeilen = b"".join(b"\0" + b"\x10\x80\xc0\xff" * breite for _ in range(hoehe))
    return (b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack("!LLBBBBB", breite, hoehe, 8, 6, 0, 0, 0))
            + (block(b"tEXt", b"Comment\0" + zusatz) if zusatz else b"")
            + block(b"IDAT", zlib.compress(zeilen)) + block(b"IEND", b"") + zusatz)


def png_grau16(wert, breite=30, hoehe=20):
    """Graustufen mit 16 Bit je Bildpunkt."""
    def block(art, daten):
        return struct.pack("!L", len(daten)) + art + daten + struct.pack("!L", zlib.crc32(art + daten))
    zeilen = (b"\0" + struct.pack("!H", wert) * breite) * hoehe
    return (b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack("!LLBBBBB", breite, hoehe, 16, 0, 0, 0, 0))
            + block(b"IDAT", zlib.compress(zeilen)) + block(b"IEND", b""))


def oeffentlich(sprache="de"):
    return requests.get(f"{BASE}/auth/methods", headers={"Accept-Language": sprache}, timeout=10).json()


@pytest.fixture()
def art(admin, suffix):
    """art(**felder) -> angelegte Objektart; wird danach gelöscht."""
    angelegt = []

    def neu(**felder):
        antwort = admin.post(ARTEN, json={"name": f"Kicker {suffix}{len(angelegt)}", **felder})
        assert antwort.status_code == 201, antwort.text
        angelegt.append(antwort.json()["key"])
        return antwort.json()
    yield neu
    for key in angelegt:
        admin.delete(f"{ARTEN}/{key}")


def mit_objekt(admin, bereich, *elemente, **felder):
    """Veröffentlicht den Plan des Bereichs mit zusätzlichen Elementen."""
    voll = admin.get(f"/api/admin/rooms/{bereich['id']}").json()
    layout = {**voll["layout"], "elements": [e for e in voll["layout"]["elements"] if not e["id"].startswith("neu")] + list(elemente)}
    return admin.put(f"/api/admin/rooms/{bereich['id']}/layout",
                     json={"layout": layout, "desks": voll["desks"], "room_params": {}, **felder})


def objekt(typ, nr=1, **felder):
    return {"id": f"neu{nr}", "type": typ, "x": 500, "y": 300, "w": 100, "h": 100, "rotation": 0, "text": "",
            "color": "#94a3b8", **felder}


# --- Name, Logo, Rechtstexte ---------------------------------------------------

def test_name_je_sprache(admin):
    for sprache, name in NAMEN.items():
        assert oeffentlich(sprache)["app_name"] == name
    try:
        assert admin.put("/api/admin/settings", json={"app.name": "Desk Müller"}).ok
        assert {oeffentlich(s)["app_name"] for s in NAMEN} == {"Desk Müller"}
    finally:
        assert admin.put("/api/admin/settings", json={"app.name": ""}).ok


def test_logo(admin, normal_user):
    nutzer = normal_user["client"]
    assert nutzer.post(LOGO, files={"file": ("l.png", png())}).status_code == 403
    assert oeffentlich()["logo"] is None and requests.get(f"{BASE}/api/logo", timeout=10).status_code == 404
    for inhalt in (b"", b"kein Bild", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", png()[:60]):
        assert admin.post(LOGO, files={"file": ("l.png", inhalt)}).status_code == 422, inhalt[:20]
    assert admin.post(LOGO, files={"file": ("l.png", png(5000, 4000))}).status_code == 422  # 20 Megapixel
    try:
        assert admin.post(LOGO, files={"file": ("l.png", png(1000, 500, b"<script>geheim</script>"))}).ok
        assert admin.put("/api/admin/settings", json={"app.logo_position": "right", "app.logo_alt": 'A"><b>'}).ok
        info = oeffentlich()["logo"]
        assert (info["position"], info["alt"]) == ("right", 'A"><b>')
        bild = requests.get(BASE + info["url"], timeout=10)
        assert bild.headers["content-type"] == "image/png" and "max-age" in bild.headers["cache-control"]
        assert b"geheim" not in bild.content  # nur Bildpunkte bleiben
        assert struct.unpack("!LL", bild.content[16:24]) == (400, 200)
        assert nutzer.get("/api/me").json()["logo"] == info
        assert admin.post(LOGO, files={"file": ("l.png", png(30, 30))}).ok
        assert oeffentlich()["logo"]["url"] != info["url"]
        assert nutzer.delete(LOGO).status_code == 403
    finally:
        assert admin.delete(LOGO).ok
        admin.put("/api/admin/settings", json={"app.logo_position": "left", "app.logo_alt": ""})
    assert oeffentlich()["logo"] is None


def test_impressum_und_datenschutz(admin):
    def setze(**werte):
        return admin.put("/api/admin/settings", json={k.replace("__", "."): v for k, v in werte.items()})

    assert oeffentlich()["legal"] == []
    try:
        for adresse in ("", "javascript:alert(1)", "//fremd.example", "firma.de", "https://", "data:text/html,x"):
            assert setze(legal__imprint_mode="link", legal__imprint_url=adresse).status_code == 422, adresse
        assert setze(legal__privacy_mode="text", legal__privacy_text={"de": " "}).status_code == 422
        text = "## Anbieter\n\nFirma <script>alert(1)</script>\nStraße 1\n\n[Post](mailto:a@example.com) <b@example.com> [böse](javascript:alert(1))"
        assert setze(legal__imprint_mode="link", legal__imprint_url="https://www.example.com/impressum",
                     legal__privacy_mode="text", legal__privacy_text={"de": text, "fr": "Texte"}).ok
        assert oeffentlich("en")["legal"] == [
            {"key": "impressum", "title": "Legal notice", "url": "https://www.example.com/impressum"},
            {"key": "datenschutz", "title": "Privacy policy", "url": "/rechtliches.html?seite=datenschutz"}]

        def seite(sprache, name="datenschutz"):
            return requests.get(f"{BASE}/api/legal/{name}", headers={"Accept-Language": sprache}, timeout=10)
        html = seite("de").json()["html"]
        assert "<script" not in html and 'href="javascript' not in html.lower()
        assert "mailto:a@example.com" in html and "mailto:b@example.com" in unescape(html) and "<br" in html
        assert seite("fr").json()["lang"] == "fr"
        assert seite("it").json()["lang"] == "de"  # nicht übersetzt
        assert seite("de", "impressum").status_code == 404  # verweist nach außen
        assert seite("de", "anderes").status_code == 404
        export = admin.get("/api/admin/settings/export").json()
        assert export["settings"]["legal.privacy_text"]["fr"] == "Texte"
        assert admin.post("/api/admin/settings/import", files={"file": ("e.json", json.dumps(export))}).ok
    finally:
        leer = dict.fromkeys(NAMEN, "")
        assert setze(legal__imprint_mode="off", legal__imprint_url="", legal__privacy_mode="off", legal__privacy_text=leer).ok


# --- Eigene Objektarten ----------------------------------------------------------

def test_objektart_anlegen_und_aendern(admin, normal_user, art, suffix):
    nutzer = normal_user["client"]
    eigene = art(w=140, h=70, hover=False, furniture=True, color="#123abc")
    assert eigene["key"].startswith("custom:") and eigene["image"] == ""
    assert eigene in nutzer.get("/api/object-types").json()
    assert requests.get(f"{BASE}/api/object-types", timeout=10).status_code == 401
    pfad = f"{ARTEN}/{eigene['key']}"
    for aufruf in (nutzer.post(ARTEN, json={"name": "x"}), nutzer.put(pfad, json={"w": 5}), nutzer.delete(pfad),
                   nutzer.put(f"{pfad}/image", files={"file": ("a.png", png())}), nutzer.delete(f"{pfad}/image")):
        assert aufruf.status_code == 403
    for falsch in ({"name": " "}, {"name": "x" * 101}, {"w": 0}, {"h": 2001}, {"color": "red"}, {"color": "#12345"}):
        assert admin.put(pfad, json=falsch).status_code == 422, falsch
        assert admin.post(ARTEN, json={"name": "Neu", **falsch}).status_code == 422, falsch
    assert admin.post(ARTEN, json={"name": eigene["name"].upper()}).status_code == 409
    assert admin.put(pfad, json={"w": 90}).json() == {**eigene, "w": 90}
    andere = art()
    assert admin.put(f"{ARTEN}/{andere['key']}", json={"name": eigene["name"]}).status_code == 409
    assert admin.put(f"{ARTEN}/custom:000000000000", json={"w": 5}).status_code == 404


def test_objektart_bild(admin, normal_user, art):
    eigene = art()
    pfad = f"{ARTEN}/{eigene['key']}/image"
    for inhalt in (b"", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"MZ" + b"\0" * 200):
        assert admin.put(pfad, files={"file": ("a.png", inhalt)}).status_code == 422
    assert admin.put(pfad, files={"file": ("a.png", b"\0" * (5 * 1024 * 1024 + 1))}).status_code == 422
    eigene = admin.put(pfad, files={"file": ("a.png", png(1200, 600, b"geheim"))}).json()
    bild = normal_user["client"].get(eigene["image"])
    assert struct.unpack("!LL", bild.content[16:24]) == (512, 256) and b"geheim" not in bild.content
    assert bild.headers["content-type"] == "image/png" and "immutable" in bild.headers["cache-control"]
    assert requests.get(BASE + eigene["image"], timeout=10).status_code == 401
    # lange im Browser bleibt nur der Stand, den die Adresse nennt
    alt = normal_user["client"].get(f"/api/object-types/{eigene['key']}/image?v=veraltet")
    assert alt.ok and alt.headers["cache-control"] == "no-store"
    # ein bereits umgerechnetes Bild bleibt beim erneuten Hochladen (oder Import) unverändert
    assert admin.put(pfad, files={"file": ("a.png", bild.content)}).json()["image"] == eigene["image"]
    # 16 Bit je Bildpunkt werden umgerechnet, nicht abgeschnitten (Mittelgrau bliebe sonst weiß)
    grau = admin.put(pfad, files={"file": ("a.png", png_grau16(0x8000))}).json()
    palette = admin.get(grau["image"]).content.partition(b"PLTE")[2][:3]
    assert palette == b"\x80\x80\x80"
    # Bild mit übergroßen Zusatzangaben: übersetzte Meldung statt der internen von Pillow
    text = b"Comment\0\0" + zlib.compress(b"x" * 3_000_000)
    zusatz = struct.pack("!L", len(text)) + b"zTXt" + text + struct.pack("!L", zlib.crc32(b"zTXt" + text))
    antwort = admin.put(pfad, files={"file": ("a.png", png()[:33] + zusatz + png()[33:])})
    assert antwort.status_code == 422 and "lesbares Bild" in antwort.json()["detail"]
    # JPEG mit unsinnig vielen Durchgängen: abgelehnt, bevor sie Rechenzeit kosten
    assert admin.put(pfad, files={"file": ("a.jpg", b"\xff\xd8" + b"\xff\xda\0\x02" * 101)}).status_code == 422
    assert admin.delete(pfad).json()["image"] == ""
    assert admin.get(f"/api/object-types/{eigene['key']}/image").status_code == 404


def test_objektart_im_plan(admin, art, test_room):
    eigene = art(furniture=True)
    lose = art()
    pfad = f"{ARTEN}/{eigene['key']}"
    assert mit_objekt(admin, test_room, objekt("custom:000000000000")).status_code == 422
    assert mit_objekt(admin, test_room, objekt("custom:<b>")).status_code == 422
    # Einrichtung darf Tische nicht überlappen, anderes schon
    ueber_tisch = mit_objekt(admin, test_room, objekt(eigene["key"], x=110, y=110))
    assert ueber_tisch.status_code == 422 and eigene["name"] in ueber_tisch.json()["detail"]
    assert mit_objekt(admin, test_room, objekt(lose["key"], x=110, y=110)).ok
    assert mit_objekt(admin, test_room, objekt(eigene["key"])).ok
    antwort = admin.delete(pfad)
    assert antwort.status_code == 409 and test_room["name"] in antwort.json()["detail"]
    assert mit_objekt(admin, test_room).ok
    # auch ein Entwurf hält die Art fest
    voll = admin.get(f"/api/admin/rooms/{test_room['id']}").json()
    entwurf = {**voll["layout"], "elements": voll["layout"]["elements"] + [objekt(eigene["key"])]}
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/draft",
                     json={"layout": entwurf, "desks": voll["desks"], "room_params": {}}).ok
    assert admin.delete(pfad).status_code == 409
    assert admin.delete(f"/api/admin/rooms/{test_room['id']}/draft").ok
    assert admin.delete(pfad).ok


def test_objektart_wandert_mit_dem_export(admin, art, test_room):
    eigene = art(w=77)
    pfad = f"{ARTEN}/{eigene['key']}"
    assert admin.put(f"{pfad}/image", files={"file": ("a.png", png())}).ok
    assert mit_objekt(admin, test_room, objekt(eigene["key"])).ok
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == test_room["room_number"]]
    export["object_types"] = [o for o in export["object_types"] if o["key"] == eigene["key"]]
    assert len(export["object_types"]) == 1

    def importiere(daten):
        return admin.post("/api/admin/import", files={"file": ("e.json", json.dumps(daten))})
    # vorhandene Art bleibt, wie sie ist; Abweichungen werden gemeldet
    export["object_types"][0]["w"] = 78
    antwort = importiere(export).json()
    assert antwort["stats"]["object_types_created"] == 0 and any(eigene["name"] in w for w in antwort["warnings"])
    # gelöschte Art entsteht mit Bild neu
    assert mit_objekt(admin, test_room).ok and admin.delete(pfad).ok
    assert importiere({**export, "object_types": []}).status_code == 422
    for bild in ("%%%", base64.b64encode(b"kein Bild").decode()):
        kaputt = {**export, "object_types": [{**export["object_types"][0], "image": bild}]}
        assert importiere(kaputt).status_code == 422
    doppelt = {**export, "object_types": export["object_types"] * 2}
    assert importiere(doppelt).status_code == 422
    antwort = importiere(export)
    assert antwort.ok and antwort.json()["stats"]["object_types_created"] == 1
    neu = next(o for o in admin.get("/api/object-types").json() if o["key"] == eigene["key"])
    assert neu["w"] == 78 and admin.get(neu["image"]).ok
    # derselbe Stand noch einmal: nichts zu melden; anderes Bild: Hinweis
    assert not any(eigene["name"] in w for w in importiere(export).json()["warnings"])
    anderes = {**export, "object_types": [{**export["object_types"][0], "image": base64.b64encode(png(31, 17)).decode()}]}
    assert any(eigene["name"] in w for w in importiere(anderes).json()["warnings"])
    # gleicher Name, andere Kennung: beide bleiben, die neue erhält einen Zähler
    text = json.dumps(export).replace(eigene["key"], "custom:0123456789ab")
    antwort = importiere(json.loads(text)).json()
    try:
        assert antwort["stats"]["object_types_created"] == 1 and any("(2)" in w for w in antwort["warnings"])
        namen = {o["key"]: o["name"] for o in admin.get("/api/object-types").json()}
        assert namen["custom:0123456789ab"] == f"{eigene['name']} (2)" and namen[eigene["key"]] == eigene["name"]
    finally:
        assert mit_objekt(admin, test_room).ok
        assert admin.delete(f"{ARTEN}/custom:0123456789ab").ok


def test_loeschen_und_verwenden_gleichzeitig(admin, art, test_room):
    """Entweder gewinnt das Löschen (Plan abgelehnt) oder der Plan (Löschen abgelehnt), nie beide."""
    for _ in range(4):
        eigene = art()
        ergebnis = parallel(lambda key=eigene["key"]: mit_objekt(admin, test_room, objekt(key)),
                            lambda key=eigene["key"]: admin.delete(f"{ARTEN}/{key}"))
        assert sorted(r.status_code for r in ergebnis) in ([200, 409], [200, 422])
        assert mit_objekt(admin, test_room).ok


def test_neue_piktogramme_im_plan(admin, test_room):
    arten = ("fire_alarm", "assembly_point", "reception", "phone_booth", "ev_charging", "wc_all")
    assert mit_objekt(admin, test_room, *[objekt(a, i) for i, a in enumerate(arten)]).ok
    einstellungen = admin.get("/api/admin/settings").json()
    assert all(a in einstellungen["editor.object_sizes"] and a in einstellungen["editor.object_hover"] for a in arten)


# --- Befunde der Audits ------------------------------------------------------------

def test_gleichnamige_standorte_im_export(admin, suffix):
    orte = [admin.post("/api/admin/locations", json={"name": f"Zwilling {suffix}", "address": a}).json()["id"] for a in ("Nord", "Süd")]
    bereiche = []
    try:
        for nr, ort in enumerate(orte):
            stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "EG"}).json()["id"]
            bereiche.append(admin.post("/api/admin/rooms", json={
                "name": f"Z{nr}", "room_number": f"ZW{nr}-{suffix}", "floor_id": stock}).json())
        export = admin.get("/api/admin/export").json()
        export["rooms"] = [r for r in export["rooms"] if r["room_number"].endswith(suffix)]
        assert admin.post("/api/admin/import", files={"file": ("e.json", json.dumps(export))}).ok
        danach = {r["room_number"]: r["floor_id"] for r in admin.get("/api/admin/rooms").json()}
        assert [danach[b["room_number"]] for b in bereiche] == [b["floor_id"] for b in bereiche]
    finally:
        for bereich in bereiche:
            admin.delete(f"/api/admin/rooms/{bereich['id']}")
        for ort in orte:
            admin.delete(f"/api/admin/locations/{ort}")


def test_rollen_einzeln_aendern(admin, normal_user, suffix):
    rollen = [admin.post("/api/admin/roles", json={"name": f"R{i} {suffix}", "permissions": []}).json()["id"] for i in range(2)]
    pfad = f"/api/admin/users/{normal_user['user']['id']}"
    vorher = {r["id"] for r in normal_user["user"]["roles"]}

    def stand():
        return {r["id"] for u in admin.get("/api/admin/users").json() if u["id"] == normal_user["user"]["id"] for r in u["roles"]}
    try:
        assert all(r.ok for r in parallel(*[lambda i=i: admin.put(pfad, json={"add_role_ids": [i]}) for i in rollen]))
        assert stand() == vorher | set(rollen)
        assert admin.put(pfad, json={"remove_role_ids": [rollen[0]]}).ok
        assert stand() == vorher | {rollen[1]}
    finally:
        for rolle in rollen:
            admin.delete(f"/api/admin/roles/{rolle}")


def test_benutzersuche_ohne_adresse(admin, normal_user):
    treffer = admin.get("/api/users/search", params={"q": normal_user["user"]["username"]}).json()
    assert treffer and "email" not in treffer[0]


def test_viele_gleichzeitige_anfragen(normal_user):
    """Mehr Anfragen als Datenbankverbindungen: warten statt scheitern."""
    def frage():
        client = Client()
        client.session.cookies.update(normal_user["client"].session.cookies.get_dict())
        return client.get("/api/me", timeout=60)
    assert {r.status_code for r in parallel(*[frage] * 130)} == {200}


def test_stimme_fuer_fehlenden_wunsch(normal_user):
    assert normal_user["client"].delete("/api/features/999999999/vote").status_code == 404

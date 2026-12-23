"""Mehrsprachigkeit: Sprachdateien vollständig, Sprachwahl und englische Meldungen."""
import json
import re
import subprocess
import sys

import requests

from conftest import BASE, REPO_ROOT, Client

EN = {"Accept-Language": "en-US,en;q=0.9,de;q=0.5"}


def sprache(client=None, **kwargs):
    return (client.session if client else requests).get(f"{BASE}/auth/language", timeout=10, **kwargs).json()["language"]


def test_sprachdateien_vollstaendig():
    lauf = subprocess.run([sys.executable, str(REPO_ROOT / "tests/i18n_check.py")], capture_output=True, text=True)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr


def test_sprache_nach_browser():
    assert sprache() == "de"
    assert sprache(headers=EN) == "en"
    assert sprache(headers={"Accept-Language": "de-AT,en;q=0.8"}) == "de"
    assert sprache(headers={"Accept-Language": "fr-FR,fr;q=0.9"}) == "fr"
    assert sprache(headers={"Accept-Language": "es-MX"}) == "es"
    assert sprache(headers={"Accept-Language": "it-IT,it;q=0.9"}) == "it"
    assert sprache(headers={"Accept-Language": "pt-BR,pt;q=0.9"}) == "pt"
    assert sprache(headers={"Accept-Language": "nl-NL,nl;q=0.9"}) == "en"


def meldung(**kwargs):
    antwort = requests.get(f"{BASE}/api/me", timeout=10, **kwargs)
    assert antwort.status_code == 401
    return antwort.json()["detail"]


def test_englische_meldungen():
    deutsch, englisch = meldung(), meldung(headers=EN)
    assert deutsch != englisch
    # Das Cookie geht vor; unbekannte Werte darin zählen nicht
    for cookie, erwartet in (("de", deutsch), ("en", englisch), ("xx", englisch)):
        assert meldung(headers=EN, cookies={"sdb_lang": cookie}) == erwartet, cookie
    # Prüffehler der Eingabefelder
    texte = [requests.post(f"{BASE}/auth/login", json={}, timeout=10, headers=h) for h in ({}, EN)]
    assert [x.status_code for x in texte] == [422, 422] and texte[0].json() != texte[1].json()


def test_eigene_sprache(admin):
    client = admin
    assert client.get("/api/me").json()["user"]["language"] == ""
    assert client.put("/api/me/language", json={"language": "xx"}).status_code == 422
    try:
        assert client.put("/api/me/language", json={"language": "en"}).status_code == 200
        assert client.session.cookies.get("sdb_lang") == "en"
        assert client.get("/api/me").json()["user"]["language"] == "en"
        namen = {h["name"] for h in client.get("/api/holidays?start=2026-12-25&end=2026-12-26").json()}
        assert namen == {"Christmas Day", "Second Day of Christmas"}
        # gilt auch in einem fremden, deutschen Browser
        client.session.cookies.set("sdb_lang", None)
        assert sprache(client, headers={"Accept-Language": "de"}) == "en"
    finally:
        client.put("/api/me/language", json={"language": ""})
        client.session.cookies.set("sdb_lang", None)


def test_voreinstellung(admin):
    assert admin.put("/api/admin/settings", json={"app.language": "nl"}).status_code == 422
    try:
        assert admin.put("/api/admin/settings", json={"app.language": "en"}).status_code == 200
        assert sprache(headers={"Accept-Language": "de"}) == "en"
    finally:
        assert admin.put("/api/admin/settings", json={"app.language": "auto"}).status_code == 200
    assert Client().get("/auth/language").json()["language"] == "de"


def test_abmelden_vergisst_sprache(admin):
    client = Client()
    client.session.cookies.set("sdb_lang", "en")
    antwort = client.post("/auth/logout")
    assert any(c.startswith("sdb_lang=") and "Max-Age=0" in c
               for c in antwort.raw.headers.getlist("set-cookie")), antwort.headers


def test_sso_seite_in_voreinstellung(admin):
    """Direkt geöffnet, ohne Sprach-Cookie: die Voreinstellung zählt, nicht der Browser."""
    try:
        assert admin.put("/api/admin/settings", json={"app.language": "de"}).ok
        assert '<html lang="de">' in requests.get(f"{BASE}/auth/sso", headers=EN, timeout=10).text
    finally:
        assert admin.put("/api/admin/settings", json={"app.language": "auto"}).ok


def test_raumimport_nach_sprachwechsel(admin, test_room):
    """Ein fehlender Standort- oder Stockwerksname nutzt die vorhandenen deutschen Vorgaben."""
    def orte():
        return [(o["name"], [f["name"] for f in o["floors"]]) for o in admin.get("/api/admin/locations").json()]

    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == test_room["room_number"]]
    export["rooms"][0] |= {"location": "", "floor": "Stockwerk"}
    vorher = orte()
    try:
        assert admin.put("/api/admin/settings", json={"app.language": "en"}).ok
        antwort = admin.post("/api/admin/import", files={"file": ("raeume.json", json.dumps(export))})
        assert antwort.ok, antwort.text
        assert orte() == vorher
    finally:
        assert admin.put("/api/admin/settings", json={"app.language": "auto"}).ok


ENGLISCH = {"BENUTZERHANDBUCH": "USER_GUIDE", "ADMINHANDBUCH": "ADMIN_GUIDE", "BETRIEB": "OPERATIONS",
            "FEATUREUEBERSICHT": "FEATURES", "ANFORDERUNGEN": "REQUIREMENTS", "USER_STORIES": "USER_STORIES",
            "LIZENZEN": "LICENCES", "QUELLCODE_REFERENZ": "SOURCE_REFERENCE"}
HANDBUECHER = {"BENUTZERHANDBUCH": ("fr/GUIDE_UTILISATEUR", "es/GUIA_USUARIO", "it/GUIDA_UTENTE", "pt/GUIA_DO_USUARIO"),
               "ADMINHANDBUCH": ("fr/GUIDE_ADMINISTRATEUR", "es/GUIA_ADMINISTRADOR", "it/GUIDA_AMMINISTRATORE",
                                  "pt/GUIA_DO_ADMINISTRADOR")}


def test_dokumente_in_allen_sprachen():
    """Alle Fassungen sind gleich gegliedert und enthalten dieselben Kennungen (KA-01, US-101 …)."""
    def aufbau(datei):
        text = re.sub(r"```.*?```", "", datei.read_text("utf-8"), flags=re.S)
        return ([len(m) for m in re.findall(r"^(#+) ", text, re.M)],
                sorted(set(re.findall(r"\b[A-Z]{1,3}-\d{2,4}\b", text))), len(re.findall(r"^\|", text, re.M)))

    docs = REPO_ROOT / "docs"
    for deutsch, englisch in ENGLISCH.items():
        assert aufbau(docs / f"{deutsch}.md") == aufbau(docs / f"en/{englisch}.md"), englisch
    for deutsch, fassungen in HANDBUECHER.items():
        for fassung in fassungen:
            assert aufbau(docs / f"{deutsch}.md") == aufbau(docs / f"{fassung}.md"), fassung
    version = re.search(r"^## Version (\S+)", (docs / "CHANGELOG.md").read_text("utf-8"), re.M)[1]
    assert f"## Version {version} (" in (docs / "en/CHANGELOG.md").read_text("utf-8")


def test_verweise_der_dokumente():
    """Relative Verweise zeigen auf vorhandene Dateien und Überschriften."""
    def anker(datei):
        titel = re.findall(r"^#+ (.+)$", datei.read_text("utf-8"), re.M)
        return {re.sub(r"[^\w\- ]", "", x.lower()).strip().replace(" ", "-") for x in titel}

    dateien = [*REPO_ROOT.glob("README*.md"), *(REPO_ROOT / "docs").rglob("*.md"), *(REPO_ROOT / "tests").rglob("*.md")]
    kaputt = []
    for datei in dateien:
        for ziel in re.findall(r"\]\((?!https?:|mailto:)([^)\s]+)\)", datei.read_text("utf-8")):
            pfad, _, stelle = ziel.partition("#")
            andere = (datei.parent / pfad) if pfad else datei
            if not andere.exists() or (stelle and stelle not in anker(andere)):
                kaputt.append(f"{datei.name}: {ziel}")
    assert kaputt == []


def test_dokumente_nennen_die_aktuelle_version():
    """Dokumente mit Versionsstand im Kopf veralten sonst unbemerkt."""
    version = re.search(r'APP_VERSION = "([\d.]+)"', (REPO_ROOT / "backend/app/config.py").read_text("utf-8")).group(1)
    for name in ("ANFORDERUNGEN", "USER_STORIES", "FEATUREUEBERSICHT", "LIZENZEN",
                 "en/REQUIREMENTS", "en/USER_STORIES", "en/FEATURES", "en/LICENCES"):
        kopf = "\n".join((REPO_ROOT / f"docs/{name}.md").read_text("utf-8").splitlines()[:6])
        assert re.search(rf"[Vv]ersion {re.escape(version)}\b", kopf), name


def test_hilfe_in_allen_sprachen(admin):
    schluessel = [d["key"] for d in admin.get("/api/help/docs").json()]
    assert len(schluessel) == 7
    for key in schluessel:
        html = {sp: admin.get(f"/api/help/docs/{key}", headers={"Accept-Language": sp}).json()["html"]
                for sp in ("de", "en", "fr", "es", "it", "pt")}
        assert html["en"] != html["de"], key
        # Handbücher in jeder Sprache, die übrigen Dokumente englisch mit Hinweis
        for sp in ("fr", "es", "it", "pt"):
            texte = json.loads((REPO_ROOT / f"backend/app/lang/{sp}.json").read_text("utf-8"))
            hinweis = texte["Dieses Dokument gibt es nur auf Deutsch und Englisch."]
            eigen = key in ("benutzerhandbuch", "adminhandbuch")
            assert (hinweis in html[sp], html["en"] in html[sp]) == (not eigen, not eigen), (key, sp)


def test_status_ist_passend_gebeugt():
    """"aktiv" gilt für Benutzer (männlich), Bereiche und Buchungen (weiblich) – je Bezug ein eigener Schlüssel."""
    formen = {"fr": ("actif", "active"), "es": ("activo", "activa"), "it": ("attivo", "attiva"),
              "pt": ("ativo", "ativa")}
    for sprache, (maennlich, weiblich) in formen.items():
        texte = json.loads((REPO_ROOT / f"frontend/public/lang/{sprache}.json").read_text(encoding="utf-8"))
        assert texte["aktiv"] == maennlich
        assert texte["Bereich::aktiv"] == texte["Buchung::aktiv"] == weiblich


def test_hilfe_zeigt_listen_als_listen(admin):
    """Kein Aufzählungszeichen bleibt als Text stehen – weder bei Unterlisten noch direkt nach einem Absatz."""
    for dokument in admin.get("/api/help/docs").json():
        for sp in ("de", "en", "fr", "es", "it", "pt"):
            html = admin.get(f"/api/help/docs/{dokument['key']}", headers={"Accept-Language": sp}).json()["html"]
            html = re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)
            assert re.findall(r"\n\s*(?:[-*]|\d+\.) \S.{0,40}", html) == [], (dokument["key"], sp)
        if dokument["key"] == "benutzerhandbuch":
            assert re.search(r"<li>(?:(?!</li>).)*<ul>", html, re.S)

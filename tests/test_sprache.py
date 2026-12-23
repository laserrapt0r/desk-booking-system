"""Mehrsprachigkeit: Sprachdateien vollständig, Sprachwahl und englische Meldungen."""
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
    assert sprache(headers={"Accept-Language": "fr-FR,fr;q=0.9"}) == "en"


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
    assert admin.put("/api/admin/settings", json={"app.language": "fr"}).status_code == 422
    try:
        assert admin.put("/api/admin/settings", json={"app.language": "en"}).status_code == 200
        assert sprache(headers={"Accept-Language": "de"}) == "en"
    finally:
        assert admin.put("/api/admin/settings", json={"app.language": "auto"}).status_code == 200
    assert Client().get("/auth/language").json()["language"] == "de"

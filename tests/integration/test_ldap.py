"""LDAP gegen echtes OpenLDAP: Verschlüsselung, Eingaben, Konten, Rollen."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import (ADMIN, BASIS, GRUPPEN, OPENLDAP, PW, Client, anmelden, in_tagen, person)

LDAPS, TLS = {"ldap.use_ssl": True}, {"ldap.use_starttls": True}
FALSCH = {"ldap.host": "falsch.firma.test"}


@pytest.mark.parametrize("extra, mit_pruefung, ohne_pruefung", [
    ({}, 200, 200),
    ({**LDAPS, "ldap.port": 636}, 200, 200),
    ({**LDAPS, "ldap.port": 1636}, 503, 200),
    ({**LDAPS, "ldap.port": 2636}, 503, 200),
    ({**LDAPS, "ldap.port": 636, **FALSCH}, 503, 200),
    ({**TLS, "ldap.port": 389}, 200, 200),
    ({**TLS, "ldap.port": 1389}, 503, 200),
    ({**TLS, "ldap.port": 2389}, 503, 200),
    ({**TLS, "ldap.port": 389, **FALSCH}, 503, 200),
    # Server ohne TLS (oder Angreifer, der StartTLS herausfiltert): nie im Klartext weiter
    ({**TLS, "ldap.port": 3389}, 503, 503),
], ids=["klartext", "ldaps-gueltig", "ldaps-selbstsigniert", "ldaps-abgelaufen", "ldaps-falscher-host",
        "starttls-gueltig", "starttls-selbstsigniert", "starttls-abgelaufen", "starttls-falscher-host",
        "starttls-nicht-unterstuetzt"])
@pytest.mark.parametrize("pruefen", [True, False], ids=["verify", "noverify"])
def test_verschluesselung(einstellen, admin, extra, mit_pruefung, ohne_pruefung, pruefen):
    einstellen(OPENLDAP, {**extra, "ldap.verify_cert": pruefen})
    erwartet = mit_pruefung if pruefen else ohne_pruefung
    assert anmelden("mmuster").status_code == erwartet
    r = admin.post("/api/admin/ldap/test", json={}).json()
    assert r["ok"] is (erwartet == 200)
    if pruefen and extra.get("ldap.port") != 3389 and not r["ok"]:
        assert "Serverzertifikat" in r["message"]


@pytest.mark.parametrize("name, passwort, status", [
    ("mmuster", PW, 200), ("MMuster@FIRMA.test", PW, 200),
    ("mmuster", "falsch", 401), ("mmuster", "", 422), ("mmuster", " ", 401), ("mmuster", "\0", 422), ("mmuster", "\a", 401),
    ("gibtsnicht", PW, 401), ("*", PW, 401), ("mm*", PW, 401), ("mmuster)(cn=*", PW, 401),
    ("\\2a", PW, 401), ("mmuster\0", PW, 422),
    ("jmüller", PW, 200), ("jörg.müller@firma.test", PW, 200), ("JMÜLLER", PW, 200),
    ("o(klammer)*x\\y", PW, 200), ("o(klammer)*x\\y@firma.test", PW, 200),
    ("x" * 200, PW, 401), ("ü" * 200, PW, 401), ("x" * 201, PW, 422), ("mmuster", "p" * 1024, 401),
    ("langname", PW, 200), ("ohneupn", PW, 200), ("ohneguid", PW, 200), ("ohnename", PW, 200),
    ("langupn", PW, 401),  # UPN über 255 Zeichen: abgelehnt, nie gekürzt
    ("a\ud800", PW, 422), ("mmuster", "a\ud800", 422),
])
def test_eingaben(einstellen, name, passwort, status):
    r = anmelden(name, passwort)
    assert r.status_code == status, r.text


def test_mehrere_treffer_werden_abgelehnt(einstellen):
    """Zwei Konten mit gleichem sAMAccountName: nicht einfach den ersten nehmen."""
    r = anmelden("doppelt")
    assert r.status_code == 401, r.json()["user"]["username"]


def test_deaktiviertes_konto(einstellen):
    """userAccountControl 514: Ein AD lehnt den Bind ab, OpenLDAP nicht."""
    assert anmelden("deaktiviert").status_code == 401


def test_deaktiviertes_konto_nicht_buchbar(einstellen, admin, tisch):
    assert admin.get("/api/users/search?q=deaktiviert").json() == []
    r = admin.post("/api/bookings", json={"desk_id": tisch[0], "date": in_tagen(3), "for_username": "deaktiviert"})
    assert r.status_code == 404, r.text


def test_gruppen_und_entzug(einstellen, verzeichnis, rolle, zuordnen, konto, neuer_name):
    r1, r2, r3 = rolle(), rolle(), rolle()
    zuordnen(f"cn=g1-{neuer_name},{GRUPPEN}", r1)   # per DN
    zuordnen(f"G2-{neuer_name}", r2)                # nur Name
    g1, g2 = f"CN=G1-{neuer_name},{GRUPPEN}", f"CN=g2-{neuer_name},{GRUPPEN}"
    dn = person(verzeichnis, neuer_name, memberOf=[g1, g2])

    def rollen():
        assert anmelden(neuer_name).status_code == 200
        return {r["name"] for r in konto(f"{neuer_name}@firma.test")["roles"]}
    assert rollen() == {r1["name"], r2["name"]}
    verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", [g2])]})
    assert rollen() == {r2["name"]}
    verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", [])]})
    assert rollen() == {"Benutzer"}


def test_manuelle_und_gruppenrolle(einstellen, admin, verzeichnis, rolle, zuordnen, konto, neuer_name):
    """Dieselbe Rolle erst manuell, dann zusätzlich per Gruppe: Der Entzug der Gruppe
    nimmt die manuelle Zuweisung nicht mit."""
    r1 = rolle()
    zuordnen(f"g-{neuer_name}", r1)
    dn = person(verzeichnis, neuer_name)
    assert anmelden(neuer_name).ok
    uid = konto(f"{neuer_name}@firma.test")["id"]
    assert admin.put(f"/api/admin/users/{uid}", json={"role_ids": [r1["id"]]}).ok
    for gruppen in ([f"CN=g-{neuer_name},{GRUPPEN}"], []):
        verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", gruppen)]})
        for _ in range(2):
            assert anmelden(neuer_name).ok
            assert {r["name"] for r in konto(f"{neuer_name}@firma.test")["roles"]} == {r1["name"]}


def test_entzug_nach_umbenannter_rolle(einstellen, admin, verzeichnis, rolle, zuordnen, konto, neuer_name):
    """Wird eine aus dem AD vergebene Rolle umbenannt, muss der Entzug weiter greifen."""
    r1 = rolle()
    zuordnen(f"g-{neuer_name}", r1)
    dn = person(verzeichnis, neuer_name, memberOf=[f"CN=g-{neuer_name},{GRUPPEN}"])
    assert anmelden(neuer_name).ok
    assert admin.put(f"/api/admin/roles/{r1['id']}", json={
        "name": r1["name"] + "-neu", "permissions": r1["permissions"]}).ok
    verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", [])]})
    assert anmelden(neuer_name).ok
    assert {r["name"] for r in konto(f"{neuer_name}@firma.test")["roles"]} == {"Benutzer"}


def test_gruppenname_mit_komma(einstellen, rolle, zuordnen, konto):
    r1 = rolle()
    zuordnen("Nord, Verwaltung", r1)
    assert anmelden("komma").ok
    assert r1["name"] in {r["name"] for r in konto("komma@firma.test")["roles"]}


def test_manuelle_rolle_bleibt(einstellen, admin, rolle, konto):
    r1 = rolle()
    assert anmelden("gruppen").ok
    u = konto("gruppen@firma.test")
    admin.put(f"/api/admin/users/{u['id']}", json={"role_ids": [r1["id"]]})
    assert anmelden("gruppen").ok
    assert {r["name"] for r in konto("gruppen@firma.test")["roles"]} == {r1["name"]}


def test_standardrolle_neben_manueller_rolle(einstellen, admin, verzeichnis, rolle, zuordnen, konto, neuer_name):
    """Die Standardrolle bleibt neben einer von Hand vergebenen Rolle bestehen, weicht
    nur einer Gruppenrolle und kommt nach einem Entzug von Hand nicht zurück."""
    manuell, gruppe = rolle(), rolle()
    zuordnen(f"g-{neuer_name}", gruppe)
    dn = person(verzeichnis, neuer_name)

    def rollen():
        for _ in range(2):  # auch die zweite Anmeldung ändert nichts mehr
            assert anmelden(neuer_name).ok
            namen = {r["name"] for r in konto(f"{neuer_name}@firma.test")["roles"]}
        return namen
    assert rollen() == {"Benutzer"}
    u = konto(f"{neuer_name}@firma.test")
    url, standard = f"/api/admin/users/{u['id']}", u["roles"][0]["id"]
    assert admin.put(url, json={"role_ids": [standard, manuell["id"]]}).ok
    assert rollen() == {"Benutzer", manuell["name"]}
    verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", [f"CN=g-{neuer_name},{GRUPPEN}"])]})
    assert rollen() == {gruppe["name"], manuell["name"]}
    verzeichnis.modify(dn, {"memberOf": [("MODIFY_REPLACE", [])]})
    assert rollen() == {"Benutzer", manuell["name"]}
    assert admin.put(url, json={"role_ids": [manuell["id"]]}).ok
    assert rollen() == {manuell["name"]}


def test_ldap_nicht_ohne_lokalen_admin_abschalten(einstellen, admin, konto):
    """Hängen alle Volladministratoren am AD, sperrte das Abschalten jeden aus."""
    assert anmelden("jmüller").ok
    rollen = admin.get("/api/admin/roles").json()["roles"]
    voll = next(r["id"] for r in rollen if r["name"] == "Administrator")
    ad_id, lokal_id = konto("jörg.müller@firma.test")["id"], konto("admin")["id"]
    assert admin.put(f"/api/admin/users/{ad_id}", json={"role_ids": [voll]}).ok
    ad_admin = Client()
    assert ad_admin.anmelden("jmüller", PW).ok
    assert ad_admin.put(f"/api/admin/users/{lokal_id}", json={"is_active": False}).ok
    try:
        export = ad_admin.get("/api/admin/settings/export").json()
        export["settings"]["ldap.enabled"] = False
        for r in (ad_admin.put("/api/admin/settings", json={"ldap.enabled": False}),
                  ad_admin.put("/api/admin/settings", json={"ldap.host": ""}),
                  ad_admin.post("/api/admin/settings/import",
                                files={"file": ("e.json", json.dumps(export).encode())})):
            assert r.status_code == 409 and "lokalem Konto" in r.json()["detail"], r.text
        assert ad_admin.get("/api/admin/settings").json()["ldap.enabled"] is True
    finally:
        assert ad_admin.put(f"/api/admin/users/{lokal_id}", json={"is_active": True}).ok
        assert admin.anmelden(*ADMIN).ok
    assert admin.put(f"/api/admin/users/{ad_id}", json={"role_ids": []}).ok
    assert admin.put("/api/admin/settings", json={"ldap.enabled": False}).ok


def test_umbenennung_behaelt_konto(einstellen, verzeichnis, konto, neuer_name):
    dn = person(verzeichnis, neuer_name, mail="alt@firma.test")
    assert anmelden(neuer_name).ok
    alt = konto(f"{neuer_name}@firma.test")
    verzeichnis.modify(dn, {"userPrincipalName": [("MODIFY_REPLACE", [f"neu-{neuer_name}@firma.test"])],
                            "displayName": [("MODIFY_REPLACE", ["Neuer Name"])],
                            "mail": [("MODIFY_REPLACE", [])]})
    assert anmelden(neuer_name).ok
    neu = konto(f"neu-{neuer_name}@firma.test")
    assert neu["id"] == alt["id"] and neu["display_name"] == "Neuer Name"
    assert konto(f"{neuer_name}@firma.test") is None
    assert neu["email"] == "", "im AD gelöschte Adresse bleibt stehen"


def test_neuanlage_mit_anderer_uuid(einstellen, verzeichnis, konto, neuer_name):
    dn = person(verzeichnis, neuer_name)
    assert anmelden(neuer_name).ok
    alt = konto(f"{neuer_name}@firma.test")
    verzeichnis.delete(dn)
    person(verzeichnis, neuer_name, passwort="Anderes!1")
    assert anmelden(neuer_name, "Anderes!1").status_code == 401
    assert konto(f"{neuer_name}@firma.test")["id"] == alt["id"]


def test_namenstausch(einstellen, verzeichnis, konto, neuer_name):
    """A gibt seinen UPN ab, B übernimmt ihn, bevor A sich wieder anmeldet."""
    a, b = f"a{neuer_name}", f"b{neuer_name}"
    dna, dnb = person(verzeichnis, a), person(verzeichnis, b)
    assert anmelden(a).ok and anmelden(b).ok
    verzeichnis.modify(dna, {"userPrincipalName": [("MODIFY_REPLACE", [f"c{neuer_name}@firma.test"])]})
    verzeichnis.modify(dnb, {"userPrincipalName": [("MODIFY_REPLACE", [f"{a}@firma.test"])]})
    assert anmelden(b).status_code == 401  # erst wenn A sich gemeldet hat, ist der Name frei
    assert anmelden(a).ok
    assert anmelden(b).ok


def test_lokales_admin_konto_geschuetzt(einstellen, konto):
    """AD-Konto mit UPN "admin" darf das lokale Konto weder öffnen noch verändern."""
    vorher = konto("admin")
    assert anmelden("admin").status_code == 401
    assert konto("admin") == vorher
    assert anmelden(*ADMIN).ok


def test_verweis_wird_nicht_verfolgt(einstellen):
    """Suche unter einem Referral-Objekt: keine Folgeverbindung zum genannten Server."""
    import socket
    s = socket.create_server(("", 4389))
    s.settimeout(3)
    einstellen(OPENLDAP, {"ldap.base_dn": f"ou=Verweis,{BASIS}"})
    try:
        assert anmelden("mmuster").status_code == 503
        with pytest.raises(TimeoutError):
            s.accept()
    finally:
        s.close()


def test_suche(einstellen, admin):
    def suche(q):
        return admin.get("/api/users/search", params={"q": q})
    treffer = suche("nurbuchung").json()
    assert [t["username"] for t in treffer] == ["nurbuchung@firma.test"]
    assert suche("Lüdenscheidt").json()[0]["display_name"] == "Jörg Müller-Lüdenscheidt"
    assert len(suche("massen").json()) == 10
    for q in ("**", ")(cn=*", "(Klammer) *"):
        assert suche(q).status_code == 200
    assert suche("**").json() == []


def test_buchen_fuer_nie_angemeldete(einstellen, admin, konto, tisch):
    r = admin.post("/api/bookings", json={"desk_id": tisch[0], "date": in_tagen(3),
                                          "for_username": "nurbuchung@firma.test"})
    assert r.status_code == 201, r.text
    c = Client()
    assert c.anmelden("nurbuchung", PW).ok
    meine = c.get("/api/bookings/mine").json()["bookings"]
    assert [b["id"] for b in meine] == [r.json()["id"]]
    eigene = c.post("/api/bookings", json={"desk_id": tisch[1], "date": in_tagen(4)})
    assert eigene.status_code == 201, eigene.text
    # Nur in der Anwendung deaktiviert, im Verzeichnis noch aktiv: nicht mehr zur Auswahl anbieten
    kennung = next(u["id"] for u in admin.get("/api/admin/users").json() if u["username"] == "nurbuchung@firma.test")
    assert admin.put(f"/api/admin/users/{kennung}", json={"is_active": False}).ok
    try:
        assert admin.get("/api/users/search?q=nurbuchung").json() == []
    finally:
        assert admin.put(f"/api/admin/users/{kennung}", json={"is_active": True}).ok


def _import_mit(admin, tisch, name):
    """Export des Testbereichs mit fester Zuweisung an name wieder importieren."""
    daten = admin.get("/api/admin/export").json()
    bereich = next(r for r in daten["rooms"] if r["room_number"].startswith("I-"))
    bereich["desks"][0]["assigned_username"] = name
    daten["rooms"] = [bereich]
    return admin.post("/api/admin/import", files={"file": ("r.json", json.dumps(daten).encode())})


def test_import_feste_arbeitsplaetze(einstellen, admin, verzeichnis, konto, tisch, neuer_name):
    """Der Raum-Import schlägt Personen im Verzeichnis nach."""
    person(verzeichnis, neuer_name)
    r = _import_mit(admin, tisch, neuer_name)
    assert r.ok, r.text
    assert konto(f"{neuer_name}@firma.test")["auth_source"] == "ldap"
    for name in ("gibtsnicht", "deaktiviert", "doppelt"):
        r = _import_mit(admin, tisch, name)
        assert r.status_code == 422 and name in r.text, r.text
    einstellen(OPENLDAP, {"ldap.port": 9})
    r = _import_mit(admin, tisch, "nochunbekannt")
    assert r.status_code == 503 and "nicht erreichbar" in r.json()["detail"], r.text
    # Bereits bekannte Personen brauchen das Verzeichnis nicht
    assert _import_mit(admin, tisch, f"{neuer_name}@firma.test").ok


def test_buchen_ueberlanger_name(einstellen, admin, tisch):
    r = admin.post("/api/bookings", json={"desk_id": tisch[1], "date": in_tagen(5), "for_username": "langname"})
    assert r.status_code == 201, r.text


def test_buchen_doppelter_name(einstellen, admin, tisch):
    r = admin.post("/api/bookings", json={"desk_id": tisch[1], "date": in_tagen(6), "for_username": "doppelt"})
    assert r.status_code in (404, 409), r.text


def test_gleichzeitige_erstanmeldung(einstellen, verzeichnis, neuer_name):
    person(verzeichnis, neuer_name)
    start = threading.Barrier(6)

    def los(_):
        start.wait()
        return anmelden(neuer_name).status_code
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(los, range(6)))
    assert codes == [200] * 6


def test_namensvarianten_teilen_sperre(einstellen):
    """Schreibweisen desselben Kontos dürfen die Sperre je Name nicht vervielfachen."""
    c = Client()
    for _ in range(10):
        assert c.anmelden("jmüller", "falsch").status_code == 401
    assert c.anmelden("jmüller", "falsch").status_code == 429
    for variante in ("jörg.müller@firma.test", "ｊmüller"):
        assert c.anmelden(variante, "falsch").status_code == 429, variante
    # Nur diese Adresse ist gesperrt, nicht das Konto
    assert anmelden("jmüller").ok and anmelden("jörg.müller@firma.test").ok


# --- Server langsam / weg ------------------------------------------------------

@pytest.fixture()
def stummer_server():
    """Nimmt TCP-Verbindungen an und antwortet nie (hängender Domänencontroller)."""
    import socket
    s = socket.create_server(("", 4390), backlog=200)
    yield {"ldap.host": "kdc.firma.test", "ldap.port": 4390}
    s.close()


@pytest.mark.parametrize("extra", [{}, LDAPS, TLS], ids=["klartext", "ldaps", "starttls"])
def test_stummer_server_zeitgrenze(einstellen, stummer_server, extra):
    einstellen(OPENLDAP, {**stummer_server, **extra})
    t = time.time()
    status = anmelden("mmuster").status_code
    dauer = time.time() - t
    print(f"{dauer:.1f} s")
    assert status == 503 and dauer < 8


def test_troepfelnder_server(einstellen):
    """Ein Byte alle 2 s setzt die Antwortgrenze immer wieder zurück: Gesamtfrist greift."""
    import socket
    s = socket.create_server(("", 4391))

    def bedienen():
        c, _ = s.accept()
        try:
            c.recv(4096)
            c.sendall(b"\x30\x84\x00\x00\x10\x00")
            while True:
                time.sleep(2)
                c.sendall(b"\0")
        except OSError:
            pass
    threading.Thread(target=bedienen, daemon=True).start()
    einstellen(OPENLDAP, {"ldap.host": "kdc.firma.test", "ldap.port": 4391})
    t = time.time()
    assert anmelden("mmuster").status_code == 503
    print(f"{time.time() - t:.1f} s")
    assert time.time() - t < 14
    s.close()


def test_nicht_erreichbar(einstellen):
    einstellen(OPENLDAP, {"ldap.host": "192.0.2.1"})
    t = time.time()
    r = anmelden("mmuster")
    assert r.status_code == 503 and time.time() - t < 8
    assert anmelden(*ADMIN).ok


def test_ausfall_sperrt_niemanden(einstellen):
    """Ist das AD weg, darf ein richtiges Passwort nicht als Fehlversuch zählen."""
    c = Client()
    einstellen(OPENLDAP, {"ldap.port": 9})
    codes = [c.anmelden("mmuster", PW).status_code for _ in range(11)]
    einstellen(OPENLDAP)
    assert codes == [503] * 11
    assert c.anmelden("mmuster", PW).status_code == 200


def test_ausfall_schuetzt_lokale_konten(einstellen, admin):
    """Während eines AD-Ausfalls bleibt das Raten lokaler Passwörter begrenzt."""
    einstellen(OPENLDAP, {"ldap.port": 9})
    c = Client()
    assert [c.anmelden(ADMIN[0], "falsch").status_code for _ in range(11)] == [503] * 10 + [429]
    assert anmelden(*ADMIN).ok


def test_ausfall_beim_buchen(einstellen, admin, tisch):
    einstellen(OPENLDAP, {"ldap.port": 9})
    r = admin.post("/api/bookings", json={"desk_id": tisch[0], "date": in_tagen(3), "for_username": "unbekannt1"})
    assert r.status_code == 503, r.text
    assert admin.get("/api/users/search?q=admin").json()[0]["username"] == "admin"


def test_app_bleibt_bedienbar(einstellen, admin, stummer_server):
    """60 Anmeldungen ohne gültiges Konto gegen ein hängendes AD: andere arbeiten weiter.
    Verglichen wird mit derselben Welle ohne LDAP, denn schon das Passwort-Hashing
    lastet einen beschäftigten Rechner aus."""
    def welle(status):
        with ThreadPoolExecutor(60) as pool:
            laufend = [pool.submit(anmelden, f"n{i}", "x", timeout=58) for i in range(60)]
            time.sleep(1)
            t = time.time()
            assert admin.get("/api/me", timeout=58).ok
            dauer = time.time() - t
            assert {f.result().status_code for f in laufend} == {status}
        return dauer
    einstellen(OPENLDAP, {"ldap.enabled": False})
    ohne = welle(401)
    einstellen(OPENLDAP, stummer_server)
    mit = welle(503)
    print(f"/api/me: {ohne:.1f} s ohne LDAP, {mit:.1f} s mit hängendem AD")
    assert mit < ohne + 4

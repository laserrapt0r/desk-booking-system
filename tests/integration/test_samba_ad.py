"""Anmeldung gegen einen echten AD-Domänencontroller (Samba)."""
import time
from contextlib import contextmanager

import ldap3
import pytest
from conftest import PW, SAMBA, Client, anmelden, keytab_hochladen, spnego_token, sso, ticket

SPN = "HTTP/buchung.ad.test@AD.TEST"


def aendern(cn, **attrs):
    c = ldap3.Connection(ldap3.Server("dc1.ad.test", port=636, use_ssl=True),
                         "Administrator@ad.test", "Admin-Pass!123", auto_bind=True)
    assert c.modify(f"CN={cn},CN=Users,DC=ad,DC=test",
                    {k: [("MODIFY_REPLACE" if v else "MODIFY_DELETE", v)] for k, v in attrs.items()}), c.result
    c.unbind()


@contextmanager
def deaktiviert(cn):
    aendern(cn, userAccountControl=["514"])
    try:
        yield
    finally:
        aendern(cn, userAccountControl=["512"])


@pytest.fixture()
def ad(einstellen):
    einstellen(SAMBA)
    return lambda extra: einstellen(SAMBA, extra)


@pytest.fixture()
def ad_sso(ad, admin):
    ad({"kerberos.enabled": True, "kerberos.service_principal": SPN})
    assert keytab_hochladen(admin, "/zertifikate/ad.keytab").ok
    yield
    admin.delete("/api/admin/kerberos/keytab")


def test_sitzung_endet_nach_deaktivierung_nicht_sofort(ad):
    """Dokumentiert das Verhalten: neue Anmeldungen scheitern, offene Sitzungen laufen weiter."""
    c = Client()
    assert c.anmelden("massen13", PW).ok
    with deaktiviert("Massen Test13"):
        assert anmelden("massen13").status_code == 401
        assert c.get("/api/me").status_code == 200


@pytest.mark.parametrize("name, passwort, status", [
    ("mmuster", PW, 200), ("mmuster@ad.test", PW, 200), ("MMUSTER", PW, 200), ("umlautä", PW, 200),
    ("abteilung.leiterin", PW, 200), ("mmuster", "falsch", 401), ("gesperrt", PW, 401),
    ("abgelaufen", PW, 401), ("mustchange", PW, 401), ("PC01$", "Rechner-Pass!1", 401),
])
def test_anmeldung(ad, name, passwort, status):
    r = anmelden(name, passwort)
    assert r.status_code == status, r.text


def test_dauer(ad):
    """Je Anmeldung nicht das vollständige AD-Schema laden."""
    zeiten = []
    for _ in range(3):
        t = time.time()
        assert anmelden("mmuster").ok
        zeiten.append(round(time.time() - t, 2))
    print("Sekunden je Anmeldung:", zeiten)
    assert min(zeiten) < 1


def test_klartext_abgelehnt(ad, admin):
    """Ein AD verlangt Verschlüsselung; der Verbindungstest soll das benennen."""
    ad({"ldap.port": 389, "ldap.use_ssl": False})
    r = admin.post("/api/admin/ldap/test", json={}).json()
    print(r)
    assert r["ok"] is False and "schlüssel" in r["message"]


def test_starttls(ad):
    ad({"ldap.port": 389, "ldap.use_ssl": False, "ldap.use_starttls": True})
    assert anmelden("mmuster").ok


def test_gruppen(ad, rolle, zuordnen, konto):
    direkt, verschachtelt, komma, primaer = rolle(), rolle(), rolle(), rolle()
    zuordnen("Buchung-Innen", direkt)
    zuordnen("Buchung-Aussen", verschachtelt)
    zuordnen("CN=Nord\\, Verwaltung,CN=Users,DC=ad,DC=test", komma)
    zuordnen("Domain Users", primaer)
    assert anmelden("abteilung.leiterin").ok
    namen = {r["name"] for r in konto("abteilung.leiterin@ad.test")["roles"]}
    print("verschachtelt:", verschachtelt["name"] in namen, "primär:", primaer["name"] in namen)
    assert {direkt["name"], komma["name"]} <= namen


def test_suche(ad, admin):
    def suche(q):
        return [t["username"] for t in admin.get("/api/users/search", params={"q": q}).json()]
    assert suche("Größe") == ["abteilung.leiterin@ad.test"]
    # Samba beachtet das Größenlimit der Suche nicht; die API kappt bei 15
    assert 10 <= len(suche("Massen")) <= 15
    assert suche("gesperrt") == []


def test_sso(ad_sso):
    env = ticket("mmuster@AD.TEST")
    print("Token:", len(spnego_token(env, "HTTP@buchung.ad.test")), "Byte")
    assert sso(env, host="buchung.ad.test")[0] == 303


def test_sso_ohne_upn(ad_sso, konto):
    aendern("Otto Upnlos", userPrincipalName=["upnlos@ad.test"])  # auch bei Wiederholung löschbar
    aendern("Otto Upnlos", userPrincipalName=[])
    assert anmelden("upnlos").ok
    assert sso(ticket("upnlos@AD.TEST"), host="buchung.ad.test")[0] == 303
    assert konto("upnlos")["auth_source"] == "ldap"  # ohne UPN gilt der Eingabename


def test_sso_computerkonto(ad_sso, konto):
    """Computerkonten sind im AD ebenfalls objectClass=user."""
    antwort = sso(ticket("PC01$@AD.TEST", "Rechner-Pass!1"), host="buchung.ad.test")
    assert antwort[0] == 403, konto("pc01$")


def test_sso_nach_deaktivierung(ad_sso):
    """Ein vor der Deaktivierung ausgestelltes Ticket gilt im KDC noch Stunden weiter."""
    env = ticket("massen14@AD.TEST")
    assert sso(env, host="buchung.ad.test")[0] == 303
    with deaktiviert("Massen Test14"):
        assert sso(env, host="buchung.ad.test")[0] == 403


def test_kerberos_konto_bleibt_bei_ad_anbindung(ad_sso, ad, konto):
    """Vor der AD-Anbindung per Kerberos angelegt: dieselbe Person behält ihr Konto."""
    kerberos = {"kerberos.enabled": True, "kerberos.service_principal": SPN}
    ad({**kerberos, "ldap.enabled": False})
    assert sso(ticket("massen15@AD.TEST"), host="buchung.ad.test")[0] == 303
    vorher = konto("massen15")
    ad(kerberos)
    assert anmelden("massen15").ok
    assert konto("massen15") is None and konto("massen15@ad.test")["id"] == vorher["id"]

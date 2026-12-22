"""Kerberos-SSO mit echten Tickets eines MIT-KDC (Realms FIRMA.TEST und FREMD.TEST)."""
import base64
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import FRONTEND, OPENLDAP, SPN, Client, keytab_hochladen, spnego_token, sso, ticket

GUT, ANDERER = "/opt/keytabs/gut.keytab", "/opt/keytabs/anderer.keytab"
KRB = {"kerberos.enabled": True, "kerberos.service_principal": SPN}


@pytest.fixture()
def krb(admin, einstellen):
    einstellen(OPENLDAP, KRB)
    assert keytab_hochladen(admin, GUT).ok
    yield lambda extra=None: einstellen(OPENLDAP, {**KRB, **(extra or {})})
    admin.delete("/api/admin/kerberos/keytab")


def methoden():
    return Client(FRONTEND).get("/auth/methods").json()


def test_ohne_sso(admin, einstellen):
    """SSO aus bzw. ohne Keytab: kein Knopf auf der Anmeldeseite, klare Statuscodes."""
    admin.delete("/api/admin/kerberos/keytab")
    einstellen()
    assert methoden()["kerberos"] is False and sso()[0] == 404
    einstellen(OPENLDAP, KRB)
    assert methoden()["kerberos"] is False and sso()[0] == 503
    assert Client(FRONTEND).get("/login.html").status_code == 200


def test_gueltiges_ticket(krb, konto):
    assert methoden()["kerberos"] is True
    status, kopf, _ = sso(ticket("mmuster@FIRMA.TEST"))
    print(kopf)
    assert status == 303 and "sdb_session=" in kopf
    assert "www-authenticate: Negotiate " in kopf  # gegenseitige Authentisierung
    assert konto("mmuster@firma.test")["auth_source"] == "ldap"


def test_ohne_ticket(krb):
    status, kopf, inhalt = sso()
    assert status == 401 and "Negotiate" in kopf
    assert "login.html" in inhalt, f"Sackgasse, Seite zeigt nur: {inhalt!r}"


def test_kaputte_token(krb):
    for token in ("", "!!!", "AAAA", base64.b64encode(b"NTLMSSP\0" + bytes(40)).decode()):
        assert sso(kopf=f"Authorization: Negotiate {token}")[0] == 401, token


@pytest.mark.parametrize("principal, status", [
    ("mmuster@FREMD.TEST", 403),      # vertrauter fremder Realm, gleicher Name
    ("nichtimad@FIRMA.TEST", 403),
    ("admin@FIRMA.TEST", 403),        # lokales Konto
    ("jmüller@FIRMA.TEST", 303),
    ("deaktiviert@FIRMA.TEST", 403),
    ("doppelt@FIRMA.TEST", 403),
])
def test_principals(krb, principal, status):
    antwort = sso(ticket(principal))
    assert antwort[0] == status, antwort


def test_upn_eines_anderen(krb, konto):
    """Principal "chef": sAMAccountName der Chefin, zugleich UPN eines anderen Kontos."""
    antwort = sso(ticket("chef@FIRMA.TEST"))
    fremd = konto("chef")
    assert fremd is None, f"SSO landete bei {fremd['display_name']}"
    assert antwort[0] in (303, 403)


def test_falscher_spn(krb):
    assert sso(ticket("mmuster@FIRMA.TEST"), host="anderer.firma.test")[0] == 401


def test_keytab_eines_anderen_dienstes(krb, admin):
    assert "keinen Schlüssel" in keytab_hochladen(admin, ANDERER).json()["warning"]
    assert sso(ticket("mmuster@FIRMA.TEST"))[0] == 401
    assert keytab_hochladen(admin, GUT).json()["warning"] is None
    assert sso(ticket("mmuster@FIRMA.TEST"))[0] == 303


def test_wiedereinspielung(krb):
    token = base64.b64encode(spnego_token(ticket("mmuster@FIRMA.TEST"))).decode()
    kopf = f"Authorization: Negotiate {token}"
    assert sso(kopf=kopf)[0] == 303
    assert sso(kopf=kopf)[0] == 401


def test_kaputte_keytab(krb, admin):
    """Eine unbrauchbare Datei muss beim Hochladen auffallen, nicht erst beim Anmelden."""
    for daten in (b"das ist keine Keytab", b"\x05\x02"):  # Müll; gültig, aber ohne Schlüssel
        assert keytab_hochladen(admin, daten).status_code == 422
    assert sso(ticket("mmuster@FIRMA.TEST"))[0] == 303  # die bisherige gilt weiter


def test_keytab_grenzen(krb, admin):
    assert keytab_hochladen(admin, b"").status_code == 422
    assert keytab_hochladen(admin, b"x" * 1_000_001).status_code == 422


def test_geloeschte_keytab(krb, admin):
    env = ticket("mmuster@FIRMA.TEST")
    assert sso(env)[0] == 303
    assert admin.delete("/api/admin/kerberos/keytab").ok
    assert methoden()["kerberos"] is False and sso(env)[0] == 503


@pytest.mark.parametrize("extra, status", [
    ({"kerberos.service_principal": "HTTP/buchung.firma.test", "kerberos.realm": "FIRMA.TEST"}, 303),
    ({"kerberos.service_principal": "", "kerberos.realm": "FIRMA.TEST"}, 303),
    ({"kerberos.service_principal": SPN, "kerberos.realm": "ANDERS.TEST"}, 403),
    ({"kerberos.service_principal": "", "kerberos.realm": ""}, 403),
    ({"kerberos.service_principal": f" {SPN} "}, 303),
], ids=["spn-ohne-realm", "nur-realm", "falscher-realm", "nichts", "leerzeichen"])
def test_konfiguration(krb, extra, status):
    krb(extra)
    antwort = sso(ticket("mmuster@FIRMA.TEST"))
    assert antwort[0] == status, antwort


def test_nur_kerberos(krb, konto):
    """LDAP aus: unbekannte Kennungen bekommen die Standardrolle, lokale bleiben geschützt."""
    krb({"ldap.enabled": False})
    assert sso(ticket("nichtimad@FIRMA.TEST"))[0] == 303
    assert [r["name"] for r in konto("nichtimad")["roles"]] == ["Benutzer"]
    assert sso(ticket("admin@FIRMA.TEST"))[0] == 403


def test_verzeichnis_weg(krb):
    krb({"ldap.port": 9})
    status, _, inhalt = sso(ticket("mmuster@FIRMA.TEST"))
    print(status, inhalt)
    assert status == 503


def test_gleichzeitig(krb):
    env = ticket("wettlauf@FIRMA.TEST")
    with ThreadPoolExecutor(6) as pool:
        codes = [a[0] for a in pool.map(lambda _: sso(env), range(6))]
    assert codes == [303] * 6


@pytest.mark.parametrize("kb", [4, 12, 48])
def test_grosses_ticket(krb, kb):
    """AD-Tickets enthalten alle Gruppen (PAC), Windows erlaubt bis 48 KB: Die Anfrage
    muss das Backend erreichen (401) statt an nginx zu scheitern (400)."""
    assert sso(kopf="Authorization: Negotiate " + "A" * kb * 1024)[0] == 401

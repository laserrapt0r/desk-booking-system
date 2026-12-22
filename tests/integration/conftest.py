"""Gemeinsame Helfer der LDAP-/Kerberos-Integrationstests.

Läuft im Container "kdc" (siehe lauf.sh) im Netz des Teststacks. LDAP-Tests
sprechen direkt mit dem Backend, damit jede Anmeldung eine eigene X-Real-IP
tragen kann (sonst griffe die Anmeldesperre); SSO läuft über nginx.
"""
import itertools
import os
import random
import subprocess
import tempfile
import uuid
from datetime import date, timedelta

import ldap3
import pytest
import requests

BACKEND = "http://backend:8000"
FRONTEND = "http://frontend"
ADMIN = ("admin", os.environ.get("TEST_ADMIN_PASSWORD", "Test-Zugang!7q4"))
PW = "Nutzer-Pass!1"
BASIS = "dc=firma,dc=test"
GRUPPEN = f"ou=Gruppen,{BASIS}"
SPN = "HTTP/buchung.firma.test@FIRMA.TEST"

OPENLDAP = {
    "ldap.enabled": True, "ldap.host": "ldap.firma.test", "ldap.port": 389,
    "ldap.use_ssl": False, "ldap.use_starttls": False, "ldap.verify_cert": True,
    "ldap.bind_dn": f"cn=dienst,{BASIS}", "ldap.bind_password": "Dienst-Pass!1",
    "ldap.base_dn": BASIS, "ldap.attr_uuid": "objectGUID",
    "ldap.attr_upn": "userPrincipalName", "ldap.default_role": "Benutzer",
    "kerberos.enabled": False, "kerberos.service_principal": "", "kerberos.realm": "",
}
SAMBA = {**OPENLDAP, "ldap.host": "dc1.ad.test", "ldap.port": 636, "ldap.use_ssl": True,
         "ldap.verify_cert": False, "ldap.bind_dn": "svc-buchung@ad.test",
         "ldap.base_dn": "DC=ad,DC=test"}

_ip = itertools.count(random.randrange(1 << 20) << 4)


def neue_ip() -> str:
    n = next(_ip)
    return f"10.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}"


class Client:
    def __init__(self, base=BACKEND, ip=None):
        self.base, self.http = base, requests.Session()
        self.http.headers["X-Real-IP"] = ip or neue_ip()
        # Keine Wiederverwendung: Der Server trennt Leerlauf nach 5 s, genau dann käme ein Reset
        self.http.headers["Connection"] = "close"

    def anmelden(self, name, passwort, timeout=60):
        r = self.http.post(f"{self.base}/auth/login", timeout=timeout,
                           json={"username": name, "password": passwort})
        if r.ok:
            self.http.headers["X-CSRF-Token"] = r.json()["csrf"]
        return r

    def __getattr__(self, methode):  # get/post/put/delete mit Pfad statt URL
        def ruf(pfad, **kw):
            kw.setdefault("timeout", 60)
            return getattr(self.http, methode)(self.base + pfad, **kw)
        return ruf


def anmelden(name, passwort=PW, **kw):
    return Client().anmelden(name, passwort, **kw)


@pytest.fixture(scope="session")
def admin():
    c = Client()
    r = c.anmelden(*ADMIN)
    assert r.ok, r.text
    if r.json()["user"]["must_change_password"]:
        zwischen = ADMIN[1] + "-Zwischen1!"
        for alt, neu in ((ADMIN[1], zwischen), (zwischen, ADMIN[1])):
            assert c.post("/api/me/password", json={"current_password": alt, "new_password": neu}).ok
    yield c
    c.put("/api/admin/settings", json={**OPENLDAP, "ldap.enabled": False})


@pytest.fixture()
def einstellen(admin):
    """Setzt die Verzeichnis-Einstellungen: einstellen(OPENLDAP, {"ldap.port": 636})."""
    def setzen(basis=OPENLDAP, extra=None):
        r = admin.put("/api/admin/settings", json={**basis, **(extra or {})})
        assert r.ok, r.text
    setzen()
    return setzen


@pytest.fixture()
def konto(admin):
    def lesen(name):
        return next((u for u in admin.get("/api/admin/users").json() if u["username"] == name), None)
    return lesen


@pytest.fixture()
def rolle(admin):
    """Legt eine Rolle an (Aufräumen am Testende)."""
    ids = []

    def anlegen(rechte=("booking.create",)):
        r = admin.post("/api/admin/roles", json={"name": f"R-{uuid.uuid4().hex[:8]}", "permissions": list(rechte)})
        assert r.ok, r.text
        ids.append(r.json()["id"])
        return r.json()
    yield anlegen
    for i in ids:
        admin.delete(f"/api/admin/roles/{i}")


@pytest.fixture()
def zuordnen(admin):
    ids = []

    def anlegen(gruppe, rolle):
        r = admin.post("/api/admin/ad-mappings", json={"group_dn": gruppe, "role_id": rolle["id"]})
        assert r.ok, r.text
        ids.append(r.json()["id"])
    yield anlegen
    for i in ids:
        admin.delete(f"/api/admin/ad-mappings/{i}")


@pytest.fixture()
def verzeichnis():
    """Schreibzugriff auf die OpenLDAP-Instanz an Port 389."""
    c = ldap3.Connection(ldap3.Server("ldap.firma.test"), f"cn=admin,{BASIS}", "Admin-Pass!123",
                         auto_bind=True)
    yield c
    c.unbind()


def person(verzeichnis, name, guid=None, passwort=PW, **attrs):
    """Legt eine Person an und liefert ihren DN."""
    dn = f"cn={name},ou=Personen,{BASIS}"
    werte = {"sn": "Test", "displayName": name, "userPassword": passwort, "sAMAccountName": name,
             "userPrincipalName": f"{name}@firma.test", "objectGUID": guid or uuid.uuid4().bytes, **attrs}
    assert verzeichnis.add(dn, "user", {k: v for k, v in werte.items() if v}), verzeichnis.result
    return dn


@pytest.fixture()
def neuer_name():
    return f"t{uuid.uuid4().hex[:10]}"


@pytest.fixture()
def tisch(admin):
    s = uuid.uuid4().hex[:6]
    raum = admin.post("/api/admin/rooms", json={"name": f"I-{s}", "room_number": f"I-{s}", "description": ""}).json()
    r = admin.put(f"/api/admin/rooms/{raum['id']}/layout", json={"room_params": {}, "layout": {
        "width": 800, "height": 500, "elements": [
            {"id": "z", "type": "room", "x": 40, "y": 40, "w": 700, "h": 400, "rotation": 0,
             "text": "Z", "color": "#f8fafc", "room_number": "Z1"}]},
        "desks": [{"id": None, "name": f"D{i}", "x": 100 + 200 * i, "y": 100, "w": 140, "h": 80, "rotation": 0,
                   "color": "#d9c8a9", "is_active": True, "params": {}} for i in range(2)]})
    assert r.ok, r.text
    yield [d["id"] for d in r.json()["desks"]]
    admin.delete(f"/api/admin/rooms/{raum['id']}")


def in_tagen(n):
    return (date.today() + timedelta(days=n)).isoformat()


# --- Kerberos -----------------------------------------------------------------

def ticket(principal, passwort=PW):
    """kinit in einen eigenen Ticket-Cache; liefert die Umgebung für curl."""
    cache = tempfile.mktemp(prefix="krb5cc_test_")
    env = {**os.environ, "KRB5CCNAME": cache, "LC_ALL": "C.UTF-8"}
    subprocess.run(["kinit", principal], input=passwort + "\n", text=True, env=env, check=True,
                   capture_output=True, timeout=20)
    return env


def sso(env=None, host="buchung.firma.test", kopf=None, ziel="frontend:80"):
    """GET /auth/sso per curl --negotiate; liefert (Status, Antwortkopf, Inhalt)."""
    cmd = ["curl", "-s", "-i", "--max-time", "50", "--connect-to", f"{host}:80:{ziel}"]
    cmd += ["-H", kopf] if kopf else ["--negotiate", "-u", ":"]
    p = subprocess.run(cmd + [f"http://{host}/auth/sso"], text=True, capture_output=True, timeout=55,
                       env=env or {**os.environ, "KRB5CCNAME": "/nichtda"})
    antwort = p.stdout.replace("\r", "").split("\n\n")
    bloecke = [b for b in antwort if b.startswith("HTTP/")]
    return int(bloecke[-1].split()[1]), bloecke[-1], antwort[-1]


def spnego_token(env, dienst="HTTP@buchung.firma.test"):
    import gssapi
    alt = os.environ.get("KRB5CCNAME")
    os.environ["KRB5CCNAME"] = env["KRB5CCNAME"]
    try:
        ctx = gssapi.SecurityContext(
            name=gssapi.Name(dienst, gssapi.NameType.hostbased_service), usage="initiate",
            mech=gssapi.OID.from_int_seq("1.3.6.1.5.5.2"))
        return ctx.step()
    finally:
        os.environ.pop("KRB5CCNAME")
        if alt:
            os.environ["KRB5CCNAME"] = alt


def keytab_hochladen(admin, daten):
    if isinstance(daten, str):
        daten = open(daten, "rb").read()
    return admin.post("/api/admin/kerberos/keytab", files={"file": ("krb5.keytab", daten)})

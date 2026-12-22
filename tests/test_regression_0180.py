"""Korrekturen 0.18.0: verständliche Fehlermeldungen, Prüfung des Mail-Zertifikats."""
import subprocess

import pytest


def test_fehlermeldungen_auf_deutsch(admin, test_room):
    tisch = test_room["desks"][0]["id"]
    faelle = [
        ("/api/bookings", {"desk_id": tisch, "date": "2099-01-01", "full_day": False, "start_hour": 12, "end_hour": 9},
         "Das Ende muss nach dem Beginn liegen."),
        ("/api/bookings", {"desk_id": tisch, "date": "2099-01-01", "full_day": False, "start_hour": 99, "end_hour": 9},
         "start_hour: höchstens 23"),
        ("/api/bookings", {"date": "2099-01-01"}, "desk_id: Angabe fehlt"),
        ("/api/bookings", {"desk_id": tisch, "date": "gestern"}, "date: ungültiger Wert"),
        ("/api/features", {"title": "x"}, "title: mindestens 3 Zeichen"),
        ("/api/admin/mail/test", {"to": "keine-adresse"}, "Ungültige E-Mail-Adresse."),
        ("/api/admin/users", {"username": "xy", "display_name": "x", "password": "x" * 12, "email": "a@"},
         "Ungültige E-Mail-Adresse."),
    ]
    for pfad, daten, meldung in faelle:
        r = admin.post(pfad, json=daten)
        assert r.status_code == 422 and r.json()["detail"][0]["msg"] == meldung, r.text


@pytest.fixture(scope="module")
def paare(tmp_path_factory):
    """Zwei Zertifikate mit Schlüssel, einer davon zusätzlich mit Passwort."""
    ordner = tmp_path_factory.mktemp("pem")

    def openssl(*argumente):
        subprocess.run(["openssl", *argumente], check=True, capture_output=True, cwd=ordner)
    for name in "ab":
        openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={name}", "-days", "2",
                "-keyout", f"{name}.key", "-out", f"{name}.pem")
    openssl("rsa", "-aes256", "-passout", "pass:geheim", "-in", "a.key", "-out", "a-pw.key")
    return ordner


def test_mail_zertifikat_wird_geprueft(admin, paare):
    def hochladen(cert, key):
        return admin.post("/api/admin/mail/cert", files={
            "cert": (cert, (paare / cert).read_bytes()), "key": (key, (paare / key).read_bytes())})
    try:
        for cert, key in (("a.pem", "b.key"), ("a.key", "a.pem"), ("a.pem", "a-pw.key")):
            r = hochladen(cert, key)
            assert r.status_code == 422 and "passen nicht zusammen" in r.text, (cert, key, r.text)
        assert admin.get("/api/admin/settings").json()["mail.cert_present"] is False
        assert hochladen("a.pem", "a.key").ok
        assert hochladen("b.pem", "a.key").status_code == 422  # das gültige Paar bleibt
        assert admin.get("/api/admin/settings").json()["mail.cert_present"] is True
    finally:
        admin.delete("/api/admin/mail/cert")

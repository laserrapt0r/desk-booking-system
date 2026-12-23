"""Code-Audit zu 0.27.0: große Anfragen, Kennung des CSRF-Fehlers, Antwort nach Stockwerkswechsel, Prüfung der Platzierung."""
import time

import requests
from conftest import BASE


def test_grosse_anfragen_ohne_sitzung_werden_nicht_gelesen(admin):
    gross = {"username": "a", "password": "b", "x": "y" * 200_000}
    assert requests.post(f"{BASE}/auth/login", json=gross, timeout=15).status_code == 401
    riesig = b'{"x": "' + b"y" * 5_000_000 + b'"}'
    kopf = {"Content-Type": "application/json"}
    # nginx: große Anfragen nur bei Uploads und Raumplänen
    assert requests.post(f"{BASE}/auth/login", data=riesig, headers=kopf, timeout=15).status_code == 413
    assert admin.post("/api/bookings", data=riesig, headers=kopf).status_code == 413
    # dort ohne Sitzung abgewiesen, mit Sitzung gelesen
    for pfad in ("/api/admin/rooms", "/api/bugreports"):
        assert requests.post(f"{BASE}{pfad}", data=riesig, headers=kopf, timeout=15).status_code == 401
        assert admin.post(pfad, data=riesig, headers=kopf).status_code == 422


def test_csrf_fehler_hat_in_jeder_sprache_dieselbe_kennung(normal_user):
    for sprache in ("de", "en", "fr", "es", "it", "pt"):
        antwort = normal_user["client"].post("/api/features", json={"title": "abc"},
                                   headers={"X-CSRF-Token": "falsch", "Accept-Language": sprache})
        assert (antwort.status_code, antwort.json()["code"]) == (403, "csrf")


def test_antwort_nennt_neues_stockwerk(admin, test_room, suffix):
    ort = admin.post("/api/admin/locations", json={"name": f"Neu {suffix}"}).json()["id"]
    try:
        stock = admin.post("/api/admin/floors", json={"location_id": ort, "name": "7. OG"}).json()["id"]
        antwort = admin.put(f"/api/admin/rooms/{test_room['id']}", json={"floor_id": stock}).json()
        assert (antwort["location"], antwort["floor"]) == (f"Neu {suffix}", "7. OG")
        admin.put(f"/api/admin/rooms/{test_room['id']}", json={"floor_id": test_room["floor_id"]})
    finally:
        admin.delete(f"/api/admin/locations/{ort}")


def test_viele_ueberlappende_tische_werden_schnell_abgelehnt(admin, test_room):
    raum = {"id": "z", "type": "room", "x": 0, "y": 0, "w": 900, "h": 900}
    tische = [{"name": f"T{i}", "x": 100, "y": 100, "w": 140, "h": 80} for i in range(2000)]
    beginn = time.monotonic()
    antwort = admin.put(f"/api/admin/rooms/{test_room['id']}/draft", json={
        "layout": {"width": 1000, "height": 1000, "elements": [raum]}, "desks": tische, "room_params": {}})
    assert antwort.status_code == 422 and antwort.json()["detail"].count("überlappt") == 3
    assert time.monotonic() - beginn < 5  # vorher rund 14 s

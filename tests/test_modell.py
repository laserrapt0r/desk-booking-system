"""Modellbasierter Test: zufällige Abläufe aus Buchen, Stornieren, Sperren und festem
Zuweisen. Ein einfaches Referenzmodell sagt zu jedem Schritt den HTTP-Status voraus;
danach müssen alle Ansichten (Verfügbarkeit, eigene Buchungen, Verwaltung, freie
Zimmer) dasselbe zeigen. Anderer Ablauf: MODELL_SEED=… setzen."""
import os
import random
from datetime import date, timedelta

import pytest
from conftest import BASE_SETTINGS, Client

SEEDS = [int(os.environ["MODELL_SEED"])] if "MODELL_SEED" in os.environ else [1, 2, 3]
SCHRITTE = int(os.environ.get("MODELL_SCHRITTE", 120))
TAGE = [(date.today() + timedelta(days=n)).isoformat() for n in (3, 4)]
LIMIT_SELBST, LIMIT_ANDERE = 3, 4


class Modell:
    def __init__(self):
        self.buchungen = {}   # id -> dict(tisch, tag, von, bis, fuer, von_wem)
        self.gesperrt = set()
        self.fest = {}        # Tisch -> Benutzername

    def status_buchen(self, wer, darf_andere, tisch, tag, von, bis, fuer, extern):
        """Erwarteter Status in der Reihenfolge der Prüfungen des Servers."""
        if tisch in self.gesperrt:
            return 404
        if tisch in self.fest:
            return 409
        selbst = extern is None and fuer in (None, wer)
        if not selbst and not darf_andere:
            return 403
        am_tag = [b for b in self.buchungen.values() if b["tag"] == tag]
        if selbst and sum(b["fuer"] == wer for b in am_tag) >= LIMIT_SELBST:
            return 422
        if not selbst and sum(b["von_wem"] == wer and b["fuer"] != wer for b in am_tag) >= LIMIT_ANDERE:
            return 422
        if any(b["tisch"] == tisch and b["von"] < bis and b["bis"] > von for b in am_tag):
            return 409
        return 201

    def entfernen(self, bedingung):
        self.buchungen = {i: b for i, b in self.buchungen.items() if not bedingung(b)}


@pytest.fixture()
def personen(admin, suffix):
    """Drei Benutzer: zwei dürfen für andere buchen, einer nur für sich."""
    rollen = {r["name"]: r["id"] for r in admin.get("/api/admin/roles").json()["roles"]}
    rolle = admin.post("/api/admin/roles", json={
        "name": f"Modell {suffix}", "permissions": ["booking.create", "booking.others"]}).json()
    angelegt = {}
    for n, rolle_id in enumerate((rolle["id"], rolle["id"], rollen["Benutzer"])):
        name, passwort = f"modell-{suffix}-{n}", f"Modell-{suffix}-Pw1!"
        r = admin.post("/api/admin/users", json={
            "username": name, "display_name": f"Modell {n}", "password": passwort, "role_ids": [rolle_id]})
        assert r.status_code == 201, r.text
        client = Client()
        assert client.login(name, passwort).ok
        angelegt[name] = (client, n < 2, r.json()["id"])
    yield angelegt
    for _, _, uid in angelegt.values():
        admin.delete(f"/api/admin/users/{uid}")
    admin.delete(f"/api/admin/roles/{rolle['id']}")


def vergleichen(admin, personen, raum, modell):
    tische = {t["id"] for t in raum["desks"]}

    def felder(b):
        return b["tisch"], b["tag"], b["von"], b["bis"]
    for tag in TAGE:
        soll = sorted(felder(b) for b in modell.buchungen.values() if b["tag"] == tag)
        ist = admin.get(f"/api/availability?date={tag}&room_id={raum['id']}").json()["bookings"]
        assert soll == sorted((int(t), tag, stunde(b["start"], tag), stunde(b["end"], tag))
                              for t, liste in ist.items() for b in liste)
        for von, bis in ((None, None), (9, 12)):
            fenster = "" if von is None else f"&start_hour={von}&end_hour={bis}"
            antwort = admin.get(f"/api/free-rooms?date={tag}{fenster}").json()["rooms"]
            frei = {t["id"] for z in antwort if z["area_id"] == raum["id"] for t in z["free_desks"]}
            belegt = {b["tisch"] for b in modell.buchungen.values()
                      if b["tag"] == tag and b["von"] < (bis or 24) and b["bis"] > (von or 0)}
            assert frei == tische - belegt - modell.gesperrt - set(modell.fest)
    for name, (client, _, _) in personen.items():
        ist = {b["id"] for b in client.get("/api/bookings/mine").json()["bookings"]}
        assert ist == {i for i, b in modell.buchungen.items() if name in (b["fuer"], b["von_wem"])}
    alle = admin.get(f"/api/admin/bookings?start={TAGE[0]}&end={TAGE[-1]}").json()["bookings"]
    assert {b["id"] for b in alle if b["status"] == "active" and b["area_number"] == raum["room_number"]} \
        == set(modell.buchungen)


def stunde(zeitpunkt, tag):
    datum, uhr = zeitpunkt.split("T")
    return int(uhr[:2]) + (24 if datum > tag else 0)


@pytest.mark.parametrize("seed", SEEDS)
def test_zufaellige_ablaeufe(admin, personen, test_room, seed):
    zufall, modell, raum = random.Random(seed), Modell(), test_room
    namen = list(personen)
    tische = [t["id"] for t in raum["desks"]]
    assert admin.put("/api/admin/settings", json={
        "booking.limit_self_per_day": LIMIT_SELBST, "booking.limit_others_per_day": LIMIT_ANDERE}).ok
    try:
        for schritt in range(SCHRITTE):
            aktion = zufall.choices(("buchen", "stornieren", "sperren", "fest"), (60, 30, 5, 5))[0]
            wo = f"Seed {seed}, Schritt {schritt}: {aktion}"
            wer = zufall.choice(namen)
            client, darf_andere, _ = personen[wer]
            if aktion == "buchen":
                tisch, tag = zufall.choice(tische), zufall.choice(TAGE)
                ganz = zufall.random() < 0.3
                von = 0 if ganz else zufall.randint(6, 18)
                bis = 24 if ganz else zufall.randint(von + 1, min(von + 4, 20))
                ziel = zufall.choice(("selbst", "selbst", "person", "extern"))
                fuer = zufall.choice(namen) if ziel == "person" else None
                extern = "Gast" if ziel == "extern" else None
                daten = {"desk_id": tisch, "date": tag, "full_day": ganz,
                         "for_username": fuer, "external_name": extern}
                if not ganz:
                    daten |= {"start_hour": von, "end_hour": bis}
                soll = modell.status_buchen(wer, darf_andere, tisch, tag, von, bis, fuer, extern)
                r = client.post("/api/bookings", json=daten)
                assert r.status_code == soll, (wo, daten, soll, r.text)
                if soll == 201:
                    modell.buchungen[r.json()["id"]] = {
                        "tisch": tisch, "tag": tag, "von": von, "bis": bis, "von_wem": wer,
                        "fuer": None if extern else fuer or wer}
            elif aktion == "stornieren" and modell.buchungen:
                nummer = zufall.choice(list(modell.buchungen))
                b = modell.buchungen[nummer]
                r = client.delete(f"/api/bookings/{nummer}")
                assert r.status_code == (200 if wer in (b["fuer"], b["von_wem"]) else 403), (wo, r.text)
                if r.ok:
                    del modell.buchungen[nummer]
                    assert client.delete(f"/api/bookings/{nummer}").status_code == 404, wo
            elif aktion in ("sperren", "fest"):
                tisch = zufall.choice(tische)
                if aktion == "sperren":
                    modell.gesperrt ^= {tisch}
                    if tisch in modell.gesperrt:
                        modell.entfernen(lambda b: b["tisch"] == tisch)
                elif modell.fest.pop(tisch, None) is None:
                    modell.fest[tisch] = wer
                    modell.entfernen(lambda b: b["tisch"] == tisch and b["fuer"] != wer)
                stand = admin.get(f"/api/admin/rooms/{raum['id']}").json()
                for t in stand["desks"]:
                    t["is_active"] = t["id"] not in modell.gesperrt
                    t["assigned_username"] = modell.fest.get(t["id"], "")
                r = admin.put(f"/api/admin/rooms/{raum['id']}/layout", json={
                    "layout": stand["layout"], "desks": stand["desks"], "room_params": {}})
                assert r.ok, (wo, r.text)
            if schritt % 10 == 9:
                vergleichen(admin, personen, raum, modell)
        vergleichen(admin, personen, raum, modell)
        # Löschen einer Person storniert, was für sie gebucht ist; der Rest bleibt
        weg = namen[0]
        assert admin.delete(f"/api/admin/users/{personen[weg][2]}").ok
        modell.entfernen(lambda b: b["fuer"] == weg)
        modell.fest = {t: n for t, n in modell.fest.items() if n != weg}
        for b in modell.buchungen.values():
            b["von_wem"] = None if b["von_wem"] == weg else b["von_wem"]
        vergleichen(admin, {n: p for n, p in personen.items() if n != weg}, raum, modell)
    finally:
        admin.put("/api/admin/settings", json={k: BASE_SETTINGS[k] for k in (
            "booking.limit_self_per_day", "booking.limit_others_per_day")})

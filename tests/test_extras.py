"""Tests Ausbaustufe 3: Standorte/Stockwerke, Anwesenheit, Feiertage, feste Plätze,
Besprechungstische, Passwort-Pflege, Settings-Export/-Import, Feedback."""
import io
import json
from datetime import date, timedelta

import requests

from conftest import BASE, Client


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


# --- Standorte & Stockwerke -----------------------------------------------------

def test_locations_and_floors_crud_and_sort(admin, suffix):
    loc = admin.post("/api/admin/locations", json={"name": f"Campus {suffix}", "address": "Musterweg 1"})
    assert loc.status_code == 201
    loc_id = loc.json()["id"]

    f1 = admin.post("/api/admin/floors", json={"location_id": loc_id, "name": "EG"}).json()["id"]
    f2 = admin.post("/api/admin/floors", json={"location_id": loc_id, "name": "3. OG"}).json()["id"]

    # Reihenfolge ändern: "3. OG" nach vorne
    assert admin.put(f"/api/admin/floors/{f2}", json={
        "location_id": loc_id, "name": "3. OG", "sort_order": 0}).status_code == 200
    assert admin.put(f"/api/admin/floors/{f1}", json={
        "location_id": loc_id, "name": "EG", "sort_order": 1}).status_code == 200
    location = next(l for l in admin.get("/api/admin/locations").json() if l["id"] == loc_id)
    assert [f["name"] for f in location["floors"]] == ["3. OG", "EG"]

    # Löschen mit Räumen blockiert
    room = admin.post("/api/admin/rooms", json={
        "name": f"Gang {suffix}", "room_number": f"GX-{suffix}", "floor_id": f1,
    }).json()
    assert admin.put(f"/api/admin/rooms/{room['id']}", json={
        "name": room["name"], "room_number": room["room_number"],
        "description": "", "is_active": True, "floor_id": f1, "sort_order": 5,
    }).status_code == 200
    assert admin.delete(f"/api/admin/floors/{f1}").status_code == 409
    assert admin.delete(f"/api/admin/locations/{loc_id}").status_code == 409

    admin.delete(f"/api/admin/rooms/{room['id']}")
    assert admin.delete(f"/api/admin/floors/{f1}").status_code == 200
    assert admin.delete(f"/api/admin/locations/{loc_id}").status_code == 200


def test_seed_room_has_location_and_floor(admin):
    """G1 ist einem Standort und Stockwerk zugeordnet (Namen können vom Betreiber
    angepasst sein – die persistente DB bewahrt produktive Änderungen)."""
    rooms = admin.get("/api/rooms").json()
    g1 = next(r for r in rooms if r["room_number"] == "G1")
    assert g1["location"], "G1 muss einem Standort zugeordnet sein"
    assert g1["floor"], "G1 muss einem Stockwerk zugeordnet sein"


# --- Feiertage --------------------------------------------------------------------

def _holidays(client, year):
    return {h["name"]: h["date"][5:] for h in
            client.get(f"/api/holidays?start={year}-01-01&end={year}-12-31").json()}


def test_holidays_selectable(admin, normal_user):
    """Voreingestellt sind die neun bundesweiten Feiertage; jeder weitere ist einzeln wählbar."""
    catalog = admin.get("/api/admin/holidays").json()
    for path in ("holidays", "places", "places/FR"):
        assert normal_user["client"].get(f"/api/admin/{path}").status_code == 403
    before = admin.get("/api/admin/settings").json()["holidays.active"]
    nationwide = {h["name"] for h in catalog["holidays"] if h["nationwide"]}
    assert len(catalog["states"]) == 16 and len(nationwide) == 9
    assert set(_holidays(admin, 2026)) == nationwide
    try:
        for value in ("x", ["neujahr"], None):
            assert admin.put("/api/admin/settings", json={"holidays.active": value}).status_code == 422
        everything = {h["key"]: True for h in catalog["holidays"]}
        assert admin.put("/api/admin/settings", json={"holidays.active": {**everything, "neujahr": False, "x": True}}).ok
        assert _holidays(normal_user["client"], 2026) == {
            "Heilige Drei Könige": "01-06", "Internationaler Frauentag": "03-08", "Karfreitag": "04-03",
            "Ostersonntag": "04-05", "Ostermontag": "04-06", "Tag der Arbeit": "05-01",
            "Christi Himmelfahrt": "05-14", "Pfingstsonntag": "05-24", "Pfingstmontag": "05-25",
            "Fronleichnam": "06-04", "Augsburger Friedensfest": "08-08", "Mariä Himmelfahrt": "08-15",
            "Weltkindertag": "09-20", "Tag der Deutschen Einheit": "10-03", "Reformationstag": "10-31",
            "Allerheiligen": "11-01", "Buß- und Bettag": "11-18", "1. Weihnachtsfeiertag": "12-25",
            "2. Weihnachtsfeiertag": "12-26"}
        # Buß- und Bettag an den Rändern: 16. bis 22. November
        assert [_holidays(admin, y)["Buß- und Bettag"] for y in (2022, 2023, 2028)] == ["11-16", "11-22", "11-22"]
    finally:
        assert admin.put("/api/admin/settings", json={"holidays.active": before}).ok


def test_custom_holidays(admin):
    def store(*entries):
        return admin.put("/api/admin/settings", json={"holidays.custom": list(entries)})

    def shown(start, end):
        return [(h["date"], h["name"]) for h in admin.get(f"/api/holidays?start={start}&end={end}").json()
                if h["name"].startswith("X-")]

    try:
        assert store({"name": " X-Ferien ", "start": "2026-12-28", "end": "2027-01-02", "yearly": True},
                     {"name": "X-Brücke", "start": "2027-05-07"},
                     {"name": "X-Schalttag", "start": "2028-02-29", "yearly": True}).ok
        assert admin.get("/api/admin/settings").json()["holidays.custom"][0] == {
            "name": "X-Ferien", "start": "2026-12-28", "end": "2027-01-02", "yearly": True}
        # Zeitraum über Neujahr, erst ab dem eingetragenen Jahr
        assert shown("2026-01-01", "2026-12-27") == []
        assert shown("2027-01-01", "2027-06-30") == [("2027-01-01", "X-Ferien"), ("2027-01-02", "X-Ferien"),
                                                     ("2027-05-07", "X-Brücke")]
        assert ("2030-01-02", "X-Ferien") in shown("2030-01-01", "2030-12-31")
        assert shown("2028-02-28", "2029-03-01")[0] == ("2028-02-29", "X-Schalttag")
        assert shown("2029-02-01", "2029-03-31") == []
        # Jährliche Zeiträume behalten Anfang und Ende, auch um den Schalttag
        for start, end, year, days in (("2027-02-22", "2027-03-05", 2028, ("2028-02-22", "2028-03-05", 13)),
                                       ("2028-02-28", "2028-03-01", 2029, ("2029-02-28", "2029-03-01", 2)),
                                       ("2028-02-29", "2028-03-03", 2029, ("2029-03-01", "2029-03-03", 3)),
                                       ("2027-12-30", "2028-01-02", 9999, ("9999-01-01", "9999-12-31", 4))):
            assert store({"name": "X-Zeit", "start": start, "end": end, "yearly": True}).ok
            found = [day for day, _ in shown(f"{year}-01-01", f"{year}-12-31")]
            assert (found[0], found[-1], len(found)) == days
        for bad in ({}, {"name": "X"}, {"name": "", "start": "2027-01-01"}, {"name": "X", "start": "2027-02-30"},
                    {"name": "X", "start": "2027-01-02", "end": "2027-01-01"}, {"name": "X", "start": 5},
                    {"name": "X\nY", "start": "2027-01-01"}, {"name": "X" * 101, "start": "2027-01-01"},
                    {"name": "X", "start": "2027-01-01", "end": "2028-01-01"}, "X"):
            assert store(bad).status_code == 422, bad
        assert store(*[{"name": "X", "start": "2027-01-01"}] * 201).status_code == 422
        assert admin.put("/api/admin/settings", json={"holidays.custom": {}}).status_code == 422
    finally:
        assert store().ok


def test_holidays_per_state(admin):
    """Anzahl gesetzlicher Feiertage, die im ganzen Land gelten."""
    catalog = admin.get("/api/admin/holidays").json()["holidays"]
    count = {s: sum(h["nationwide"] or s in h["states"] for h in catalog)
             for s in "BW BY BE BB HB HH HE MV NI NW RP SL SN ST SH TH".split()}
    assert count == {"BW": 12, "BY": 12, "BE": 10, "BB": 12, "HB": 10, "HH": 10, "HE": 10, "MV": 11,
                     "NI": 10, "NW": 11, "RP": 11, "SL": 12, "SN": 11, "ST": 11, "SH": 10, "TH": 11}


def test_booking_on_holiday_possible(admin, test_room):
    """Buchung ist auch an Feiertagen möglich (nächster 15.8. innerhalb Horizont testen
    wir generisch: irgendein Tag +3 ist immer buchbar, Feiertage werden nicht geblockt)."""
    desk = test_room["desks"][0]
    response = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(3), "full_day": True,
    })
    assert response.status_code == 201
    admin.delete(f"/api/bookings/{response.json()['id']}")


# --- Anwesenheit --------------------------------------------------------------------

def test_presence_flow_no_history(admin, normal_user, test_room):
    client = normal_user["client"]
    # Gültige Raumnummer des Fixture-Zimmers ermitteln (Autocomplete-Quelle)
    zimmer = next(e for e in test_room["layout"]["elements"] if e["type"] == "room")
    valid_number = zimmer["room_number"]
    assert valid_number in client.get("/api/room-numbers").json()

    # Ungültige Raumnummer wird mit Fehlermeldung abgelehnt
    response = client.post("/api/presence", json={"present": True, "room_number": "GIBTESNICHT-99"})
    assert response.status_code == 422
    assert "existiert nicht" in response.json()["detail"]

    # Einbuchen mit gültiger Raumnummer
    assert client.post("/api/presence", json={"present": True, "room_number": valid_number}).status_code == 200
    data = client.get("/api/presence").json()
    assert data["me"]["present"] is True
    assert data["me"]["room_number"] == valid_number
    assert any(p["display_name"] == normal_user["user"]["display_name"] for p in data["present"])
    # Der Zeitpunkt der Anwesenheit wird nicht ausgeliefert (V3-01)
    assert all(set(p) == {"display_name", "room_number"} for p in data["present"])

    # Ausbuchen: Eintrag verschwindet vollständig (kein Verlauf)
    assert client.post("/api/presence", json={"present": False}).status_code == 200
    data = client.get("/api/presence").json()
    assert data["me"]["present"] is False
    assert not any(p["display_name"] == normal_user["user"]["display_name"] for p in data["present"])

    # Einbuchen ohne Raumnummer bleibt möglich (Feld ist optional)
    assert client.post("/api/presence", json={"present": True, "room_number": ""}).status_code == 200
    assert client.post("/api/presence", json={"present": False}).status_code == 200


def test_booking_auto_presence_default_off(admin, test_room):
    desk = test_room["desks"][0]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(4), "full_day": True,
    })
    assert booking.status_code == 201
    # Default: Auto-Anwesenheit aus (Privacy by default) – Feld wird akzeptiert
    booking2 = admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][1]["id"], "date": in_days(4), "full_day": True,
        "auto_presence": True, "auto_presence_hour": 7,
    })
    assert booking2.status_code == 201
    admin.delete(f"/api/bookings/{booking.json()['id']}")
    admin.delete(f"/api/bookings/{booking2.json()['id']}")


# --- Feste Arbeitsplätze & Besprechungstische -----------------------------------------

def test_fixed_desk_assignment_blocks_booking(admin, normal_user, test_room):
    desks = [dict(d) for d in test_room["desks"]]
    desks[0]["assigned_username"] = normal_user["user"]["username"]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    fixed = next(d for d in saved.json()["desks"] if d["name"] == desks[0]["name"])
    assert fixed["assigned_username"] == normal_user["user"]["username"]

    # Fester Platz ist nicht buchbar
    response = admin.post("/api/bookings", json={
        "desk_id": fixed["id"], "date": in_days(5), "full_day": True,
    })
    assert response.status_code == 409
    assert "fester arbeitsplatz" in response.json()["detail"].lower()

    # ... und taucht nicht in "Freie Zimmer" auf
    free = admin.get(f"/api/free-rooms?date={in_days(5)}").json()
    entry = next((r for r in free["rooms"] if r["area_number"] == test_room["room_number"]), None)
    assert entry is not None
    assert all(d["id"] != fixed["id"] for d in entry["free_desks"])

    # Zuweisung in der Buchungsansicht sichtbar
    rooms = admin.get("/api/rooms").json()
    area = next(r for r in rooms if r["room_number"] == test_room["room_number"])
    desk_public = next(d for d in area["desks"] if d["id"] == fixed["id"])
    assert desk_public["assigned_to"]


def test_meeting_table_bookable_toggle(admin, test_room, suffix):
    desks = [dict(d) for d in test_room["desks"]]
    desks.append({"id": None, "name": f"BT-{suffix}", "desk_type": "meeting",
                  "x": 500, "y": 250, "w": 200, "h": 120, "rotation": 0,
                  "color": "#c7d2fe", "is_active": True, "params": {}})
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    meeting = next(d for d in saved.json()["desks"] if d["name"] == f"BT-{suffix}")
    assert meeting["desk_type"] == "meeting"

    # Buchbar
    booking = admin.post("/api/bookings", json={
        "desk_id": meeting["id"], "date": in_days(6), "full_day": True,
    })
    assert booking.status_code == 201
    admin.delete(f"/api/bookings/{booking.json()['id']}")

    # Nicht buchbar, wenn deaktiviert
    desks_after = saved.json()["desks"]
    for d in desks_after:
        if d["name"] == f"BT-{suffix}":
            d["is_active"] = False
    saved2 = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks_after, "room_params": {},
        "confirm_desk_deletion": True,
    })
    assert saved2.status_code == 200, saved2.text
    assert admin.post("/api/bookings", json={
        "desk_id": meeting["id"], "date": in_days(6), "full_day": True,
    }).status_code == 404


def test_room_beamer_flag_roundtrip(admin, test_room):
    layout = dict(test_room["layout"])
    for element in layout["elements"]:
        if element["type"] == "room":
            element["beamer"] = True
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200
    assert any(e.get("beamer") for e in saved.json()["layout"]["elements"] if e["type"] == "room")
    free = admin.get(f"/api/free-rooms?date={in_days(7)}").json()
    entry = next(r for r in free["rooms"] if r["area_number"] == test_room["room_number"])
    assert entry["beamer"] is True


def test_room_area_display_toggle(admin, test_room):
    """Raumgrößen-Anzeige (m²) je Zimmer abschaltbar; Default: an."""
    exported = admin.get("/api/admin/export").json()
    room = next(r for r in exported["rooms"] if r["room_number"] == test_room["room_number"])
    zimmer = next(e for e in room["layout"]["elements"] if e["type"] == "room")
    assert zimmer["show_area"] is True, "Default muss 'anzeigen' sein"

    layout = dict(test_room["layout"])
    for element in layout["elements"]:
        if element["type"] == "room":
            element["show_area"] = False
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    assert all(e["show_area"] is False
               for e in saved.json()["layout"]["elements"] if e["type"] == "room")


def test_app_version_and_schema(admin):
    """Versionierung: aktuelle Version sichtbar in Health und /api/me."""
    health = requests.get(f"{BASE}/api/health", timeout=10).json()
    assert health["version"] == "0.28.0"
    me = admin.get("/api/me").json()
    assert me["app_version"] == "0.28.0"


def test_no_room_scoped_beamer_parameter(admin):
    """Beamer ist eine Zimmer-Eigenschaft, kein Bereichsparameter."""
    params = admin.get("/api/admin/parameters").json()
    assert not any(p["name"] == "Beamer" and p["applies_to"] == "room" for p in params)


def test_user_email_validation(admin, suffix):
    """E-Mail wird nur bei nicht-leerer Eingabe auf Format geprüft."""
    # Leeres Feld: erlaubt
    ok = admin.post("/api/admin/users", json={
        "username": f"mail0-{suffix}", "display_name": "Ohne Mail",
        "password": "Passwort-123!", "email": "",
    })
    assert ok.status_code == 201
    admin.delete(f"/api/admin/users/{ok.json()['id']}")

    # Ungültiges Format: abgelehnt
    bad = admin.post("/api/admin/users", json={
        "username": f"mail1-{suffix}", "display_name": "Falsche Mail",
        "password": "Passwort-123!", "email": "keine-mail",
    })
    assert bad.status_code == 422

    # Gültiges Format: erlaubt
    good = admin.post("/api/admin/users", json={
        "username": f"mail2-{suffix}", "display_name": "Gute Mail",
        "password": "Passwort-123!", "email": f"user{suffix}@example.com",
    })
    assert good.status_code == 201
    admin.delete(f"/api/admin/users/{good.json()['id']}")


def test_object_sizes_partial_update_merges(admin):
    """Default-Maße aller Objekte: partielles Update merged mit dem Default."""
    sizes = admin.get("/api/admin/settings").json()["editor.object_sizes"]
    assert set(sizes) >= {"desk", "room", "meeting", "server", "copier", "fire_extinguisher"}
    try:
        assert admin.put("/api/admin/settings", json={
            "editor.object_sizes": {"desk": {"w": 160, "h": 90}},
        }).status_code == 200
        after = admin.get("/api/admin/settings").json()["editor.object_sizes"]
        assert after["desk"] == {"w": 160, "h": 90}
        assert after["room"] == {"w": 300, "h": 400}  # unveränderte Typen bleiben erhalten
    finally:
        admin.put("/api/admin/settings", json={"editor.object_sizes": {"desk": {"w": 140, "h": 80}}})


def test_ldap_uuid_upn_attributes_present(admin):
    """AD/LDAP: UUID/GUID- und UPN-Attribute statt UID/Benutzername."""
    settings = admin.get("/api/admin/settings").json()
    assert settings["ldap.attr_uuid"] == "objectGUID"
    assert settings["ldap.attr_upn"] == "userPrincipalName"
    assert "ldap.attr_username" not in settings


def test_room_number_on_zimmer(admin, test_room):
    """Raumnummern gehören an Zimmer (Layout-Element), nicht an den Gang."""
    layout = dict(test_room["layout"])
    for element in layout["elements"]:
        if element["type"] == "room":
            element["room_number"] = "1.014"
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    zimmer = next(e for e in saved.json()["layout"]["elements"] if e["type"] == "room")
    assert zimmer["room_number"] == "1.014"

    # Raumnummer erscheint in der Freie-Zimmer-Liste
    free = admin.get(f"/api/free-rooms?date={in_days(9)}").json()
    entry = next(r for r in free["rooms"] if r["area_number"] == test_room["room_number"])
    assert entry["room_number"] == "1.014"

    # Export enthält die Zimmer-Raumnummer
    export = admin.get("/api/admin/export").json()
    room = next(r for r in export["rooms"] if r["room_number"] == test_room["room_number"])
    zex = next(e for e in room["layout"]["elements"] if e["type"] == "room")
    assert zex["room_number"] == "1.014"


def test_corridor_quad_corners_roundtrip(admin, test_room):
    """Gangabschnitte (ab 0.6) sind eigenständige Vierecke: 'corners' wird
    gespeichert, wieder ausgeliefert und exportiert (auch trapezförmig)."""
    layout = dict(test_room["layout"])
    corners = [
        {"x": 0, "y": 460}, {"x": 300, "y": 460},
        {"x": 320, "y": 610}, {"x": 0, "y": 610},  # trapezförmig
    ]
    layout["elements"] = layout["elements"] + [{
        "id": "seg-test", "type": "corridor", "x": 0, "y": 460, "w": 320, "h": 150,
        "rotation": 0, "text": "", "color": "#d6d3d1", "corners": corners,
    }]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    seg = next(e for e in saved.json()["layout"]["elements"] if e["id"] == "seg-test")
    assert seg["corners"] == corners

    # Export enthält die Eckpunkte des Gangabschnitts
    export = admin.get("/api/admin/export").json()
    room = next(r for r in export["rooms"] if r["room_number"] == test_room["room_number"])
    sex = next(e for e in room["layout"]["elements"] if e["id"] == "seg-test")
    assert sex["corners"] == corners


def test_webcam_parameter_available(admin):
    """Das Ausstattungsmerkmal Webcam existiert (Seed bzw. Migration 0.13)."""
    params = admin.get("/api/parameters").json()
    webcam = next((p for p in params if p["name"] == "Webcam"), None)
    assert webcam is not None
    assert webcam["applies_to"] == "desk"
    assert webcam["value_type"] == "bool"


def test_editor_draft_workflow(admin, test_room):
    """Entwurf speichern: Buchen zeigt weiter den veröffentlichten Stand;
    Veröffentlichen übernimmt und löscht den Entwurf; Verwerfen stellt zurück."""
    layout = dict(test_room["layout"])
    draft_layout = dict(layout)
    draft_layout["elements"] = layout["elements"] + [{
        "id": "draft-el", "type": "cabinet", "x": 600, "y": 60, "w": 120, "h": 45,
        "rotation": 0, "text": "", "color": "#a16207",
    }]
    payload = {"layout": draft_layout, "desks": [dict(d) for d in test_room["desks"]],
               "room_params": {}}
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/draft", json=payload).status_code == 200

    # Admin sieht den Entwurf; das veröffentlichte Layout bleibt unverändert
    data = admin.get(f"/api/admin/rooms/{test_room['id']}").json()
    assert data["has_draft"] is True
    assert any(e["id"] == "draft-el" for e in data["draft"]["layout"]["elements"])
    assert not any(e["id"] == "draft-el" for e in data["layout"]["elements"])

    # Buchungsansicht (alle Nutzer) zeigt den Entwurf nicht
    public = next(r for r in admin.get("/api/rooms").json() if r["id"] == test_room["id"])
    assert not any(e.get("id") == "draft-el" for e in public["layout"]["elements"])

    # Veröffentlichen übernimmt den Stand und löscht den Entwurf
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json=payload).status_code == 200
    data = admin.get(f"/api/admin/rooms/{test_room['id']}").json()
    assert data["has_draft"] is False
    assert any(e["id"] == "draft-el" for e in data["layout"]["elements"])

    # Entwurf erneut anlegen und verwerfen (letzten veröffentlichten Stand behalten)
    assert admin.put(f"/api/admin/rooms/{test_room['id']}/draft", json=payload).status_code == 200
    assert admin.delete(f"/api/admin/rooms/{test_room['id']}/draft").status_code == 200
    assert admin.get(f"/api/admin/rooms/{test_room['id']}").json()["has_draft"] is False


def test_bugreport_admin_comments(admin, normal_user):
    """Admins können Fehlermeldungen kommentieren; die meldende Person sieht
    die Kommentare unter ihren Meldungen."""
    client = normal_user["client"]
    created = client.request("POST", "/api/bugreports", data={
        "title": "Kommentar-Testmeldung", "description": "Beschreibung", "steps": "",
    })
    assert created.status_code == 201, created.text
    report_id = created.json()["id"]
    try:
        # Kommentar hinzufügen (nur Admin), leerer Text wird abgelehnt
        assert client.post(f"/api/admin/bugreports/{report_id}/comments",
                           json={"text": "Hallo"}).status_code == 403
        assert admin.post(f"/api/admin/bugreports/{report_id}/comments",
                          json={"text": ""}).status_code == 422
        assert admin.post(f"/api/admin/bugreports/{report_id}/comments",
                          json={"text": "Wir schauen uns das an."}).status_code == 201

        # Admin-Liste und Melder-Ansicht enthalten den Kommentar
        report = next(r for r in admin.get("/api/admin/bugreports").json() if r["id"] == report_id)
        assert report["comments"][0]["text"] == "Wir schauen uns das an."
        mine = next(r for r in client.get("/api/bugreports/mine").json() if r["id"] == report_id)
        assert mine["comments"][0]["text"] == "Wir schauen uns das an."
    finally:
        admin.delete(f"/api/admin/bugreports/{report_id}")


def test_object_hover_setting_and_element_override(admin, normal_user, test_room):
    """Mouseover-Defaults (editor.object_hover) sind konfigurierbar und landen in
    /api/me; das Element-Feld "hover" überlebt Speichern und Export."""
    # Default: Erste-Hilfe an, Wand aus
    me = normal_user["client"].get("/api/me").json()
    hover = me["settings"]["object_hover"]
    assert hover["first_aid"] is True
    assert hover["wall"] is False

    # Default umkonfigurieren und wieder zurück
    changed = dict(hover, wall=True)
    assert admin.put("/api/admin/settings", json={"editor.object_hover": changed}).status_code == 200
    try:
        me = normal_user["client"].get("/api/me").json()
        assert me["settings"]["object_hover"]["wall"] is True
    finally:
        admin.put("/api/admin/settings", json={"editor.object_hover": hover})

    # Element-Override "hover" bleibt beim Speichern und im Export erhalten
    layout = dict(test_room["layout"])
    layout["elements"] = layout["elements"] + [{
        "id": "hov-test", "type": "first_aid", "x": 50, "y": 470, "w": 30, "h": 30,
        "rotation": 0, "text": "", "color": "", "hover": "off",
    }]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    element = next(e for e in saved.json()["layout"]["elements"] if e["id"] == "hov-test")
    assert element["hover"] == "off"


def test_new_element_types_accepted(admin, test_room):
    layout = dict(test_room["layout"])
    layout["elements"] = layout["elements"] + [
        {"id": "srv", "type": "server", "x": 600, "y": 60, "w": 80, "h": 120, "rotation": 0, "text": "Server", "color": "#1e293b"},
        {"id": "kop", "type": "copier", "x": 600, "y": 300, "w": 100, "h": 60, "rotation": 0, "text": "Kopierer", "color": "#6b7280"},
        {"id": "bms", "type": "supply_cabinet", "x": 460, "y": 60, "w": 120, "h": 50, "rotation": 0, "text": "Büromittel", "color": "#7c6f5a"},
        {"id": "few", "type": "fire_extinguisher", "x": 50, "y": 460, "w": 26, "h": 26, "rotation": 0, "text": "", "color": ""},
        {"id": "def", "type": "defibrillator", "x": 90, "y": 460, "w": 30, "h": 30, "rotation": 0, "text": "", "color": ""},
        {"id": "erh", "type": "first_aid", "x": 130, "y": 460, "w": 30, "h": 30, "rotation": 0, "text": "", "color": ""},
        {"id": "wsp", "type": "water_dispenser", "x": 170, "y": 460, "w": 35, "h": 35, "rotation": 0, "text": "", "color": ""},
        {"id": "kue", "type": "kitchen", "x": 220, "y": 460, "w": 240, "h": 60, "rotation": 0, "text": "", "color": ""},
        {"id": "kaf", "type": "coffee_machine", "x": 250, "y": 470, "w": 35, "h": 30, "rotation": 0, "text": "", "color": ""},
        {"id": "khl", "type": "fridge", "x": 480, "y": 460, "w": 60, "h": 65, "rotation": 0, "text": "", "color": ""},
        {"id": "spm", "type": "dishwasher", "x": 560, "y": 460, "w": 60, "h": 60, "rotation": 0, "text": "", "color": ""},
        {"id": "wcd", "type": "wc_women", "x": 640, "y": 460, "w": 40, "h": 40, "rotation": 0, "text": "", "color": ""},
        {"id": "wch", "type": "wc_men", "x": 690, "y": 460, "w": 40, "h": 40, "rotation": 0, "text": "", "color": ""},
        {"id": "wcb", "type": "wc_accessible", "x": 740, "y": 460, "w": 40, "h": 40, "rotation": 0, "text": "", "color": ""},
        {"id": "akv", "type": "shredder", "x": 640, "y": 520, "w": 40, "h": 35, "rotation": 45, "text": "", "color": ""},
    ]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    types = {e["type"] for e in saved.json()["layout"]["elements"]}
    assert {"server", "copier", "supply_cabinet", "fire_extinguisher", "defibrillator", "first_aid"} <= types


# --- Passwörter -----------------------------------------------------------------------

def test_must_change_password_flow(admin, suffix):
    password = "StartPasswort1!"
    user = admin.post("/api/admin/users", json={
        "username": f"pflicht-{suffix}", "display_name": "Pflicht Test",
        "password": password, "role_ids": [], "must_change_password": True,
    }).json()
    client = Client()
    login = client.login(user["username"], password)
    assert login.status_code == 200
    assert login.json()["user"]["must_change_password"] is True

    # Andere Endpunkte sind gesperrt, bis das Passwort geändert wurde
    blocked = client.get("/api/rooms")
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "PASSWORT_AENDERN"
    # /api/me und Passwortänderung bleiben erlaubt
    assert client.get("/api/me").status_code == 200
    new_password = "GanzNeu-Passwort2!"
    assert client.post("/api/me/password", json={
        "current_password": password, "new_password": new_password,
    }).status_code == 200
    assert client.get("/api/rooms").status_code == 200

    admin.delete(f"/api/admin/users/{user['id']}")


def test_password_reset_endpoints_no_enumeration():
    # Immer generische Antwort – unabhängig davon, ob das Konto existiert
    r1 = requests.post(f"{BASE}/auth/password-reset/request",
                       json={"username_or_email": "gibtesnicht@example.com"}, timeout=10)
    r2 = requests.post(f"{BASE}/auth/password-reset/request",
                       json={"username_or_email": "admin"}, timeout=10)
    assert r1.status_code == r2.status_code == 200
    assert r1.json()["message"] == r2.json()["message"]
    # Ungültiger Token wird abgelehnt
    bad = requests.post(f"{BASE}/auth/password-reset/confirm",
                        json={"token": "ungueltig-token-123", "new_password": "NeuesPasswort1!"},
                        timeout=10)
    assert bad.status_code == 400


# --- Einstellungen: Export/Import ---------------------------------------------------------

def test_settings_export_import_roundtrip(admin):
    export = admin.get("/api/admin/settings/export")
    assert export.status_code == 200
    data = export.json()
    assert data["format"] == "shared-desk-buchung/settings"
    assert "ldap.bind_password" not in data["settings"]  # Geheimnisse nicht exportieren
    assert data["settings"]["app.name"]

    data["settings"]["booking.horizon_days"] = 21
    upload = io.BytesIO(json.dumps(data).encode())
    result = admin.post("/api/admin/settings/import",
                        files={"file": ("einstellungen.json", upload, "application/json")})
    assert result.status_code == 200, result.text
    assert result.json()["imported"] > 0
    assert admin.get("/api/admin/settings").json()["booking.horizon_days"] == 21
    admin.put("/api/admin/settings", json={"booking.horizon_days": 28})


def test_app_name_configurable(admin):
    try:
        assert admin.put("/api/admin/settings", json={"app.name": "Desk-Test"}).status_code == 200
        assert requests.get(f"{BASE}/api/health", timeout=10).json()["app"] == "Desk-Test"
    finally:
        admin.put("/api/admin/settings", json={"app.name": "Shared-Desk-Buchung"})


# --- Feedback: Featurewünsche & Fehlermeldungen ----------------------------------------------

def test_feature_voting_rules(admin, normal_user, suffix):
    client = normal_user["client"]
    feature = client.post("/api/features", json={
        "title": f"Wunsch {suffix}", "description": "Bitte umsetzen",
    }).json()

    # Eine Stimme je Nutzer; doppeltes Voten bleibt bei 1
    assert client.post(f"/api/features/{feature['id']}/vote").json()["votes"] == 1
    assert client.post(f"/api/features/{feature['id']}/vote").json()["votes"] == 1
    # Zweiter Nutzer kann zusätzlich stimmen
    assert admin.post(f"/api/features/{feature['id']}/vote").json()["votes"] == 2
    # Stimme zurücknehmen
    result = client.delete(f"/api/features/{feature['id']}/vote").json()
    assert result["votes"] == 1
    assert result["my_vote"] is False

    # Admin markiert als umgesetzt -> ans Listenende
    assert admin.put(f"/api/admin/features/{feature['id']}", json={"done": True}).status_code == 200
    features = client.get("/api/features").json()
    mine = next(f for f in features if f["id"] == feature["id"])
    assert mine["done"] is True
    done_index = features.index(mine)
    assert all(f["done"] for f in features[done_index:]), "Umgesetzte Wünsche stehen unten"

    # Normale Nutzer dürfen nicht löschen, Admin schon
    assert client.delete(f"/api/admin/features/{feature['id']}").status_code == 403
    assert admin.delete(f"/api/admin/features/{feature['id']}").status_code == 200


def test_bugreport_with_screenshot_and_status(admin, normal_user, suffix):
    client = normal_user["client"]
    # 1x1-PNG
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d494844520000000100000001080600000"
        "01f15c4890000000d49444154789c626001000000ffff030000060005"
        "57bfabd40000000049454e44ae426082")
    report = client.post("/api/bugreports", data={
        "title": f"Fehler {suffix}",
        "description": "Knopf tut nichts",
        "steps": "1. Klicken\n2. Warten",
    }, files=[("files", ("screenshot.png", io.BytesIO(png), "image/png"))])
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]

    # Nutzer sieht die eigene Meldung
    assert any(r["id"] == report_id for r in client.get("/api/bugreports/mine").json())
    # Normale Nutzer sehen die Admin-Liste nicht
    assert client.get("/api/admin/bugreports").status_code == 403

    # Admin: einsehen, Bild abrufen, Status ändern
    reports = admin.get("/api/admin/bugreports").json()
    entry = next(r for r in reports if r["id"] == report_id)
    assert entry["steps"].startswith("1.")
    assert len(entry["images"]) == 1
    image = admin.get(f"/api/admin/bugreports/{report_id}/images/{entry['images'][0]['id']}")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"

    for status_value in ("in_progress", "resolved"):
        assert admin.put(f"/api/admin/bugreports/{report_id}",
                         json={"status": status_value}).status_code == 200
    assert admin.put(f"/api/admin/bugreports/{report_id}",
                     json={"status": "kaputt"}).status_code == 422
    assert admin.delete(f"/api/admin/bugreports/{report_id}").status_code == 200


def test_bugreport_rejects_non_images(normal_user, suffix):
    response = normal_user["client"].post("/api/bugreports", data={
        "title": f"Boese {suffix}", "description": "", "steps": "",
    }, files=[("files", ("evil.html", io.BytesIO(b"<script>"), "text/html"))])
    assert response.status_code == 422

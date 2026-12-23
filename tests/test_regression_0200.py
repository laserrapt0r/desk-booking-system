"""Änderungen 0.20.0: Buchungsübersicht, überschnittene Zimmerwände, Objekt Aufzug."""
from test_bookings import in_days


def test_buchungsuebersicht_nennt_alle_angaben(admin, normal_user, test_room):
    tisch = test_room["desks"][0]
    tag = in_days(1)
    extern = admin.post("/api/bookings", json={
        "desk_id": tisch["id"], "date": tag, "full_day": False, "start_hour": 9, "end_hour": 11, "external_name": "Gast Übersicht"})
    assert extern.status_code == 201, extern.text
    storniert = admin.post("/api/bookings", json={
        "desk_id": tisch["id"], "date": tag, "full_day": False, "start_hour": 12, "end_hour": 14})
    assert storniert.status_code == 201, storniert.text
    assert admin.delete(f"/api/bookings/{storniert.json()['id']}").ok
    zeilen = {b["id"]: b for b in admin.get(f"/api/admin/bookings?start={tag}&end={tag}").json()["bookings"]}
    zeile, weg = zeilen[extern.json()["id"]], zeilen[storniert.json()["id"]]
    ich = admin.get("/api/me").json()["user"]["display_name"]
    assert (zeile["booked_for"], zeile["booked_by"], zeile["status"]) == ("Gast Übersicht", ich, "active")
    assert (weg["booked_for"], weg["booked_by"], weg["status"]) == (ich, ich, "cancelled")
    assert zeile["desk_name"] == tisch["name"] and zeile["area_number"] == test_room["room_number"]
    assert zeile["start"] == f"{tag}T09:00:00" and zeile["is_full_day"] is False
    assert set(zeile) == {"id", "start", "end", "is_full_day", "status", "desk_name", "area_name",
                          "area_number", "zimmer", "booked_for", "booked_by", "timezone", "can_cancel"}


def test_ueberschnittene_waende_und_aufzug(admin, test_room):
    def speichern(punkte):
        zimmer = {"id": "z", "type": "room", "x": 0, "y": 0, "w": 600, "h": 400, "room_number": "X1",
                  "points": [{"x": x, "y": y} for x, y in punkte]}
        aufzug = {"id": "a", "type": "elevator", "x": 700, "y": 0, "w": 160, "h": 180}
        return admin.put(f"/api/admin/rooms/{test_room['id']}/draft", json={
            "layout": {"width": 1000, "height": 600, "elements": [zimmer, aufzug]}, "desks": [], "room_params": {}})
    r = speichern([(0, 0), (600, 400), (600, 0), (0, 400)])
    assert r.status_code == 422 and "Die Wände von Zimmer 'X1' überschneiden sich." in r.text
    r = speichern([(0, 0), (600, 0), (600, 400), (0, 400)])
    assert r.status_code == 200, r.text

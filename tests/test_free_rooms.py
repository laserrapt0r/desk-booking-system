"""Tests: Liste freier Zimmer (/api/free-rooms) inkl. Filterung nach Eigenschaften."""
from datetime import date, timedelta


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def zimmer_entry(payload, test_room):
    """Sucht den Eintrag des Test-Zimmers in der Antwort."""
    return next(
        (r for r in payload["rooms"] if r["area_number"] == test_room["room_number"]),
        None,
    )


def test_free_rooms_basic_and_booking_reduces(admin, test_room):
    day = in_days(20)
    data = admin.get(f"/api/free-rooms?date={day}").json()
    entry = zimmer_entry(data, test_room)
    assert entry is not None
    assert entry["desks_total"] == 2
    assert entry["desks_free"] == 2

    # Eine Buchung reduziert die freien Tische
    desk = test_room["desks"][0]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": day, "full_day": True,
    }).json()
    entry = zimmer_entry(admin.get(f"/api/free-rooms?date={day}").json(), test_room)
    assert entry["desks_free"] == 1
    assert all(d["id"] != desk["id"] for d in entry["free_desks"])

    # Beide Tische gebucht -> Zimmer erscheint nicht mehr
    booking2 = admin.post("/api/bookings", json={
        "desk_id": test_room["desks"][1]["id"], "date": day, "full_day": True,
    }).json()
    assert zimmer_entry(admin.get(f"/api/free-rooms?date={day}").json(), test_room) is None
    admin.delete(f"/api/bookings/{booking['id']}")
    admin.delete(f"/api/bookings/{booking2['id']}")


def test_free_rooms_hour_window(admin, test_room):
    day = in_days(21)
    desk = test_room["desks"][0]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 9, "end_hour": 12,
    }).json()
    # Nachmittags ist der Tisch wieder frei
    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&start_hour=13&end_hour=15").json(), test_room)
    assert entry["desks_free"] == 2
    # Im belegten Fenster ist nur noch ein Tisch frei
    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&start_hour=10&end_hour=11").json(), test_room)
    assert entry["desks_free"] == 1
    admin.delete(f"/api/bookings/{booking['id']}")


def test_free_rooms_filter_by_properties(admin, test_room):
    """Filter: höhenverstellbar (bool) und Mindestanzahl Monitore (int)."""
    desks = [dict(d) for d in test_room["desks"]]
    desks[0]["params"] = {"Anzahl Bildschirme": "2", "Höhenverstellbar": "true"}
    desks[1]["params"] = {"Anzahl Bildschirme": "1", "Höhenverstellbar": "false"}
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    day = in_days(22)

    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&filter=Anzahl Bildschirme%3D2").json(), test_room)
    assert entry is not None
    assert [d["name"] for d in entry["free_desks"]] == [desks[0]["name"]]

    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&filter=Höhenverstellbar").json(), test_room)
    assert [d["name"] for d in entry["free_desks"]] == [desks[0]["name"]]

    # Mindestwert 1 trifft beide Tische
    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&filter=Anzahl Bildschirme%3D1").json(), test_room)
    assert entry["desks_free"] == 2

    # Kombination, die kein Tisch erfüllt
    entry = zimmer_entry(
        admin.get(f"/api/free-rooms?date={day}&filter=Anzahl Bildschirme%3D2&filter=Höhenverstellbar%3Dfalse").json(),
        test_room)
    assert entry is None


def test_free_rooms_unknown_filter_rejected(admin):
    response = admin.get(f"/api/free-rooms?date={in_days(23)}&filter=GibtEsNicht%3D1")
    assert response.status_code == 422


def test_free_rooms_requires_login():
    import requests

    from conftest import BASE

    assert requests.get(f"{BASE}/api/free-rooms?date={in_days(24)}", timeout=10).status_code == 401

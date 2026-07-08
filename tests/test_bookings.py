"""Tests: Buchen (Tag/Stunden), Konflikte, Horizont, Dritte, Meine Buchungen, Storno."""
from datetime import date, timedelta

from conftest import Client


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_daily_booking_limits(admin, test_room):
    """Tageslimits (Version 0.14): eigene Buchungen und Buchungen für andere
    Personen (intern+extern zusammen) pro Tag; 0 = unbegrenzt (Suiten-Standard)."""
    desks = test_room["desks"]
    day = in_days(4)
    try:
        assert admin.put("/api/admin/settings", json={
            "booking.limit_self_per_day": 1,
            "booking.limit_others_per_day": 2,
        }).status_code == 200
        # Eigene Buchungen: die erste geht, die zweite (anderer Tisch) nicht
        first = admin.post("/api/bookings", json={"desk_id": desks[0]["id"], "date": day, "full_day": True})
        assert first.status_code == 201, first.text
        second = admin.post("/api/bookings", json={"desk_id": desks[1]["id"], "date": day, "full_day": True})
        assert second.status_code == 422
        assert "Tageslimit" in second.json()["detail"]
        # Anderer Tag ist unabhängig
        other_day = admin.post("/api/bookings", json={"desk_id": desks[1]["id"], "date": in_days(5), "full_day": True})
        assert other_day.status_code == 201, other_day.text
        # Buchungen für andere (extern zählt mit): 2 erlaubt, die dritte nicht
        for i, hours in enumerate([(6, 8), (8, 10)]):
            r = admin.post("/api/bookings", json={
                "desk_id": desks[1]["id"], "date": day, "full_day": False,
                "start_hour": hours[0], "end_hour": hours[1], "external_name": f"Gast {i}",
            })
            assert r.status_code == 201, r.text
        third = admin.post("/api/bookings", json={
            "desk_id": desks[1]["id"], "date": day, "full_day": False,
            "start_hour": 10, "end_hour": 12, "external_name": "Gast 3",
        })
        assert third.status_code == 422
        assert "andere Personen" in third.json()["detail"]
    finally:
        assert admin.put("/api/admin/settings", json={
            "booking.limit_self_per_day": 0,
            "booking.limit_others_per_day": 0,
        }).status_code == 200


def test_book_full_day_and_conflict(admin, test_room):
    desk = test_room["desks"][0]
    day = in_days(3)
    response = admin.post("/api/bookings", json={"desk_id": desk["id"], "date": day, "full_day": True})
    assert response.status_code == 201, response.text
    booking = response.json()
    assert booking["is_full_day"] is True
    assert booking["booked_for"] == "Administrator"
    # Bereich (Gang) und Zimmer, in dem der Schreibtisch steht
    assert booking["room_number"] == test_room["room_number"]
    zimmer = next(e for e in test_room["layout"]["elements"] if e["type"] == "room")
    assert booking["zimmer"] == zimmer["room_number"]

    # Ganztags-Konflikt
    assert admin.post(
        "/api/bookings", json={"desk_id": desk["id"], "date": day, "full_day": True}
    ).status_code == 409
    # Stunden-Konflikt am selben Tag
    assert admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 9, "end_hour": 11},
    ).status_code == 409


def test_book_hourly_no_overlap(admin, test_room):
    desk = test_room["desks"][1]
    day = in_days(4)
    first = admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 8, "end_hour": 10},
    )
    assert first.status_code == 201
    # Angrenzende Buchung (10-12 Uhr) ist erlaubt
    second = admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 10, "end_hour": 12},
    )
    assert second.status_code == 201
    # Überlappung (11-13 Uhr) nicht
    assert admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 11, "end_hour": 13},
    ).status_code == 409


def test_booking_window_and_horizon(admin, test_room):
    desk = test_room["desks"][0]
    # Außerhalb des Buchungszeitfensters (6-20 Uhr)
    assert admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": in_days(5), "full_day": False, "start_hour": 4, "end_hour": 6},
    ).status_code == 422
    # Jenseits des Horizonts (30 Tage)
    assert admin.post(
        "/api/bookings", json={"desk_id": desk["id"], "date": in_days(60), "full_day": True}
    ).status_code == 422
    # Vergangenheit
    assert admin.post(
        "/api/bookings", json={"desk_id": desk["id"], "date": in_days(-2), "full_day": True}
    ).status_code == 422
    # Ende vor Beginn (Validierung)
    assert admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": in_days(5), "full_day": False, "start_hour": 12, "end_hour": 10},
    ).status_code == 422


def test_book_for_external_and_ad_user(admin, normal_user, test_room):
    desk = test_room["desks"][1]
    # Admin (booking.others) darf für Externe buchen
    response = admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": in_days(6), "full_day": True, "external_name": "Gast Extern"},
    )
    assert response.status_code == 201
    assert response.json()["booked_for"] == "Gast Extern"

    # ... und für einen anderen (lokalen) Benutzer
    response = admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": in_days(7), "full_day": True,
              "for_username": normal_user["user"]["username"]},
    )
    assert response.status_code == 201
    assert response.json()["booked_for"] == normal_user["user"]["display_name"]

    # Normaler Benutzer ohne booking.others darf das nicht
    assert normal_user["client"].post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": in_days(8), "full_day": True, "external_name": "X"},
    ).status_code == 403


def test_my_bookings_and_cancel(normal_user, test_room):
    client = normal_user["client"]
    desk = test_room["desks"][0]
    created = client.post(
        "/api/bookings", json={"desk_id": desk["id"], "date": in_days(9), "full_day": True}
    ).json()

    mine = client.get("/api/bookings/mine").json()["bookings"]
    assert any(b["id"] == created["id"] for b in mine)

    assert client.delete(f"/api/bookings/{created['id']}").status_code == 200
    mine = client.get("/api/bookings/mine").json()["bookings"]
    assert not any(b["id"] == created["id"] for b in mine)
    # Doppelt stornieren -> 404
    assert client.delete(f"/api/bookings/{created['id']}").status_code == 404


def test_cannot_cancel_foreign_booking(admin, normal_user, test_room):
    desk = test_room["desks"][0]
    booking = admin.post(
        "/api/bookings", json={"desk_id": desk["id"], "date": in_days(10), "full_day": True}
    ).json()
    assert normal_user["client"].delete(f"/api/bookings/{booking['id']}").status_code == 403
    assert admin.delete(f"/api/bookings/{booking['id']}").status_code == 200


def test_availability_shows_bookings(admin, test_room):
    desk = test_room["desks"][0]
    day = in_days(11)
    booking = admin.post(
        "/api/bookings",
        json={"desk_id": desk["id"], "date": day, "full_day": False, "start_hour": 9, "end_hour": 12},
    ).json()
    data = admin.get(f"/api/availability?date={day}&room_id={test_room['id']}").json()
    entries = data["bookings"][str(desk["id"])]
    assert any(e["id"] == booking["id"] and e["can_cancel"] for e in entries)
    assert entries[0]["booked_for"] == "Administrator"


def test_history_setting_controls_past_view(admin, test_room):
    yesterday = in_days(-1)
    assert admin.put("/api/admin/settings", json={"booking.history_enabled": False}).status_code == 200
    assert admin.get(f"/api/availability?date={yesterday}").status_code == 422
    assert admin.put("/api/admin/settings", json={"booking.history_enabled": True}).status_code == 200
    assert admin.get(f"/api/availability?date={yesterday}").status_code == 200
    admin.put("/api/admin/settings", json={"booking.history_enabled": False})


def test_show_booker_setting(admin, normal_user, test_room):
    desk = test_room["desks"][1]
    day = in_days(12)
    admin.post("/api/bookings", json={"desk_id": desk["id"], "date": day, "full_day": True})
    try:
        assert admin.put("/api/admin/settings", json={"booking.show_booker": False}).status_code == 200
        data = normal_user["client"].get(f"/api/availability?date={day}&room_id={test_room['id']}").json()
        entry = data["bookings"][str(desk["id"])][0]
        assert entry["booked_for"] is None  # Name verborgen
        assert entry["id"] is None          # fremde Buchung: keine Storno-Möglichkeit
    finally:
        admin.put("/api/admin/settings", json={"booking.show_booker": True})


def test_user_search_requires_permission(admin, normal_user):
    assert normal_user["client"].get("/api/users/search?q=admin").status_code == 403
    results = admin.get("/api/users/search?q=admin").json()
    assert any(u["username"] == "admin" for u in results)


def test_admin_bookings_overview_and_cancel(admin, normal_user, test_room):
    """Admin-Übersicht: alle Buchungen aller Personen, Datumsspanne, Aufheben."""
    desk = test_room["desks"][0]
    booking = normal_user["client"].post(
        "/api/bookings", json={"desk_id": desk["id"], "date": in_days(14), "full_day": True}
    ).json()
    start = in_days(0)
    end = in_days(20)

    data = admin.get(f"/api/admin/bookings?start={start}&end={end}").json()
    assert data["retention_days"] == 30
    entry = next(b for b in data["bookings"] if b["id"] == booking["id"])
    assert entry["status"] == "active"
    assert entry["booked_for"] == normal_user["user"]["display_name"]

    # Normale Benutzer haben keinen Zugriff auf die Übersicht
    assert normal_user["client"].get(
        f"/api/admin/bookings?start={start}&end={end}"
    ).status_code == 403
    # Ende vor Beginn wird abgelehnt
    assert admin.get(f"/api/admin/bookings?start={end}&end={start}").status_code == 422

    # Admin darf fremde Buchungen aufheben; die Übersicht zeigt sie als storniert
    assert admin.delete(f"/api/bookings/{booking['id']}").status_code == 200
    data = admin.get(f"/api/admin/bookings?start={start}&end={end}").json()
    entry = next(b for b in data["bookings"] if b["id"] == booking["id"])
    assert entry["status"] == "cancelled"


def test_daily_mode_can_be_disabled(admin, test_room):
    desk = test_room["desks"][0]
    try:
        assert admin.put("/api/admin/settings", json={"booking.allow_daily": False}).status_code == 200
        assert admin.post(
            "/api/bookings", json={"desk_id": desk["id"], "date": in_days(13), "full_day": True}
        ).status_code == 422
    finally:
        admin.put("/api/admin/settings", json={"booking.allow_daily": True})

"""Tests: Raum-CRUD, grafischer Editor (Layout), Parameterwerte, Export/Import."""
import io
import json
from datetime import date, timedelta

from conftest import BASE


def in_days(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_room_crud(admin, suffix):
    created = admin.post("/api/admin/rooms", json={
        "name": f"Raum {suffix}", "room_number": f"R-{suffix}", "description": "Testraum",
    })
    assert created.status_code == 201
    room = created.json()
    assert room["layout"]["width"] == 1000

    # Doppelte Raumnummer
    assert admin.post("/api/admin/rooms", json={
        "name": "X", "room_number": f"R-{suffix}",
    }).status_code == 409

    # Umbenennen + deaktivieren
    updated = admin.put(f"/api/admin/rooms/{room['id']}", json={
        "name": f"Raum {suffix} neu", "room_number": f"R-{suffix}",
        "description": "", "is_active": False,
    }).json()
    assert updated["name"].endswith("neu")
    assert updated["is_active"] is False

    # Inaktiver Raum erscheint nicht in der Buchungsansicht
    rooms = admin.get("/api/rooms").json()
    assert not any(r["id"] == room["id"] for r in rooms)

    assert admin.delete(f"/api/admin/rooms/{room['id']}").status_code == 200


def test_seeded_corridors_exist(admin):
    rooms = admin.get("/api/rooms").json()
    numbers = {r["room_number"]: r for r in rooms}
    assert "G1" in numbers and "G2" in numbers, "Vorkonfigurierte Gänge fehlen"
    for room in (numbers["G1"], numbers["G2"]):
        assert len(room["desks"]) >= 8
        types = {e["type"] for e in room["layout"]["elements"]}
        assert "corridor" in types  # Gang-Zone
        assert "cabinet" in types   # Schränke
        assert "door" in types      # Tür


def test_editor_layout_save(admin, test_room, suffix):
    room_id = test_room["id"]
    layout = test_room["layout"]
    # Objekt mit Farbe hinzufügen (Schrank), Tisch verschieben/drehen, neuen Tisch anlegen
    layout["elements"].append({
        "id": "schrank-1", "type": "cabinet", "x": 500, "y": 300, "w": 120, "h": 45,
        "rotation": 0, "text": "Schrank", "color": "#123456",
    })
    desks = [dict(d) for d in test_room["desks"]]
    desks[0].update({"x": 250, "rotation": 90, "color": "#ff8800"})
    desks.append({"id": None, "name": f"T-{suffix}-03", "x": 500, "y": 100, "w": 120, "h": 70,
                  "rotation": 0, "color": "#00ff00", "is_active": True,
                  "params": {"Anzahl Bildschirme": "2"}})
    saved = admin.put(f"/api/admin/rooms/{room_id}/layout", json={
        "layout": layout, "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    data = saved.json()
    assert any(e["type"] == "cabinet" and e["color"] == "#123456" for e in data["layout"]["elements"])
    by_name = {d["name"]: d for d in data["desks"]}
    assert by_name[desks[0]["name"]]["rotation"] == 90
    assert by_name[desks[0]["name"]]["color"] == "#ff8800"
    assert by_name[f"T-{suffix}-03"]["params"]["Anzahl Bildschirme"] == "2"

    # Doppelte Tischnamen werden abgelehnt
    dup = [dict(d) for d in data["desks"]]
    dup[1]["name"] = dup[0]["name"]
    assert admin.put(f"/api/admin/rooms/{room_id}/layout", json={
        "layout": layout, "desks": dup, "room_params": {},
    }).status_code == 422


def test_desk_with_bookings_deactivated_not_deleted(admin, test_room):
    desk = test_room["desks"][0]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(14), "full_day": True,
    }).json()
    # Tisch aus dem Layout entfernen -> wird deaktiviert statt gelöscht
    remaining = [dict(d) for d in test_room["desks"] if d["id"] != desk["id"]]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": remaining, "room_params": {},
    }).json()
    assert saved["notices"], "Hinweis über Deaktivierung erwartet"
    by_name = {d["name"]: d for d in saved["desks"]}
    assert by_name[desk["name"]]["is_active"] is False
    admin.delete(f"/api/bookings/{booking['id']}")


def test_room_delete_blocked_with_future_bookings(admin, test_room):
    desk = test_room["desks"][1]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(15), "full_day": True,
    }).json()
    assert admin.delete(f"/api/admin/rooms/{test_room['id']}").status_code == 409
    admin.delete(f"/api/bookings/{booking['id']}")


def test_export_import_roundtrip(admin, suffix):
    response = admin.get("/api/admin/export")
    assert response.status_code == 200
    assert "attachment" in response.headers.get("content-disposition", "")
    data = response.json()
    assert data["format"] == "shared-desk-buchung/rooms"
    assert data["version"] == 1
    assert len(data["rooms"]) >= 2

    # Neuen Raum über Import anlegen
    data["rooms"].append({
        "name": f"Importraum {suffix}", "room_number": f"IMP-{suffix}",
        "description": "aus Import", "is_active": True,
        "layout": {"width": 600, "height": 400, "elements": [
            {"id": "e1", "type": "wall", "x": 0, "y": 0, "w": 600, "h": 10,
             "rotation": 0, "text": "", "color": "#333333"},
        ]},
        "desks": [{"name": f"IMP-{suffix}-01", "x": 50, "y": 50, "w": 120, "h": 70,
                   "rotation": 0, "color": "#d9c8a9", "is_active": True,
                   "params": {"Dockingstation": "true"}}],
        "params": {},
    })
    upload = io.BytesIO(json.dumps(data).encode())
    result = admin.post("/api/admin/import", files={"file": ("export.json", upload, "application/json")})
    assert result.status_code == 200, result.text
    stats = result.json()["stats"]
    assert stats["rooms_created"] == 1
    assert stats["desks_created"] == 1

    imported = next(r for r in admin.get("/api/admin/rooms").json()
                    if r["room_number"] == f"IMP-{suffix}")
    detail = admin.get(f"/api/admin/rooms/{imported['id']}").json()
    assert detail["desks"][0]["params"]["Dockingstation"] == "true"
    admin.delete(f"/api/admin/rooms/{imported['id']}")


def test_import_rejects_invalid_files(admin):
    bad = io.BytesIO(b"kein json {")
    assert admin.post("/api/admin/import",
                      files={"file": ("x.json", bad, "application/json")}).status_code == 422
    wrong_format = io.BytesIO(json.dumps({"format": "anderes/format", "version": 1}).encode())
    response = admin.post("/api/admin/import",
                          files={"file": ("x.json", wrong_format, "application/json")})
    assert response.status_code == 422
    assert "Format" in response.json()["detail"]

"""Tests: Raum-CRUD, grafischer Editor (Layout), Parameterwerte, Export/Import."""
import io
import json
from datetime import date, timedelta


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
        elements = room["layout"]["elements"]
        zimmer = [e for e in elements if e["type"] == "room"]
        corridors = [e for e in elements if e["type"] == "corridor"]
        doors = [e for e in elements if e["type"] == "door"]
        lockers = [e for e in elements if e["type"] == "locker"]
        # 14 Zimmer (7 gegenüber 7), Flur als Polylinie, Türen je Zimmer,
        # KEINE Spinde in der Voreinstellung
        assert len(zimmer) == 14
        assert len({z["y"] for z in zimmer}) == 2  # zwei gegenüberliegende Reihen
        assert corridors and len(corridors[0]["points"]) >= 2
        assert len(doors) >= 14
        assert len(lockers) == 0
        # Zimmer mit 2 oder 4 Tischen; Tische links und rechts gegenüber (90°/270°)
        assert len(room["desks"]) == 7 * 2 + 7 * 4  # 42 je Gang
        sizes = set()
        for z in zimmer:
            inside = [d for d in room["desks"]
                      if z["x"] <= d["x"] + d["w"] / 2 <= z["x"] + z["w"]
                      and z["y"] <= d["y"] + d["h"] / 2 <= z["y"] + z["h"]]
            assert len(inside) in (2, 4), f"Zimmer {z['text']} hat {len(inside)} Tische"
            sizes.add(len(inside))
            rotations = {d["rotation"] for d in inside}
            assert rotations == {90, 270}, f"Zimmer {z['text']}: Tische nicht links/rechts gegenüber"
            # links/rechts: die Tisch-Mittelpunkte liegen in beiden Zimmerhälften
            mid = z["x"] + z["w"] / 2
            assert any(d["x"] + d["w"] / 2 < mid for d in inside)
            assert any(d["x"] + d["w"] / 2 > mid for d in inside)
        assert sizes == {2, 4}, "Es soll Zimmer mit zwei UND mit vier Tischen geben"


def test_editor_layout_save(admin, test_room, suffix):
    room_id = test_room["id"]
    layout = test_room["layout"]
    # Objekt mit Farbe hinzufügen (Schrank), Tisch verschieben/drehen, neuen Tisch anlegen
    layout["elements"].append({
        "id": "schrank-1", "type": "cabinet", "x": 500, "y": 300, "w": 120, "h": 45,
        "rotation": 0, "text": "Schrank", "color": "#123456",
    })
    desks = [dict(d) for d in test_room["desks"]]
    desks[0].update({"x": 80, "rotation": 90, "color": "#ff8800"})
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


def test_inactive_desk_visible_but_flagged(admin, test_room):
    """Deaktivierte (nicht buchbare) Tische werden im Buchungsplan angezeigt:
    /api/rooms liefert sie mit is_active=false; Buchung wird abgelehnt."""
    room_id = test_room["id"]
    desks = [dict(d) for d in test_room["desks"]]
    desks[1]["is_active"] = False
    saved = admin.put(f"/api/admin/rooms/{room_id}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    rooms = admin.get("/api/rooms").json()
    mine = next(r for r in rooms if r["id"] == room_id)
    by_name = {d["name"]: d for d in mine["desks"]}
    assert by_name[desks[0]["name"]]["is_active"] is True
    assert by_name[desks[1]["name"]]["is_active"] is False, "inaktiver Tisch muss mitgeliefert werden"
    # Auch der Admin-Endpunkt (Datenquelle des Editors) liefert inaktive Tische:
    # sie werden im Editor grau dargestellt und muessen erhalten bleiben
    detail = admin.get(f"/api/admin/rooms/{room_id}").json()
    admin_names = {d["name"]: d["is_active"] for d in detail["desks"]}
    assert admin_names[desks[1]["name"]] is False
    # Buchungsversuch auf den inaktiven Tisch wird serverseitig abgelehnt
    inactive_id = by_name[desks[1]["name"]]["id"]
    from datetime import date, timedelta
    day = (date.today() + timedelta(days=1)).isoformat()
    response = admin.post("/api/bookings", json={
        "desk_id": inactive_id, "date": day, "full_day": True,
    })
    assert response.status_code in (404, 422), response.text


def test_layout_corner_angles_roundtrip(admin, test_room):
    """Fest vorgegebene Eckwinkel (Editor: Winkel-Fensterchen an Zimmerecken)
    überstehen das Speichern des Layouts – das Schema-Feld corner_angles darf
    beim Validieren nicht verworfen werden."""
    room_id = test_room["id"]
    room = admin.get(f"/api/admin/rooms/{room_id}").json()
    zimmer = [e for e in room["layout"]["elements"] if e["type"] == "room"]
    assert zimmer, "Testraum ohne Zimmer-Element"
    zimmer[0]["corner_angles"] = {"0": 60.0, "2": 135.5}
    saved = admin.put(f"/api/admin/rooms/{room_id}/layout", json={
        "layout": room["layout"], "desks": room["desks"], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    gespeichert = [e for e in saved.json()["layout"]["elements"] if e["type"] == "room"]
    assert gespeichert[0]["corner_angles"] == {"0": 60.0, "2": 135.5}


def test_apply_room_text_styles(admin, test_room):
    """Standard-Schriftbild (Administration > Objekte) auf alle Zimmer eines
    Bereichs anwenden: schreibt editor.room_text_styles in jedes Zimmer-Element."""
    room_id = test_room["id"]
    styles = {
        "name": {"font_size": 22, "color": "#112233", "bold": False, "italic": True},
        "number": {"font_size": 10, "color": "#445566", "bold": True, "italic": False},
        "area": {"font_size": 9, "color": "#778899", "bold": False, "italic": False},
    }
    assert admin.put("/api/admin/settings",
                     json={"editor.room_text_styles": styles}).status_code == 200
    try:
        applied = admin.post(f"/api/admin/rooms/{room_id}/apply-room-text-styles")
        assert applied.status_code == 200, applied.text
        assert applied.json()["updated"] == 1  # ein Zimmer-Element im Testraum
        room = admin.get(f"/api/admin/rooms/{room_id}").json()
        zimmer = [e for e in room["layout"]["elements"] if e["type"] == "room"]
        assert zimmer and zimmer[0]["text_styles"]["name"]["font_size"] == 22
        assert zimmer[0]["text_styles"]["name"]["italic"] is True
        assert zimmer[0]["text_styles"]["number"]["color"] == "#445566"
        # Schriftbild uebersteht das erneute Speichern des Layouts (Schema-Feld)
        saved = admin.put(f"/api/admin/rooms/{room_id}/layout", json={
            "layout": room["layout"], "desks": room["desks"], "room_params": {},
        })
        assert saved.status_code == 200, saved.text
        zimmer = [e for e in saved.json()["layout"]["elements"] if e["type"] == "room"]
        assert zimmer[0]["text_styles"]["area"]["font_size"] == 9
    finally:
        # Standardwerte wiederherstellen
        admin.put("/api/admin/settings", json={"editor.room_text_styles": {
            "name": {"font_size": 15, "color": "#334155", "bold": True, "italic": False},
            "number": {"font_size": 13, "color": "#1d4ed8", "bold": True, "italic": False},
            "area": {"font_size": 12, "color": "#64748b", "bold": False, "italic": False},
        }})


def test_desk_outside_room_rejected(admin, test_room):
    """Platzierungsregel: Schreibtische müssen innerhalb eines Zimmers liegen."""
    desks = [dict(d) for d in test_room["desks"]]
    desks[0].update({"x": 760, "y": 450})  # außerhalb des Zimmers (40..740 / 40..440)
    response = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert response.status_code == 422
    assert "außerhalb" in response.json()["detail"]


def test_overlapping_furniture_rejected(admin, test_room):
    """Platzierungsregel: Einrichtungsobjekte dürfen sich nicht überlappen."""
    desks = [dict(d) for d in test_room["desks"]]
    desks[1].update({"x": desks[0]["x"] + 20, "y": desks[0]["y"] + 10})  # überlappt Tisch 1
    response = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert response.status_code == 422
    assert "überlappt" in response.json()["detail"]

    # Auch Schrank-über-Tisch wird abgelehnt
    layout = dict(test_room["layout"])
    layout["elements"] = layout["elements"] + [{
        "id": "s1", "type": "cabinet", "x": test_room["desks"][0]["x"], "y": test_room["desks"][0]["y"],
        "w": 120, "h": 45, "rotation": 0, "text": "Schrank", "color": "#a16207",
    }]
    response = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert response.status_code == 422


def test_desk_without_any_room_rejected(admin, suffix):
    """Ohne Zimmer-Element können keine aktiven Schreibtische gespeichert werden."""
    room = admin.post("/api/admin/rooms", json={
        "name": f"Leer {suffix}", "room_number": f"L-{suffix}",
    }).json()
    response = admin.put(f"/api/admin/rooms/{room['id']}/layout", json={
        "layout": {"width": 600, "height": 400, "elements": []},
        "desks": [{"id": None, "name": "X-01", "x": 100, "y": 100, "w": 140, "h": 80,
                   "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}}],
        "room_params": {},
    })
    assert response.status_code == 422
    assert "Zimmer" in response.json()["detail"]
    admin.delete(f"/api/admin/rooms/{room['id']}")


def test_corridor_polyline_roundtrip(admin, test_room):
    """Flure als Polylinie (ums Eck) und Spind-Schränke werden gespeichert und exportiert."""
    layout = dict(test_room["layout"])
    layout["elements"] = layout["elements"] + [{
        "id": "flur1", "type": "corridor", "x": 0, "y": 0, "w": 0, "h": 150,
        "rotation": 0, "text": "Gang", "color": "#e5e7eb",
        "points": [{"x": 50, "y": 470}, {"x": 400, "y": 470}, {"x": 400, "y": 250}],
    }, {
        "id": "spind1", "type": "locker", "x": 600, "y": 460, "w": 120, "h": 50,
        "rotation": 0, "text": "Spinde", "color": "#94a3b8",
    }]
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": layout, "desks": [dict(d) for d in test_room["desks"]], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    corridor = next(e for e in saved.json()["layout"]["elements"] if e["type"] == "corridor")
    assert len(corridor["points"]) == 3  # Polylinie mit Ecke

    export = admin.get("/api/admin/export").json()
    assert export["version"] == 2
    exported_room = next(r for r in export["rooms"] if r["room_number"] == test_room["room_number"])
    exported_corridor = next(e for e in exported_room["layout"]["elements"] if e["type"] == "corridor")
    assert len(exported_corridor["points"]) == 3


def test_trapezoid_room_polygon_containment(admin, suffix):
    """Zimmer können trapezförmig sein (Polygon-Eckpunkte); die Platzierungsregel
    prüft dann Punkt-in-Polygon statt Hüllrechteck."""
    room = admin.post("/api/admin/rooms", json={
        "name": f"Trapez {suffix}", "room_number": f"TZ-{suffix}",
    }).json()
    # Trapez: oben breit (40..440), unten schmal (140..340)
    layout = {"width": 600, "height": 500, "elements": [{
        "id": "z1", "type": "room", "x": 40, "y": 40, "w": 400, "h": 400,
        "rotation": 0, "text": "Trapez", "color": "#f8fafc", "room_number": f"TZ-{suffix}.1",
        "points": [{"x": 40, "y": 40}, {"x": 440, "y": 40},
                   {"x": 340, "y": 440}, {"x": 140, "y": 440}],
    }]}
    inside = {"id": None, "name": f"TZ-{suffix}-01", "x": 170, "y": 200, "w": 140, "h": 80,
              "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}}
    saved = admin.put(f"/api/admin/rooms/{room['id']}/layout", json={
        "layout": layout, "desks": [inside], "room_params": {},
    })
    assert saved.status_code == 200, saved.text
    zimmer = next(e for e in saved.json()["layout"]["elements"] if e["type"] == "room")
    assert len(zimmer["points"]) == 4  # Polygonform bleibt erhalten

    # Tisch im Hüllrechteck, aber AUSSERHALB des Trapezes -> abgelehnt
    outside = {"id": None, "name": f"TZ-{suffix}-02", "x": 10, "y": 360, "w": 120, "h": 80,
               "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}}
    response = admin.put(f"/api/admin/rooms/{room['id']}/layout", json={
        "layout": layout, "desks": [inside, outside], "room_params": {},
    })
    assert response.status_code == 422
    assert "außerhalb" in response.json()["detail"]

    # Export enthält die Polygon-Eckpunkte
    export = admin.get("/api/admin/export").json()
    exported = next(r for r in export["rooms"] if r["room_number"] == f"TZ-{suffix}")
    zex = next(e for e in exported["layout"]["elements"] if e["type"] == "room")
    assert len(zex["points"]) == 4

    admin.delete(f"/api/admin/rooms/{room['id']}")


def test_import_v1_auto_creates_room(admin, suffix):
    """Alte Exporte (Version 1, ohne Zimmer) erhalten beim Import automatisch ein Zimmer."""
    import io
    import json as jsonlib

    data = {
        "format": "shared-desk-buchung/rooms", "version": 1,
        "parameters": [],
        "rooms": [{
            "name": f"Altbestand {suffix}", "room_number": f"V1-{suffix}",
            "description": "", "is_active": True,
            "layout": {"width": 800, "height": 500, "elements": []},
            "desks": [{"name": f"V1-{suffix}-01", "x": 100, "y": 100, "w": 140, "h": 80,
                       "rotation": 0, "color": "#d9c8a9", "is_active": True, "params": {}}],
            "params": {},
        }],
    }
    upload = io.BytesIO(jsonlib.dumps(data).encode())
    result = admin.post("/api/admin/import", files={"file": ("v1.json", upload, "application/json")})
    assert result.status_code == 200, result.text
    imported = next(r for r in admin.get("/api/admin/rooms").json()
                    if r["room_number"] == f"V1-{suffix}")
    detail = admin.get(f"/api/admin/rooms/{imported['id']}").json()
    assert any(e["type"] == "room" for e in detail["layout"]["elements"]), "Auto-Zimmer fehlt"
    admin.delete(f"/api/admin/rooms/{imported['id']}")


def test_desk_delete_requires_confirmation_and_removes_bookings(admin, test_room):
    """Tisch-Löschen mit heutigen/zukünftigen Buchungen: Warnung + Bestätigung;
    das Löschen entfernt alle verbundenen Buchungen."""
    desk = test_room["desks"][0]
    booking = admin.post("/api/bookings", json={
        "desk_id": desk["id"], "date": in_days(14), "full_day": True,
    }).json()
    remaining = [dict(d) for d in test_room["desks"] if d["id"] != desk["id"]]

    # Ohne Bestätigung: Warnmeldung (409)
    response = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": remaining, "room_params": {},
    })
    assert response.status_code == 409
    assert "BESTAETIGUNG_ERFORDERLICH" in response.json()["detail"]
    assert desk["name"] in response.json()["detail"]

    # Mit Bestätigung: Tisch UND Buchung werden gelöscht
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": remaining, "room_params": {},
        "confirm_desk_deletion": True,
    })
    assert saved.status_code == 200, saved.text
    assert desk["name"] not in [d["name"] for d in saved.json()["desks"]]
    mine = admin.get("/api/bookings/mine").json()["bookings"]
    assert not any(b["id"] == booking["id"] for b in mine), "Buchung muss mitgelöscht sein"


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
    assert data["version"] == 2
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


def test_import_alte_formatkennung(admin):
    """Bis 0.21.0 trug die Kennung einen Zusatz; solche Dateien bleiben importierbar."""
    for ziel, inhalt in (("import", {"version": 2, "rooms": []}), ("settings/import", {"settings": {}})):
        art = "rooms" if ziel == "import" else "settings"
        for kennung, status in ((f"shared-desk-buchung-alt/{art}", 200), (f"shared-desk-buchung/{art}", 200),
                                (f"anderes-alt/{art}", 422), ("shared-desk-buchung-alt/anderes", 422)):
            datei = io.BytesIO(json.dumps({"format": kennung, **inhalt}).encode())
            antwort = admin.post(f"/api/admin/{ziel}", files={"file": ("x.json", datei, "application/json")})
            assert antwort.status_code == status, (kennung, antwort.text)


def test_import_rejects_invalid_files(admin):
    bad = io.BytesIO(b"kein json {")
    assert admin.post("/api/admin/import",
                      files={"file": ("x.json", bad, "application/json")}).status_code == 422
    wrong_format = io.BytesIO(json.dumps({"format": "anderes/format", "version": 1}).encode())
    response = admin.post("/api/admin/import",
                          files={"file": ("x.json", wrong_format, "application/json")})
    assert response.status_code == 422
    assert "Format" in response.json()["detail"]


def test_import_stellt_ausstattung_wieder_her(admin, suffix):
    """Ein nach dem Export gesetztes Merkmal entfällt beim Zurückspielen; Merkmale, die die Datei nicht kennt, bleiben."""
    kennung = f"RUE-{suffix}"
    daten = {"format": "shared-desk-buchung/rooms", "version": 2,
             "parameters": [{"name": f"{n}-{suffix}", "applies_to": "both", "value_type": "bool"} for n in ("Alt", "Fremd")],
             "rooms": [{"name": kennung, "room_number": kennung, "params": {f"Alt-{suffix}": "true"},
                        "desks": [{"name": "T", "params": {f"Alt-{suffix}": "true", f"Fremd-{suffix}": "true"}}]}]}

    def importiere(inhalt):
        assert admin.post("/api/admin/import", files={"file": ("e.json", json.dumps(inhalt))}).ok

    importiere(daten)
    raum = next(r for r in admin.get("/api/admin/rooms").json() if r["room_number"] == kennung)
    try:
        daten["parameters"] = daten["parameters"][:1]
        daten["rooms"][0]["params"] = daten["rooms"][0]["desks"][0]["params"] = {}
        importiere(daten)
        neu = admin.get(f"/api/admin/rooms/{raum['id']}").json()
        assert neu["desks"][0]["params"] == {f"Fremd-{suffix}": "true"} and not neu["params"]
    finally:
        admin.delete(f"/api/admin/rooms/{raum['id']}")
        for p in admin.get("/api/admin/parameters").json():
            if p["name"].endswith(f"-{suffix}"):
                admin.delete(f"/api/admin/parameters/{p['id']}")

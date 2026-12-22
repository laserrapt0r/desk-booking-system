"""Prüfrunden 0.21.0: Fehler, die über die API nachstellbar sind (weitere: jobs_check.py)."""
import io
import json


def test_import_mit_doppelter_bereichskennung(admin, test_room):
    datei = admin.get("/api/admin/export").json()
    bereich = next(r for r in datei["rooms"] if r["room_number"] == test_room["room_number"])
    datei["rooms"] = [bereich, {**bereich, "desks": []}]
    r = admin.post("/api/admin/import", files={"file": ("k.json", io.BytesIO(json.dumps(datei).encode()))})
    assert r.status_code == 422 and test_room["room_number"] in r.text and "mehrfach" in r.text
    tische = admin.get(f"/api/admin/rooms/{test_room['id']}").json()["desks"]
    assert all(d["is_active"] for d in tische)

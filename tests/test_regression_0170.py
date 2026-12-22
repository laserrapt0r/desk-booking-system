"""Korrekturen 0.17.0: gleichzeitige Bearbeitung im Editor, Import-Hinweise, Suche."""
import json
from datetime import date, timedelta


def _plan(raum, **mehr):
    return {"layout": raum["layout"], "desks": raum["desks"], "room_params": {}, **mehr}


def test_editor_erkennt_fremde_aenderung(admin, test_room):
    """Wer auf einem alten Stand speichert, überschreibt fremde Arbeit nicht unbemerkt."""
    pfad = f"/api/admin/rooms/{test_room['id']}"
    alt = test_room["revision"]
    neu = admin.put(f"{pfad}/layout", json=_plan(test_room, base_revision=alt))
    assert neu.status_code == 200 and neu.json()["revision"] == alt + 1
    for ziel in ("layout", "draft"):
        r = admin.put(f"{pfad}/{ziel}", json=_plan(test_room, desks=[], base_revision=alt))
        assert r.status_code == 409 and r.json()["detail"].startswith("BEREICH_GEAENDERT"), r.text
    stand = admin.get(pfad).json()
    assert len(stand["desks"]) == 2 and stand["draft"] is None and stand["revision"] == alt + 1
    # Auch Entwurf speichern und verwerfen zählt; ohne Angabe wird bewusst überschrieben
    entwurf = admin.put(f"{pfad}/draft", json=_plan(test_room, base_revision=alt + 1))
    assert entwurf.json()["revision"] == alt + 2
    assert admin.delete(f"{pfad}/draft").ok
    assert admin.put(f"{pfad}/draft", json=_plan(test_room, base_revision=alt + 2)).status_code == 409
    assert admin.put(f"{pfad}/layout", json=_plan(test_room)).ok
    # Stammdaten ändern den Plan nicht
    stand = admin.get(pfad).json()
    assert admin.put(pfad, json={"name": "Neu", "room_number": test_room["room_number"]}).ok
    assert admin.get(pfad).json()["revision"] == stand["revision"]


def test_import_meldet_stornierungen(admin, normal_user, test_room):
    """Stornierte Buchungen einzelner Tische erscheinen in den Hinweisen; offene Editoren
    erkennen den Import."""
    export = admin.get("/api/admin/export").json()
    export["rooms"] = [r for r in export["rooms"] if r["room_number"] == test_room["room_number"]]
    tag = (date.today() + timedelta(days=6)).isoformat()

    def importieren():
        for tisch in test_room["desks"]:
            r = normal_user["client"].post("/api/bookings", json={"desk_id": tisch["id"], "date": tag})
            assert r.status_code in (201, 404, 409), r.text
        r = admin.post("/api/admin/import", files={"file": ("a.json", json.dumps(export), "application/json")})
        assert r.status_code == 200, r.text
        return " ".join(r.json()["warnings"])

    erster, zweiter = export["rooms"][0]["desks"]
    assert "storniert" not in importieren()
    erster["assigned_username"] = "admin"
    hinweise = importieren()
    assert f"'{erster['name']}' ist jetzt fest vergeben; 1 " in hinweise and zweiter["name"] not in hinweise
    zweiter["is_active"] = False
    assert f"'{zweiter['name']}' ist deaktiviert; 1 " in importieren()
    zweiter["is_active"] = True
    importieren()
    importieren()  # beide Tische belegt bzw. vergeben
    export["rooms"][0]["desks"].remove(zweiter)
    assert f"'{zweiter['name']}' fehlt im Import und wurde deaktiviert; 1 " in importieren()
    assert admin.get(f"/api/admin/rooms/{test_room['id']}").json()["revision"] > test_room["revision"]


def test_suche_ohne_platzhalter(admin, normal_user):
    """% und _ sind gewöhnliche Zeichen, keine Platzhalter."""
    for eingabe in ("%%", "__", "test%er", "testuser_"):
        assert admin.get("/api/users/search", params={"q": eingabe}).json() == [], eingabe
    name = normal_user["user"]["username"]
    assert [t["username"] for t in admin.get("/api/users/search", params={"q": name.upper()}).json()] == [name]


# --- Lücken, die ein Mutationstest gezeigt hat: Der Code war richtig, aber kein
# --- Test hätte einen Fehler an diesen Stellen bemerkt

def test_buchungshorizont_grenze(admin, test_room):
    """Der letzte Tag des Horizonts ist buchbar, der Tag danach nicht."""
    horizont = admin.get("/api/me").json()["settings"]["horizon_days"]
    for tage, status in ((horizont, 201), (horizont + 1, 422)):
        r = admin.post("/api/bookings", json={
            "desk_id": test_room["desks"][0]["id"], "date": (date.today() + timedelta(days=tage)).isoformat()})
        assert r.status_code == status, (tage, r.text)


def test_tisch_eines_anderen_bereichs(admin, test_room):
    """Über den Plan eines Bereichs lässt sich kein Tisch eines anderen ändern."""
    fremd = next(r for r in admin.get("/api/admin/rooms").json() if r["id"] != test_room["id"])
    tisch = admin.get(f"/api/admin/rooms/{fremd['id']}").json()["desks"][0]
    r = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json=_plan(
        test_room, desks=[{**test_room["desks"][0], "id": tisch["id"]}, test_room["desks"][1]]))
    assert r.status_code == 422 and "Ungültige Schreibtisch-ID" in r.text, r.text
    assert tisch in admin.get(f"/api/admin/rooms/{fremd['id']}").json()["desks"]


def test_feste_zuweisung_storniert_auch_externe(admin, normal_user, test_room):
    """Wird ein Tisch fest vergeben, entfallen Buchungen für Externe; die der Person bleiben."""
    tisch = test_room["desks"][0]
    name = normal_user["user"]["username"]
    ids = {}
    for tage, felder in ((5, {"external_name": "Gast"}), (6, {"for_username": name})):
        r = admin.post("/api/bookings", json={
            "desk_id": tisch["id"], "date": (date.today() + timedelta(days=tage)).isoformat(), **felder})
        assert r.status_code == 201, r.text
        ids[tage] = r.json()["id"]
    r = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json=_plan(
        test_room, desks=[{**tisch, "assigned_username": name}, test_room["desks"][1]]))
    assert r.ok and "1 Buchung(en) anderer Personen" in " ".join(r.json()["notices"]), r.text
    aktiv = {b["id"] for b in admin.get("/api/bookings/mine").json()["bookings"]}
    assert ids[5] not in aktiv and ids[6] in aktiv


def test_suche_ohne_deaktivierte(admin, normal_user):
    nutzer = normal_user["user"]
    assert admin.put(f"/api/admin/users/{nutzer['id']}", json={"is_active": False}).ok
    assert admin.get("/api/users/search", params={"q": nutzer["username"]}).json() == []

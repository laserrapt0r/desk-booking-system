"""Serienbuchungen (Rollenrecht, Vorschau, Feiertage, Storno), Kalenderdatei und -Abo, Auslastung."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from conftest import BASE

HEUTE = datetime.now(ZoneInfo("Europe/Berlin")).date()


def iso(tage):
    return (HEUTE + timedelta(days=tage)).isoformat()


def serie(client, tisch, ab=2, bis=16, **felder):
    return client.post("/api/bookings/series", json={
        "desk_id": tisch, "date": iso(ab), "until": iso(bis), "weekdays": [date.fromisoformat(iso(ab)).weekday()],
        "skip_holidays": False, **felder})


def meine(client):
    return client.get("/api/bookings/mine").json()["bookings"]


def test_serie_buchen_und_stornieren(admin, normal_user, test_room):
    ich, (a, b) = normal_user["client"], [d["id"] for d in test_room["desks"]]
    # Der zweite Termin ist schon vergeben: Die Vorschau zeigt es, gebucht wird der Rest
    assert admin.post("/api/bookings", json={"desk_id": a, "date": iso(9), "external_name": "Gast"}).status_code == 201
    vorschau = serie(ich, a, preview=True).json()
    assert [(t["date"], t["ok"]) for t in vorschau["days"]] == [(iso(2), True), (iso(9), False), (iso(16), True)]
    assert "bereits gebucht" in vorschau["days"][1]["reason"] and vorschau["booked"] == 2 and meine(ich) == []
    assert serie(ich, a).json() == vorschau
    buchungen = meine(ich)
    assert [x["start"][:10] for x in buchungen] == [iso(2), iso(16)]
    assert len({x["series_id"] for x in buchungen}) == 1 and buchungen[0]["series_id"]
    # Alles belegt: Fehler statt leerer Serie
    assert serie(ich, a).status_code == 409
    # Jeden Tag, danach ab der Mitte stornieren; frühere Termine und andere Buchungen bleiben
    assert serie(ich, b, ab=3, bis=8, weekdays=list(range(7))).json()["booked"] == 6
    taeglich = [x for x in meine(ich) if x["desk_id"] == b]
    antwort = ich.delete(f"/api/bookings/{taeglich[2]['id']}?following=true")
    assert antwort.json()["cancelled"] == 4
    assert [x["start"][:10] for x in meine(ich) if x["desk_id"] == b] == [iso(3), iso(4)]
    assert len(meine(ich)) == 4
    # Ohne den Zusatz nur der eine Termin; Fremde dürfen die Serie nicht stornieren
    assert ich.delete(f"/api/bookings/{taeglich[0]['id']}").json()["cancelled"] == 1
    einzeln = ich.post("/api/bookings", json={"desk_id": b, "date": iso(20)}).json()
    assert einzeln["series_id"] is None
    assert ich.delete(f"/api/bookings/{einzeln['id']}?following=true").json()["cancelled"] == 1


def test_rhythmus_und_feiertage(admin, normal_user, test_room):
    ich, tisch = normal_user["client"], test_room["desks"][0]["id"]
    alle_zwei = serie(ich, tisch, ab=1, bis=28, every_weeks=2, preview=True).json()["days"]
    assert [t["date"] for t in alle_zwei] == [iso(1), iso(15)]
    # Gezählt wird in Kalenderwochen: Montag und Sonntag derselben Woche gehören zusammen
    tage = [date.fromisoformat(t["date"]) for t in
            serie(ich, tisch, ab=1, bis=28, every_weeks=3, weekdays=[0, 6], preview=True).json()["days"]]
    start = date.fromisoformat(iso(1))
    montag = start - timedelta(days=start.weekday())
    assert tage and all((t - montag).days // 7 % 3 == 0 and t.weekday() in (0, 6) for t in tage)
    gesetzlich = admin.get("/api/admin/settings").json()["holidays.active"]
    try:  # nur der eigene Feiertag, sonst hinge das Ergebnis vom heutigen Datum ab
        assert admin.put("/api/admin/settings", json={"holidays.active": dict.fromkeys(gesetzlich, False), "holidays.custom": [
            {"name": "Betriebsausflug", "start": iso(10), "end": iso(10), "yearly": False}]}).ok
        ohne = serie(ich, tisch, ab=3, bis=17, skip_holidays=True, preview=True).json()["days"]
        assert [(t["ok"], t["holiday"]) for t in ohne] == [(True, None), (False, "Betriebsausflug"), (True, None)]
        assert ohne[1]["reason"] == "Feiertag"
        mit = serie(ich, tisch, ab=3, bis=17, preview=True).json()["days"]
        assert mit[1]["ok"] and mit[1]["holiday"] == "Betriebsausflug"
    finally:
        assert admin.put("/api/admin/settings", json={"holidays.active": gesetzlich, "holidays.custom": []}).ok


def test_letzter_darstellbarer_tag(normal_user, test_room):
    ich, tisch = normal_user["client"], test_room["desks"][0]["id"]
    ende = {"desk_id": tisch, "date": "9999-12-31"}
    assert ich.post("/api/bookings", json=ende).status_code == 422
    assert ich.post("/api/bookings/series", json={**ende, "until": "9999-12-31", "weekdays": [4]}).status_code == 422


def test_serie_grenzen(admin, normal_user, test_room):
    ich, tisch = normal_user["client"], test_room["desks"][0]["id"]
    for falsch in ({"bis": 1}, {"bis": 29}, {"bis": 4000}, {"ab": -1}, {"weekdays": []}, {"weekdays": [7]}, {"every_weeks": 0},
                   {"ab": 2, "bis": 2, "weekdays": [date.fromisoformat(iso(3)).weekday()]}, {"full_day": False}):
        assert serie(ich, tisch, **falsch).status_code == 422, falsch
    assert serie(ich, tisch, external_name="Gast").status_code == 403
    assert serie(ich, 99999999).status_code == 404
    try:  # Tageslimit gilt je Termin
        admin.put("/api/admin/settings", json={"booking.limit_self_per_day": 1})
        assert ich.post("/api/bookings", json={"desk_id": test_room["desks"][1]["id"], "date": iso(2)}).status_code == 201
        antwort = serie(ich, tisch).json()
        assert [t["ok"] for t in antwort["days"]] == [False, True, True] and "Tageslimit" in antwort["days"][0]["reason"]
    finally:
        admin.put("/api/admin/settings", json={"booking.limit_self_per_day": 0})
    assert meine(ich)


def test_serie_ist_ein_rollenrecht(admin, normal_user, test_room):
    """Vorgabe: alle Rollen dürfen; entziehbar auch bei Systemrollen, die übrigen Rechte bleiben geschützt."""
    ich, tisch = normal_user["client"], test_room["desks"][0]["id"]
    rollen = admin.get("/api/admin/roles").json()
    assert "booking.series" in rollen["catalog"]
    assert all("booking.series" in r["permissions"] for r in rollen["roles"] if r["is_system"])
    rolle = next(r for r in rollen["roles"] if r["name"] == "Benutzer")

    def rechte(*namen):
        return admin.put(f"/api/admin/roles/{rolle['id']}", json={**rolle, "permissions": list(namen)})
    try:
        assert rechte("booking.create").ok
        assert serie(ich, tisch).status_code == 403 and serie(ich, tisch, preview=True).status_code == 403
        assert ich.post("/api/bookings", json={"desk_id": tisch, "date": iso(2)}).status_code == 201
        assert rechte("booking.series").status_code == 400  # Buchen selbst bleibt Systemrollen erhalten
    finally:
        assert rechte(*rolle["permissions"]).ok
    assert serie(ich, tisch, ab=3, bis=10).ok


def test_kalender(admin, normal_user, test_room, suffix):
    ich, (a, b) = normal_user["client"], [d["id"] for d in test_room["desks"]]
    ganz = ich.post("/api/bookings", json={"desk_id": a, "date": iso(5)}).json()
    stunden = ich.post("/api/bookings", json={"desk_id": b, "date": iso(6), "full_day": False,
                                              "start_hour": 9, "end_hour": 12}).json()
    fremd = admin.post("/api/bookings", json={"desk_id": a, "date": iso(7)}).json()
    datei = ich.get(f"/api/bookings/{ganz['id']}/calendar")
    assert datei.ok and datei.headers["Content-Type"].startswith("text/calendar") and "attachment" in datei.headers["Content-Disposition"]
    tag = iso(5).replace("-", "")
    assert f"DTSTART;VALUE=DATE:{tag}\r\n" in datei.text and f"DTEND;VALUE=DATE:{iso(6).replace('-', '')}\r\n" in datei.text
    assert f"SUMMARY:Schreibtisch T-{suffix}-01" in datei.text
    assert ich.get(f"/api/bookings/{fremd['id']}/calendar").status_code == 404

    def abo(pfad):
        return requests.get(BASE + pfad, timeout=10)  # ohne Anmeldung
    assert ich.get("/api/me/calendar").json() == {"enabled": True, "active": False}
    erster = ich.post("/api/me/calendar").json()["path"]
    pfad = ich.post("/api/me/calendar").json()["path"]
    assert abo(erster).status_code == 404 and ich.get("/api/me/calendar").json()["active"]
    text = abo(pfad).text
    beginn = datetime.fromisoformat(stunden["start"]).replace(tzinfo=ZoneInfo("Europe/Berlin")).astimezone(timezone.utc)
    assert text.count("BEGIN:VEVENT") == 2 and f"DTSTART:{beginn:%Y%m%dT%H%M%SZ}" in text
    assert all(len(zeile.encode()) <= 75 for zeile in text.split("\r\n")) and "\n" not in text.replace("\r\n", "")
    assert ich.delete(f"/api/bookings/{ganz['id']}").ok
    assert abo(pfad).text.count("BEGIN:VEVENT") == 1
    try:
        admin.put("/api/admin/settings", json={"calendar.feed_enabled": False})
        assert abo(pfad).status_code == 404 and ich.post("/api/me/calendar").status_code == 404
    finally:
        admin.put("/api/admin/settings", json={"calendar.feed_enabled": True})
    assert abo(pfad).ok
    # Passwortwechsel und Deaktivierung entwerten den Link
    neu = normal_user["password"] + "x"
    assert ich.post("/api/me/password", json={"current_password": normal_user["password"], "new_password": neu}).ok
    assert abo(pfad).status_code == 404
    pfad = ich.post("/api/me/calendar").json()["path"]
    assert ich.delete("/api/me/calendar").ok and abo(pfad).status_code == 404


def test_kalender_maskiert_namen(admin, test_room):
    """Sonderzeichen im Tischnamen erzeugen keine eigenen Kalenderzeilen."""
    raum = admin.get(f"/api/admin/rooms/{test_room['id']}").json()
    raum["desks"][0]["name"] = "A; B, C\\ END:VEVENT " + "ä" * 60
    antwort = admin.put(f"/api/admin/rooms/{raum['id']}/layout", json={"layout": raum["layout"], "desks": raum["desks"], "room_params": {}})
    assert antwort.ok, antwort.text
    buchung = admin.post("/api/bookings", json={"desk_id": raum["desks"][0]["id"], "date": iso(5)}).json()
    text = admin.get(f"/api/bookings/{buchung['id']}/calendar").text
    assert all(len(zeile.encode()) <= 75 for zeile in text.split("\r\n"))
    offen = text.replace("\r\n ", "")
    assert "SUMMARY:Schreibtisch A\\; B\\, C\\\\ END:VEVENT " + "ä" * 60 + "\r\n" in offen and offen.count("\r\nEND:VEVENT") == 1


def test_auslastung(admin, normal_user, test_room):
    # Nächster Werktag, der kein Feiertag ist
    frei = {f["date"] for f in admin.get(f"/api/holidays?start={iso(0)}&end={iso(28)}").json()}
    tag = next(iso(n) for n in range(1, 20) if date.fromisoformat(iso(n)).weekday() < 5 and iso(n) not in frei)

    def bereich(start=tag, end=tag):
        antwort = admin.get(f"/api/admin/occupancy?start={start}&end={end}")
        assert antwort.ok, antwort.text
        assert normal_user["user"]["display_name"] not in antwort.text
        return next(a for a in antwort.json()["areas"] if a["number"] == test_room["room_number"])
    assert (bereich()["desks"], bereich()["average"], bereich()["peak"]) == (2, 0, None)
    tisch = test_room["desks"][0]["id"]
    for von, bis in ((8, 10), (12, 14)):  # zweimal am selben Tag zählt einmal
        assert normal_user["client"].post("/api/bookings", json={"desk_id": tisch, "date": tag, "full_day": False,
                                                                 "start_hour": von, "end_hour": bis}).status_code == 201
    jetzt = bereich()
    assert (jetzt["average"], jetzt["days"], jetzt["peak"]) == (50, 1, {"date": tag, "percent": 50})
    assert jetzt["weekdays"][date.fromisoformat(tag).weekday()] == 50 and jetzt["weekdays"].count(None) == 4
    assert normal_user["client"].get(f"/api/admin/occupancy?start={tag}&end={tag}").status_code == 403
    assert admin.get(f"/api/admin/occupancy?start={tag}&end=2100-01-01").status_code == 422
    assert admin.get(f"/api/admin/occupancy?start={tag}&end={iso(-5)}").status_code == 422

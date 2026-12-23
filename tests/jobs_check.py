"""Prüfungen, die Datenbank und Uhrzeit brauchen (Hintergrundjobs). Läuft NUR im
Backend-Container eines Wegwerf-Teststacks (tests/stack.sh test)."""
import asyncio
import json
import os
import smtplib
import socket
import struct
import sys
import threading
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, "/srv")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine, delete, inspect, select, text, update  # noqa: E402
from sqlalchemy.exc import DataError, IntegrityError, OperationalError  # noqa: E402

from app import clock, config, ldap_auth, mailer, main as app_main, migrations, notzugang, scheduler, security, seed, settings_service, virus_scan  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.models import AdGroupMapping, Booking, BugReport, BugReportImage, Desk, Location, Presence, Role, Room, Setting, User  # noqa: E402
from app.routers import auth as auth_routes, bookings as bookings_router, extras as extras_router, rooms as rooms_router  # noqa: E402
from app.routers.admin import dashboard, users as users_router  # noqa: E402
from app.routers.admin.feedback import delete_bugreport  # noqa: E402
from app.routers.admin.users import _rename_ad_role  # noqa: E402
from app.services import authz, layout, users as user_service  # noqa: E402
from app.services.bookings import BookingPayload, create_booking  # noqa: E402
from app.services.booking_rules import cancel_booking, cancel_future_bookings  # noqa: E402

DAY = timedelta(days=1)
TODAY = datetime.combine(date.today(), time.min)
RealDatetime = datetime


def set_clock(moment: datetime) -> None:
    class FakeDatetime(RealDatetime):
        @classmethod
        def now(cls, tz=None):
            return moment

    scheduler.datetime = FakeDatetime
    clock.utcnow = lambda: moment.astimezone(UTC)


def book(db, desk, user, start, end, **kw) -> Booking:
    booking = Booking(desk_id=desk.id, user_id=user.id, booked_by_id=user.id, start_at=start, end_at=end,
                      is_full_day=end - start == DAY, status="active", **kw)
    db.add(booking)
    db.commit()
    return booking


def reset(db) -> None:
    db.rollback()
    db.execute(delete(Booking))
    db.execute(delete(Presence))
    db.commit()


def shown(db) -> dict[int, str]:
    db.expire_all()
    return {p.user_id: p.room_number for p in db.scalars(select(Presence))}


def call(path: str) -> tuple[int, dict, dict]:
    """GET direkt gegen die ASGI-Anwendung (ohne Server): Status, Kopfzeilen, JSON."""
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http",
             "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "", "headers": [],
             "client": ("127.0.0.1", 1), "server": ("test", 80)}
    asyncio.run(app_main.app(scope, receive, send))
    body = b"".join(m.get("body", b"") for m in sent[1:])
    return sent[0]["status"], {k.decode(): v.decode() for k, v in sent[0]["headers"]}, json.loads(body)


def check_database_errors() -> None:
    """Datenbankausfall → 503, Fehler erst beim Commit → 409/422/503 statt 500."""
    try:
        SessionLocal.configure(bind=create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x"))
        status, headers, _ = call("/api/health")
        assert status == 503 and headers["x-frame-options"] == "DENY", status
    finally:
        SessionLocal.configure(bind=engine)
    real = SessionLocal.class_.commit
    for error, expected in ((IntegrityError, 409), (DataError, 422), (OperationalError, 503)):
        def failing(_self, error=error):
            raise error("COMMIT", {}, Exception("geheimer Wert"))
        SessionLocal.class_.commit = failing
        try:
            status, headers, body = call("/api/health")
        finally:
            SessionLocal.class_.commit = real
        assert (status, headers["x-frame-options"]) == (expected, "DENY"), (error, status)
        assert "geheim" not in body["detail"]


def check_unreadable_settings(db) -> None:
    """Bereits gespeicherte unzulässige Zeichen legen Ausgabe und Formular nicht lahm."""
    db.merge(Setting(key="app.name", value='"A\\ud800\\u0000B\\nC"'))
    db.flush()
    name = settings_service.get_all(db)["app.name"]
    assert name.encode("utf-8").decode() == "A\ufffd\ufffdB C", ascii(name)
    settings_service.set_many(db, {"app.name": name})
    db.rollback()


def check_ad_admins(db, user) -> None:
    """Volladmins, deren Rechte nur aus AD-Gruppen stammen, gelten nicht als sicher."""
    settings_service.set_value(db, "kerberos.enabled", True)  # sonst zählen AD-Konten gar nicht
    full = db.scalar(select(Role).where(Role.name == "Administrator"))
    before = authz.count_full_admins(db)
    user.roles = [full]
    user.ad_role_names = json.dumps([full.name])
    after = authz.count_full_admins(db)
    assert (after.safe, after.total) == (before.safe, before.total + 1), (before, after)
    try:  # der letzte sichere geht, ein AD-Admin bliebe: abgelehnt
        authz.ensure_full_admin_remains(db, authz.FullAdmins(safe=after.safe + 1, total=after.total + 1))
        for other in db.scalars(select(User).where(User.auth_source == "local")):
            other.is_active = False
        authz.ensure_full_admin_remains(db, after)
        raise AssertionError("letzter sicherer Volladmin entfernt")
    except HTTPException as exc:
        assert exc.status_code == 409
    # Ohne sicheren Volladmin bleibt die Verwaltung bedienbar, nur die letzte
    # Zuordnung mit vollen Rechten nicht löschbar
    only_ad = authz.count_full_admins(db)
    assert only_ad.safe == 0 and only_ad.total >= 1
    authz.ensure_full_admin_remains(db, only_ad)
    db.execute(delete(AdGroupMapping))
    mappings = [AdGroupMapping(group_dn=f"CN={n}", role_id=full.id) for n in "ab"]
    db.add_all(mappings)
    db.flush()
    users_router.delete_mapping(mappings[0].id, db=db, actor=user)
    try:
        users_router.delete_mapping(mappings[1].id, db=db, actor=user)
        raise AssertionError("letzte Admin-Zuordnung gelöscht")
    except HTTPException as exc:
        assert exc.status_code == 409
    user.ad_role_names = "[]"  # dieselbe Rolle von Hand vergeben: sicher
    assert authz.count_full_admins(db).safe == 1
    db.rollback()


def check_reminder_reload(db, desk, other_desk, user, day) -> None:
    """Wird während des Versands storniert, geht für diese Buchung keine Mail mehr raus."""
    reset(db)
    first, second = book(db, desk, user, day, day + DAY), book(db, other_desk, user, day, day + DAY)
    pending, sent = {first.id, second.id}, []

    def send(_db, _to, subject, _body, **_kw):
        sent.append(subject)
        with SessionLocal() as other:
            for booking in other.scalars(select(Booking).where(Booking.id.in_(pending))):
                if booking.desk.name not in subject:
                    booking.status = "cancelled"
            other.commit()

    mailer.send_mail = send
    scheduler.process_reminders()
    assert len(sent) == 1, sent


def check_presence_only_for_self(db, desk, user) -> None:
    """Niemand kann für eine andere Person die automatische Anwesenheit einschalten."""
    admin = db.scalar(select(User).where(User.username == "admin"))
    reset(db)
    for days, name in ((1, user.username), (2, None)):
        booking = create_booking(db, BookingPayload(
            desk_id=desk.id, date=date.today() + days * DAY, for_username=name, auto_presence=True), admin)
        assert booking.auto_presence is (name is None), name
    db.rollback()


def check_emergency_access(db, user) -> None:
    """Notzugang (python -m app.notzugang): Passwort setzen, Secure-Flag ausschalten."""
    user.auth_source = "local"
    user.is_active = False
    notzugang.reset_password(db, user.username, "Notzugang-Pw-1")
    assert user.is_active and user.must_change_password
    assert security.verify_password(user.password_hash, "Notzugang-Pw-1")
    for name, password in ((user.username, "kurz"), ("gibt-es-nicht", "Notzugang-Pw-1")):
        try:
            notzugang.reset_password(db, name, password)
            raise AssertionError(name)
        except SystemExit:
            pass
    settings_service.set_value(db, "security.cookie_secure", True)
    notzugang.allow_http(db)
    assert settings_service.get(db, "security.cookie_secure") is False
    db.rollback()


def check_round_0210(db, user) -> None:
    """Prüfrunde 0.21.0: SSO-Konto per UPN, AD-Adresse, Umlaut-Empfänger, Fremdschlüssel."""
    cfg = {**settings_service.get_all(db), "kerberos.realm": "FIRMA.DE", "ldap.enabled": False}
    upn = User(username="mmuster@firma.de", display_name="M", auth_source="ldap", email="m@firma.local")
    db.add(upn)
    db.flush()
    assert user_service.sso_user(db, "MMuster", cfg).id == upn.id
    try:
        user_service.sso_user(db, "mmuster", {**cfg, "kerberos.realm": "ANDERS.DE"})
        raise AssertionError("fremde Domäne angemeldet")
    except HTTPException as exc:
        assert exc.status_code == 403
    assert user_service.sso_user(db, "neu", cfg).username == "neu"
    for dienst in ("PC01$", "http/server"):
        try:
            user_service.sso_user(db, dienst, cfg)
        except HTTPException as exc:
            assert exc.status_code == 403
        else:
            raise AssertionError(dienst)

    admin = db.scalar(select(User).where(User.username == "admin"))
    # LDAP nachträglich eingeschaltet: das per Kerberos angelegte Konto bleibt dasselbe
    neu = db.scalar(select(User).where(User.username == "neu"))
    info = {"username": "neu@firma.de", "groups": [], "dn": "CN=Neu,OU=X,DC=firma,DC=de", "short_name": "Neu", "details": {"ldap_uuid": "u-neu", "upn": "neu@firma.de"}}
    settings_service.set_value(db, "kerberos.realm", "ANDERS.DE")
    user_service._adopt_kerberos_account(db, info)
    assert neu.username == "neu"  # Eintrag aus einer anderen Domäne: nicht übernehmen
    settings_service.set_value(db, "kerberos.realm", "FIRMA.DE")
    assert user_service.login_directory_user(db, info).id == neu.id
    assert user_service.login_directory_user(db, info).id == neu.id

    users_router.update_user(upn.id, users_router.UserUpdate(email="m@firma.local", is_active=False), None, db, admin)
    assert not upn.is_active
    try:
        users_router.update_user(upn.id, users_router.UserUpdate(email="keine"), None, db, admin)
        raise AssertionError("ungültige Adresse angenommen")
    except HTTPException as exc:
        assert exc.status_code == 422
    db.rollback()

    class Server:  # Mailserver ohne SMTPUTF8
        sent = []
        def __init__(self, *_, **__): pass
        def ehlo_or_helo_if_needed(self): pass
        def has_extn(self, _name): return False
        def send_message(self, msg): self.sent.append(msg["To"])
        def quit(self): pass
    settings_service.set_many(db, {"mail.enabled": True, "mail.host": "x", "mail.security": "none", "mail.username": "",
                                   "mail.password": "x"})
    real, smtplib.SMTP = smtplib.SMTP, Server
    try:
        mailer.send_mail(db, "a@b.de", "s", "t")
        try:
            mailer.send_mail(db, "müller@b.de", "s", "t")
            raise AssertionError("Umlaut-Adresse angenommen")
        except mailer.AddressNotSupported as exc:
            assert mailer.is_rejected(exc) and not mailer.is_outage(exc)
    finally:
        smtplib.SMTP = real
        db.rollback()
    assert Server.sent == ["a@b.de"]

    # Altbestand ohne Fremdschlüssel: verwaiste Zuweisung wird gelöst, Verweis ergänzt
    conn = db.connection()
    name = next(fk["name"] for fk in inspect(conn).get_foreign_keys("desks")
                if fk["constrained_columns"] == ["assigned_user_id"])
    conn.execute(text(f'ALTER TABLE desks DROP CONSTRAINT "{name}"'))
    conn.execute(text("UPDATE desks SET assigned_user_id = 999999 WHERE id = (SELECT min(id) FROM desks)"))
    migrations._add_missing_foreign_keys(conn)
    assert conn.scalar(text("SELECT count(*) FROM desks WHERE assigned_user_id = 999999")) == 0
    assert any(fk["constrained_columns"] == ["assigned_user_id"] and fk["options"].get("ondelete") == "SET NULL"
               for fk in inspect(conn).get_foreign_keys("desks"))
    db.rollback()


def check_virus_scan() -> None:
    """Nachgestellter clamd: Befund und jeder Ausfall lehnen ab, nur "stream: OK" lässt durch."""
    received = []

    def serve(server, answer):
        conn, _ = server.accept()
        with conn:
            stream = conn.makefile("rb")
            assert stream.read(10) == b"zINSTREAM\0"
            data = b""
            while size := struct.unpack("!L", stream.read(4))[0]:
                data += stream.read(size)
            received.append(data)
            conn.sendall(answer)

    def ask(answer):
        with socket.create_server(("127.0.0.1", 0)) as server:
            config.CLAMAV_HOST = f"127.0.0.1:{server.getsockname()[1]}"
            thread = threading.Thread(target=serve, args=(server, answer))
            thread.start()
            try:
                return virus_scan.check(b"x" * 200_000)
            finally:
                thread.join(10)

    try:
        assert ask(b"stream: OK\0") is None and received[-1] == b"x" * 200_000
        for answer, status in ((b"stream: Eicar-Test-Signature FOUND\0", 422), (b"", 503),
                               (b"INSTREAM size limit exceeded. ERROR\0", 503), (b"stream: OK oder so\0", 503)):
            try:
                ask(answer)
                raise AssertionError(answer)
            except HTTPException as exc:
                assert exc.status_code == status, (answer, exc.status_code)
        config.CLAMAV_HOST = "127.0.0.1:1"
        try:
            virus_scan.check(b"x")
            raise AssertionError("ohne Scanner angenommen")
        except HTTPException as exc:
            assert exc.status_code == 503
    finally:
        config.CLAMAV_HOST = ""


def check_presence_moves(db, desk, other_desk, user, day) -> None:
    """Die automatische Anwesenheit folgt der laufenden Buchung; eine selbst eingetragene bleibt."""
    reset(db)
    first = book(db, desk, user, day + timedelta(hours=8), day + timedelta(hours=10), auto_presence=True, auto_presence_hour=8)
    second = book(db, other_desk, user, day + timedelta(hours=9), day + timedelta(hours=12), auto_presence=True, auto_presence_hour=9)
    rooms = [scheduler.auto_presence_entry(b)["room_number"] for b in (first, second)]
    assert rooms[0] != rooms[1]
    for hour, expected in ((8, rooms[0]), (9, rooms[1])):
        set_clock(day + timedelta(hours=hour, minutes=5))
        scheduler.process_auto_presence()
        assert shown(db)[user.id] == expected
    cancel_booking(db, second)  # zurück zur noch laufenden ersten
    db.commit()
    assert shown(db)[user.id] == rooms[0]
    db.execute(update(Presence).values(auto=False, room_number="selbst"))
    db.commit()
    second.status, second.auto_presence_done = "active", False
    db.commit()
    scheduler.process_auto_presence()
    assert shown(db)[user.id] == "selbst"
    reset(db)


def check_reminder_failures(db, desk, other_desk, user, day) -> None:
    """Endgültige Ablehnung: kein neuer Versuch. Serverstörung: Pause statt Dauerfeuer."""
    reset(db)
    first = book(db, desk, user, day, day + DAY)
    book(db, other_desk, user, day, day + DAY)
    attempts, error = [], None

    def send(*_, **_kw):
        attempts.append(1)
        raise error

    mailer.send_mail = send
    for error, per_run in ((ConnectionRefusedError("weg"), 1), (smtplib.SMTPAuthenticationError(535, b"nein"), 1)):
        attempts.clear()
        scheduler._mail_paused_until = datetime.min
        for _ in range(3):
            scheduler.process_reminders()
        db.expire_all()
        assert len(attempts) == per_run and not first.reminder_sent, (error, attempts)
    scheduler._mail_paused_until = datetime.min
    # Kein Relay für diese Adresse: Einstellung des Servers, also Pause und nicht verwerfen
    attempts.clear()
    error = smtplib.SMTPRecipientsRefused({"a@b.de": (550, b"5.7.54 Unable to relay")})
    for _ in range(3):
        scheduler.process_reminders()
    db.expire_all()
    assert len(attempts) == 2 and not first.reminder_sent, attempts
    scheduler._mail_paused_until = datetime.min
    # Vorübergehend (450, Greylisting) wird je Mail wiederholt, 550 nicht
    for code, expected in ((450, 4), (550, 2)):
        attempts.clear()
        error = smtplib.SMTPRecipientsRefused({"a@b.de": (code, b"x")})
        for _ in range(2):
            scheduler.process_reminders()
        assert len(attempts) == expected, (code, attempts)
    db.expire_all()
    assert first.reminder_sent
    # Protokolle überdauern Buchung und Konto: keine Adressen
    for refused in (error, smtplib.SMTPRecipientsRefused({"max.muster@firma.de": (550, b"User max.muster unknown")}),
                    smtplib.SMTPDataError(554, b"rejected for <max.muster@firma.de>")):
        line = mailer.log_text(refused)
        assert "@" not in line and "muster" not in line and "55" in line, line
    for target, expected in (("/meine-buchungen.html?x=1", None), ("//evil.example", "/"), ("/\\evil.example", "/"),
                             ("https://evil.example", "/"), ("/a\r\nX: 1", "/"), ("", "/")):
        assert auth_routes._local_target(target) == (expected or target), target


def check_presence_during_cancel(db, desk, user, day) -> None:
    """Während eine Stornierung läuft, trägt der Job die Person nicht als anwesend ein;
    kommt der Job zuvor, räumt die Stornierung den Eintrag wieder ab."""
    reset(db)
    booking = book(db, desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
    set_clock(day + timedelta(hours=9))
    with SessionLocal() as other:
        bookings_router.cancel_booking(booking.id, db=other, user=other.get(User, user.id))
        other.flush()
        scheduler.process_auto_presence()
        other.commit()
    scheduler.process_auto_presence()
    assert shown(db) == {}, shown(db)
    set_clock(day - timedelta(hours=2))


def check_time_zones(db, area, desk, user, day) -> None:
    """Maßgeblich ist die Uhr am Standort: heute, vorbei, Anwesenheit, Erinnerung, Kennzahlen."""
    def at(zone: str, moment: datetime) -> None:
        set_clock(moment.replace(tzinfo=ZoneInfo(zone)).astimezone().replace(tzinfo=None))

    def refused(action) -> str:
        try:
            action()
        except HTTPException as exc:
            db.rollback()
            return str(exc.detail)
        raise AssertionError("nicht abgelehnt")

    def booking(moment: datetime, **kw) -> BookingPayload:
        return BookingPayload(desk_id=desk.id, date=moment.date(), **kw)

    location = area.floor.location
    other = Location(name="Nebenan", timezone="America/New_York")
    db.add(other)
    db.commit()
    # Tag mit Zeitumstellung in Berlin, aber nicht in Auckland oder Los Angeles
    summer = datetime(day.year + 1, 3, 31)
    summer -= timedelta(days=(summer.weekday() + 1) % 7)
    for zone in ("Pacific/Auckland", "America/Los_Angeles", "Europe/Berlin", "Asia/Kolkata"):
        for local in (day, summer):
            reset(db)
            location.timezone = zone
            db.commit()
            # 0:30 Uhr vor Ort: gestern ist vorbei, heute noch buchbar
            at(zone, local + timedelta(minutes=30))
            assert refused(lambda: create_booking(db, booking(local - DAY), user)), zone
            today = create_booking(db, booking(local, auto_presence=True, auto_presence_hour=9), user)
            db.commit()
            assert dashboard.stats(db, user)["bookings_today"] == 1, zone
            assert [b["can_cancel"] for b in bookings_router.my_bookings(False, db, user)["bookings"]] == [True]
            # Anwesenheit ab 9 Uhr Ortszeit bis Mitternacht vor Ort
            for hours, expected in ((8.99, {}), (9, {user.id: "G1.02"}), (23.99, {user.id: "G1.02"}), (24, {})):
                at(zone, local + timedelta(hours=hours))
                scheduler.process_auto_presence()
                assert shown(db) == expected, (zone, local, hours, shown(db))
            db.expire_all()
            assert today.auto_presence is False
            assert bookings_router.my_bookings(False, db, user)["bookings"] == []
            assert refused(lambda: bookings_router.cancel_booking(today.id, db, user))
            assert cancel_future_bookings(db, desk_id=desk.id) == 0
            assert dashboard.stats(db, user)["bookings_today"] == 0
            # Selbst eingetragen: Raum bzw. heutige Buchung bestimmen die Zeitzone
            for number in ("G1.02", ""):
                reset(db)
                book(db, desk, user, local, local + DAY)
                at(zone, local + timedelta(hours=1))
                extras_router.set_presence(extras_router.PresencePayload(present=True, room_number=number), db, user)
                db.commit()
                at(zone, local + timedelta(hours=23.9))
                assert extras_router.presence_list(db, user)["me"]["present"], (zone, number)
                at(zone, local + DAY)
                assert not extras_router.presence_list(db, user)["me"]["present"], (zone, number)
                db.commit()
            # Stundenbuchung und Erinnerung 24 Stunden vor 8 Uhr Ortszeit
            reset(db)
            start = local + 2 * DAY + timedelta(hours=8)
            hourly = book(db, desk, user, start, start + timedelta(hours=1))
            sent = []
            mailer.send_mail = lambda _db, _to, _subject, body, **_kw: sent.append(body)
            for before, count in ((24.1, 0), (23.9, 1)):
                at(zone, start - timedelta(hours=before))
                scheduler.process_reminders()
                assert len(sent) == count, (zone, before)
            assert ("(Ortszeit " in sent[0]) == (zone != config.TIMEZONE), sent
            at(zone, start + timedelta(minutes=59))
            db.expire_all()
            with SessionLocal() as second:
                bookings_router.cancel_booking(hourly.id, second, second.get(User, user.id))
            at(zone, start + timedelta(hours=1))
            assert refused(lambda: bookings_router.cancel_booking(hourly.id, db, user))
            assert refused(lambda: create_booking(db, booking(start, full_day=False, start_hour=8, end_hour=9), user))
    # Nur eine Zeitzone: einfacher Wert statt Unterabfrage je Buchung
    location.timezone = config.TIMEZONE
    db.delete(db.get(Location, other.id))
    db.commit()
    assert isinstance(clock.booking_now(db), datetime)
    # Anwesenheit ohne Raum und Buchung: der angezeigte Standort zählt; eine beendete Buchung geht vor
    reset(db)
    far = Location(name="Fern", timezone="Pacific/Auckland")
    db.add(far)
    db.commit()
    far_id = far.id
    at("Pacific/Auckland", day + timedelta(hours=15))
    present = extras_router.PresencePayload(present=True, location_id=far_id)
    extras_router.set_presence(present, db, user)
    assert db.scalar(select(Presence.timezone)) == "Pacific/Auckland"
    # Wer in Berlin sitzt und nur den fernen Plan ansieht, bleibt bei seinem Tag; Unsinn zählt nicht
    for browser, expected in (("Europe/Paris", config.TIMEZONE), ("Mars/Olympus", "Pacific/Auckland")):
        extras_router.set_presence(present.model_copy(update={"timezone": browser}), db, user)
        assert db.scalar(select(Presence.timezone)) == expected, browser
    at(config.TIMEZONE, day + timedelta(hours=15))
    book(db, desk, user, day + timedelta(hours=8), day + timedelta(hours=9))
    extras_router.set_presence(present, db, user)
    assert db.scalar(select(Presence.timezone)) == config.TIMEZONE
    reset(db)
    db.delete(db.get(Location, far_id))
    # Unbekannte Zeitzone im Bestand: die der Installation statt eines Fehlers
    location.timezone = "Mars/Olympus"
    db.commit()
    assert clock.zone_name(area) == "Mars/Olympus" and clock.room_now(area) == clock.now_in(config.TIMEZONE)
    location.timezone = ""
    db.commit()
    set_clock(day - timedelta(hours=2))


def check_bugreport_folder(db, user) -> None:
    report = BugReport(user_id=user.id, title="Ordner")
    db.add(report)
    db.flush()
    folder = os.path.join(config.DATA_DIR, "bugreports", str(report.id))
    os.makedirs(folder)
    path = os.path.join(folder, "a.png")
    open(path, "wb").close()
    db.add(BugReportImage(report_id=report.id, filename="a.png", content_type="image/png", path=path))
    db.commit()
    db.expire_all()
    delete_bugreport(report.id, db=db, _=user)
    db.commit()
    assert not os.path.exists(folder)


def check_mail_subject(db) -> None:
    messages = []

    class FakeSmtp:
        def ehlo_or_helo_if_needed(self):
            pass

        def __init__(self, *_, **__): pass
        def login(self, *_): pass
        def quit(self): pass
        def send_message(self, msg): messages.append(msg)

    real, mailer.smtplib.SMTP = mailer.smtplib.SMTP, FakeSmtp
    try:
        settings_service.set_many(db, {"mail.enabled": True, "mail.host": "x", "mail.security": "none",
                                       "mail.password": "x", "mail.from": "a@example.org"})
        mailer.send_mail(db, "b@example.org", "Tisch\r\nBcc: c@example.org", "Text")
    finally:
        mailer.smtplib.SMTP = real
        db.rollback()
    assert messages[0]["Subject"] == "Tisch Bcc: c@example.org" and messages[0]["Bcc"] is None
    assert messages[0]["Date"] and messages[0]["Message-ID"].endswith("@example.org>"), messages[0].items()


def check_password_reset(db) -> None:
    """Geteilte Adresse: je Konto ein Link mit Benutzername; eine neue Adresse entwertet alte Links."""
    from app.models import PasswordReset
    from app.routers import auth as auth_router
    from app.routers.admin import users as users_router
    sent: list[tuple] = []
    real, mailer.send_mail = mailer.send_mail, lambda _db, to, _subject, body, **_kw: sent.append((to, body))
    settings_service.set_value(db, "app.base_url", "https://buchung.example")
    people = [User(username=f"reset-{i}", display_name=f"R{i}", email="Team@example.org", auth_source="local") for i in (1, 2)]
    db.add_all(people)
    db.commit()
    try:
        auth_router._send_reset_mail("team@example.org")
        assert [to for to, _ in sent] == ["Team@example.org"] * 2
        assert all(f"Benutzername: reset-{i}\n" in body for i, (_, body) in enumerate(sent, 1)), sent
        auth_router._send_reset_mail("reset-2")
        assert len(sent) == 3 and "reset-2" in sent[2][1]

        def open_links(user) -> int:
            return len(db.scalars(select(PasswordReset).where(
                PasswordReset.user_id == user.id, PasswordReset.used.is_(False))).all())

        db.expire_all()
        assert [open_links(p) for p in people] == [1, 2]
        admin = db.scalar(select(User).where(User.username == "admin"))
        users_router.update_user(people[1].id, users_router.UserUpdate(email="neu@example.org"), None, db, admin)
        assert [open_links(p) for p in people] == [1, 0]
    finally:
        mailer.send_mail = real
        db.rollback()
        db.execute(text("DELETE FROM users WHERE username LIKE 'reset-%'"))
        settings_service.set_value(db, "app.base_url", "")
        db.commit()


def check_area_closed_meanwhile(db, desk) -> None:
    """Wird der Bereich während des Nachschlagens der Person (AD) deaktiviert, entsteht keine Buchung."""
    from fastapi import HTTPException

    from app.services import bookings as booking_service

    def set_active(value: bool) -> None:
        with SessionLocal() as other:
            other.get(Room, desk.room_id).is_active = value
            other.commit()

    real = booking_service.resolve_target

    def slow(*args):
        set_active(False)
        return real(*args)

    admin = db.scalar(select(User).where(User.username == "admin"))
    booking_service.resolve_target = slow
    try:
        create_booking(db, BookingPayload(desk_id=desk.id, date=date.today() + 3 * DAY), admin)
        raise AssertionError("Buchung in deaktiviertem Bereich")
    except HTTPException as exc:
        assert exc.status_code == 404, exc.detail
    finally:
        booking_service.resolve_target = real
        db.rollback()
        set_active(True)


def check_client_ip() -> None:
    """Drosselung je Anschluss: Ein IPv6-Netz /64 zählt wie eine IPv4-Adresse."""
    from types import SimpleNamespace

    from app.routers.auth import _client_ip

    def key(address: str) -> str:
        return _client_ip(SimpleNamespace(headers={"x-real-ip": address}, client=None))

    assert key("192.0.2.7") == key("::ffff:192.0.2.7") == "192.0.2.7"
    assert key("2001:db8:1:2::5") == key("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64" != key("2001:db8:1:3::5")
    assert key("unbekannt") == "unbekannt"


def main() -> None:
    check_database_errors()
    with SessionLocal() as db:
        area = db.scalar(select(Room).where(Room.room_number == "G1"))
        desk, other_desk = (db.scalar(select(Desk).where(Desk.room_id == area.id, Desk.name == n))
                            for n in ("G1.02-A", "G1.03-A"))
        user = User(username="jobtest", display_name="Job Test", email="job@example.org", auth_source="ldap")
        user.roles = [db.scalar(select(Role).where(Role.name == "Benutzer"))]
        user.ad_role_names = json.dumps(["Benutzer", "Alt"])
        db.add(user)
        db.commit()
        uid = user.id
        check_unreadable_settings(db)
        check_ad_admins(db, user)
        check_bugreport_folder(db, user)
        check_presence_only_for_self(db, desk, user)
        check_mail_subject(db)
        check_password_reset(db)
        check_client_ip()
        check_virus_scan()
        check_area_closed_meanwhile(db, desk)
        check_emergency_access(db, user)
        check_round_0210(db, user)
        # Der echte Minutenjob soll nicht dazwischenfunken: Zieltag weit in der Zukunft
        day = TODAY + 10 * DAY

        # Auto-Anwesenheit: Zimmernummer (nicht Bereichskennung), erst ab der Uhrzeit
        reset(db)
        booking = book(db, desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=9)
        set_clock(day + timedelta(hours=8, minutes=59))
        scheduler.process_auto_presence()
        assert shown(db) == {}
        set_clock(day + timedelta(hours=9))
        scheduler.process_auto_presence()
        assert shown(db) == {uid: "G1.02"}, shown(db)

        # Freigeben beendet sie – außer eine zweite Buchung trägt sie ebenfalls
        second = book(db, other_desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
        scheduler.process_auto_presence()
        db.expire_all()
        cancel_booking(db, booking)
        db.commit()
        assert uid in shown(db)
        assert cancel_future_bookings(db, desk_id=second.desk_id) == 1
        db.commit()
        assert shown(db) == {}

        # Selbst eingetragene Anwesenheit bleibt beim Freigeben bestehen
        reset(db)
        booking = book(db, desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
        db.add(Presence(user_id=uid, room_number="", auto=False, since=day))
        db.commit()
        scheduler.process_auto_presence()
        db.expire_all()
        cancel_booking(db, booking)
        db.commit()
        assert uid in shown(db)

        # Ein liegen gebliebener Eintrag vom Vortag verhindert die Anzeige nicht
        reset(db)
        book(db, desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
        db.add(Presence(user_id=uid, room_number="alt", auto=False, since=day - DAY))
        db.commit()
        scheduler.process_auto_presence()
        assert shown(db) == {uid: "G1.02"}

        # Tagesende: Liste leer, keine Spur an der Buchung; künftige bleiben unberührt
        future = book(db, desk, user, day + DAY, day + 2 * DAY, auto_presence=True, auto_presence_hour=7)
        set_clock(day + DAY)
        scheduler.process_auto_presence()
        assert shown(db) == {}
        flags = {b.id: (b.auto_presence, b.auto_presence_hour, b.auto_presence_done)
                 for b in db.scalars(select(Booking))}
        assert flags.pop(future.id) == (True, 7, False)
        assert set(flags.values()) == {(False, 8, False)}

        # Altbestand (Tagesende verpasst) räumt der nächste Lauf auf
        old = book(db, desk, user, day - 5 * DAY, day - 4 * DAY,
                   auto_presence=True, auto_presence_hour=9, auto_presence_done=True)
        scheduler.process_auto_presence()
        db.expire_all()
        assert (old.auto_presence, old.auto_presence_hour, old.auto_presence_done) == (False, 8, False)

        # Liste ausgeschaltet: niemand erscheint, vorgemerkte Anzeigen sind zurückgenommen
        reset(db)
        booking = book(db, desk, user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
        db.add(Presence(user_id=uid, room_number="", auto=False, since=day))
        settings_service.set_value(db, "presence.visibility", "off")
        db.commit()
        scheduler.process_auto_presence()
        db.expire_all()
        assert shown(db) == {} and booking.auto_presence is False
        settings_service.set_value(db, "presence.visibility", "all")
        db.commit()

        # Erinnerungsmail: Zimmer und Bereich; nichts an deaktivierte Konten
        reset(db)
        set_clock(day - timedelta(hours=2))
        booking = book(db, desk, user, day, day + DAY)
        _, body = scheduler.reminder_text(booking, "App")
        assert "Raum: G1.02\n" in body and "(G1)" in body, body
        sent = []
        mailer.send_mail = lambda _db, to, *_, **_kw: sent.append(to)
        for key in ("reminder.enabled", "mail.enabled"):
            settings_service.set_value(db, key, True)
        user.is_active = False
        db.commit()
        scheduler.process_reminders()
        assert sent == []
        user.is_active = True
        db.commit()
        scheduler.process_reminders()
        assert sent == ["job@example.org"]
        check_reminder_reload(db, desk, other_desk, user, day)
        check_reminder_failures(db, desk, other_desk, user, day)
        check_presence_moves(db, desk, other_desk, user, day)
        check_presence_during_cancel(db, desk, user, day)

        check_time_zones(db, area, desk, user, day)
        set_clock(RealDatetime.now())

        # Beendete Buchungen: nicht stornierbar
        reset(db)
        past = book(db, desk, user, TODAY - 3 * DAY, TODAY - 2 * DAY)
        settings_service.set_value(db, "booking.history_enabled", True)
        entries = rooms_router.availability(day=(TODAY - 3 * DAY).date(), room_id=None, db=db, user=user)
        assert entries["bookings"][desk.id][0]["can_cancel"] is False
        try:
            bookings_router.cancel_booking(past.id, db=db, user=user)
            raise AssertionError("beendete Buchung wurde storniert")
        except HTTPException as exc:
            assert exc.status_code == 409

        # Löschen eines Tisches: Eine gestrige Ganztagsbuchung (Ende heute 0:00) löst
        # keine Rückfrage aus, eine heutige schon
        reset(db)
        book(db, desk, user, TODAY - DAY, TODAY)
        db.refresh(area)
        keep = {d.id for d in area.desks} - {desk.id}
        assert layout._remove_desks(db, area, keep, confirmed=False)
        db.rollback()
        book(db, desk, user, TODAY, TODAY + DAY)
        db.refresh(area)
        try:
            layout._remove_desks(db, area, keep, confirmed=False)
            raise AssertionError("Rückfrage fehlt")
        except HTTPException as exc:
            assert exc.status_code == 409
        db.rollback()

        # Altwerte außerhalb der heutigen Grenzen blockieren das Formular nicht
        db.merge(Setting(key="booking.horizon_days", value="3650"))
        db.flush()
        values = settings_service.get_all(db)
        assert values["booking.horizon_days"] == 365
        settings_service.set_many(db, {k: v for k, v in values.items() if k.startswith("booking.")})
        db.rollback()

        # Rolle umbenennen: Merker der AD-Rollen zieht mit
        _rename_ad_role(db, "Alt", "Neu")
        assert json.loads(user.ad_role_names) == ["Benutzer", "Neu"]
        db.rollback()

        # Die letzte AD-Rolle wird gelöscht: Neben einer manuellen Rolle greift wieder die Standardrolle
        manual, gone = Role(name="Von Hand"), Role(name="Aus dem AD")
        db.add_all([manual, gone])
        user.roles, user.ad_role_names = [manual, gone], json.dumps([gone.name])
        db.flush()
        _rename_ad_role(db, gone.name, None)
        user.roles = [manual]
        ldap_auth.sync_ad_roles(db, user, [], settings_service.get_all(db))
        assert {role.name for role in user.roles} == {"Von Hand", "Benutzer"}
        db.rollback()

        # Tisch im Editor gelöscht: Die automatische Anwesenheit endet mit der Buchung
        reset(db)
        set_clock(day + timedelta(hours=9))
        room = Room(name="Lösch", room_number="LOESCH", layout={})
        room.desks = [Desk(name="L1", x=0, y=0, w=100, h=80)]
        db.add(room)
        db.commit()
        book(db, room.desks[0], user, day, day + DAY, auto_presence=True, auto_presence_hour=0)
        scheduler.process_auto_presence()
        db.expire_all()
        assert uid in shown(db)
        layout._remove_desks(db, room, set(), confirmed=True)
        db.commit()
        assert uid not in shown(db)
        db.delete(room)
        db.commit()

        # AD-Volladmin mit manueller Rolle zählt nur, solange AD-Anmeldung möglich ist
        base = authz.count_full_admins(db)
        db.add(User(username="ad-admin", display_name="AD", auth_source="ldap", ad_role_names="[]",
                    roles=[db.scalar(select(Role).where(Role.name == "Administrator"))]))
        assert authz.count_full_admins(db) == base
        settings_service.set_value(db, "kerberos.enabled", True)
        assert authz.count_full_admins(db).safe == base.safe + 1
        db.rollback()

        reset(db)
        for key in ("reminder.enabled", "mail.enabled", "booking.history_enabled"):
            settings_service.set_value(db, key, False)
        db.execute(text("DELETE FROM users WHERE username = 'jobtest'"))
        db.commit()
        # Neue Installation: Featurewünsche hat keine Rolle, alles andere der Administrator
        with db.no_autoflush:
            grants = {name: {p.permission for p in role.permissions} for name, role in seed._seed_roles(db).items()}
        db.rollback()
        assert not any("feedback.features" in perms for perms in grants.values()), grants
        assert grants["Administrator"] == set(security.PERMISSIONS) - {"feedback.features"}
    print("jobs_check: alles in Ordnung")


main()

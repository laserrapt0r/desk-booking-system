"""Prüfungen, die Datenbank und Uhrzeit brauchen (Hintergrundjobs). Läuft NUR im
Backend-Container eines Wegwerf-Teststacks (tests/stack.sh test)."""
import json
import sys
from datetime import date, datetime, time, timedelta

sys.path.insert(0, "/srv")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import delete, select, text  # noqa: E402

from app import mailer, scheduler, settings_service  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import Booking, Desk, Presence, Role, Room, Setting, User  # noqa: E402
from app.routers import bookings as bookings_router, rooms as rooms_router  # noqa: E402
from app.routers.admin.users import _rename_ad_role  # noqa: E402
from app.services import layout  # noqa: E402
from app.services.booking_rules import cancel_booking, cancel_future_bookings  # noqa: E402

DAY = timedelta(days=1)
TODAY = datetime.combine(date.today(), time.min)
RealDatetime, RealDate = datetime, date


def set_clock(moment: datetime) -> None:
    class FakeDatetime(RealDatetime):
        @classmethod
        def now(cls, tz=None):
            return moment

    class FakeDate(RealDate):
        @classmethod
        def today(cls):
            return moment.date()

    from app import models
    from app.services import booking_rules
    for module in (scheduler, booking_rules, models):
        module.datetime, module.date = FakeDatetime, FakeDate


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


def main() -> None:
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
        set_clock(day + timedelta(hours=23, minutes=59))
        scheduler.cleanup_presence()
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

        # Erinnerungsmail: Zimmer und Bereich; nichts an deaktivierte Konten
        reset(db)
        set_clock(day - timedelta(hours=2))
        booking = book(db, desk, user, day, day + DAY)
        _, body = scheduler.reminder_text(booking, "App")
        assert "Raum: G1.02\n" in body and "(G1)" in body, body
        sent = []
        mailer.send_mail = lambda _db, to, *_: sent.append(to)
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

        reset(db)
        for key in ("reminder.enabled", "mail.enabled", "booking.history_enabled"):
            settings_service.set_value(db, key, False)
        db.execute(text("DELETE FROM users WHERE username = 'jobtest'"))
        db.commit()
    print("jobs_check: alles in Ordnung")


main()

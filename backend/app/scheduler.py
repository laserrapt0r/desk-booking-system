"""Hintergrundjobs (APScheduler): Erinnerungsmails, automatische Anwesenheit,
tägliche Anwesenheits-Bereinigung (Privacy by default: kein Verlauf)."""
import logging
from datetime import date, datetime, time, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import delete, select

from . import config, mailer, settings_service
from .db import SessionLocal
from .models import Booking, Presence
from .services.booking_rules import STATUS_ACTIVE

log = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def process_auto_presence() -> None:
    """Setzt Nutzer mit aktivierter Auto-Anwesenheit ab der gewählten Uhrzeit
    des Buchungstags auf 'anwesend' (höchstens einmal je Buchung)."""
    with SessionLocal() as db:
        try:
            now = datetime.now()
            today_start = datetime.combine(date.today(), time.min)
            bookings = db.scalars(
                select(Booking).where(
                    Booking.status == STATUS_ACTIVE,
                    Booking.auto_presence.is_(True),
                    Booking.auto_presence_done.is_(False),
                    Booking.start_at < today_start + timedelta(days=1),
                    Booking.end_at > now,
                )
            ).all()
            for booking in bookings:
                if booking.user_id is None:
                    booking.auto_presence_done = True
                    continue
                trigger = max(
                    datetime.combine(date.today(), time(hour=int(booking.auto_presence_hour))),
                    booking.start_at if booking.start_at > today_start else today_start,
                )
                if now < trigger:
                    continue
                room_number = booking.desk.room.room_number if booking.desk and booking.desk.room else ""
                existing = db.get(Presence, booking.user_id)
                if existing is None:
                    db.add(Presence(user_id=booking.user_id, room_number=room_number, auto=True))
                booking.auto_presence_done = True
            db.commit()
        except Exception:  # noqa: BLE001
            log.exception("Fehler im Auto-Anwesenheits-Job")
            db.rollback()


def cleanup_old_bookings() -> None:
    """Löscht Buchungen endgültig, deren Ende länger als
    BOOKING_RETENTION_DAYS (30 Tage) zurückliegt (Datensparsamkeit)."""
    with SessionLocal() as db:
        try:
            cutoff = datetime.now() - timedelta(days=config.BOOKING_RETENTION_DAYS)
            result = db.execute(delete(Booking).where(Booking.end_at < cutoff))
            db.commit()
            if result.rowcount:
                log.info("%s Buchungen älter als %s Tage endgültig gelöscht.",
                         result.rowcount, config.BOOKING_RETENTION_DAYS)
        except Exception:  # noqa: BLE001
            log.exception("Fehler beim Löschen alter Buchungen")
            db.rollback()


def cleanup_presence() -> None:
    """Löscht am Tagesende sämtliche Anwesenheits-Einträge (kein Verlauf)."""
    with SessionLocal() as db:
        try:
            db.execute(delete(Presence))
            db.commit()
            log.info("Anwesenheitsliste zum Tagesende geleert.")
        except Exception:  # noqa: BLE001
            log.exception("Fehler beim Leeren der Anwesenheitsliste")
            db.rollback()


def process_reminders() -> None:
    with SessionLocal() as db:
        try:
            cfg = settings_service.get_all(db)
            if not (cfg["reminder.enabled"] and cfg["mail.enabled"]):
                return
            lead = timedelta(hours=int(cfg["reminder.lead_hours"]))
            now = datetime.now()
            bookings = db.scalars(
                select(Booking).where(
                    Booking.status == STATUS_ACTIVE,
                    Booking.reminder_sent.is_(False),
                    Booking.start_at > now,
                    Booking.start_at <= now + lead,
                )
            ).all()
            for booking in bookings:
                user = booking.user
                if user is None or not user.email:
                    booking.reminder_sent = True  # keine Zustellmöglichkeit
                    continue
                desk = booking.desk
                room = desk.room if desk else None
                when = (
                    booking.start_at.strftime("%d.%m.%Y (ganztägig)")
                    if booking.is_full_day
                    else f"{booking.start_at.strftime('%d.%m.%Y %H:%M')}–{booking.end_at.strftime('%H:%M')} Uhr"
                )
                body = (
                    f"Guten Tag {user.display_name},\n\n"
                    f"dies ist eine Erinnerung an Ihre Schreibtischbuchung:\n\n"
                    f"  Schreibtisch: {desk.name if desk else '–'}\n"
                    f"  Raum: {room.name} ({room.room_number})\n"
                    f"  Zeitraum: {when}\n\n"
                    f"Viele Grüße\n{cfg['app.name']}"
                )
                try:
                    mailer.send_mail(db, user.email, f"Erinnerung: Buchung {desk.name if desk else ''}", body)
                    booking.reminder_sent = True
                    # Sofort festschreiben: Scheitert eine spätere Mail bzw. der
                    # Job, würde diese Erinnerung sonst erneut verschickt
                    db.commit()
                    log.info("Erinnerung für Buchung %s an %s gesendet", booking.id, user.email)
                except Exception as exc:  # noqa: BLE001
                    log.warning("Erinnerung für Buchung %s fehlgeschlagen: %s", booking.id, exc)
            db.commit()
        except Exception:  # noqa: BLE001
            log.exception("Fehler im Erinnerungsjob")
            db.rollback()


def start() -> BackgroundScheduler:
    global _scheduler
    _scheduler = BackgroundScheduler(timezone="Europe/Berlin")
    _scheduler.add_job(process_reminders, "interval", seconds=60, id="reminders")
    _scheduler.add_job(process_auto_presence, "interval", seconds=60, id="auto_presence")
    _scheduler.add_job(cleanup_presence, "cron", hour=23, minute=59, id="presence_cleanup")
    _scheduler.add_job(cleanup_old_bookings, "cron", hour=2, minute=30, id="booking_cleanup")
    _scheduler.start()
    # Einmal sofort aufräumen, damit die Frist auch greift, wenn der Server
    # zur nächtlichen Job-Zeit nicht läuft.
    cleanup_old_bookings()
    return _scheduler


def shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)

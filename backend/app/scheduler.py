"""Hintergrundjob für Erinnerungsmails (APScheduler)."""
import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from . import config, mailer, settings_service
from .db import SessionLocal
from .models import Booking

log = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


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
                    Booking.status == "active",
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
                    f"Viele Grüße\n{config.APP_NAME}"
                )
                try:
                    mailer.send_mail(db, user.email, f"Erinnerung: Buchung {desk.name if desk else ''}", body)
                    booking.reminder_sent = True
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
    _scheduler.start()
    return _scheduler


def shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)

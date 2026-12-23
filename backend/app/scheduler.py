"""Hintergrundjobs (APScheduler): Erinnerungsmails, automatische Anwesenheit,
tägliche Anwesenheits-Bereinigung (Privacy by default: kein Verlauf)."""
import logging
from datetime import datetime, time, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from . import clock, config, geometry, mailer, security, settings_service
from .db import SessionLocal
from .i18n import fmt_date, fmt_datetime, mail_language, tr, use_language
from .models import Booking, Presence
from .services.booking_rules import (
    STATUS_ACTIVE,
    auto_presence_entry,
    clear_all_presence,
    purge_stale_presence,
    reset_auto_presence,
)

log = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def process_auto_presence() -> None:
    """Setzt Nutzer mit aktivierter Auto-Anwesenheit ab der gewählten Uhrzeit
    des Buchungstags auf 'anwesend' (höchstens einmal je Buchung). Vorher löscht er
    die Einträge vergangener Tage – je Standort also gleich nach dessen Mitternacht."""
    with SessionLocal() as db:
        try:
            if settings_service.get(db, "presence.visibility") == "off":
                clear_all_presence(db)
                db.commit()
                return
            # Erst Buchungen, dann die Liste: dieselbe Sperrreihenfolge wie clear_all_presence
            reset_auto_presence(db)
            purge_stale_presence(db)
            bookings = db.scalars(
                select(Booking).where(
                    Booking.status == STATUS_ACTIVE,
                    Booking.auto_presence.is_(True),
                    Booking.auto_presence_done.is_(False),
                    Booking.start_at < clock.booking_now(db, lambda now: clock.midnight(now) + timedelta(days=1)),
                    Booking.end_at > clock.booking_now(db),
                )
                .order_by(Booking.start_at)  # bei mehreren gilt die zuletzt begonnene
                # Gerade in Stornierung (gesperrt): überspringen, sonst erschiene die Person
                # trotz Freigabe als anwesend. Nicht warten (Deadlock mit Sammelstornos)
                .with_for_update(of=Booking, skip_locked=True)
            ).all()
            for booking in bookings:
                if booking.user is None or not booking.user.is_active:
                    continue
                now = clock.room_now(booking.desk.room)
                trigger = max(datetime.combine(now.date(), time(hour=int(booking.auto_presence_hour))), booking.start_at)
                if now < trigger:
                    continue
                # Eine selbst eingetragene Anwesenheit bleibt, eine automatische zieht mit um
                entry = auto_presence_entry(booking)
                db.execute(
                    pg_insert(Presence).values(user_id=booking.user_id, auto=True, **entry)
                    .on_conflict_do_update(index_elements=["user_id"], set_=entry, where=Presence.auto.is_(True))
                )
                booking.auto_presence_done = True
            db.commit()
        except Exception:  # noqa: BLE001
            log.exception("Fehler im Auto-Anwesenheits-Job")
            db.rollback()


def cleanup_old_bookings() -> None:
    """Löscht Buchungen endgültig, deren Ende länger als
    BOOKING_RETENTION_DAYS (30 Tage) zurückliegt, und abgelaufene Anmeldedaten (Datensparsamkeit)."""
    with SessionLocal() as db:
        try:
            cutoff = clock.booking_now(db, lambda now: now - timedelta(days=config.BOOKING_RETENTION_DAYS))
            result = db.execute(delete(Booking).where(Booking.end_at < cutoff))
            security.cleanup_expired(db)
            db.commit()
            if result.rowcount:
                log.info("%s Buchungen älter als %s Tage endgültig gelöscht.",
                         result.rowcount, config.BOOKING_RETENTION_DAYS)
        except Exception:  # noqa: BLE001
            log.exception("Fehler beim Löschen alter Buchungen")
            db.rollback()


def reminder_text(booking: Booking, app_name: str) -> tuple[str, str]:
    """(Betreff, Text) der Erinnerungsmail."""
    desk = booking.desk
    room = desk.room
    zimmer = geometry.zimmer_label_for_desk(desk)
    when = (
        tr("{date} (ganztägig)", date=fmt_date(booking.start_at))
        if booking.is_full_day
        else tr("{start}–{end} Uhr", start=fmt_datetime(booking.start_at), end=booking.end_at.strftime("%H:%M"))
    )
    zone = clock.zone_name(room)
    if zone != config.TIMEZONE and not booking.is_full_day:
        when += " " + tr("(Ortszeit {place})", place=zone.split("/")[-1].replace("_", " "))
    return tr("Erinnerung: Buchung {desk}", desk=desk.name), "\n".join([
        tr("Guten Tag {name},", name=booking.user.display_name),
        "",
        tr("dies ist eine Erinnerung an Ihre Schreibtischbuchung:"),
        "",
        "  " + tr("Schreibtisch: {desk}", desk=desk.name),
        *(["  " + tr("Raum: {room}", room=zimmer)] if zimmer else []),
        "  " + tr("Bereich: {area} ({number})", area=room.name, number=room.room_number),
        "  " + tr("Zeitraum: {period}", period=when),
        "",
        tr("Viele Grüße"),
        app_name,
    ])


MAIL_PAUSE = timedelta(minutes=5)
_mail_paused_until = datetime.min


def _pause_mail(exc: Exception) -> None:
    global _mail_paused_until
    _mail_paused_until = datetime.now() + MAIL_PAUSE
    log.warning("Mailversand gestört, Erinnerungen pausieren %d Minuten: %s",
                MAIL_PAUSE.total_seconds() // 60, mailer.log_text(exc))


def process_reminders() -> None:
    """Verschickt fällige Erinnerungen. Lehnt der Mailserver eine Mail endgültig ab,
    wird sie nicht wiederholt; ist er selbst gestört, pausiert der Versand – sonst
    liefe bis zum Buchungsbeginn jede Minute derselbe Fehlversuch."""
    if datetime.now() < _mail_paused_until:
        return
    with SessionLocal() as db:
        try:
            cfg = settings_service.get_all(db)
            if not (cfg["reminder.enabled"] and cfg["mail.enabled"]):
                return
            lead = timedelta(hours=int(cfg["reminder.lead_hours"]))
            now = clock.booking_now(db)
            due = (Booking.status == STATUS_ACTIVE, Booking.reminder_sent.is_(False),
                   Booking.start_at > now,
                   Booking.start_at <= clock.booking_now(db, lambda now: now + lead))
            relay_refused = None
            for booking_id in db.scalars(select(Booking.id).where(*due)).all():
                # Jede Mail kann Sekunden dauern: die Buchung unmittelbar vorher neu
                # lesen – sie kann inzwischen storniert, der Bereich gelöscht sein
                db.commit()
                db.expire_all()
                booking = db.scalar(select(Booking).where(Booking.id == booking_id, *due))
                if booking is None or not (booking.desk.is_active and booking.desk.room.is_active):
                    continue
                user = booking.user
                if user is None or not user.email:
                    booking.reminder_sent = True  # keine Zustellmöglichkeit
                    continue
                if not user.is_active:
                    continue
                with use_language(mail_language(db, user.preferred_language)):
                    subject, body = reminder_text(booking, settings_service.app_name(cfg))
                try:
                    mailer.send_mail(db, user.email, subject, body, patience=300)
                    booking.reminder_sent = True
                    # Sofort festschreiben: Scheitert eine spätere Mail bzw. der
                    # Job, würde diese Erinnerung sonst erneut verschickt
                    db.commit()
                    log.info("Erinnerung für Buchung %s gesendet", booking_id)  # ohne Person: Protokolle überdauern die Buchung
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    if mailer.is_relay_refused(exc):
                        relay_refused = exc  # Einstellung des Servers, betrifft nur manche Empfänger: später erneut
                    elif mailer.is_rejected(exc):
                        db.execute(update(Booking).where(Booking.id == booking_id).values(reminder_sent=True))
                        db.commit()
                        log.warning("Erinnerung für Buchung %s abgelehnt, kein neuer Versuch: %s", booking_id, mailer.log_text(exc))
                    elif mailer.is_outage(exc):
                        _pause_mail(exc)
                        return
                    else:
                        log.warning("Erinnerung für Buchung %s fehlgeschlagen: %s", booking_id, mailer.log_text(exc))
            db.commit()
            if relay_refused:
                _pause_mail(relay_refused)
        except Exception:  # noqa: BLE001
            log.exception("Fehler im Erinnerungsjob")
            db.rollback()


def start() -> BackgroundScheduler:
    global _scheduler
    _scheduler = BackgroundScheduler(timezone=config.TIMEZONE)
    _scheduler.add_job(process_reminders, "interval", seconds=60, id="reminders")
    _scheduler.add_job(process_auto_presence, "interval", seconds=60, id="auto_presence")
    _scheduler.add_job(cleanup_old_bookings, "cron", hour=2, minute=30, id="booking_cleanup")
    _scheduler.start()
    # Einmal sofort aufräumen, damit die Fristen auch greifen, wenn der Server
    # zur nächtlichen Job-Zeit nicht läuft.
    cleanup_old_bookings()
    process_auto_presence()
    return _scheduler


def shutdown() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)

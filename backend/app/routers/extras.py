"""Feiertage, Anwesenheitsliste, Featurewünsche und Fehlermeldungen (Nutzerseite)."""
import logging
import os
import uuid
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session

from .. import clock, config, geometry, holidays as holidays_mod, settings_service, virus_scan
from ..db import get_db
from ..deps import get_current_user, require_perms
from ..fields import Title
from ..i18n import fmt_date, fmt_datetime, tr
from ..models import Booking, BugReport, BugReportImage, FeatureRequest, FeatureVote, Location, Presence, Room, User
from ..services.booking_rules import STATUS_ACTIVE, PresenceShown, ensure_presence_consent, presence_audience, purge_stale_presence

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


# --- Feiertage (nur Anzeige; Buchung bleibt an jedem Tag möglich) --------------

@router.get("/holidays")
def holidays(
    start: date = Query(default=None),
    end: date = Query(default=None),
    location_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = date.today()
    start = start or today.replace(month=1, day=1)
    end = end or today.replace(month=12, day=31)
    if (end - start).days > 800:
        raise HTTPException(status_code=422, detail=tr("Zeitraum zu groß (max. 2 Jahre)."))
    location = db.get(Location, location_id) if location_id else None
    return holidays_mod.holidays_between(start, end, settings_service.get_all(db),
                                         location.country if location else "", location.region if location else "")


# --- Anwesenheitsliste ---------------------------------------------------------
# Privacy by default: Es wird ausschließlich der AKTUELLE Zustand gespeichert –
# kein Verlauf. Einträge vergangener Tage werden gelöscht (zusätzlich zum
# Hintergrundjob).

# Wer sie sieht, legt die Einstellung presence.visibility fest: alle Angemeldeten,
# nur Rollen mit dem Recht presence.view oder niemand (Funktion ausgeschaltet).

@router.get("/presence")
def presence_list(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    visibility = settings_service.get(db, "presence.visibility")
    if visibility == "off":
        return {"visibility": "off", "can_view": False, "audience": [],
                "me": {"present": False, "room_number": ""}, "present": []}
    can_view = visibility == "all" or user.has_perm("presence.view")
    purge_stale_presence(db)
    # Nach Namen sortiert: die Reihenfolge des Eintreffens soll nicht erkennbar sein
    entries = sorted(
        db.scalars(select(Presence)),
        key=lambda p: (p.user.display_name.casefold() if p.user else "", p.user_id),
    )
    me_entry = next((p for p in entries if p.user_id == user.id), None)
    return {
        "visibility": visibility,
        "can_view": can_view,
        # Transparenz: Wer sich einträgt, erfährt, welche Rollen die Angabe sehen
        "audience": presence_audience(db) if visibility == "permission" else [],
        "me": {
            "present": me_entry is not None,
            "room_number": me_entry.room_number if me_entry else "",
        },
        "present": [
            {
                "display_name": p.user.display_name if p.user else tr("Unbekannt"),
                "room_number": p.room_number,
            }
            for p in entries
            if can_view and p.user and p.user.is_active
        ],
    }


def _existing_room_numbers(db: Session) -> dict[str, list[Room]]:
    """Alle vergebenen Zimmer-Raumnummern der aktiven Bereiche mit ihren Bereichen."""
    numbers: dict[str, list[Room]] = {}
    for area in db.scalars(select(Room).where(Room.is_active.is_(True))):
        for zimmer in geometry.room_rects(area.layout):
            number = (zimmer.get("room_number") or "").strip()
            if number:
                numbers.setdefault(number, []).append(area)
    return numbers


def _presence_zone(db: Session, user: User, areas: list[Room], payload: "PresencePayload") -> str:
    """Zeitzone, deren Mitternacht den Eintrag beendet: die des angegebenen Raums, sonst der
    heutigen Buchung, sonst die des Browsers (wenn es sie an einem Standort gibt), sonst die
    des angezeigten Standorts. Wer nur einen fremden Plan ansieht, sitzt nicht dort."""
    today = db.scalars(select(Booking).where(
        Booking.user_id == user.id, Booking.status == STATUS_ACTIVE,
        Booking.end_at > clock.booking_now(db, clock.midnight),
        Booking.start_at < clock.booking_now(db, lambda now: clock.midnight(now) + timedelta(days=1)),
    ).order_by(Booking.start_at))
    likely = [clock.zone_name(booking.desk.room) for booking in today]
    used = {clock.zone_name(area) for area in areas} or {
        clock.zone_name(room) for room in db.scalars(select(Room).where(Room.is_active.is_(True)))}
    if browser := clock.same_time(payload.timezone, used):
        likely.append(browser)
    location = db.get(Location, payload.location_id) if payload.location_id else None
    if location is not None:
        likely.append(location.timezone or config.TIMEZONE)
    if not areas:
        return likely[0] if likely else used.pop() if len(used) == 1 else config.TIMEZONE
    # Dieselbe Raumnummer in mehreren Zeitzonen: im Zweifel die, in der der Tag zuerst endet
    return next((zone for zone in likely if zone in used), max(used, key=lambda zone: clock.now_in(zone).time()))


@router.get("/room-numbers")
def room_numbers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Vergebene Raumnummern (für Autocomplete, z. B. bei der Anwesenheitsbuchung)."""
    return sorted(_existing_room_numbers(db))


class PresencePayload(BaseModel):
    present: bool
    room_number: str = Field(default="", max_length=64)
    location_id: int | None = None  # Standort des angezeigten Bereichs
    timezone: str = Field(default="", max_length=64)  # Zeitzone des Browsers
    shown: PresenceShown | None = None  # Personenkreis, den die Seite angezeigt hat


@router.post("/presence")
def set_presence(
    payload: PresencePayload,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.present:
        if settings_service.get(db, "presence.visibility") == "off":
            raise HTTPException(status_code=409, detail=tr("Die Anwesenheitsliste ist ausgeschaltet."))
        ensure_presence_consent(db, payload.shown)
    purge_stale_presence(db)
    if payload.present:
        room_number = payload.room_number.strip()
        # Nur existierende Raumnummern zulassen (leer = ohne Raumangabe)
        areas = _existing_room_numbers(db).get(room_number, []) if room_number else []
        if room_number and not areas:
            raise HTTPException(
                status_code=422,
                detail=tr("Die Raumnummer '{number}' existiert nicht. Bitte wählen Sie eine vorhandene Raumnummer oder lassen Sie das Feld leer.", number=room_number),
            )
        # Atomar: parallele Klicks dürfen nicht an der Eindeutigkeit scheitern
        zone = _presence_zone(db, user, areas, payload)
        entry = {"room_number": room_number, "auto": False, "timezone": zone,
                 "since": clock.midnight(clock.now_in(zone))}
        db.execute(
            pg_insert(Presence).values(user_id=user.id, **entry)
            .on_conflict_do_update(index_elements=["user_id"], set_=entry)
        )
    else:
        db.execute(delete(Presence).where(Presence.user_id == user.id))
    return {"ok": True}


# --- Featurewünsche mit Voting -------------------------------------------------
# Aus, solange keine Rolle das Recht feedback.features hat

class FeaturePayload(BaseModel):
    title: Title
    description: str = Field(default="", max_length=4000)


def _feature_dict(f: FeatureRequest, user: User) -> dict:
    return {
        "id": f.id,
        "title": f.title,
        "description": f.description,
        "done": f.done,
        "created_by": f.user.display_name if f.user else tr("Unbekannt"),
        "created_at": fmt_date(f.created_at),
        "votes": len(f.votes),
        "my_vote": any(v.user_id == user.id for v in f.votes),
    }


@router.get("/features")
def list_features(db: Session = Depends(get_db), user: User = Depends(require_perms("feedback.features"))):
    features = db.scalars(select(FeatureRequest)).all()
    # Offene Wünsche nach Stimmen sortiert; umgesetzte ganz unten
    features.sort(key=lambda f: (f.done, -len(f.votes), f.created_at))
    return [_feature_dict(f, user) for f in features]


MAX_FEATURES_PER_DAY = 20


@router.post("/features", status_code=201)
def create_feature(
    payload: FeaturePayload,
    db: Session = Depends(get_db),
    user: User = Depends(require_perms("feedback.features")),
):
    # Obergrenze wie bei den Fehlermeldungen, die Sperre ordnet parallele Anfragen derselben Person
    db.execute(select(User.id).where(User.id == user.id).with_for_update(key_share=True))
    recent = db.scalar(select(func.count(FeatureRequest.id)).where(
        FeatureRequest.user_id == user.id, FeatureRequest.created_at >= datetime.now() - timedelta(days=1)
    )) or 0
    if recent >= MAX_FEATURES_PER_DAY:
        raise HTTPException(status_code=429, detail=tr(
            "Höchstens {max} Featurewünsche pro Tag. Bitte morgen erneut versuchen.", max=MAX_FEATURES_PER_DAY))
    feature = FeatureRequest(user_id=user.id, title=payload.title,
                             description=payload.description.strip())
    db.add(feature)
    db.flush()
    return _feature_dict(feature, user)


@router.post("/features/{feature_id}/vote")
def vote_feature(feature_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_perms("feedback.features"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail=tr("Featurewunsch nicht gefunden."))
    # Atomar: parallele Klicks dürfen nicht an der Unique-Bedingung scheitern
    db.execute(
        pg_insert(FeatureVote)
        .values(request_id=feature_id, user_id=user.id)
        .on_conflict_do_nothing(index_elements=["request_id", "user_id"])
    )
    db.flush()
    db.refresh(feature)
    return _feature_dict(feature, user)


@router.delete("/features/{feature_id}/vote")
def unvote_feature(feature_id: int, db: Session = Depends(get_db),
                   user: User = Depends(require_perms("feedback.features"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail=tr("Featurewunsch nicht gefunden."))
    db.execute(delete(FeatureVote).where(
        FeatureVote.request_id == feature_id, FeatureVote.user_id == user.id))
    db.flush()
    try:
        db.refresh(feature)
    except InvalidRequestError as exc:  # inzwischen gelöscht
        raise HTTPException(status_code=404, detail=tr("Featurewunsch nicht gefunden.")) from exc
    return _feature_dict(feature, user)


# --- Fehlermeldungen (Nutzer) ----------------------------------------------------

ALLOWED_IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
                       "image/webp": ".webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGES = 5


MAX_BUGREPORTS_PER_DAY = 20


def _check_report_limit(db: Session, user: User) -> None:
    """Obergrenze je Benutzer und Tag (Speicherplatz/Admin-Postfach)."""
    recent = db.scalar(select(func.count(BugReport.id)).where(
        BugReport.user_id == user.id, BugReport.created_at >= datetime.now() - timedelta(days=1)
    )) or 0
    if recent >= MAX_BUGREPORTS_PER_DAY:
        raise HTTPException(status_code=429,
                            detail=tr("Höchstens {max} Fehlermeldungen pro Tag. Bitte morgen erneut versuchen.", max=MAX_BUGREPORTS_PER_DAY))


@router.post("/bugreports", status_code=201)
def create_bugreport(
    title: Annotated[Title, Form()],
    description: str = Form(default="", max_length=8000),
    steps: str = Form(default="", max_length=8000),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if len(files) > MAX_IMAGES:
        raise HTTPException(status_code=422, detail=tr("Maximal {max} Bilder erlaubt.", max=MAX_IMAGES))
    _check_report_limit(db, user)
    # Erst ALLE Dateien prüfen und einlesen, dann schreiben (kein halber Bestand
    # bei einer ungültigen Datei)
    images: list[tuple[UploadFile, bytes]] = []
    for upload in files:
        if not upload.filename:
            continue
        if upload.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=422,
                                detail=tr("Nur Bilddateien (PNG, JPEG, GIF, WebP) sind erlaubt."))
        data = upload.file.read(MAX_IMAGE_SIZE + 1)
        if len(data) > MAX_IMAGE_SIZE:
            raise HTTPException(status_code=422, detail=tr("Bilder dürfen höchstens 5 MB groß sein."))
        virus_scan.check(data)
        images.append((upload, data))
    # Erst nach dem Virenscan sperren, er kann dauern: Die Sperre auf die eigene
    # Benutzerzeile ordnet parallele Meldungen derselben Person
    db.execute(select(User.id).where(User.id == user.id).with_for_update(key_share=True))
    _check_report_limit(db, user)

    report = BugReport(user_id=user.id, title=title,
                       description=description.strip(), steps=steps.strip())
    db.add(report)
    db.flush()

    target_dir = os.path.join(config.DATA_DIR, "bugreports", str(report.id))
    written: list[str] = []
    try:
        for upload, data in images:
            os.makedirs(target_dir, exist_ok=True)
            safe_name = f"{uuid.uuid4().hex}{ALLOWED_IMAGE_TYPES[upload.content_type]}"
            path = os.path.join(target_dir, safe_name)
            with open(path, "wb") as fh:
                fh.write(data)
            written.append(path)
            db.add(BugReportImage(report_id=report.id, filename=upload.filename[:255],
                                  content_type=upload.content_type, path=path))
        db.flush()
    except Exception as exc:
        for path in written:
            try:
                os.remove(path)
            except OSError:
                pass
        try:
            os.rmdir(target_dir)
        except OSError:
            pass
        if isinstance(exc, OSError):
            log.error("Screenshot konnte nicht gespeichert werden: %s", exc)
            raise HTTPException(status_code=500,
                                detail=tr("Screenshot konnte nicht gespeichert werden.")) from exc
        raise
    return {"id": report.id, "ok": True}


@router.get("/bugreports/mine")
def my_bugreports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    reports = db.scalars(
        select(BugReport).where(BugReport.user_id == user.id).order_by(BugReport.created_at.desc())
    ).all()
    return [
        {"id": r.id, "title": r.title, "status": r.status,
         "description": r.description or "", "steps": r.steps or "",
         "created_at": fmt_datetime(r.created_at),
         # Rückmeldungen der Administration (Verlauf)
         "comments": [
             {"text": c.text, "created_at": fmt_datetime(c.created_at)}
             for c in r.comments
         ]}
        for r in reports
    ]

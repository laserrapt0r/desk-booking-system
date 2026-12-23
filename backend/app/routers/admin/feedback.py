"""Administration: Fehlermeldungen (Status, Kommentare, Bilder) und Featurewünsche."""
import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import config
from ...db import get_db
from ...deps import require_perms
from ...i18n import fmt_datetime, tr
from ...models import BugReport, BugReportComment, FeatureRequest, User

router = APIRouter()


# --- Fehlermeldungen (Admin) --------------------------------------------------------

BUG_STATUSES = ("new", "in_progress", "resolved")


@router.get("/bugreports")
def list_bugreports(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    reports = db.scalars(select(BugReport).order_by(BugReport.created_at.desc())).all()
    return [
        {
            "id": r.id, "title": r.title, "description": r.description, "steps": r.steps,
            "status": r.status,
            "created_by": r.user.display_name if r.user else tr("Unbekannt"),
            "created_at": fmt_datetime(r.created_at),
            "images": [{"id": img.id, "filename": img.filename} for img in r.images],
            "comments": [
                {"id": c.id, "text": c.text,
                 "author": c.user.display_name if c.user else tr("Unbekannt"),
                 "created_at": fmt_datetime(c.created_at)}
                for c in r.comments
            ],
        }
        for r in reports
    ]


class BugStatusPayload(BaseModel):
    status: str = Field(pattern="^(new|in_progress|resolved)$")


class BugCommentPayload(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


@router.post("/bugreports/{report_id}/comments", status_code=201)
def add_bugreport_comment(report_id: int, payload: BugCommentPayload,
                          db: Session = Depends(get_db),
                          actor: User = Depends(require_perms("admin.settings"))):
    """Kommentar der Administration zu einer Fehlermeldung (Verlauf)."""
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=tr("Fehlermeldung nicht gefunden."))
    db.add(BugReportComment(report_id=report.id, user_id=actor.id, text=payload.text))
    return {"ok": True}


@router.put("/bugreports/{report_id}")
def update_bugreport(report_id: int, payload: BugStatusPayload, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=tr("Fehlermeldung nicht gefunden."))
    report.status = payload.status
    return {"ok": True}


@router.delete("/bugreports/{report_id}")
def delete_bugreport(report_id: int, db: Session = Depends(get_db),
                     _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=tr("Fehlermeldung nicht gefunden."))
    for image in report.images:
        try:
            os.remove(image.path)
        except OSError:
            pass
    try:
        os.rmdir(os.path.join(config.DATA_DIR, "bugreports", str(report.id)))
    except OSError:
        pass  # keine Bilder oder nicht leer
    db.delete(report)
    return {"ok": True}


@router.get("/bugreports/{report_id}/images/{image_id}")
def bugreport_image(report_id: int, image_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.settings"))):
    report = db.get(BugReport, report_id)
    image = next((i for i in (report.images if report else []) if i.id == image_id), None)
    if image is None or not os.path.isfile(image.path):
        raise HTTPException(status_code=404, detail=tr("Bild nicht gefunden."))
    with open(image.path, "rb") as fh:
        content = fh.read()
    return Response(content=content, media_type=image.content_type)


# --- Featurewünsche (Admin) ----------------------------------------------------------

class FeatureAdminPayload(BaseModel):
    done: bool


@router.put("/features/{feature_id}")
def update_feature(feature_id: int, payload: FeatureAdminPayload, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.settings"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail=tr("Featurewunsch nicht gefunden."))
    feature.done = payload.done
    return {"ok": True}


@router.delete("/features/{feature_id}")
def delete_feature(feature_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perms("admin.settings"))):
    feature = db.get(FeatureRequest, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail=tr("Featurewunsch nicht gefunden."))
    db.delete(feature)
    return {"ok": True}

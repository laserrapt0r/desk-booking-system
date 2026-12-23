"""Öffentliche Angaben der Installation: Logo, Impressum und Datenschutzerklärung (ohne Anmeldung)."""
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import branding, config
from ..db import get_db
from ..i18n import tr

router = APIRouter(prefix="/api")


@router.get("/logo")
def logo():
    if not os.path.isfile(config.LOGO_PATH):
        raise HTTPException(status_code=404, detail=tr("Kein Logo hinterlegt."))
    # Die Adresse enthält den Stand der Datei (branding.py): Ein neues Logo hat eine neue Adresse
    return FileResponse(config.LOGO_PATH, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})


@router.get("/legal/{page}")
def legal(page: str, db: Session = Depends(get_db)):
    text = branding.legal_text(db, page)
    if text is None:
        raise HTTPException(status_code=404, detail=tr("Diese Angaben sind nicht hinterlegt."))
    return text

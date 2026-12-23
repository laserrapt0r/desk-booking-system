"""Eigene Objektarten: Liste und Bilder für alle Angemeldeten (Buchungsplan und Editor)."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import object_types
from ..db import get_db
from ..deps import get_current_user
from ..i18n import tr
from ..models import ObjectType, User

router = APIRouter(prefix="/api/object-types")


@router.get("")
def list_object_types(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [object_types.as_dict(kind) for kind in object_types.all_types(db)]


@router.get("/{key}/image")
def object_type_image(key: str, v: str = "", db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    image, stand = db.execute(select(ObjectType.image, ObjectType.image_hash).where(ObjectType.key == key)).first() or (None, "")
    if image is None:
        raise HTTPException(status_code=404, detail=tr("Kein Bild hinterlegt."))
    # Nur der Stand aus der Adresse darf lange im Browser bleiben: Vielleicht ist das Bild inzwischen ein neueres
    cache = "private, max-age=31536000, immutable" if v == stand else "no-store"
    return Response(image, media_type="image/png", headers={"Cache-Control": cache})

"""Administration: eigene Objektarten (Administration → Objekte)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import object_types
from ...db import get_db
from ...deps import require_perms
from ...fields import Name
from ...i18n import tr
from ...locks import OBJECT_TYPES, advisory_lock
from ...models import ObjectType, User

router = APIRouter(prefix="/object-types")

TypeName = Annotated[Name, Field(max_length=100)]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class ObjectTypePayload(BaseModel):
    name: TypeName
    w: object_types.Centimetres = 100
    h: object_types.Centimetres = 100
    hover: bool = True
    furniture: bool = False
    color: Color = "#94a3b8"


class ObjectTypeUpdate(BaseModel):
    """Nur mitgeschickte Felder ändern."""
    name: TypeName | None = None
    w: object_types.Centimetres | None = None
    h: object_types.Centimetres | None = None
    hover: bool | None = None
    furniture: bool | None = None
    color: Color | None = None


def _get(db: Session, key: str) -> ObjectType:
    kind = db.scalar(select(ObjectType).where(ObjectType.key == key).with_for_update())
    if kind is None:
        raise HTTPException(status_code=404, detail=tr("Diese Objektart gibt es nicht mehr."))
    return kind


def _ensure_name_free(db: Session, name: str, key: str = "") -> None:
    """Gleiche Namen wären in der Objektauswahl nicht zu unterscheiden."""
    if any(kind.name.casefold() == name.casefold() and kind.key != key for kind in db.scalars(select(ObjectType))):
        raise HTTPException(status_code=409, detail=tr("Eine eigene Objektart mit diesem Namen gibt es bereits."))


@router.post("", status_code=201)
def create_object_type(payload: ObjectTypePayload, db: Session = Depends(get_db),
                       _: User = Depends(require_perms("admin.settings"))):
    advisory_lock(db, OBJECT_TYPES)
    _ensure_name_free(db, payload.name)
    object_types.ensure_room_for(db, extra_types=1)
    kind = ObjectType(key=object_types.new_key(), **payload.model_dump())
    db.add(kind)
    db.flush()
    return object_types.as_dict(kind)


@router.put("/{key}")
def update_object_type(key: str, payload: ObjectTypeUpdate, db: Session = Depends(get_db),
                       _: User = Depends(require_perms("admin.settings"))):
    advisory_lock(db, OBJECT_TYPES)
    kind = _get(db, key)
    changes = payload.model_dump(exclude_none=True)
    if "name" in changes:
        _ensure_name_free(db, changes["name"], key)
    for field, value in changes.items():
        setattr(kind, field, value)
    return object_types.as_dict(kind)


@router.delete("/{key}")
def delete_object_type(key: str, db: Session = Depends(get_db),
                       _: User = Depends(require_perms("admin.settings"))):
    advisory_lock(db, OBJECT_TYPES)  # gerade gespeicherte Pläne abwarten
    kind = _get(db, key)
    areas = [f"{room.name} ({room.room_number})" for room in object_types.rooms_using(db, key)]
    if areas:
        shown = ", ".join(areas[:5]) + (" " + tr("(und {n} weitere)", n=len(areas) - 5) if len(areas) > 5 else "")
        raise HTTPException(status_code=409, detail=tr(
            "Die Objektart wird noch verwendet und kann nicht gelöscht werden. Plan oder Entwurf von: {areas}", areas=shown))
    db.delete(kind)
    return {"ok": True}


@router.put("/{key}/image")
def upload_image(key: str, file: UploadFile, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.settings"))):
    data = file.file.read(object_types.MAX_UPLOAD + 1)
    if len(data) > object_types.MAX_UPLOAD:
        raise HTTPException(status_code=422, detail=tr("Bilder dürfen höchstens 5 MB groß sein."))
    clean = object_types.checked_image(data)  # vor den Sperren: der Virenscan kann dauern
    advisory_lock(db, OBJECT_TYPES)
    kind = _get(db, key)
    object_types.set_image(db, kind, clean)
    return object_types.as_dict(kind)


@router.delete("/{key}/image")
def delete_image(key: str, db: Session = Depends(get_db), _: User = Depends(require_perms("admin.settings"))):
    kind = _get(db, key)
    kind.image, kind.image_hash = None, ""
    return object_types.as_dict(kind)

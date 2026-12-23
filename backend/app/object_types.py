"""Eigene Objektarten für den Raumplan: in der Administration angelegt, mit oder ohne Bild.

Layout-Elemente nennen sie als Typ `custom:<Schlüssel>`. Eine verwendete Art lässt sich nicht löschen,
ein Plan mit einer unbekannten nicht speichern; Pläne verweisen also nie ins Leere."""
import secrets
from collections.abc import Iterable
from typing import Annotated, Any

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, undefer

from . import images, virus_scan
from .i18n import tr
from .locks import OBJECT_TYPES, advisory_lock
from .models import ObjectType, Room

PREFIX = "custom:"
KEY_PATTERN = r"^custom:[0-9a-f]{12}$"
Key = Annotated[str, Field(pattern=KEY_PATTERN)]
Centimetres = Annotated[int, Field(ge=1, le=2000)]

MAX_TYPES = 200
MAX_UPLOAD = 5 * 1024 * 1024
IMAGE_SIZE = (512, 512)
MAX_IMAGE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024  # zusammen, damit der Raum-Export unter der Grenze des Imports bleibt


def new_key() -> str:
    return PREFIX + secrets.token_hex(6)


def as_dict(kind: ObjectType) -> dict[str, Any]:
    return {
        "key": kind.key, "name": kind.name, "w": kind.w, "h": kind.h, "hover": kind.hover,
        "furniture": kind.furniture, "color": kind.color,
        # Die Adresse enthält den Stand des Bildes: Ein neues Bild hat eine neue Adresse
        "image": f"/api/object-types/{kind.key}/image?v={kind.image_hash}" if kind.image_hash else "",
    }


def all_types(db: Session, with_images: bool = False) -> list[ObjectType]:
    query = select(ObjectType).options(undefer(ObjectType.image)) if with_images else select(ObjectType)
    return sorted(db.scalars(query), key=lambda kind: (kind.name.casefold(), kind.key))


def furniture_names(db: Session) -> dict[str, str]:
    """Eigene Arten, die andere Einrichtung nicht überlappen dürfen, mit Namen."""
    return {kind.key: kind.name for kind in db.scalars(select(ObjectType).where(ObjectType.furniture.is_(True)))}


def ensure_room_for(db: Session, extra_types: int = 0, extra_bytes: int = 0, except_key: str = "") -> None:
    count, size = db.execute(select(
        func.count(ObjectType.key),
        func.coalesce(func.sum(func.length(ObjectType.image)).filter(ObjectType.key != except_key), 0))).one()
    if extra_types and count + extra_types > MAX_TYPES:
        raise HTTPException(status_code=422, detail=tr("Es sind höchstens {max} eigene Objektarten möglich.", max=MAX_TYPES))
    if extra_bytes and size + extra_bytes > MAX_TOTAL_BYTES:
        raise HTTPException(status_code=422, detail=tr("Die Bilder aller eigenen Objektarten sind zusammen zu groß. Bitte ein kleineres oder einfacheres Bild verwenden."))


def checked_image(data: bytes) -> bytes:
    """Hochgeladenes Bild auf Schadsoftware geprüft und vollständig neu erzeugt."""
    virus_scan.check(data)
    try:
        return images.rebuild(data, IMAGE_SIZE, MAX_IMAGE_BYTES)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def set_image(db: Session, kind: ObjectType, clean: bytes) -> None:
    ensure_room_for(db, extra_bytes=len(clean), except_key=kind.key)
    kind.image, kind.image_hash = clean, images.fingerprint(clean)


def used_keys(layout: dict | None) -> set[str]:
    return {e["type"] for e in (layout or {}).get("elements", []) if str(e.get("type")).startswith(PREFIX)}


def ensure_known(db: Session, layouts: Iterable[dict | None]) -> None:
    """Vor dem Speichern eines Plans: Alle verwendeten eigenen Arten gibt es noch, und bis zum
    Ende dieser Transaktion löscht sie niemand."""
    keys = set().union(*(used_keys(layout) for layout in layouts))
    if not keys:
        return
    advisory_lock(db, OBJECT_TYPES, shared=True)
    if keys - set(db.scalars(select(ObjectType.key).where(ObjectType.key.in_(keys)))):
        raise HTTPException(status_code=422, detail=tr("Der Plan verwendet eine eigene Objektart, die es nicht mehr gibt. Bitte die gestrichelt gezeichneten Objekte entfernen."))


def rooms_using(db: Session, key: str) -> list[Room]:
    """Bereiche, deren Plan oder Entwurf die Art enthält."""
    elements = {"elements": [{"type": key}]}
    return list(db.scalars(select(Room).where(
        or_(Room.layout.contains(elements), Room.draft.contains({"layout": elements}))).order_by(Room.room_number)))

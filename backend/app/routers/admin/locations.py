"""Administration: Standorte und Stockwerke."""
import os
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import clock, config, holidays
from ...db import get_db
from ...deps import require_any_admin_perm, require_perms
from ...fields import Name, SortOrder
from ...i18n import tr
from ...models import Floor, Location, Room, User

router = APIRouter()


# --- Standorte & Stockwerke -----------------------------------------------------

class LocationPayload(BaseModel):
    name: Name = "Standort"
    address: str = Field(default="", max_length=1000)
    sort_order: SortOrder = 0
    country: str = Field(default="", max_length=2)
    region: str = Field(default="", max_length=32)
    timezone: str = Field(default="", max_length=64)


class FloorPayload(BaseModel):
    location_id: int
    name: Name = "Stockwerk"
    sort_order: SortOrder = 0


class FloorUpdate(FloorPayload):
    location_id: int | None = None


# Beim Ändern gelten nur die mitgeschickten Felder: Umsortieren schreibt sonst Namen und
# Adressen zurück, die inzwischen jemand anderes geändert hat
def _apply(target: Location | Floor, payload: BaseModel) -> None:
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(target, key, value)


def _checked(location: Location) -> Location:
    try:
        clock.check_place(location.country, location.region, location.timezone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return location


_MAIN_ZONES = {"AU": "Australia/Sydney", "BR": "America/Sao_Paulo", "CA": "America/Toronto", "RU": "Europe/Moscow"}


@lru_cache(maxsize=1)
def _country_zones() -> dict[str, list[str]]:
    """Gebräuchliche Zeitzonen je Land aus der Zeitzonendatenbank des Systems."""
    zones: dict[str, list[str]] = {}
    path = "/usr/share/zoneinfo/zone.tab"
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as lines:
            for line in lines:
                if not line.startswith("#"):
                    code, _, zone = line.rstrip("\n").split("\t")[:3]
                    zones.setdefault(code, []).append(zone)
    # Die erste schlägt die Oberfläche vor; die Datei ordnet manche Länder nach der Lage
    for code, zone in _MAIN_ZONES.items():
        if zone in zones.get(code, []):
            zones[code].sort(key=lambda other, main=zone: other != main)
    return zones


@router.get("/places")
def places(_: User = Depends(require_any_admin_perm)):
    """Auswahl für Land und Zeitzone; die Namen der Länder kennt der Browser."""
    zones = _country_zones()
    return {"countries": holidays.COUNTRIES, "zones": zones, "default_timezone": config.TIMEZONE,
            "timezones": sorted({zone for group in zones.values() for zone in group} | {"UTC", config.TIMEZONE})}


@router.get("/places/{country}")
def regions(country: str, _: User = Depends(require_any_admin_perm)):
    if country not in holidays.COUNTRIES:
        raise HTTPException(status_code=404, detail=tr("Unbekanntes Land: {country}", country=country))
    return sorted(({"code": code, "name": name} for code, name in holidays.regions(country).items()),
                  key=lambda region: region["name"])


@router.get("/locations")
def list_locations(db: Session = Depends(get_db), _: User = Depends(require_perms("admin.rooms"))):
    locations = db.scalars(
        select(Location).order_by(Location.sort_order, Location.name)
    ).all()
    return [
        {
            "id": loc.id, "name": loc.name, "address": loc.address, "sort_order": loc.sort_order,
            "country": loc.country, "region": loc.region,
            "region_name": holidays.regions(loc.country).get(loc.region, "") if loc.region else "",
            "timezone": loc.timezone, "local_time": clock.now_in(loc.timezone).isoformat(timespec="minutes"),
            "floors": [
                {"id": f.id, "name": f.name, "sort_order": f.sort_order,
                 "room_count": db.scalar(select(func.count(Room.id)).where(Room.floor_id == f.id))}
                for f in loc.floors
            ],
        }
        for loc in locations
    ]


@router.post("/locations", status_code=201)
def create_location(payload: LocationPayload, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    location = _checked(Location(**payload.model_dump()))
    db.add(location)
    db.flush()
    return {"id": location.id}


@router.put("/locations/{location_id}")
def update_location(location_id: int, payload: LocationPayload, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    location = db.get(Location, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail=tr("Standort nicht gefunden."))
    _apply(location, payload)
    if payload.model_fields_set & {"country", "region", "timezone"}:
        _checked(location)
    return {"ok": True}


@router.delete("/locations/{location_id}")
def delete_location(location_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perms("admin.rooms"))):
    # Sperren: Ein gerade hierher verschobener Bereich oder ein neues Stockwerk wird abgewartet und
    # dann gesehen, spätere scheitern am Fremdschlüssel (409)
    location = db.get(Location, location_id, with_for_update=True)
    if location is None:
        raise HTTPException(status_code=404, detail=tr("Standort nicht gefunden."))
    floor_ids = db.scalars(select(Floor.id).where(Floor.location_id == location_id)
                           .order_by(Floor.id).with_for_update()).all()
    db.expire(location, ["floors"])
    if floor_ids and db.scalar(select(Room).where(Room.floor_id.in_(floor_ids)).limit(1)):
        raise HTTPException(status_code=409,
                            detail=tr("Der Standort enthält noch Gänge/Bereiche. Bitte zuerst umziehen."))
    db.delete(location)
    return {"ok": True}


def _check_floor_name(db: Session, location_id: int, name: str) -> None:
    """Export und Import erkennen ein Stockwerk an seinem Namen: je Standort eindeutig."""
    if db.scalar(select(Floor.id).where(Floor.location_id == location_id, Floor.name == name).limit(1)):
        raise HTTPException(status_code=409, detail=tr("Das Stockwerk '{name}' gibt es an diesem Standort schon.", name=name))


@router.post("/floors", status_code=201)
def create_floor(payload: FloorPayload, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    if db.get(Location, payload.location_id, with_for_update={"key_share": True}) is None:
        raise HTTPException(status_code=404, detail=tr("Standort nicht gefunden."))
    _check_floor_name(db, payload.location_id, payload.name)
    floor = Floor(**payload.model_dump())
    db.add(floor)
    db.flush()
    return {"id": floor.id}


@router.put("/floors/{floor_id}")
def update_floor(floor_id: int, payload: FloorUpdate, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    floor = db.get(Floor, floor_id, with_for_update={"key_share": True})
    if floor is None:
        raise HTTPException(status_code=404, detail=tr("Stockwerk nicht gefunden."))
    if "location_id" in payload.model_fields_set and (
            payload.location_id is None or db.get(Location, payload.location_id) is None):
        raise HTTPException(status_code=404, detail=tr("Standort nicht gefunden."))
    wanted = {"location_id": floor.location_id, "name": floor.name, **payload.model_dump(exclude_unset=True)}
    if (wanted["location_id"], wanted["name"]) != (floor.location_id, floor.name):  # Altbestand bleibt bearbeitbar
        _check_floor_name(db, wanted["location_id"], wanted["name"])
    _apply(floor, payload)
    return {"ok": True}


@router.delete("/floors/{floor_id}")
def delete_floor(floor_id: int, db: Session = Depends(get_db),
                 _: User = Depends(require_perms("admin.rooms"))):
    floor = db.get(Floor, floor_id, with_for_update=True)  # siehe delete_location
    if floor is None:
        raise HTTPException(status_code=404, detail=tr("Stockwerk nicht gefunden."))
    if db.scalar(select(Room).where(Room.floor_id == floor_id).limit(1)):
        raise HTTPException(status_code=409,
                            detail=tr("Das Stockwerk enthält noch Gänge/Bereiche. Bitte zuerst umziehen."))
    db.delete(floor)
    return {"ok": True}

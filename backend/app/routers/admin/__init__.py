"""Administrations-API (Präfix /api/admin), aufgeteilt nach Fachbereichen."""
from fastapi import APIRouter

from . import config, dashboard, feedback, locations, object_types, rooms, users

router = APIRouter(prefix="/api/admin")
for _module in (dashboard, users, rooms, locations, object_types, config, feedback):
    router.include_router(_module.router)

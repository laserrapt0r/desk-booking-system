"""Administrations-API (Präfix /api/admin), aufgeteilt nach Fachbereichen."""
from fastapi import APIRouter

from . import config, dashboard, feedback, locations, rooms, users

router = APIRouter(prefix="/api/admin")
for _module in (dashboard, users, rooms, locations, config, feedback):
    router.include_router(_module.router)

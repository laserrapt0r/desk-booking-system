"""Kleine gemeinsame Helfer rund um Bereiche (Gänge) und ihre Einordnung."""
from ..models import Room


def default_layout() -> dict:
    """Leeres Standard-Layout eines neuen Bereichs (immer eine frische Kopie)."""
    return {"width": 1000, "height": 600, "elements": []}


def layout_or_default(room: Room) -> dict:
    return room.layout or default_layout()


def location_floor_names(room: Room) -> tuple[str, str]:
    """(Standortname, Stockwerkname) eines Bereichs; leer, wenn nicht zugeordnet."""
    floor = room.floor
    location = floor.location if floor else None
    return (location.name if location else ""), (floor.name if floor else "")


def room_sort_key(room: Room) -> tuple:
    """Sortierung: Standort → Stockwerk → Reihenfolge im Stockwerk → Nummer."""
    floor = room.floor
    location = floor.location if floor else None
    return (
        location.sort_order if location else 999,
        location.name if location else "",
        floor.sort_order if floor else 999,
        floor.name if floor else "",
        room.sort_order or 0,
        room.room_number,
    )

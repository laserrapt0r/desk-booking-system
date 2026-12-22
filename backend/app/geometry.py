"""Geometrie des Layout-JSON: Zimmer, Punkt-in-Zimmer, Platzierungsregeln.

Zimmer sind Layout-Elemente vom Typ "room" (Rechteck oder Polygon über
"points"); Schreibtische müssen mit ihrem Mittelpunkt in einem Zimmer liegen.
Einrichtungsobjekte (Tische, Schränke) dürfen sich nicht überlappen (Prüfung
über achsenparallele Hüllrechtecke der ggf. rotierten Objekte).
"""
import math

# Einrichtung, die der Überlappungsprüfung unterliegt (Sicherheits-Icons sind
# wandmontiert und ausgenommen)
FURNITURE_ELEMENT_TYPES = ("cabinet", "locker", "server", "copier", "supply_cabinet",
                           "shredder", "viko_system", "kicker")

FURNITURE_LABELS = {
    "cabinet": "Schrank", "locker": "Spind", "server": "Server",
    "copier": "Kopierer", "supply_cabinet": "Büromittelschrank",
    "viko_system": "Viko-System", "kicker": "Tischkicker",
    "shredder": "Aktenvernichter",
}


def finite(value, default: float = 0.0) -> float:
    """Gespeicherte Zahl für die Ausgabe: NaN/Unendlich (Altbestand) würden die
    JSON-Antwort für alle Nutzer scheitern lassen."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    return value if math.isfinite(value) else default


def desk_box(d) -> dict:
    """Position und Größe eines Tisches, auf endliche Werte bereinigt."""
    return {
        "x": finite(d.x), "y": finite(d.y),
        "w": finite(d.w, 120.0), "h": finite(d.h, 70.0),
        "rotation": finite(d.rotation),
    }


def room_rects(layout: dict | None) -> list[dict]:
    """Alle Zimmer-Elemente eines Layouts."""
    return [e for e in (layout or {}).get("elements", []) if e.get("type") == "room"]


def point_in_polygon(px: float, py: float, points: list[dict]) -> bool:
    """Ray-Casting-Test für Polygon-Zimmer (z. B. Trapeze)."""
    inside = False
    j = len(points) - 1
    for i in range(len(points)):
        xi, yi = points[i]["x"], points[i]["y"]
        xj, yj = points[j]["x"], points[j]["y"]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def point_in_zimmer(zimmer: dict, px: float, py: float) -> bool:
    """Liegt der Punkt im Zimmer (Polygon, sonst Rechteck inkl. Rand)?"""
    points = zimmer.get("points") or []
    if len(points) >= 3:
        return point_in_polygon(px, py, points)
    return (zimmer["x"] <= px <= zimmer["x"] + zimmer["w"]
            and zimmer["y"] <= py <= zimmer["y"] + zimmer["h"])


def center(x: float, y: float, w: float, h: float) -> tuple[float, float]:
    return x + w / 2, y + h / 2


def zimmer_at(layout: dict | None, px: float, py: float) -> dict | None:
    """Erstes Zimmer, das den Punkt enthält (oder None)."""
    for zimmer in room_rects(layout):
        if point_in_zimmer(zimmer, px, py):
            return zimmer
    return None


def center_in_any_room(layout: dict | None, x: float, y: float, w: float, h: float) -> bool:
    return zimmer_at(layout, *center(x, y, w, h)) is not None


def zimmer_label_for_desk(desk) -> str:
    """Bezeichnung des Zimmers, in dem ein Schreibtisch steht
    (Raumnummer, sonst Beschriftung; leer wenn keinem Zimmer zuordenbar)."""
    layout = desk.room.layout if desk.room else None
    zimmer = zimmer_at(layout, *center(desk.x, desk.y, desk.w, desk.h))
    if zimmer is None:
        return ""
    return (zimmer.get("room_number") or "").strip() or (zimmer.get("text") or "").strip()


def rotated_aabb(x: float, y: float, w: float, h: float, rotation: float) -> tuple[float, float, float, float]:
    """Achsenparalleles Hüllrechteck eines um den Mittelpunkt rotierten Rechtecks."""
    cx, cy = center(x, y, w, h)
    rad = math.radians(rotation or 0)
    half_w = (abs(w * math.cos(rad)) + abs(h * math.sin(rad))) / 2
    half_h = (abs(w * math.sin(rad)) + abs(h * math.cos(rad))) / 2
    return cx - half_w, cy - half_h, cx + half_w, cy + half_h


def overlaps(a: tuple, b: tuple, tolerance: float = 1.0) -> bool:
    return (
        a[0] < b[2] - tolerance and a[2] > b[0] + tolerance
        and a[1] < b[3] - tolerance and a[3] > b[1] + tolerance
    )


def validate_furniture(layout: dict, desks: list[dict]) -> list[str]:
    """Prüft Platzierungsregeln; liefert Liste verständlicher Fehlermeldungen.

    - Aktive Schreibtische müssen in einem Zimmer liegen.
    - Einrichtungsobjekte (aktive Tische + Schränke) dürfen sich nicht überlappen.
    """
    errors: list[str] = []
    if not room_rects(layout):
        if any(d.get("is_active", True) for d in desks):
            errors.append("Es ist kein Zimmer angelegt. Bitte zuerst ein Zimmer (Raum) platzieren.")
        return errors

    furniture: list[tuple[str, tuple]] = []
    for desk in desks:
        if not desk.get("is_active", True):
            continue
        if not center_in_any_room(layout, desk["x"], desk["y"], desk["w"], desk["h"]):
            errors.append(f"Schreibtisch '{desk['name']}' liegt außerhalb eines Zimmers.")
        furniture.append((f"Schreibtisch '{desk['name']}'",
                          rotated_aabb(desk["x"], desk["y"], desk["w"], desk["h"], desk.get("rotation", 0))))
    for element in (layout or {}).get("elements", []):
        if element.get("type") in FURNITURE_ELEMENT_TYPES:
            kind = FURNITURE_LABELS.get(element.get("type"), "Objekt")
            label = f"{kind} '{element.get('text') or element.get('id')}'"
            furniture.append((label, rotated_aabb(element["x"], element["y"],
                                                  element["w"], element["h"], element.get("rotation", 0))))
    for i, (name_a, box_a) in enumerate(furniture):
        for name_b, box_b in furniture[i + 1:]:
            if overlaps(box_a, box_b):
                errors.append(f"{name_a} überlappt mit {name_b}.")
    return errors

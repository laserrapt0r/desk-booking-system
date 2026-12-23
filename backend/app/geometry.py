"""Geometrie des Layout-JSON: Zimmer, Punkt-in-Zimmer, Platzierungsregeln.

Zimmer sind Layout-Elemente vom Typ "room" (Rechteck oder Polygon über
"points"); Schreibtische müssen mit ihrem Mittelpunkt in einem Zimmer liegen.
Einrichtungsobjekte (Tische, Schränke) dürfen sich nicht überlappen – exakte
Prüfung der gedrehten Rechtecke, identisch zum Editor (frontend/public/js/geometry.js).
"""
import itertools
import math
from collections.abc import Iterator

from .i18n import tr

# Einrichtung, die der Überlappungsprüfung unterliegt (Sicherheits-Icons sind
# wandmontiert und ausgenommen)
FURNITURE_ELEMENT_TYPES = ("cabinet", "locker", "server", "copier", "supply_cabinet",
                           "shredder", "viko_system", "kicker")

FURNITURE_LABELS = {
    "cabinet": "Schrank",  # tr
    "locker": "Spind",  # tr
    "server": "Server",  # tr
    "copier": "Kopierer",  # tr
    "supply_cabinet": "Büromittelschrank",  # tr
    "viko_system": "Viko-System",  # tr
    "kicker": "Tischkicker",  # tr
    "shredder": "Aktenvernichter",  # tr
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


def zimmer_label_for_desk(desk) -> str:
    """Bezeichnung des Zimmers, in dem ein Schreibtisch steht
    (Raumnummer, sonst Beschriftung; leer wenn keinem Zimmer zuordenbar)."""
    layout = desk.room.layout if desk.room else None
    zimmer = zimmer_at(layout, *center(desk.x, desk.y, desk.w, desk.h))
    if zimmer is None:
        return ""
    return (zimmer.get("room_number") or "").strip() or (zimmer.get("text") or "").strip()


def zimmer_number_for_desk(desk) -> str:
    """Nur die Raumnummer des Zimmers (leer, wenn das Zimmer keine hat)."""
    layout = desk.room.layout if desk.room else None
    zimmer = zimmer_at(layout, *center(desk.x, desk.y, desk.w, desk.h))
    return (zimmer.get("room_number") or "").strip() if zimmer else ""


def rotated_aabb(x: float, y: float, w: float, h: float, rotation: float) -> tuple[float, float, float, float]:
    """Achsenparalleles Hüllrechteck eines um den Mittelpunkt rotierten Rechtecks."""
    cx, cy = center(x, y, w, h)
    rad = math.radians(rotation or 0)
    half_w = (abs(w * math.cos(rad)) + abs(h * math.sin(rad))) / 2
    half_h = (abs(w * math.sin(rad)) + abs(h * math.cos(rad))) / 2
    return cx - half_w, cy - half_h, cx + half_w, cy + half_h


def rotated_corners(x: float, y: float, w: float, h: float, rotation: float) -> list[tuple[int, int]]:
    """Eckpunkte des gedrehten Rechtecks, wie im Editor auf ganze px gerundet
    (floor(v + 0.5) entspricht Math.round in JavaScript)."""
    cx, cy = center(x, y, w, h)
    rad = math.radians(rotation or 0)
    cos, sin = math.cos(rad), math.sin(rad)
    corners = []
    for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
        dx, dy = px - cx, py - cy
        corners.append((math.floor(cx + dx * cos - dy * sin + 0.5),
                        math.floor(cy + dx * sin + dy * cos + 0.5)))
    return corners


def _aabb_overlap(a: tuple, b: tuple, tolerance: float = 1.0) -> bool:
    return (
        a[0] < b[2] - tolerance and a[2] > b[0] + tolerance
        and a[1] < b[3] - tolerance and a[3] > b[1] + tolerance
    )


def rects_overlap(corners_a: list[tuple], corners_b: list[tuple], tolerance: float = 1.0) -> bool:
    """Exakte Überlappung zweier gedrehter Rechtecke über die Trennachsen;
    1 px Toleranz, damit bündig anliegende Kanten nicht als Überlappung zählen."""
    for poly in (corners_a, corners_b):
        for i, (x1, y1) in enumerate(poly):
            x2, y2 = poly[(i + 1) % len(poly)]
            length = math.hypot(x2 - x1, y2 - y1) or 1
            ax, ay = (y2 - y1) / length, (x1 - x2) / length
            a = [x * ax + y * ay for x, y in corners_a]
            b = [x * ax + y * ay for x, y in corners_b]
            if max(a) <= min(b) + tolerance or max(b) <= min(a) + tolerance:
                return False
    return True


def _shape(item: dict) -> tuple[tuple, list[tuple]]:
    """(Hüllrechteck für den Grobtest, Eckpunkte für die exakte Prüfung)"""
    box = (item["x"], item["y"], item["w"], item["h"], item.get("rotation", 0))
    return rotated_aabb(*box), rotated_corners(*box)


def polygon_self_intersects(points: list[dict]) -> bool:
    """Überschneiden sich zwei nicht benachbarte Wände? (wie polygonSelfIntersects im Editor)"""
    def side(a: dict, b: dict, c: dict) -> int:
        value = (b["x"] - a["x"]) * (c["y"] - a["y"]) - (b["y"] - a["y"]) * (c["x"] - a["x"])
        return (value > 0) - (value < 0)

    n = len(points)
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue  # schließende Wand grenzt an die erste
            a, b, c, d = points[i], points[i + 1], points[j], points[(j + 1) % n]
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return True
    return False


def validate_furniture(layout: dict, desks: list[dict], own_furniture: dict[str, str] | None = None) -> Iterator[str]:
    """Prüft Platzierungsregeln; liefert nach und nach verständliche Fehlermeldungen. Der
    Aufrufer nimmt nur so viele, wie er zeigt: Tausend übereinanderliegende Tische ergäben
    sonst eine halbe Million Meldungen.

    - Die Wände eines Zimmers dürfen sich nicht überschneiden.
    - Aktive Schreibtische müssen in einem Zimmer liegen.
    - Einrichtungsobjekte (aktive Tische + Schränke) dürfen sich nicht überlappen.

    own_furniture: eigene Objektarten, für die das auch gilt (Typ → Name).
    """
    rooms = room_rects(layout)
    if not rooms:
        if any(d.get("is_active", True) for d in desks):
            yield tr("Es ist kein Zimmer angelegt. Bitte zuerst ein Zimmer (Raum) platzieren.")
        return

    for zimmer in rooms:
        if polygon_self_intersects(zimmer.get("points") or []):
            name = zimmer.get("room_number") or zimmer.get("text") or zimmer.get("id")
            yield tr("Die Wände von Zimmer '{name}' überschneiden sich.", name=name)

    furniture: list[tuple[str, tuple, list[tuple]]] = []
    for desk in desks:
        if not desk.get("is_active", True):
            continue
        middle = center(desk["x"], desk["y"], desk["w"], desk["h"])
        if not any(point_in_zimmer(zimmer, *middle) for zimmer in rooms):
            yield tr("Schreibtisch '{name}' liegt außerhalb eines Zimmers.", name=desk["name"])
        furniture.append((tr("Schreibtisch '{name}'", name=desk["name"]), *_shape(desk)))
    for element in (layout or {}).get("elements", []):
        own = (own_furniture or {}).get(element.get("type"))
        if own or element.get("type") in FURNITURE_ELEMENT_TYPES:
            kind = own or tr(FURNITURE_LABELS[element["type"]])
            label = f"{kind} '{element['text']}'" if element.get("text") else kind
            furniture.append((label, *_shape(element)))
    # Nach linker Kante sortiert: Beginnt ein Objekt erst rechts vom aktuellen, gilt das
    # auch für alle folgenden – so werden nur Nachbarn verglichen
    furniture.sort(key=lambda entry: entry[1][0])
    for i, (name_a, box_a, corners_a) in enumerate(furniture):
        for name_b, box_b, corners_b in itertools.islice(furniture, i + 1, None):
            if box_b[0] >= box_a[2]:
                break
            if _aabb_overlap(box_a, box_b) and rects_overlap(corners_a, corners_b):
                yield tr("{a} überlappt mit {b}.", a=name_a, b=name_b)

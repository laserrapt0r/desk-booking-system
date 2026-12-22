/* Platzierungsregeln (Spiegel der Server-Validierung): Tische nur in
   Zimmern, Einrichtung ohne Überlappung; Zimmer-Inhalt. */
import { pointInRoom, roomPolygon, rotatedAabb, rotatedCorners, rotatedRectsOverlap } from "../geometry.js";
import { FURNITURE_TYPES } from "../object-types.js";
import { worldViewCenter } from "./camera.js";
import { GRID, snap, state } from "./state.js";

export const roomsOf = () => state.layout.elements.filter((e) => e.type === "room");

export function centerInAnyRoom(x, y, w, h) {
  const cx = x + w / 2;
  const cy = y + h / 2;
  return roomsOf().some((r) => pointInRoom(r, cx, cy));
}

/** Aktiver Tisch, der in keinem Zimmer liegt – so lehnt ihn der Server beim
 *  Speichern ab (etwa nachdem das Zimmer umgeformt oder verkleinert wurde). */
export function deskOutsideRooms(desk) {
  return desk.is_active !== false && !centerInAnyRoom(desk.x, desk.y, desk.w, desk.h);
}

/** Hüllrechteck (x/y/w/h) eines Polygon-Zimmers nachführen –
 *  wird für Beschriftung, Eigenschaften und Inhalts-Bounding-Box genutzt. */
export function syncRoomBBox(item) {
  const polygon = roomPolygon(item);
  if (!polygon) return;
  const xs = polygon.map((p) => p.x);
  const ys = polygon.map((p) => p.y);
  item.x = Math.min(...xs);
  item.y = Math.min(...ys);
  item.w = Math.max(...xs) - item.x;
  item.h = Math.max(...ys) - item.y;
}

export function furnitureItems() {
  return [
    ...state.desks.filter((d) => d.is_active !== false),
    ...state.layout.elements.filter((e) => FURNITURE_TYPES.has(e.type)),
  ];
}

/** Prüft Überlappung eines (Kandidaten-)Objekts; `original` wird ausgenommen,
    damit ein verschobenes/gedrehtes Objekt nicht mit sich selbst kollidiert. */
export function overlapsOther(candidate, original = candidate) {
  const a = rotatedAabb(candidate);
  const cornersA = rotatedCorners(candidate);
  return furnitureItems().some((other) => {
    if (other === original || other === candidate) return false;
    const b = rotatedAabb(other);
    // Grobtest über die Hüllrechtecke, dann exakte Prüfung der gedrehten Form
    if (!(a[0] < b[2] - 1 && a[2] > b[0] + 1 && a[1] < b[3] - 1 && a[3] > b[1] + 1)) {
      return false;
    }
    return rotatedRectsOverlap(cornersA, rotatedCorners(other));
  });
}

export function placementValid(candidate, kind, original = candidate) {
  if (kind === "desk") {
    return centerInAnyRoom(candidate.x, candidate.y, candidate.w, candidate.h)
      && !overlapsOther(candidate, original);
  }
  if (FURNITURE_TYPES.has(candidate.type)) return !overlapsOther(candidate, original);
  return true;
}

/** Freier Platz für einen neuen Tisch; `rotation` ist die Drehung, mit der er
 *  eingefügt wird (bei gedrehter Ansicht ≠ 0) – geprüft wird die echte Lage. */
export function findFreeSpotInRooms(w, h, rotation = 0) {
  for (const zimmer of roomsOf()) {
    for (let y = zimmer.y + GRID; y + h < zimmer.y + zimmer.h; y += GRID * 2) {
      for (let x = zimmer.x + GRID; x + w < zimmer.x + zimmer.w; x += GRID * 2) {
        const candidate = { x, y, w, h, rotation, is_active: true };
        // Bei Polygon-Zimmern (Trapez) muss der Mittelpunkt in der Form liegen
        if (!overlapsOther(candidate) && centerInAnyRoom(x, y, w, h)) return { x, y };
      }
    }
  }
  return null;
}

export function findFreeSpotNearViewCenter(w, h, rotation = 0) {
  const center = worldViewCenter();
  const baseX = snap(center.x - w / 2);
  const baseY = snap(center.y - h / 2);
  for (let ring = 0; ring < 60; ring += 1) {
    const y = baseY + ring * GRID * 2;
    for (let dx = 0; dx <= ring; dx += 1) {
      for (const x of [baseX + dx * GRID * 2, baseX - dx * GRID * 2]) {
        const candidate = { x, y, w, h, rotation, type: "cabinet" };
        if (!overlapsOther(candidate)) return { x, y };
      }
    }
  }
  return { x: baseX, y: baseY };
}

/** Tische, deren Mittelpunkt im Zimmer liegt (Polygon bzw. Rechteck) – sie
 *  gehören zum Zimmer und werden beim Verschieben mitgenommen. */
/** Zimmer, dem ein Tisch gehört: das ERSTE Zimmer (Layout-Reihenfolge), das
 *  seinen Mittelpunkt enthält – bei überlappenden Zimmern also eindeutig. */
export function ownerRoom(desk) {
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  return state.layout.elements.find((e) => e.type === "room" && pointInRoom(e, cx, cy)) || null;
}

/** Tische, die einem Zimmer gehören (für das Mitnehmen beim Verschieben). */
export function ownedDesks(roomEl) {
  return state.desks.filter((d) => ownerRoom(d) === roomEl);
}

export function desksInRoom(roomEl) {
  return state.desks.filter((d) => pointInRoom(roomEl, d.x + d.w / 2, d.y + d.h / 2));
}

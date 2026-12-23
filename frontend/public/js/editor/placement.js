/* Platzierungsregeln (Spiegel der Server-Validierung): Tische nur in
   Zimmern, Einrichtung ohne Überlappung; Zimmer-Inhalt. */
import { distanceToOutline, itemCenter, outlinesCross, pointInRoom, polygonSelfIntersects, roomCorners, roomPolygon, rotatedAabb, rotatedCorners, rotatedRectsOverlap } from "../geometry.js";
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
    if (candidate.is_active === false) return true;  // nicht buchbar: belegt keinen Platz (wie im Server)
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

/** Zimmer, dem ein Tisch gehört: das ERSTE Zimmer (Layout-Reihenfolge), das
 *  seinen Mittelpunkt enthält – bei überlappenden Zimmern also eindeutig. */
export function ownerRoom(desk) {
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  return state.layout.elements.find((e) => e.type === "room" && pointInRoom(e, cx, cy)) || null;
}

/** Zimmer, auf dessen Wand eine Tür oder ein Fenster sitzt: das mit der nächsten Wand,
 *  bei einer gemeinsamen Wand das zuerst angelegte – nie beide. */
function openingRoom(element) {
  const center = itemCenter(element);
  let best = null;
  for (const room of roomsOf()) {
    const distance = distanceToOutline(roomCorners(room), center);
    if (distance <= 15 && (!best || distance < best.distance - 0.5)) best = { room, distance };
  }
  return best?.room;
}

/** Markierung nach der tatsächlichen Lage setzen – auch ein bloßer Klick darf die
 *  einer weiter bestehenden Überlappung nicht löschen. */
export function markPlacement(ref) {
  const furniture = !ref.type || FURNITURE_TYPES.has(ref.type);
  if (furniture && !placementValid(ref, ref.type ? "element" : "desk", ref)) ref._invalid = true;
  else delete ref._invalid;
}

/** Ungültige Lage, die sich inzwischen erledigt hat (Objekt oder Hindernis bewegt,
 *  gelöscht, gedreht), nicht weiter markieren. */
export function clearSolvedPlacement(ref) {
  if (!ref._invalid || (ref.type && !FURNITURE_TYPES.has(ref.type))) return;
  markPlacement(ref);
}

/** Gehört ein Objekt zur Ausstattung des Zimmers? Türen und Fenster sitzen auf
 *  einer Zimmerwand, alles andere liegt mit dem Mittelpunkt im Zimmer (frei
 *  gezeichnete Wände auf dem Umriss gehören zum Gebäude, nicht zum Zimmer). */
function furnishes(roomEl, element) {
  if (element.type === "room" || element.type === "corridor") return false;
  const toWall = distanceToOutline(roomCorners(roomEl), itemCenter(element));
  if (element.type === "door" || element.type === "window") {
    const room = openingRoom(element);
    if (room) return room === roomEl;
  }
  if (element.type === "wall" && toWall <= 15) return false;
  return ownerRoom(element) === roomEl;
}

/** Inhalt eines Zimmers: Tische, Einrichtung, Türen und Fenster. Er wird beim
 *  Verschieben, Duplizieren und Drehen des Zimmers mitgenommen. */
export function roomContents(roomEl) {
  return [
    ...state.desks.filter((d) => ownerRoom(d) === roomEl),
    ...state.layout.elements.filter((e) => furnishes(roomEl, e)),
  ];
}

/** Ragt ein aktiver Tisch durch eine Wand seines Zimmers? Erlaubt (maßgeblich
 *  ist der Mittelpunkt), aber meist ein Versehen – der Editor weist darauf hin. */
export function deskCrossesWall(desk) {
  if (desk.is_active === false) return false;
  const room = ownerRoom(desk);
  if (!room) return false;
  // Die halbe Wandstärke darf der Tisch berühren
  const inner = rotatedCorners({ ...desk, x: desk.x + 5, y: desk.y + 5, w: Math.max(1, desk.w - 10), h: Math.max(1, desk.h - 10) });
  return inner.some((p) => !pointInRoom(room, p.x, p.y)) || outlinesCross(inner, roomCorners(room));
}

export function desksInRoom(roomEl) {
  return state.desks.filter((d) => pointInRoom(roomEl, d.x + d.w / 2, d.y + d.h / 2));
}

/** Ungültige Lage, wie sie der Plan rot zeigt. */
export function isMisplaced(item) {
  if (item.type === undefined) return Boolean(item._invalid || deskOutsideRooms(item));
  return Boolean(item._invalid || (item.type === "room" && roomPolygon(item) && polygonSelfIntersects(item.points)));
}

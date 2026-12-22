/** Verschiebt den gespeicherten Beschriftungs-Anker eines Zimmers oder
 *  Objekts (Büromittelschrank, Spind) mit, wenn das Element selbst
 *  verschoben wird. */
import { polygonWinding, roomCorners, roomPolygon, signedCornerAngle } from "../geometry.js";
import { FREE_LABEL_TYPES } from "../object-types.js";
import { syncRoomBBox } from "./placement.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { snapToCandidates, wallSnapCandidates } from "./snapping.js";
import { SCALE, markDirty, snap } from "./state.js";
import { pushUndo } from "./undo.js";

export function shiftRoomLabel(item, dx, dy) {
  if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
      && item.label_x != null && item.label_y != null) {
    item.label_x += dx;
    item.label_y += dy;
  }
}

/** Wandlänge anwenden: verschiebt die Folge-Ecken; die schließende Wand gleicht aus. */
export function applyWallLength(item, index, meters) {
  const corners = roomCorners(item);
  const a = corners[index];
  const b = corners[(index + 1) % corners.length];
  const current = Math.hypot(b.x - a.x, b.y - a.y) || 1;
  const target = Math.max(0.2, meters) * SCALE;
  pushUndo();
  if (!roomPolygon(item)) item.points = roomCorners(item);
  if (index === item.points.length - 1) return;  // schließende Wand ergibt sich
  const factor = target / current;
  const moved = {
    x: Math.round(a.x + (b.x - a.x) * factor),
    y: Math.round(a.y + (b.y - a.y) * factor),
  };
  const dx = moved.x - item.points[index + 1].x;
  const dy = moved.y - item.points[index + 1].y;
  for (let k = index + 1; k < item.points.length; k += 1) {
    item.points[k] = { x: item.points[k].x + dx, y: item.points[k].y + dy };
  }
  applyFixedCornerAngles(item);
  syncRoomBBox(item);
  markDirty(); render(); renderProps();
}

/** Setzt den Innenwinkel an einer Ecke: dreht die auslaufende Wand samt aller
 *  Folge-Ecken starr um die Ecke (Wandlängen bleiben erhalten); die schließende
 *  Wand zum Vorgänger gleicht aus – wie bei der Längeneingabe. */
export function applyCornerAngle(item, index, targetDeg) {
  if (!roomPolygon(item)) item.points = roomCorners(item);
  const points = item.points;
  const n = points.length;
  if (index >= n) return;
  const p = points[index];
  const w = polygonWinding(points);
  const current = signedCornerAngle(points, index);
  let target = w * (360 - targetDeg);
  target = (((target + 180) % 360) + 360) % 360 - 180;
  let delta = target - current;
  delta = (((delta + 180) % 360) + 360) % 360 - 180;
  if (Math.abs(delta) < 0.01) return;
  const rad = (delta * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  for (let k = 1; k <= n - 2; k += 1) {  // alle Ecken außer der Ecke selbst und dem Vorgänger
    const i = (index + k) % n;
    const q = points[i];
    const dx = q.x - p.x;
    const dy = q.y - p.y;
    points[i] = {
      x: Math.round(p.x + dx * cos - dy * sin),
      y: Math.round(p.y + dx * sin + dy * cos),
    };
  }
  syncRoomBBox(item);
}

/** Fest vorgegebene Eckwinkel eines Zimmers erneut anwenden (nach dem Ziehen
 *  einer Ecke oder Wand). Aufsteigend; direkt benachbarte feste Winkel können
 *  sich im Grenzfall gegenseitig überschreiben (der spätere gewinnt). */
export function applyFixedCornerAngles(item) {
  const fixed = item?.corner_angles;
  if (!fixed || item.type !== "room") return false;
  let changed = false;
  for (const key of Object.keys(fixed).map(Number).sort((a, b) => a - b)) {
    const value = Number(fixed[key]);
    if (!Number.isFinite(value)) continue;
    applyCornerAngle(item, key, value);
    changed = true;
  }
  return changed;
}

/** Eckwinkel-Indizes nachziehen, wenn eine Ecke entfernt oder eingefügt wurde. */
export function shiftCornerAngles(item, { removed = null, inserted = null }) {
  const fixed = item?.corner_angles;
  if (!fixed) return;
  const next = {};
  for (const [key, value] of Object.entries(fixed)) {
    let idx = Number(key);
    if (removed != null) {
      if (idx === removed) continue;
      if (idx > removed) idx -= 1;
    }
    if (inserted != null && idx >= inserted) idx += 1;
    next[idx] = value;
  }
  item.corner_angles = next;
}

/** Ecke eines (Polygon-)Zimmers ziehen: rastet auf 90°-Winkel zu den Nachbarecken
 *  sowie an Wänden anderer Zimmer und an Gangkanten ein. */
export function dragRoomCorner(item, index, pos, magnetOff = false) {
  const points = item.points;
  const count = points.length;
  const prev = points[(index + count - 1) % count];
  const next = points[(index + 1) % count];
  // 90°-Snap: Ecke auf die X/Y-Koordinaten der Nachbarecken ziehen
  // (dadurch werden die angrenzenden Wände achsenparallel);
  // mit gedrückter Shift-Taste ist der Magnet aus (nur 1-cm-Raster)
  if (magnetOff) {
    points[index] = { x: snap(pos.x), y: snap(pos.y) };
  } else {
    const walls = wallSnapCandidates(item);
    const x = snapToCandidates(pos.x, [prev.x, next.x, ...walls.xs]);
    const y = snapToCandidates(pos.y, [prev.y, next.y, ...walls.ys]);
    points[index] = { x, y };
  }
  syncRoomBBox(item);
}

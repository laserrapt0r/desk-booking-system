/** Verschiebt den gespeicherten Beschriftungs-Anker eines Zimmers oder
 *  Objekts (Büromittelschrank, Spind) mit, wenn das Element selbst
 *  verschoben wird. */
import { showStatus } from "../common.js";
import { lineIntersection, polygonSelfIntersects, polygonWinding, roomCorners, roomPolygon, signedCornerAngle, unitVec } from "../geometry.js";
import { t } from "../i18n.js";
import { FREE_LABEL_TYPES } from "../object-types.js";
import { syncRoomBBox } from "./placement.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { snapPointToAxes } from "./snapping.js";
import { SCALE, markDirty, snap, status } from "./state.js";
import { pushUndo } from "./undo.js";

export function shiftRoomLabel(item, dx, dy) {
  if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
      && item.label_x != null && item.label_y != null) {
    item.label_x += dx;
    item.label_y += dy;
  }
}

/** Wandlänge anwenden: Die nächste Wand rückt parallel, bis die Länge passt;
 *  die übernächste wird entsprechend länger oder kürzer. Alle Winkel und alle
 *  übrigen Wände bleiben – ein Rechteck bleibt ein Rechteck, ein L ein L. */
export function applyWallLength(item, index, meters) {
  const corners = roomCorners(item);
  const n = corners.length;
  const at = (k) => corners[(index + k) % n];
  const [a, b, c, d] = [at(0), at(1), at(2), at(3)];
  const direction = unitVec(b.x - a.x, b.y - a.y);
  const target = Math.max(0.2, meters) * SCALE;
  const points = corners.map((p) => ({ ...p }));
  if (meters > 0) {
    const moved = { x: a.x + direction.x * target, y: a.y + direction.y * target };
    // Ecke c gleitet auf ihrer eigenen Wand; ist diese parallel zur Nachbarwand, rückt sie mit
    const slid = lineIntersection(moved, { x: c.x - b.x, y: c.y - b.y }, c, { x: d.x - c.x, y: d.y - c.y })
      || { x: c.x + moved.x - b.x, y: c.y + moved.y - b.y };
    points[(index + 1) % n] = { x: Math.round(moved.x), y: Math.round(moved.y) };
    points[(index + 2) % n] = { x: Math.round(slid.x), y: Math.round(slid.y) };
  }
  // Jede Wand muss ihre Richtung behalten – sonst ist eine verschwunden oder umgeklappt
  const keepsShape = points.every((p, k) => {
    const [q, p0, q0] = [points[(k + 1) % n], corners[k], corners[(k + 1) % n]];
    return (q.x - p.x) * (q0.x - p0.x) + (q.y - p.y) * (q0.y - p0.y) > 0;
  }) && !polygonSelfIntersects(points);
  if (!(meters > 0) || !keepsShape) {
    showStatus(status(), meters > 0
      ? t("Mit dieser Länge ginge die Zimmerform nicht auf: Eine andere Wand würde verschwinden oder sich überschneiden.")
      : t("Bitte eine Wandlänge größer als 0 eingeben."), "error");
    renderProps(false);
    return;
  }
  pushUndo();
  if (roomPolygon(item)) {
    item.points = points;
    syncRoomBBox(item);
  } else {
    item.x = points[0].x;
    item.y = points[0].y;
    item.w = points[2].x - points[0].x;
    item.h = points[2].y - points[0].y;
  }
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
  // 90°-Snap: Ecke auf die X/Y-Koordinaten der Nachbarecken ziehen
  // (dadurch werden die angrenzenden Wände achsenparallel – bei einem in
  // gedrehter Ansicht gezeichneten Zimmer parallel zu den Bildschirmachsen);
  // mit gedrückter Shift-Taste ist der Magnet aus (nur 1-cm-Raster)
  item.points[index] = magnetOff
    ? { x: snap(pos.x), y: snap(pos.y) }
    : snapPointToAxes(pos, item.points, index, item);
  syncRoomBBox(item);
}

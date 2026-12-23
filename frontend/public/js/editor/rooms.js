/** Verschiebt den gespeicherten Beschriftungs-Anker eines Zimmers oder
 *  Objekts (Büromittelschrank, Spind) mit, wenn das Element selbst
 *  verschoben wird. */
import { showStatus } from "../common.js";
import { lineIntersection, midPt, polygonSelfIntersects, polygonWinding, roomCorners, roomPolygon, signedCornerAngle, unitVec } from "../geometry.js";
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
  markDirty(); render();
  renderProps(false);  // Zahl der Wände bleibt: Felder nicht neu aufbauen, der Fokus ginge verloren
}

/** Fehlende Drehung (Grad) der auslaufenden Wand bis zum gewünschten Innenwinkel. */
function missingTurn(points, index, targetDeg) {
  const w = polygonWinding(points);
  const current = signedCornerAngle(points, index);
  let target = w * (360 - targetDeg);
  target = (((target + 180) % 360) + 360) % 360 - 180;
  let delta = target - current;
  delta = (((delta + 180) % 360) + 360) % 360 - 180;
  return delta;
}

/** Hat die Ecke diesen Winkel? Die Ecken liegen auf ganzen cm, kurze Wände treffen ihn nur ungefähr. */
function angleHolds(points, index, targetDeg) {
  const n = points.length;
  const p = points[index];
  const shortest = Math.min(...[points[(index + 1) % n], points[(index + n - 1) % n]]
    .map((q) => Math.hypot(q.x - p.x, q.y - p.y)));
  return Math.abs(missingTurn(points, index, targetDeg)) <= 0.05 + (Math.atan2(3, shortest) * 180) / Math.PI;
}

/** Fest vorgegebener Winkel einer Ecke, sofern sie ihn hat – sonst undefined. */
export function fixedCornerAngle(item, index) {
  const value = item.corner_angles?.[index];
  const points = roomCorners(item);
  return value != null && index < points.length && angleHolds(points, index, Number(value)) ? Number(value) : undefined;
}

/** Setzt den Innenwinkel an einer Ecke: dreht die auslaufende Wand samt aller
 *  Folge-Ecken starr um die Ecke (Wandlängen bleiben erhalten); die schließende
 *  Wand zum Vorgänger gleicht aus – wie bei der Längeneingabe. Das ändert die
 *  Winkel der zwei Ecken davor. Ist einer davon fest vorgegeben, wird gespiegelt
 *  gedreht (einlaufende Wand, geändert werden die zwei Ecken danach).
 *  Rückgabe: false, wenn der Winkel wegen anderer fester Winkel nicht möglich ist. */
export function applyCornerAngle(item, index, targetDeg) {
  if (!roomPolygon(item)) item.points = roomCorners(item);
  const points = item.points;
  const n = points.length;
  if (index >= n) return true;
  const p = points[index];
  const delta = missingTurn(points, index, targetDeg);
  if (Math.abs(delta) < 0.01) return true;
  const others = new Set(Object.keys(item.corner_angles || {}).map(Number).filter((k) => k !== index));
  const step = [1, -1].find((s) => ![1, 2].some((k) => others.has((index - s * k + 2 * n) % n)));
  if (!step) return angleHolds(points, index, targetDeg);
  const rad = (step * delta * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  for (let k = 1; k <= n - 2; k += 1) {  // alle Ecken außer der Ecke selbst und der stehenden Nachbarecke
    const i = (index + step * k + n) % n;
    const q = points[i];
    const dx = q.x - p.x;
    const dy = q.y - p.y;
    points[i] = {
      x: Math.round(p.x + dx * cos - dy * sin),
      y: Math.round(p.y + dx * sin + dy * cos),
    };
  }
  syncRoomBBox(item);
  return true;
}

/** Fest vorgegebene Eckwinkel eines Zimmers erneut anwenden (nach dem Ziehen
 *  einer Ecke oder Wand). Rückgabe: false, wenn sie sich nicht alle einhalten lassen. */
export function applyFixedCornerAngles(item) {
  return Object.entries(item.corner_angles || {})
    .every(([key, value]) => applyCornerAngle(item, Number(key), Number(value)));
}

/** Eckwinkel-Indizes nachziehen, wenn eine Ecke entfernt oder eingefügt wurde. Beim
 *  Entfernen ändern sich die Winkel der beiden Nachbarecken: deren Vorgaben entfallen. */
export function shiftCornerAngles(item, { removed = null, inserted = null }) {
  const fixed = item?.corner_angles;
  if (!fixed) return;
  const next = {};
  const count = item.points.length + 1;  // Ecken vor dem Entfernen
  for (const [key, value] of Object.entries(fixed)) {
    let idx = Number(key);
    if (removed != null) {
      if ([0, 1, count - 1].includes((idx - removed + count) % count)) continue;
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

/** Ecke entfernen; das Zimmer bleibt geschlossen. */
export function removeCorner(item, index) {
  if (roomCorners(item).length <= 3) {
    showStatus(status(), t("Ein Zimmer braucht mindestens drei Ecken – es bleibt immer geschlossen."), "error");
    return;
  }
  pushUndo();
  if (!roomPolygon(item)) item.points = roomCorners(item);  // Rechteck: vier Ecken
  item.points.splice(index, 1);
  shiftCornerAngles(item, { removed: index });
  syncRoomBBox(item);
  markDirty(); render(); renderProps();
}

/** Neue Ecke auf der Wand nach Ecke `index`, ohne Angabe in ihrer Mitte. Rückgabe: false, wenn die Wand zu kurz ist. */
export function insertCorner(item, index, vertex = null) {
  const corners = roomCorners(item);
  const [a, b] = [corners[index], corners[(index + 1) % corners.length]];
  const mid = midPt(a, b);
  const corner = vertex || { x: snap(mid.x), y: snap(mid.y) };
  if ([a, b].some((p) => p.x === corner.x && p.y === corner.y)) {  // sonst entstünde eine Wand mit 0 m
    showStatus(status(), t("Diese Wand ist zu kurz für eine weitere Ecke."), "error");
    return false;
  }
  pushUndo();
  if (!roomPolygon(item)) item.points = corners;
  item.points.splice(index + 1, 0, corner);
  shiftCornerAngles(item, { inserted: index + 1 });
  syncRoomBBox(item);
  markDirty();
  return true;
}

/** Innenwinkel einer Ecke fest vorgeben. Rückgabe: false, wenn er nicht möglich ist (mit Meldung). */
export function fixCornerAngle(item, index, value) {
  const trial = structuredClone(item);
  const possible = applyCornerAngle(trial, index, value);
  if (!possible || (roomPolygon(trial) && polygonSelfIntersects(trial.points))) {
    showStatus(status(), possible ? t("Mit diesem Winkel würden sich die Wände des Zimmers überschneiden.")
      : t("Dieser Winkel ist nicht möglich, solange die Winkel anderer Ecken fest vorgegeben sind. Bitte erst eine davon auf „Automatisch“ stellen."), "error");
    return false;
  }
  pushUndo();
  if (!item.corner_angles) item.corner_angles = {};
  item.corner_angles[index] = value;
  applyCornerAngle(item, index, value);
  markDirty(); render();
  renderProps(false);  // nicht neu aufbauen: Das Feld wird gerade verlassen, Fokus oder Klick gingen verloren
  return true;
}

/** Vorgabe des Eckwinkels aufheben. */
export function releaseCornerAngle(item, index) {
  if (item.corner_angles?.[index] == null) return;
  pushUndo();
  delete item.corner_angles[index];
  markDirty(); render(); renderProps();
}

/* Ausrichten: Hilfslinien beim Ziehen, Ausrichten und Verteilen einer Auswahl, Auswahlrahmen.
   Gerechnet wird im Achsensystem des Bezugsobjekts: In einem schräg stehenden Zimmer heißt
   „gleiche Höhe“ also parallel zu dessen Wänden, unabhängig von der Drehung der Ansicht. */
import { el, showStatus } from "../common.js";
import { itemCenter, polygonWinding, roomCorners } from "../geometry.js";
import { t } from "../i18n.js";
import { ROOM_WALL_STROKE, SVG_NS } from "../plan-render.js";
import { currentViewAngle, displayPoint, snapToleranceWorld } from "./camera.js";
import { markPlacement, ownerRoom, placementValid } from "./placement.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { flushPendingPropEdit, selectMany } from "./selection.js";
import { nearestWallSegment } from "./snapping.js";
import { markDirty, state, status } from "./state.js";
import { dropUnchangedUndo, pushUndo } from "./undo.js";

/** Bauteile richten sich nach eigenen Regeln aus (snapping.js). */
const STRUCTURE = new Set(["room", "corridor", "wall", "door", "window"]);
export const isAlignable = (item) => !STRUCTURE.has(item.type) && !item.corners?.length && !item.points?.length;

const NEIGHBOUR_RANGE = 1500;  // Bezugsobjekte bis 15 m Entfernung
const OTHER_ROOM_PENALTY = 4;  // Objekte im selben Zimmer gehen vor

const frameOf = (degrees) => {
  const rad = (degrees * Math.PI) / 180;
  return { u: { x: Math.cos(rad), y: Math.sin(rad) }, v: { x: -Math.sin(rad), y: Math.cos(rad) } };
};
const along = (p, axis) => p.x * axis.x + p.y * axis.y;

/** Ecken eines gedrehten Rechtecks. Anders als rotatedCorners() ohne Rundung auf ganze
 *  Zentimeter, sonst lägen schräge Kanten nicht genau auf einer Linie. */
function exactCorners(item) {
  const { u, v } = frameOf(item.rotation || 0);
  const c = itemCenter(item);
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => ({
    x: c.x + (a * item.w * u.x + b * item.h * v.x) / 2,
    y: c.y + (a * item.w * u.y + b * item.h * v.y) / 2,
  }));
}

/** Abweichung zweier Drehungen, wenn Vierteldrehungen gleich zählen (−45…45°). */
const quarterDelta = (from, to) => {
  const delta = (((to - from) % 90) + 90) % 90;
  return delta > 45 ? delta - 90 : delta;
};
const isParallel = (a, b) => Math.abs(quarterDelta(a, b)) < 0.5;

function extent(points, axis) {
  const values = points.map((p) => along(p, axis));
  const min = Math.min(...values);
  const max = Math.max(...values);
  return { min, max, mid: (min + max) / 2 };
}

/** Koordinate auf 0,1 mm: Feiner als das 1-cm-Raster, weil schräge Objekte und halbe
 *  Breiten sonst nicht genau auf einer Linie lägen. */
const fine = (value) => {
  const whole = Math.round(value);
  return Math.abs(value - whole) < 0.02 ? whole : Math.round(value * 100) / 100;
};

/** Innenkanten und Mitte des Zimmers, soweit sie zum Achsensystem passen. */
function roomLines(room, axis, other) {
  const corners = roomCorners(room);
  const inward = polygonWinding(corners) > 0 ? 1 : -1;
  const lines = [];
  corners.forEach((a, i) => {
    const b = corners[(i + 1) % corners.length];
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const direction = { x: (b.x - a.x) / (length || 1), y: (b.y - a.y) / (length || 1) };
    if (length < 1 || Math.abs(along(direction, axis)) > 0.01) return;  // nicht parallel
    const normal = along({ x: -direction.y * inward, y: direction.x * inward }, axis);
    const span = extent([a, b], other);
    lines.push({ value: along(a, axis) + Math.sign(normal) * (ROOM_WALL_STROKE / 2),
      edge: normal > 0 ? "min" : "max", from: span.min, to: span.max });
  });
  if (lines.length === 2 && corners.length === 4) {
    const span = extent(corners, other);
    lines.push({ value: extent(corners, axis).mid, edge: "mid", from: span.min, to: span.max });
  }
  return lines;
}

/** Ziellinien quer zu `axis`: {value, edge, from, to, penalty}. edge: welche Kante des gezogenen
 *  Objekts dort anliegen darf (min, max, mid oder "side" = beide Außenkanten). */
function targetLines(item, exclude, rotation, axis, other) {
  const center = itemCenter(item);
  const room = ownerRoom(item);
  const lines = room ? roomLines(room, axis, other).map((line) => ({ ...line, penalty: 0 })) : [];
  for (const target of [...state.desks, ...state.layout.elements]) {
    if (exclude.has(target) || !isAlignable(target)) continue;
    const c = itemCenter(target);
    if (Math.hypot(c.x - center.x, c.y - center.y) > NEIGHBOUR_RANGE) continue;
    const penalty = ownerRoom(target) === room ? 0 : OTHER_ROOM_PENALTY;
    const corners = exactCorners(target);
    const { min: from, max: to } = extent(corners, other);
    const across = extent(corners, axis);
    lines.push({ value: across.mid, edge: "mid", from, to, penalty });
    // Bei anderer Drehung gibt es keine gemeinsame Kante, nur die Mitte
    if (isParallel(target.rotation || 0, rotation)) {
      lines.push({ value: across.min, edge: "side", from, to, penalty }, { value: across.max, edge: "side", from, to, penalty });
    }
  }
  return lines;
}

const ownValues = (own, edge) => (edge === "side" ? [own.min, own.max] : [own[edge]]);

/** Magnet für ein gezogenes Möbelstück an der Lage (x, y): Versatz auf die nächsten Ziellinien
 *  und die dort anzuzeigenden Hilfslinien. `exclude`: das Objekt selbst und Mitgezogenes. */
export function alignSnap(item, x, y, exclude) {
  const moved = { ...item, x, y };
  const rotation = item.rotation || 0;
  const { u, v } = frameOf(rotation);
  const tolerance = snapToleranceWorld(8);
  const offset = { x: 0, y: 0 };
  const found = [];
  for (const [axis, other] of [[u, v], [v, u]]) {
    const own = extent(exactCorners(moved), axis);
    const lines = targetLines(moved, exclude, rotation, axis, other);
    let best = null;
    for (const line of lines) {
      for (const value of ownValues(own, line.edge)) {
        const delta = line.value - value;
        const rank = Math.abs(delta) + line.penalty;
        if (Math.abs(delta) <= tolerance && (!best || rank < best.rank)) best = { delta, rank };
      }
    }
    if (!best) continue;
    offset.x += axis.x * best.delta;
    offset.y += axis.y * best.delta;
    found.push({ axis, other, own, delta: best.delta, lines });
  }
  if (!found.length) return null;
  const result = { x: fine(x + offset.x), y: fine(y + offset.y), guides: [] };
  const corners = exactCorners({ ...item, x: result.x, y: result.y });
  for (const { axis, other, own, delta, lines } of found) {
    const mine = extent(corners, other);
    const spans = new Map();  // je Linie eine Hilfslinie über alle Objekte, die auf ihr liegen
    for (const line of lines) {
      if (!ownValues(own, line.edge).some((value) => Math.abs(value + delta - line.value) < 0.1)) continue;
      const key = Math.round(line.value * 5);
      const span = spans.get(key) || { value: line.value, from: mine.min, to: mine.max };
      spans.set(key, { value: line.value, from: Math.min(span.from, line.from), to: Math.max(span.to, line.to) });
    }
    const point = (value, position) => ({ x: axis.x * value + other.x * position, y: axis.y * value + other.y * position });
    for (const { value, from, to } of spans.values()) result.guides.push([point(value, from - 15), point(value, to + 15)]);
  }
  return result;
}

/** Hilfslinien des laufenden Zugs zeichnen. */
export function renderGuides(world) {
  for (const [a, b] of state.guides) {
    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("x1", a.x);
    line.setAttribute("y1", a.y);
    line.setAttribute("x2", b.x);
    line.setAttribute("y2", b.y);
    line.setAttribute("class", "align-guide");
    world.appendChild(line);
  }
}

/* ---------- Auswahl ausrichten und verteilen ---------- */

const alignableSelection = () => (state.multiSelection.length ? state.multiSelection
  : state.selected ? [state.selected] : []).filter((entry) => isAlignable(entry.ref));

/** Bezugsobjekt der Auswahl: das zuletzt gewählte Möbelstück (Bauteile zählen nicht).
 *  Es bleibt beim Ausrichten stehen und ist im Plan mit durchgezogenem Rahmen markiert. */
export function alignReference() {
  const entries = alignableSelection();
  if (entries.length < 2) return null;
  return (entries.find((e) => e.ref === state.selected?.ref) || entries.at(-1)).ref;
}

/** Achsen des Bezugsobjekts, so gewählt, dass „rechts“ und „unten“ auf dem Bildschirm stimmen. */
function screenFrame(reference) {
  const view = currentViewAngle();
  const onScreen = (reference.rotation || 0) + view;
  return frameOf(onScreen - Math.round(onScreen / 90) * 90 - view);
}

/** Änderung anwenden und zurücknehmen, wenn danach etwas ungültig läge. */
function applyChecked(entries, change) {
  flushPendingPropEdit();
  const before = entries.map(({ ref }) => ({ x: ref.x, y: ref.y, label_x: ref.label_x, label_y: ref.label_y, rotation: ref.rotation }));
  pushUndo();
  change();
  if (entries.some(({ kind, ref }) => !placementValid(ref, kind, ref))) {
    entries.forEach(({ ref }, i) => Object.assign(ref, before[i]));
    dropUnchangedUndo();
    showStatus(status(), t("Ausrichten hier nicht möglich: Objekte würden sich überlappen oder Tische außerhalb eines Zimmers liegen."), "error");
  } else {
    markDirty();
    dropUnchangedUndo();
  }
  for (const { ref } of entries) markPlacement(ref);
  render(); renderProps();
}

function shift(item, axis, distance) {
  const x = fine(item.x + axis.x * distance);
  const y = fine(item.y + axis.y * distance);
  if (item.label_x != null && item.label_y != null) {
    item.label_x += x - item.x;
    item.label_y += y - item.y;
  }
  item.x = x;
  item.y = y;
}

/** Kante ("min", "max") oder Mitte ("mid") aller Objekte auf die des Bezugsobjekts legen. */
function alignSelection(direction, edge) {
  const entries = alignableSelection();
  const reference = alignReference();
  if (!reference) return;
  const axis = screenFrame(reference)[direction];
  const goal = extent(exactCorners(reference), axis)[edge];
  applyChecked(entries, () => {
    for (const { ref } of entries) {
      if (ref !== reference) shift(ref, axis, goal - extent(exactCorners(ref), axis)[edge]);
    }
  });
}

/** Gleiche Abstände zwischen den Objekten; die beiden äußeren bleiben stehen. */
function distributeSelection(direction) {
  const entries = alignableSelection();
  if (entries.length < 3) return;
  const axis = screenFrame(alignReference())[direction];
  const row = entries.map(({ ref }) => ({ ref, ...extent(exactCorners(ref), axis) })).sort((a, b) => a.mid - b.mid);
  const last = row.at(-1);
  const gap = (last.max - row[0].min - row.reduce((sum, o) => sum + o.max - o.min, 0)) / (row.length - 1);
  applyChecked(entries, () => {
    let position = row[0].max + gap;
    for (const o of row.slice(1, -1)) {
      shift(o.ref, axis, position - o.min);
      position += o.max - o.min + gap;
    }
  });
}

/** Drehung angleichen: an das Bezugsobjekt, bei einem einzelnen Objekt an die nächste Wand.
 *  Immer auf dem kürzesten Weg, damit gegenüberstehende Tische gegenüber bleiben. */
function matchRotation() {
  const entries = alignableSelection();
  if (!entries.length) return;
  let goal;
  if (entries.length > 1) {
    goal = alignReference().rotation || 0;
  } else {
    const wall = nearestWallSegment(itemCenter(entries[0].ref), Infinity);
    if (!wall) {
      showStatus(status(), t("Im Plan gibt es keine Wand, an die sich die Drehung angleichen ließe."), "error");
      return;
    }
    goal = (Math.atan2(wall.b.y - wall.a.y, wall.b.x - wall.a.x) * 180) / Math.PI;
  }
  applyChecked(entries, () => {
    for (const { ref } of entries) {
      const turned = (ref.rotation || 0) + quarterDelta(ref.rotation || 0, goal);
      ref.rotation = Math.round((((turned % 360) + 360) % 360) * 100) / 100 % 360;
    }
  });
}

/** Schaltflächen passend zur Auswahl freigeben. */
export function updateAlignActions() {
  const count = alignableSelection().length;
  for (const button of document.querySelectorAll("[data-align]")) button.disabled = count < 2;
  for (const button of document.querySelectorAll("[data-distribute]")) button.disabled = count < 3;
  el("match-rotation").disabled = count < 1;
}

export function setupAlignActions() {
  for (const button of document.querySelectorAll("[data-align]")) {
    button.addEventListener("click", () => alignSelection(...button.dataset.align.split(" ")));
  }
  for (const button of document.querySelectorAll("[data-distribute]")) {
    button.addEventListener("click", () => distributeSelection(button.dataset.distribute));
  }
  el("match-rotation").addEventListener("click", matchRotation);
}

/* ---------- Auswahlrahmen (Umschalt + Ziehen auf freier Fläche) ---------- */

/** Objekte im Rahmen (Anzeige-Koordinaten): Möbel mit der Mitte, Bauteile vollständig. */
function entriesInside(x0, y0, x1, y1) {
  const inside = (p) => {
    const q = state.worldTransform.transformPoint(new DOMPoint(p.x, p.y));
    return q.x >= x0 && q.x <= x1 && q.y >= y0 && q.y <= y1;
  };
  const outline = (e) => (e.type === "room" ? roomCorners(e) : e.corners?.length ? e.corners
    : e.points?.length ? e.points : exactCorners(e));
  return [
    ...state.desks.filter((d) => inside(itemCenter(d))).map((ref) => ({ kind: "desk", ref })),
    ...state.layout.elements.filter((e) => (isAlignable(e) ? inside(itemCenter(e)) : outline(e).every(inside)))
      .map((ref) => ({ kind: "element", ref })),
  ];
}

export function startMarquee(event) {
  event.preventDefault();
  event.stopPropagation();
  const { pointerId } = event;
  const start = displayPoint(event);
  const frame = document.createElementNS(SVG_NS, "rect");
  frame.setAttribute("class", "marquee");
  el("editor-svg").appendChild(frame);
  let box = null;
  const move = (evt) => {
    if (evt.pointerId !== pointerId) return;
    if (!frame.isConnected) el("editor-svg").appendChild(frame);  // Zoomen zeichnet den Plan neu
    const p = displayPoint(evt);
    box = [Math.min(start.x, p.x), Math.min(start.y, p.y), Math.max(start.x, p.x), Math.max(start.y, p.y)];
    frame.setAttribute("x", box[0]);
    frame.setAttribute("y", box[1]);
    frame.setAttribute("width", box[2] - box[0]);
    frame.setAttribute("height", box[3] - box[1]);
  };
  const finish = (evt) => {
    if (evt.pointerId !== pointerId) return;
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", finish);
    window.removeEventListener("pointercancel", finish);
    frame.remove();
    if (evt.type !== "pointerup" || !box) return;
    // Zur bisherigen Auswahl hinzufügen; deren Bezugsobjekt bleibt
    const current = state.multiSelection.length ? state.multiSelection : state.selected ? [state.selected] : [];
    const reference = state.selected;
    const known = new Set(current.map((e) => e.ref));
    const all = [...current, ...entriesInside(...box).filter((e) => !known.has(e.ref))];
    if (!all.length) return;
    all.sort((a, b) => (b.ref === reference?.ref) - (a.ref === reference?.ref));
    selectMany(all);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", finish);
  window.addEventListener("pointercancel", finish);
}

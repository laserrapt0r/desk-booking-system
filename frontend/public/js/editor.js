/* Grafischer Raumeditor.

   Funktionen:
   - Freie Grundfläche: Objekte lassen sich in alle Richtungen platzieren; die
     dargestellte Fläche wächst und schrumpft automatisch mit dem Inhalt
   - Navigation: Zoom mit dem Mausrad (um den Mauszeiger), Verschieben der Ansicht
     mit der mittleren Maustaste, Zoom-Schaltflächen (+/−/Einpassen)
   - Zimmer (Räume) mit Wänden; Wandlängen numerisch UND durch Ziehen der Wandlinien
     einstellbar (Snap-in: 1-cm-Raster + Kanten anderer Zimmer)
   - Drag & Drop; Rotationsgriff (15°-Raster) und Größen-Ziehgriff an jedem drehbaren
     Objekt; Flure (Gänge) als Polylinien mit Eckpunkt-Griffen (auch ums Eck)
   - Platzierungsregeln: Schreibtische nur in Zimmern; Einrichtung (Tische, Schränke,
     Spinde) ohne Überlappung – ungültige Lagen werden rot markiert und zurückgesetzt
   - Entf-Taste löscht das ausgewählte Objekt; Undo mit Strg+Z oder Schaltfläche
   - Objekte: Zimmer, Schreibtisch, Flur, Wand, Tür, Fenster, Schrank, Spind-Schrank,
     Treppenhaus, Beschriftung – Default-Maße aus der Administration, Farben frei

   Maßstab: 1 m = 100 px. Eigenschaften-Panel arbeitet in Metern. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";
import {
  SVG_NS, ELEMENT_COLORS, TYPE_LABELS, elementShape, deskVisual, corridorPoints,
  roomPolygon, roomLabelAnchor, elementLabelAnchor, ROOM_WALL_STROKE,
  roomTextStyle } from "./plan-render.js";

const SCALE = 100;    // px pro Meter
const GRID = 10;      // Tastatur-Schritt 10 cm (Shift: 1 cm)
const EDGE_SNAP = 12; // Snap-in-Toleranz an fremde Zimmerkanten (px)
const SURFACE_PAD = 100; // automatischer Rand der Grundfläche (1 m)
const UNDO_LIMIT = 60;

let roomId = null;
let room = null;
let layout = { width: 1000, height: 600, elements: [] };
let desks = [];
let paramDefs = [];
let roomParams = {};
let adminSettings = {};
let selected = null;   // {kind:"element"|"desk", ref}
let multiSelection = [];  // Mehrfachauswahl (Strg+Klick): [{kind, ref}, …]
let selectedCorridorVertex = null;  // Index des gewählten Gang-Eckpunkts (für Abzweig)
let keyCounter = 0;
let dirty = false;
let worldTransform = new DOMMatrix();  // Drehung der Ansicht (Welt→Anzeige)
let selectedWallIndex = null;          // angeklickte Zimmerwand (Inline-Längenfeld)
let view = { x: 0, y: 0, w: 1000, h: 600 }; // Kamera (viewBox)
let undoStack = [];

const el = (id) => document.getElementById(id);
const status = () => el("page-status");
const toM = (px) => Math.round((px / SCALE) * 100) / 100;
const toPx = (m) => Math.round(m * SCALE);
// Globales 1-cm-Raster: grob genug gegen Koordinaten-Drift, fein genug,
// damit auch gedrehte Elemente (deren Endpunkte nie auf einem 10-cm-Raster
// liegen koennen) buendig zusammenpassen.
const snap = (value) => Math.round(value);
const markDirty = () => { dirty = true; };

function typeDefaults(type) {
  // Voreingestellte Maße (cm) aus der Administration; beim Einfügen angewendet.
  const sizes = adminSettings["editor.object_sizes"] || {};
  const dims = sizes[type] || { w: 100, h: 100 };
  return { w: dims.w || 100, h: dims.h || 100, color: ELEMENT_COLORS[type] || "#e5e7eb" };
}

const FURNITURE_TYPES = new Set(["cabinet", "locker", "server", "copier", "supply_cabinet",
  "shredder", "viko_system", "kicker"]);
// Objekte mit frei verschieb-/drehbarer Beschriftung (label_x/label_y/label_rotation)
const FREE_LABEL_TYPES = new Set(["supply_cabinet", "locker"]);
const ROTATABLE_TYPES = new Set([
  "cabinet", "locker", "wall", "window", "door", "label", "zone", "stairs",
  "server", "copier", "supply_cabinet",
  "water_dispenser", "kitchen", "coffee_machine", "fridge", "dishwasher",
  "wc_women", "wc_men", "wc_accessible", "shower", "shredder",
  "escape_route_left", "escape_route_right", "viko_system", "kicker",
  "fire_extinguisher", "defibrillator", "first_aid",
]);

/* ---------- Undo ---------- */

function snapshotState() {
  return JSON.stringify({ layout, desks, roomParams });
}

function pushUndo() {
  const snap_ = snapshotState();
  if (undoStack[undoStack.length - 1] === snap_) return;
  undoStack.push(snap_);
  if (undoStack.length > UNDO_LIMIT) undoStack.shift();
  updateUndoButton();
}

function undo() {
  if (!undoStack.length) return;
  const state = JSON.parse(undoStack.pop());
  layout = state.layout;
  desks = state.desks;
  roomParams = state.roomParams;
  selected = null;
  markDirty();
  render();
  renderProps();
  renderRoomParams();
  updateUndoButton();
}

function updateUndoButton() {
  const button = el("undo-btn");
  if (button) button.disabled = undoStack.length === 0;
}

/* ---------- Platzierungsregeln (Spiegel der Server-Validierung) ---------- */

const roomsOf = () => layout.elements.filter((e) => e.type === "room");

function pointInPolygon(px, py, points) {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i, i += 1) {
    const a = points[i];
    const b = points[j];
    if ((a.y > py) !== (b.y > py)
        && px < ((b.x - a.x) * (py - a.y)) / (b.y - a.y) + a.x) {
      inside = !inside;
    }
  }
  return inside;
}

function centerInAnyRoom(x, y, w, h) {
  const cx = x + w / 2;
  const cy = y + h / 2;
  return roomsOf().some((r) => {
    const polygon = roomPolygon(r);
    if (polygon) return pointInPolygon(cx, cy, polygon);
    return r.x <= cx && cx <= r.x + r.w && r.y <= cy && cy <= r.y + r.h;
  });
}

/** Hüllrechteck (x/y/w/h) eines Polygon-Zimmers nachführen –
 *  wird für Beschriftung, Eigenschaften und Inhalts-Bounding-Box genutzt. */
function syncRoomBBox(item) {
  const polygon = roomPolygon(item);
  if (!polygon) return;
  const xs = polygon.map((p) => p.x);
  const ys = polygon.map((p) => p.y);
  item.x = Math.min(...xs);
  item.y = Math.min(...ys);
  item.w = Math.max(...xs) - item.x;
  item.h = Math.max(...ys) - item.y;
}

function rotatedAabb(item) {
  const rad = ((item.rotation || 0) * Math.PI) / 180;
  const cx = item.x + item.w / 2;
  const cy = item.y + item.h / 2;
  const hw = (Math.abs(item.w * Math.cos(rad)) + Math.abs(item.h * Math.sin(rad))) / 2;
  const hh = (Math.abs(item.w * Math.sin(rad)) + Math.abs(item.h * Math.cos(rad))) / 2;
  return [cx - hw, cy - hh, cx + hw, cy + hh];
}

/** Eck-Punkte eines (ggf. rotierten) Rechteck-Objekts (Tisch, Schrank …). */
function rotatedCorners(item) {
  const center = { x: item.x + item.w / 2, y: item.y + item.h / 2 };
  return [
    { x: item.x, y: item.y },
    { x: item.x + item.w, y: item.y },
    { x: item.x + item.w, y: item.y + item.h },
    { x: item.x, y: item.y + item.h },
  ].map((p) => rotatePointAround(p, center, item.rotation || 0));
}

/** Exakte Überlappungsprüfung zweier (rotierter) Rechtecke über die
 *  Trennachsen (SAT) – Hüllrechtecke wären bei gedrehten Tischen zu grob
 *  und melden Kollisionen, wo gar keine sind. 1 px Toleranz, damit bündig
 *  anliegende Kanten nicht als Überlappung zählen. */
function rotatedRectsOverlap(cornersA, cornersB) {
  for (const poly of [cornersA, cornersB]) {
    for (let i = 0; i < poly.length; i += 1) {
      const p1 = poly[i];
      const p2 = poly[(i + 1) % poly.length];
      const len = Math.hypot(p2.x - p1.x, p2.y - p1.y) || 1;
      const ax = (p2.y - p1.y) / len;
      const ay = (p1.x - p2.x) / len;
      let minA = Infinity; let maxA = -Infinity;
      let minB = Infinity; let maxB = -Infinity;
      for (const p of cornersA) {
        const v = p.x * ax + p.y * ay;
        minA = Math.min(minA, v); maxA = Math.max(maxA, v);
      }
      for (const p of cornersB) {
        const v = p.x * ax + p.y * ay;
        minB = Math.min(minB, v); maxB = Math.max(maxB, v);
      }
      if (maxA <= minB + 1 || maxB <= minA + 1) return false;
    }
  }
  return true;
}

function furnitureItems() {
  return [
    ...desks.filter((d) => d.is_active !== false),
    ...layout.elements.filter((e) => FURNITURE_TYPES.has(e.type)),
  ];
}

/** Prüft Überlappung eines (Kandidaten-)Objekts; `original` wird ausgenommen,
    damit ein verschobenes/gedrehtes Objekt nicht mit sich selbst kollidiert. */
function overlapsOther(candidate, original = candidate) {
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

function placementValid(candidate, kind, original = candidate) {
  if (kind === "desk") {
    return centerInAnyRoom(candidate.x, candidate.y, candidate.w, candidate.h)
      && !overlapsOther(candidate, original);
  }
  if (FURNITURE_TYPES.has(candidate.type)) return !overlapsOther(candidate, original);
  return true;
}

/* ---------- Grundfläche & Kamera ---------- */

function contentBBox() {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  const add = (x0, y0, x1, y1) => {
    minX = Math.min(minX, x0); minY = Math.min(minY, y0);
    maxX = Math.max(maxX, x1); maxY = Math.max(maxY, y1);
  };
  for (const element of layout.elements) {
    if (element.type === "corridor") {
      if (element.corners?.length) {
        for (const p of element.corners) add(p.x, p.y, p.x, p.y);
        continue;
      }
      const half = (element.h || 100) / 2;
      for (const p of corridorPoints(element)) add(p.x - half, p.y - half, p.x + half, p.y + half);
    } else {
      const box = rotatedAabb(element);
      add(box[0], box[1], box[2], box[3]);
    }
  }
  for (const desk of desks) {
    const box = rotatedAabb(desk);
    add(box[0] - 25, box[1] - 25, box[2] + 25, box[3] + 25); // Platz für Stuhl-Symbol
  }
  if (!Number.isFinite(minX)) return { x: 0, y: 0, w: 1000, h: 600 };
  return { x: minX, y: minY, w: Math.max(200, maxX - minX), h: Math.max(200, maxY - minY) };
}

function baseSurface() {
  const box = contentBBox();
  return {
    x: box.x - SURFACE_PAD, y: box.y - SURFACE_PAD,
    w: box.w + 2 * SURFACE_PAD, h: box.h + 2 * SURFACE_PAD,
  };
}

/** Grundfläche im ANZEIGE-Raum (nach Ansicht-Drehung): Hüllrechteck der vier
 *  durch worldTransform abgebildeten Ecken. Der viewBox (`view`) lebt im
 *  Anzeige-Raum – Fit/Zoom müssen hierauf basieren, nicht auf den
 *  Welt-Koordinaten der Objekte. */
function displaySurface() {
  const s = baseSurface();
  const pts = [
    { x: s.x, y: s.y }, { x: s.x + s.w, y: s.y },
    { x: s.x + s.w, y: s.y + s.h }, { x: s.x, y: s.y + s.h },
  ].map((p) => worldTransform.transformPoint(new DOMPoint(p.x, p.y)));
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  return { x: minX, y: minY, w: Math.max(...xs) - minX, h: Math.max(...ys) - minY };
}

function fitView() {
  view = { ...displaySurface() };
  updateView();
}

function updateView() {
  const svg = el("editor-svg");
  svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
  const percent = Math.round((displaySurface().w / view.w) * 100);
  el("zoom-level").textContent = `${percent} %`;
}

function zoomAt(point, factor) {
  hideWallEditor();
  // point ist im ANZEIGE-Raum (viewBox). factor < 1 = hineinzoomen.
  const surface = displaySurface();
  const newW = Math.min(surface.w * 8, Math.max(surface.w / 16, view.w * factor));
  const scale = newW / view.w;
  view.x = point.x - (point.x - view.x) * scale;
  view.y = point.y - (point.y - view.y) * scale;
  view.w *= scale;
  view.h *= scale;
  updateView();
}

function viewCenter() {
  return { x: view.x + view.w / 2, y: view.y + view.h / 2 };
}

/** Bildmitte in WELT-Koordinaten (berücksichtigt die Ansicht-Drehung). */
function worldViewCenter() {
  const c = viewCenter();
  const w = worldTransform.inverse().transformPoint(new DOMPoint(c.x, c.y));
  return { x: w.x, y: w.y };
}

/** Nächstes Wandsegment (freistehende Wand oder Zimmerwand) zu einem Punkt.
 *  Liefert Mittellinien-Endpunkte, Dicke und den projizierten Punkt. */
function nearestWallSegment(pos, tolerance = 40) {
  let best = null;
  const consider = (a, b, thickness) => {
    const cp = closestPointOnSegment(a, b, pos);
    const dist = Math.hypot(cp.x - pos.x, cp.y - pos.y);
    if (dist <= tolerance && (!best || dist < best.dist)) {
      best = { a, b, thickness, point: cp, dist };
    }
  };
  for (const wall of layout.elements.filter((e) => e.type === "wall")) {
    const cx = wall.x + wall.w / 2;
    const cy = wall.y + wall.h / 2;
    consider(
      rotatePointAround({ x: wall.x, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
      rotatePointAround({ x: wall.x + wall.w, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
      wall.h || 8,
    );
  }
  // Zimmerwände (Wandstärke der Zimmer: 8 px Rahmenlinie)
  for (const roomEl of roomsOf()) {
    const corners = roomCorners(roomEl);
    corners.forEach((a, i) => consider(a, corners[(i + 1) % corners.length], 8));
  }
  return best;
}

/** Mittellinien-Endpunkte einer (ggf. rotierten) Wand – optional an einer
 *  Kandidaten-Position statt der aktuellen. */
function wallEndpoints(wall, x = wall.x, y = wall.y) {
  const cx = x + wall.w / 2;
  const cy = y + wall.h / 2;
  return [
    rotatePointAround({ x, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
    rotatePointAround({ x: x + wall.w, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
  ];
}

/** Snap-Toleranz in Welt-px: konstantes Bildschirm-Gefühl unabhängig vom Zoom.
 *  Bei herausgezoomter Ansicht (Übersicht) wächst der Fangradius in Weltkoordinaten,
 *  bei starkem Hineinzoomen schrumpft er – so "fühlt" sich der Magnet immer
 *  gleich an und greift auch in der eingepassten Gesamtansicht zuverlässig. */
function snapToleranceWorld(screenPx = 14) {
  const svg = el("editor-svg");
  const zoom = (svg?.clientWidth || 1000) / view.w;  // Bildschirm-px je Welt-px
  return Math.min(80, Math.max(8, screenPx / zoom));
}

/** Umriss-Ecken einer (ggf. rotierten) Wand – die sichtbaren Außenkanten;
 *  optional an einer Kandidaten-Position statt der aktuellen. */
function wallOutlineCorners(wall, x = wall.x, y = wall.y) {
  const center = { x: x + wall.w / 2, y: y + wall.h / 2 };
  return [
    { x, y },
    { x: x + wall.w, y },
    { x: x + wall.w, y: y + wall.h },
    { x, y: y + wall.h },
  ].map((p) => rotatePointAround(p, center, wall.rotation || 0));
}

/** Sichtbarer Außenumriss eines Zimmers: Die Wände werden als Strich der
 *  Stärke ROOM_WALL_STROKE MITTIG auf dem Umriss-Polygon gezeichnet – bündig
 *  „an der Wand" ist für Gänge daher der äußere Rand des Strichs
 *  (Umriss + halbe Wandstärke nach außen, Ecken gemitert). */
function roomOuterCorners(room) {
  return outerOutline(roomCorners(room));
}

/** Außenrand zu einem (geschlossenen) Umriss-Polygon: jede Kante um die halbe
 *  Wandstärke nach außen versetzt, Ecken gemitert. */
function outerOutline(corners) {
  let area = 0;
  for (let i = 0; i < corners.length; i += 1) {
    const a = corners[i];
    const b = corners[(i + 1) % corners.length];
    area += a.x * b.y - b.x * a.y;
  }
  const sign = area > 0 ? 1 : -1;  // Normale zeigt nach außen (y wächst nach unten)
  const HALF_WALL = ROOM_WALL_STROKE / 2;
  const normals = corners.map((a, i) => {
    const b = corners[(i + 1) % corners.length];
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    return { x: (sign * (b.y - a.y)) / len, y: (sign * (a.x - b.x)) / len };
  });
  return corners.map((c, i) => {
    const n1 = normals[(i - 1 + corners.length) % corners.length];
    const n2 = normals[i];
    const dot = Math.max(-0.9, n1.x * n2.x + n1.y * n2.y);
    const f = HALF_WALL / (1 + dot);
    return { x: c.x + f * (n1.x + n2.x), y: c.y + f * (n1.y + n2.y) };
  });
}

/** Ziel-Segmente für den Bündig-Magneten: freistehende Wände, Kanten von
 *  Gangabschnitten und Zimmerwände (jeweils ohne das Element selbst).
 *  wallSurface: "center" = Wand-Mittellinie (für Wand-an-Wand-Stöße wie im
 *  Grundriss üblich), "outline" = sichtbarer Wand-Umriss (Gänge und andere
 *  Flächen schließen an der Außenkante der Wand ab, nicht an ihrer Mitte). */
function flushSnapTargets(exclude, wallSurface = "center") {
  const segments = [];
  for (const other of layout.elements) {
    if (other === exclude) continue;
    if (other.type === "wall") {
      if (wallSurface === "outline") {
        const o = wallOutlineCorners(other);
        o.forEach((a, i) => segments.push([a, o[(i + 1) % o.length]]));
      } else {
        const [a, b] = wallEndpoints(other);
        segments.push([a, b]);
      }
    } else if (other.type === "corridor" && other.corners?.length) {
      const quad = other.corners;
      quad.forEach((a, i) => segments.push([a, quad[(i + 1) % quad.length]]));
    } else if (other.type === "room") {
      // Für Gänge & Co. ("outline") zählt der sichtbare Außenrand des
      // Wandstrichs, für Wand-an-Zimmer-Stöße ("center") der Umriss selbst
      const corners = wallSurface === "outline" ? roomOuterCorners(other) : roomCorners(other);
      corners.forEach((a, i) => segments.push([a, corners[(i + 1) % corners.length]]));
    }
  }
  return segments;
}

/** Magnetisches Bündig-Snapping: Liegt einer der übergebenen Punkte (Wand-Endpunkte
 *  bzw. Gang-Ecken an der Kandidaten-Position) nahe an einem Segment-Endpunkt
 *  (bevorzugt) oder auf einer Segment-Linie (T-Stoß), liefert die Funktion die
 *  Verschiebung dorthin (nur Translation – die Ausrichtung bleibt unverändert). */
function flushSnapDelta(myPoints, targets,
  cornerTolerance = snapToleranceWorld(14), lineTolerance = snapToleranceWorld(9),
  mySegments = null) {
  // Je Ziel-Segment gewinnt eine nahe ECKE gegen den Linien-Treffer desselben
  // Segments (bündiger Eckstoß statt T-Stoß kurz vor der Ecke). ÜBER die
  // Segmente hinweg gilt zweistufig: SEHR nahe Ecken gewinnen immer (der
  // bündige Eckstoß ist dann klar gemeint), ansonsten zählt schlicht die
  // Distanz – eine entfernte Fremd-Ecke (z. B. eines Zimmers dahinter) darf
  // die eigentlich angepeilte, nähere Fläche nicht verdrängen.
  let best = null;
  for (const [a, b] of targets) {
    let corner = null;
    let line = null;
    // Ecke an Ecke
    for (const tp of [a, b]) {
      for (const mp of myPoints) {
        const dist = Math.hypot(tp.x - mp.x, tp.y - mp.y);
        if (dist <= cornerTolerance && (!corner || dist < corner.dist)) {
          corner = { dx: tp.x - mp.x, dy: tp.y - mp.y, dist, corner: true };
        }
      }
    }
    // Eigener Punkt auf Ziel-Linie (T-Stoß)
    for (const mp of myPoints) {
      const cp = closestPointOnSegment(a, b, mp);
      const dist = Math.hypot(cp.x - mp.x, cp.y - mp.y);
      if (dist <= lineTolerance && (!line || dist < line.dist)) {
        line = { dx: cp.x - mp.x, dy: cp.y - mp.y, dist };
      }
    }
    // Umkehr-Regel: Ziel-Ecke auf eigene Fläche legen (z. B. kurze Gangkante
    // mitten an einer langen Wand – keine eigene Ecke ist dann in der Nähe)
    if (mySegments) {
      for (const tp of [a, b]) {
        for (const [ma, mb] of mySegments) {
          const cp = closestPointOnSegment(ma, mb, tp);
          const dist = Math.hypot(cp.x - tp.x, cp.y - tp.y);
          if (dist <= lineTolerance && (!line || dist < line.dist)) {
            line = { dx: tp.x - cp.x, dy: tp.y - cp.y, dist };
          }
        }
      }
    }
    const candidate = corner || line;
    if (candidate && (!best || snapRank(candidate) < snapRank(best))) best = candidate;
  }
  return best;
}

/** Rangfolge von Snap-Kandidaten: sehr nahe Ecken gewinnen immer (bündiger
 *  Eckstoß ist dann klar gemeint), ansonsten entscheidet die Distanz. */
function snapRank(c) {
  if (c.corner && c.dist <= snapToleranceWorld(5)) return c.dist - 1000000;
  return c.dist;
}

/** Magnet für gezogene Wände: An andere Wände und Zimmerwände stößt die Wand
 *  mit ihrer MITTELLINIE (bündiger Wandstoß wie im Grundriss üblich); an
 *  Gangkanten dockt sie dagegen mit ihrem sichtbaren UMRISS an, damit die
 *  wandzugewandte Gangkante an der Wand-Außenkante abschließt. */
function wallSnapDelta(wall, candX, candY) {
  const centerSegs = [];
  const corridorSegs = [];
  for (const other of layout.elements) {
    if (other === wall) continue;
    if (other.type === "wall") {
      centerSegs.push(wallEndpoints(other));
    } else if (other.type === "room") {
      const corners = roomCorners(other);
      corners.forEach((a, i) => centerSegs.push([a, corners[(i + 1) % corners.length]]));
    } else if (other.type === "corridor" && other.corners?.length) {
      const quad = other.corners;
      quad.forEach((a, i) => corridorSegs.push([a, quad[(i + 1) % quad.length]]));
    }
  }
  const byCenter = flushSnapDelta(wallEndpoints(wall, candX, candY), centerSegs);
  const outline = wallOutlineCorners(wall, candX, candY);
  const outlineSegs = outline.map((p, i) => [p, outline[(i + 1) % outline.length]]);
  const byOutline = flushSnapDelta(outline, corridorSegs,
    snapToleranceWorld(14), snapToleranceWorld(9), outlineSegs);
  // Gleiche Rangfolge wie in flushSnapDelta (sehr nahe Ecken gewinnen immer)
  if (byCenter && byOutline) return snapRank(byCenter) <= snapRank(byOutline) ? byCenter : byOutline;
  return byCenter || byOutline;
}

/** Magnet für gezogene Zimmer (candCorners = Kandidaten-Umriss): An andere
 *  Zimmer stößt der UMRISS (die mittig gezeichneten Wandstriche überlagern
 *  sich zu einer gemeinsamen Wand) und an freistehende Wände deren
 *  Mittellinie; an Gangkanten dockt dagegen der sichtbare AUSSENRAND des
 *  eigenen Wandstrichs an. */
function roomSnapDelta(room, candCorners) {
  const centerSegs = [];
  const corridorSegs = [];
  for (const other of layout.elements) {
    if (other === room) continue;
    if (other.type === "room") {
      const corners = roomCorners(other);
      corners.forEach((a, i) => centerSegs.push([a, corners[(i + 1) % corners.length]]));
    } else if (other.type === "wall") {
      centerSegs.push(wallEndpoints(other));
    } else if (other.type === "corridor" && other.corners?.length) {
      const quad = other.corners;
      quad.forEach((a, i) => corridorSegs.push([a, quad[(i + 1) % quad.length]]));
    }
  }
  const mySegs = candCorners.map((p, i) => [p, candCorners[(i + 1) % candCorners.length]]);
  const byCenter = flushSnapDelta(candCorners, centerSegs,
    snapToleranceWorld(14), snapToleranceWorld(9), mySegs);
  const myOuter = outerOutline(candCorners);
  const myOuterSegs = myOuter.map((p, i) => [p, myOuter[(i + 1) % myOuter.length]]);
  const byOuter = flushSnapDelta(myOuter, corridorSegs,
    snapToleranceWorld(14), snapToleranceWorld(9), myOuterSegs);
  if (byCenter && byOuter) return snapRank(byCenter) <= snapRank(byOuter) ? byCenter : byOuter;
  return byCenter || byOuter;
}

/** Dockt eine Wandöffnung (Tür oder Fenster) an die nächstgelegene Wand an:
 *  Dicke = Wanddicke, parallel ausgerichtet und deckend auf der
 *  Wand-Mittellinie (steht vorne/hinten nicht über); die Position entlang
 *  der Wand (links/rechts) bleibt erhalten. */
function snapOpeningToWall(opening) {
  const center = { x: opening.x + opening.w / 2, y: opening.y + opening.h / 2 };
  const wall = nearestWallSegment(center);
  if (!wall) return false;
  const angle = (Math.atan2(wall.b.y - wall.a.y, wall.b.x - wall.a.x) * 180) / Math.PI;
  opening.h = Math.max(4, Math.round(wall.thickness));
  opening.rotation = ((Math.round(angle) % 360) + 360) % 360;
  opening.x = Math.round(wall.point.x - opening.w / 2);
  opening.y = Math.round(wall.point.y - opening.h / 2);
  return true;
}

/** Verschiebt den gespeicherten Beschriftungs-Anker eines Zimmers oder
 *  Objekts (Büromittelschrank, Spind) mit, wenn das Element selbst
 *  verschoben wird. */
function shiftRoomLabel(item, dx, dy) {
  if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
      && item.label_x != null && item.label_y != null) {
    item.label_x += dx;
    item.label_y += dy;
  }
}

/** Zentriert die Ansicht auf ein Objekt (z. B. ein frisch eingefügtes),
 *  zoomt moderat heran und scrollt die Seite zur Zeichenfläche –
 *  damit man nach dem Einfügen weder scrollen noch suchen muss. */
function centerViewOn(item) {
  let cx;
  let cy;
  if (item.corners?.length) {
    const centroid = quadCentroid(item.corners);
    cx = centroid.x;
    cy = centroid.y;
  } else if (item.points?.length) {
    cx = item.points.reduce((s, p) => s + p.x, 0) / item.points.length;
    cy = item.points.reduce((s, p) => s + p.y, 0) / item.points.length;
  } else {
    cx = item.x + (item.w || 0) / 2;
    cy = item.y + (item.h || 0) / 2;
  }
  // Aktuelle Zoomstufe beibehalten – nur den Ausschnitt zentrieren
  // (bei gedrehter Ansicht auf die Anzeigeposition des Objekts)
  const shown = worldTransform.transformPoint(new DOMPoint(cx, cy));
  view.x = shown.x - view.w / 2;
  view.y = shown.y - view.h / 2;
  updateView();
  // Die Objektpalette steht oberhalb der Zeichenfläche: automatisch hinscrollen
  el("editor-svg").scrollIntoView({ behavior: "smooth", block: "center" });
}

/** Verschiebt die Ansicht (Pan). Bei `deselectOnClick` wird ein reiner Klick
 *  (ohne nennenswerte Bewegung) als Abwählen interpretiert. */
function startPan(event, { deselectOnClick = false } = {}) {
  event.preventDefault();
  hideWallEditor();
  const svg = el("editor-svg");
  const startView = { ...view };
  const startClient = { x: event.clientX, y: event.clientY };
  const rect = svg.getBoundingClientRect();
  const pxPerUnit = rect.width / view.w;
  let moved = false;
  svg.classList.add("panning");
  const move = (evt) => {
    const dx = evt.clientX - startClient.x;
    const dy = evt.clientY - startClient.y;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
    view.x = startView.x - dx / pxPerUnit;
    view.y = startView.y - dy / pxPerUnit;
    updateView();
  };
  const up = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    svg.classList.remove("panning");
    if (deselectOnClick && !moved) select(null);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

/** Kontextmenü (Rechtsklick auf die Zeichenfläche): alle Objekte lassen sich
 *  auch hierüber hinzufügen – an der Stelle, an der geklickt wurde. */
/** Nächste Zimmerwand (Kante) zu einem Punkt – für "Eckpunkt hinzufügen". */
function nearestRoomEdge(pos, tolerance) {
  let best = null;
  for (const roomEl of roomsOf()) {
    const corners = roomCorners(roomEl);
    for (let i = 0; i < corners.length; i += 1) {
      const a = corners[i];
      const b = corners[(i + 1) % corners.length];
      const cp = closestPointOnSegment(a, b, pos);
      const dist = Math.hypot(cp.x - pos.x, cp.y - pos.y);
      if (dist <= tolerance && (!best || dist < best.dist)) {
        best = { room: roomEl, index: i, point: cp, dist };
      }
    }
  }
  return best;
}

function setupContextMenu(svg) {
  const menu = document.createElement("div");
  menu.id = "editor-context-menu";
  menu.setAttribute("role", "menu");
  menu.setAttribute("aria-label", "Objekt an dieser Stelle hinzufügen");
  menu.hidden = true;
  document.body.appendChild(menu);

  let target = null;  // Plan-Koordinate des Rechtsklicks
  let edgeTarget = null;  // nächstgelegene Zimmerwand (für neuen Eckpunkt)
  // Spezial-Eintrag: neuen Eckpunkt in eine Zimmerwand einfügen
  const vertexItem = document.createElement("button");
  vertexItem.type = "button";
  vertexItem.setAttribute("role", "menuitem");
  vertexItem.hidden = true;
  vertexItem.addEventListener("click", () => {
    menu.hidden = true;
    if (!edgeTarget) return;
    const { room: roomEl, index, point } = edgeTarget;
    pushUndo();
    if (!roomPolygon(roomEl)) roomEl.points = roomCorners(roomEl);
    roomEl.points.splice(index + 1, 0, { x: snap(point.x), y: snap(point.y) });
    shiftCornerAngles(roomEl, { inserted: index + 1 });
    syncRoomBBox(roomEl);
    markDirty();
    select({ kind: "element", ref: roomEl });
  });
  menu.appendChild(vertexItem);

  const title = document.createElement("div");
  title.className = "context-title";
  title.textContent = "Hier hinzufügen:";
  menu.appendChild(title);
  // Einträge aus der Objektpalette ableiten (bleibt automatisch konsistent),
  // alphabetisch sortiert für schnelles Auffinden
  const paletteButtons = [...document.querySelectorAll("[data-add]")].sort((a, b) =>
    a.textContent.replace(/^\+\s*/, "").localeCompare(
      b.textContent.replace(/^\+\s*/, ""), "de"));
  for (const paletteButton of paletteButtons) {
    const item = document.createElement("button");
    item.type = "button";
    item.setAttribute("role", "menuitem");
    item.textContent = paletteButton.textContent.replace(/^\+\s*/, "");
    item.addEventListener("click", () => {
      menu.hidden = true;
      if (target) addObject(paletteButton.dataset.add, target);
    });
    menu.appendChild(item);
  }

  const hide = () => { menu.hidden = true; };
  svg.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    target = svgPoint(event);
    // Nahe einer Zimmerwand? Dann "Eckpunkt hinzufügen" anbieten
    edgeTarget = nearestRoomEdge(target, Math.max(12, view.w / 60));
    if (edgeTarget) {
      const label = edgeTarget.room.room_number || edgeTarget.room.text || "Zimmer";
      vertexItem.textContent = `Eckpunkt hinzufügen (${label})`;
      vertexItem.hidden = false;
    } else {
      vertexItem.hidden = true;
    }
    menu.hidden = false;
    // Am Bildschirmrand nicht überstehen
    const rect = menu.getBoundingClientRect();
    const x = Math.min(event.clientX, window.innerWidth - rect.width - 8);
    const y = Math.min(event.clientY, window.innerHeight - rect.height - 8);
    menu.style.left = `${Math.max(4, x)}px`;
    menu.style.top = `${Math.max(4, y)}px`;
  });
  document.addEventListener("click", hide);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") hide();
  });
  window.addEventListener("scroll", hide, { passive: true });
}

function setupNavigation() {
  const svg = el("editor-svg");
  const wrap = svg.parentElement;

  // Zoom mit dem Mausrad (um die Zeigerposition; Anzeige-Raum, damit die
  // Vergrößerung auch bei gedrehter Ansicht am Cursor bleibt)
  wrap.addEventListener("wheel", (event) => {
    event.preventDefault();
    zoomAt(displayPoint(event), event.deltaY < 0 ? 1 / 1.15 : 1.15);
  }, { passive: false });

  // Ansicht verschieben mit der mittleren Maustaste (überall)
  svg.addEventListener("pointerdown", (event) => {
    if (event.button === 1) startPan(event);
  });
  // Autoscroll der mittleren Maustaste unterdrücken
  svg.addEventListener("auxclick", (event) => {
    if (event.button === 1) event.preventDefault();
  });

  setupContextMenu(svg);

  el("zoom-in").addEventListener("click", () => zoomAt(viewCenter(), 1 / 1.25));
  el("zoom-out").addEventListener("click", () => zoomAt(viewCenter(), 1.25));
  el("rotate-left").addEventListener("click", () => rotateView(-15));
  el("rotate-right").addEventListener("click", () => rotateView(15));
  el("rotate-reset").addEventListener("click", resetViewRotation);
  // Winkel frei eingeben (beliebige Gradzahl)
  el("rotate-level").addEventListener("change", () => {
    const target = Number(el("rotate-level").value) || 0;
    rotateView(target - currentViewAngle());
  });
  el("zoom-reset").addEventListener("click", fitView);
}

/* ---------- Rendering ---------- */

function render() {
  const svg = el("editor-svg");
  svg.innerHTML = "";
  updateView();

  const surface = baseSurface();
  const defs = document.createElementNS(SVG_NS, "defs");
  defs.innerHTML = `
    <pattern id="grid" width="${SCALE}" height="${SCALE}" patternUnits="userSpaceOnUse">
      <path d="M ${SCALE} 0 L 0 0 0 ${SCALE}" fill="none" stroke="#e2e8f0" stroke-width="1"/>
    </pattern>`;
  svg.appendChild(defs);
  // Weltgruppe: trägt die (optionale) Drehung der Ansicht
  const world = document.createElementNS(SVG_NS, "g");
  world.setAttribute("transform", worldTransform.toString());
  svg.appendChild(world);
  const bg = document.createElementNS(SVG_NS, "rect");
  bg.setAttribute("x", surface.x);
  bg.setAttribute("y", surface.y);
  bg.setAttribute("width", surface.w);
  bg.setAttribute("height", surface.h);
  bg.setAttribute("fill", "#fafaf9");
  bg.setAttribute("stroke", "#d1d5db");
  world.appendChild(bg);
  const grid = document.createElementNS(SVG_NS, "rect");
  grid.setAttribute("x", surface.x);
  grid.setAttribute("y", surface.y);
  grid.setAttribute("width", surface.w);
  grid.setAttribute("height", surface.h);
  grid.setAttribute("fill", "url(#grid)");
  // Freie Fläche: mit linker Maustaste ziehen (Pan); reiner Klick wählt ab.
  // Der Hand-Cursor (grab) signalisiert die Zieh-Möglichkeit.
  grid.classList.add("pan-surface");
  grid.addEventListener("pointerdown", (event) => {
    if (event.button === 0) startPan(event, { deselectOnClick: true });
  });
  world.appendChild(grid);

  // Reihenfolge: Gangabschnitte immer zuunterst → Zimmer → sonstige → Tische
  const order = { corridor: 0, room: 1 };
  const sortedElements = [...layout.elements]
    .sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sortedElements) {
    const shape = elementShape(element);
    makeInteractive(shape, element, "element");
    world.appendChild(shape);
  }
  for (const desk of desks) {
    const shape = deskVisual(desk, { fill: desk.is_active === false ? "#e5e7eb" : desk.color });
    makeInteractive(shape, desk, "desk");
    world.appendChild(shape);
  }
  renderHandles(world);
}

function makeInteractive(shape, item, kind) {
  shape.classList.add("desk-shape");
  shape.setAttribute("tabindex", "0");
  shape.setAttribute("role", "button");
  const label = kind === "desk"
    ? `Schreibtisch ${item.name}`
    : `${TYPE_LABELS[item.type] || item.type}${item.text ? " " + item.text : ""}`;
  shape.setAttribute("aria-label", label);

  enableMoveDrag(shape, item, kind);
  shape.addEventListener("keydown", (event) => {
    // Pfeiltasten behandelt der globale Editor-Handler (siehe init)
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      select({ kind, ref: item });
    }
  });
}

function moveItem(item, kind, dx, dy) {
  if (item.type === "corridor" && item.corners?.length) {
    item.corners = item.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    syncCorridorBBox(item);
    markDirty(); render(); renderProps(false);
    return;
  }
  if ((item.type === "corridor" || item.type === "room") && item.points?.length) {
    item.points = item.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    shiftRoomLabel(item, dx, dy);
    if (item.type === "room") syncRoomBBox(item);
    markDirty(); render(); renderProps(false);
    return;
  }
  const candidate = { ...item, x: item.x + dx, y: item.y + dy };
  if (!placementValid(candidate, kind, item)) return;
  item.x = candidate.x;
  item.y = candidate.y;
  shiftRoomLabel(item, dx, dy);
  markDirty(); render(); renderProps(false);
}

/** Größe ändern, ohne dass sich das Objekt verschiebt: Da Objekte um ihren
 *  Mittelpunkt rotieren, würde eine bloße w/h-Änderung rotierte Elemente
 *  (z. B. gedrehte Wände) seitlich versetzen. Hier bleibt stattdessen die
 *  (in Objektrichtung) obere linke Ecke an Ort und Stelle. */
function resizeKeepingAnchor(c, newW, newH) {
  const rad = (((c.rotation || 0) % 360) * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const cx = c.x + c.w / 2;
  const cy = c.y + c.h / 2;
  // Weltposition der lokalen oberen linken Ecke (Anker)
  const ax = cx + (-c.w / 2) * cos - (-c.h / 2) * sin;
  const ay = cy + (-c.w / 2) * sin + (-c.h / 2) * cos;
  const ncx = ax + (newW / 2) * cos - (newH / 2) * sin;
  const ncy = ay + (newW / 2) * sin + (newH / 2) * cos;
  c.w = newW;
  c.h = newH;
  c.x = Math.round(ncx - newW / 2);
  c.y = Math.round(ncy - newH / 2);
}

/* ---------- Gangabschnitte als eigenständige Vierecke (ab 0.6) ----------
   Jeder Gangabschnitt ist ein eigenes Element mit vier Eckpunkten (corners):
   [0] Anfang links, [1] Ende links, [2] Ende rechts, [3] Anfang rechts.
   Seiten: 0-1 und 2-3; Endkanten: 1-2 (Ende) und 3-0 (Anfang).
   Abschnitte werden über exakt gemeinsame Eckkoordinaten "angekoppelt" –
   ohne Rand gezeichnet entsteht so ein nahtloser Übergang. */

const corridorQuad = (item) => (item.corners?.length >= 3 ? item.corners : null);
const midPt = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
const unitVec = (dx, dy) => {
  const len = Math.hypot(dx, dy) || 1;
  return { x: dx / len, y: dy / len };
};
const movePt = (p, d, len) => ({ x: Math.round(p.x + d.x * len), y: Math.round(p.y + d.y * len) });

function quadCentroid(quad) {
  return {
    x: quad.reduce((s, p) => s + p.x, 0) / quad.length,
    y: quad.reduce((s, p) => s + p.y, 0) / quad.length,
  };
}

/** Hüllrechteck in x/y/w/h nachführen (für Grundflächen- und Kompatibilitätslogik). */
function syncCorridorBBox(item) {
  const xs = item.corners.map((p) => p.x);
  const ys = item.corners.map((p) => p.y);
  item.x = Math.min(...xs);
  item.y = Math.min(...ys);
  item.w = Math.max(...xs) - item.x;
  item.h = Math.max(...ys) - item.y;
}

/** Breite des Abschnitts: Abstand der Mitten beider Seiten (bei Trapez der Mittelwert). */
function corridorWidth(item) {
  const quad = corridorQuad(item);
  if (!quad) return item.h || 100;
  const m0 = midPt(quad[0], quad[1]);
  const m2 = midPt(quad[3], quad[2]);
  return Math.hypot(m0.x - m2.x, m0.y - m2.y);
}

/** Setzt die Breite exakt: Seite 2-3 wird parallel zur Seite 0-1 gelegt
 *  (Anker: Seite 0-1 bleibt stehen); ein Trapez wird dabei zum Parallelogramm. */
function setCorridorWidth(c, newWidth) {
  const quad = c.corners;
  const along = unitVec(quad[1].x - quad[0].x, quad[1].y - quad[0].y);
  let n = { x: -along.y, y: along.x };
  const m0 = midPt(quad[0], quad[1]);
  const m2 = midPt(quad[3], quad[2]);
  if ((m2.x - m0.x) * n.x + (m2.y - m0.y) * n.y < 0) n = { x: -n.x, y: -n.y };
  c.corners = [
    { ...quad[0] }, { ...quad[1] },
    movePt(quad[1], n, newWidth), movePt(quad[0], n, newWidth),
  ];
  syncCorridorBBox(c);
}

/** Zerlegt eine Mittellinien-Polylinie (Altformat) in einzelne Viereck-Abschnitte.
 *  An Knicken teilen sich benachbarte Abschnitte die Gehrungs-Eckpunkte –
 *  die Verbindung bleibt dadurch nahtlos (keine Kerbe, keine Überlappung). */
function corridorQuadsFromPolyline(pts, width) {
  const half = width / 2;
  const dirs = [];
  for (let i = 0; i < pts.length - 1; i += 1) {
    dirs.push(unitVec(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y));
  }
  const left = [];
  const right = [];
  for (let i = 0; i < pts.length; i += 1) {
    const d1 = dirs[i - 1] || dirs[i];
    const d2 = dirs[i] || dirs[i - 1];
    const n1 = { x: -d1.y, y: d1.x };
    const n2 = { x: -d2.y, y: d2.x };
    let mx = n1.x + n2.x;
    let my = n1.y + n2.y;
    const ml = Math.hypot(mx, my) || 1;
    mx /= ml; my /= ml;
    const dot = mx * n1.x + my * n1.y || 1;
    const miter = half / dot;
    left.push({ x: Math.round(pts[i].x + mx * miter), y: Math.round(pts[i].y + my * miter) });
    right.push({ x: Math.round(pts[i].x - mx * miter), y: Math.round(pts[i].y - my * miter) });
  }
  const quads = [];
  for (let i = 0; i < pts.length - 1; i += 1) {
    quads.push([left[i], left[i + 1], right[i + 1], right[i]]);
  }
  return quads;
}

/** Konvertiert Altformat-Gänge (Polylinie + Dicke) beim Laden in einzelne
 *  Viereck-Abschnitte; alles andere bleibt unverändert. */
function upgradeCorridors(elements) {
  const out = [];
  for (const element of elements) {
    if (element.type !== "corridor" || corridorQuad(element)) {
      out.push(element);
      continue;
    }
    const pts = corridorPoints(element);
    const quads = corridorQuadsFromPolyline(pts, element.h || 100);
    quads.forEach((corners, index) => {
      const segment = {
        ...element,
        id: quads.length > 1 ? `${element.id}-s${index + 1}` : element.id,
        corners,
      };
      delete segment.points;
      syncCorridorBBox(segment);
      out.push(segment);
    });
  }
  return out;
}

function nearestOtherCorridorCorner(item, pos) {
  let best = null;
  let bestDist = Math.max(EDGE_SNAP, snapToleranceWorld(12)) + 1;
  for (const other of layout.elements) {
    if (other === item || other.type !== "corridor") continue;
    for (const p of other.corners || []) {
      const dist = Math.hypot(p.x - pos.x, p.y - pos.y);
      if (dist < bestDist) { best = p; bestDist = dist; }
    }
  }
  return best;
}

/** Ecke eines Gangabschnitts ziehen: rastet magnetisch exakt auf Ecken anderer
 *  Gangabschnitte (nahtloses Ankoppeln), dann bündig auf Wand-Enden/-Linien und
 *  Zimmerwände (gleicher Magnet wie beim Verschieben – so schließen Ganglängen
 *  exakt mit Wänden ab), sonst achsweise an Nachbarecken/Wänden. */
function dragCorridorCorner(item, index, pos, magnetOff = false) {
  const corners = item.corners;
  const magnet = magnetOff ? null : nearestOtherCorridorCorner(item, pos);
  const flush = (magnet || magnetOff) ? null
    : flushSnapDelta([pos], flushSnapTargets(item, "outline"),
        snapToleranceWorld(9), snapToleranceWorld(7));
  if (magnet) {
    corners[index] = { x: magnet.x, y: magnet.y };
  } else if (flush) {
    corners[index] = {
      x: Math.round(pos.x + flush.dx),
      y: Math.round(pos.y + flush.dy),
    };
  } else {
    const prev = corners[(index + 3) % 4];
    const next = corners[(index + 1) % 4];
    const walls = wallSnapCandidates(null);
    corners[index] = {
      x: snapToCandidates(pos.x, [prev.x, next.x, ...walls.xs]),
      y: snapToCandidates(pos.y, [prev.y, next.y, ...walls.ys]),
    };
  }
  syncCorridorBBox(item);
}

function closestPointOnSegment(a, b, p) {
  const abx = b.x - a.x;
  const aby = b.y - a.y;
  const lenSq = abx * abx + aby * aby || 1;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * abx + (p.y - a.y) * aby) / lenSq));
  return { x: a.x + abx * t, y: a.y + aby * t };
}

/** Nächster Punkt auf dem Umriss eines Abschnitts; nahe Ecken werden bevorzugt. */
function closestPointOnQuadOutline(other, p) {
  const quad = other.corners;
  let best = null;
  let bestDist = Infinity;
  for (let i = 0; i < quad.length; i += 1) {
    const cp = closestPointOnSegment(quad[i], quad[(i + 1) % quad.length], p);
    const dist = Math.hypot(cp.x - p.x, cp.y - p.y);
    if (dist < bestDist) { bestDist = dist; best = cp; }
  }
  for (const corner of quad) {
    if (Math.hypot(corner.x - best.x, corner.y - best.y) <= EDGE_SNAP * 2) {
      return { x: corner.x, y: corner.y };
    }
  }
  return { x: Math.round(best.x), y: Math.round(best.y) };
}

/** Ankoppeln: Die dem nächsten Gangabschnitt zugewandte Kante wird mit beiden
 *  Ecken exakt auf dessen Umriss gelegt – bündig, ohne Kerbe oder Überlappung. */
function coupleCorridor(item) {
  const quad = corridorQuad(item);
  const others = layout.elements.filter(
    (e) => e !== item && e.type === "corridor" && corridorQuad(e)
  );
  if (!quad || !others.length) {
    showStatus(status(), "Kein anderer Gangabschnitt zum Ankoppeln vorhanden.", "error");
    return;
  }
  let best = null;
  for (const other of others) {
    for (let e = 0; e < 4; e += 1) {
      const m = midPt(quad[e], quad[(e + 1) % 4]);
      const cp = closestPointOnQuadOutline(other, m);
      const dist = Math.hypot(cp.x - m.x, cp.y - m.y);
      if (!best || dist < best.dist) best = { edge: e, other, dist };
    }
  }
  pushUndo();
  const ia = best.edge;
  const ib = (best.edge + 1) % 4;
  item.corners = quad.map((p, i) =>
    i === ia ? closestPointOnQuadOutline(best.other, quad[ia])
      : i === ib ? closestPointOnQuadOutline(best.other, quad[ib])
      : p);
  syncCorridorBBox(item);
  markDirty(); render(); renderProps(false);
  showStatus(status(), "Gangabschnitt angekoppelt.", "success");
}

/** Abkoppeln: Abschnitt freistellen (leicht versetzen), danach frei verschiebbar. */
function decoupleCorridor(item) {
  pushUndo();
  item.corners = item.corners.map((p) => ({ x: p.x + GRID * 3, y: p.y + GRID * 3 }));
  syncCorridorBBox(item);
  markDirty(); render(); renderProps(false);
  showStatus(status(), "Gangabschnitt abgekoppelt (versetzt) – er lässt sich jetzt frei verschieben.", "info");
}

/** Neuen, eigenständigen Abschnitt an einer Endkante anfügen; die geteilte
 *  Kante macht die Verbindung nahtlos, trennbar bleibt er trotzdem. */
function addCorridorSegment(item, where) {
  const quad = corridorQuad(item);
  if (!quad) return;
  pushUndo();
  const length = Math.max(GRID * 4, typeDefaults("corridor").w || 300);
  const axis = unitVec(
    midPt(quad[1], quad[2]).x - midPt(quad[0], quad[3]).x,
    midPt(quad[1], quad[2]).y - midPt(quad[0], quad[3]).y,
  );
  const corners = where === "end"
    ? [{ ...quad[1] }, movePt(quad[1], axis, length), movePt(quad[2], axis, length), { ...quad[2] }]
    : [movePt(quad[0], axis, -length), { ...quad[0] }, { ...quad[3] }, movePt(quad[3], axis, -length)];
  const segment = {
    id: `el-${keyCounter++}-seg`, type: "corridor",
    x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: item.color, corners,
  };
  syncCorridorBBox(segment);
  layout.elements.push(segment);
  markDirty();
  select({ kind: "element", ref: segment });
}

/** Abzweig: neuer Abschnitt, dessen Anfangskante bündig auf der Seite des
 *  gewählten Abschnitts liegt (ab der gewählten Ecke) und senkrecht abgeht. */
function branchCorridorAt(item, cornerIndex) {
  const quad = corridorQuad(item);
  if (!quad) return;
  const corner = quad[cornerIndex];
  // Seitenkante, zu der die Ecke gehört (0/1 → Seite 0-1, 2/3 → Seite 2-3)
  const partnerIndex = cornerIndex === 0 ? 1 : cornerIndex === 1 ? 0 : cornerIndex === 2 ? 3 : 2;
  const partner = quad[partnerIndex];
  const along = unitVec(partner.x - corner.x, partner.y - corner.y);
  const width = Math.min(
    Math.max(GRID * 2, Math.round(corridorWidth(item))),
    Math.round(Math.hypot(partner.x - corner.x, partner.y - corner.y)) || GRID * 2,
  );
  const second = movePt(corner, along, width);
  let n = { x: -along.y, y: along.x };
  const centroid = quadCentroid(quad);
  if ((corner.x - centroid.x) * n.x + (corner.y - centroid.y) * n.y < 0) n = { x: -n.x, y: -n.y };
  const length = 150;
  pushUndo();
  const segment = {
    id: `el-${keyCounter++}-branch`, type: "corridor",
    x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: item.color,
    corners: [{ ...corner }, movePt(corner, n, length), movePt(second, n, length), second],
  };
  syncCorridorBBox(segment);
  layout.elements.push(segment);
  markDirty();
  select({ kind: "element", ref: segment });
}

/* ---------- Drag-Infrastruktur ---------- */

/** Zeiger → ANZEIGE-Raum (viewBox-Koordinaten, ohne Ansicht-Drehung).
 *  Für Kamera-Operationen (Zoom/Pan), die auf `view` arbeiten. */
function displayPoint(event) {
  const svg = el("editor-svg");
  const point = svg.createSVGPoint();
  point.x = event.clientX;
  point.y = event.clientY;
  return point.matrixTransform(svg.getScreenCTM().inverse());
}

/** Zeiger → WELT-Koordinaten (inkl. Rück-Drehung der Ansicht).
 *  Für Objekt-Interaktion (Ziehen, Griffe, Treffer). */
function svgPoint(event) {
  const p = displayPoint(event);
  const world = worldTransform.inverse().transformPoint(new DOMPoint(p.x, p.y));
  return { x: world.x, y: world.y };
}

/** Aktueller Drehwinkel der Ansicht in Grad. */
function currentViewAngle() {
  return (Math.atan2(worldTransform.b, worldTransform.a) * 180) / Math.PI;
}

function updateRotationLabel() {
  const input = el("rotate-level");
  if (input) input.value = Math.round(((currentViewAngle() % 360) + 360) % 360);
}

/** Dreht die Ansicht um delta Grad um die aktuelle Bildmitte. */
function rotateView(delta) {
  hideWallEditor();
  const center = viewCenter();
  worldTransform = new DOMMatrix()
    .translateSelf(center.x, center.y)
    .rotateSelf(delta)
    .translateSelf(-center.x, -center.y)
    .multiplySelf(worldTransform);
  render();
  updateRotationLabel();
}

function resetViewRotation() {
  worldTransform = new DOMMatrix();
  render();
  updateRotationLabel();
}

function startDrag(event, onMove, onEnd) {
  event.preventDefault();
  event.stopPropagation();
  const move = (evt) => onMove(svgPoint(evt), evt);
  const up = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    if (onEnd) onEnd();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

function enableMoveDrag(shape, item, kind) {
  shape.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return; // mittlere Taste = Ansicht verschieben
    if (event.ctrlKey || event.metaKey) {
      // Strg+Klick (macOS: Cmd): Objekt zur Mehrfachauswahl hinzufügen
      // bzw. wieder abwählen
      event.preventDefault();
      toggleMultiSelect({ kind, ref: item });
      return;
    }
    // Shift: Klick OHNE Bewegung = Mehrfachauswahl an/abwählen;
    // Shift+ZIEHEN = verschieben mit ausgeschaltetem Magneten
    const shiftClick = event.shiftKey;
    if (multiSelection.length > 1 && multiSelection.some((s) => s.ref === item)) {
      // Klick auf ein Objekt der Mehrfachauswahl: ALLE gemeinsam verschieben
      pushUndo();
      const origin = svgPoint(event);
      const starts = multiSelection.map((s) => positionSnapshot(s.ref));
      let lastValid = { dx: 0, dy: 0 };
      let dragMoved = false;
      startDrag(event, (pos) => {
        const dx = snap(pos.x - origin.x);
        const dy = snap(pos.y - origin.y);
        if (dx || dy) dragMoved = true;
        if (applyMultiDelta(starts, dx, dy)) lastValid = { dx, dy };
        markDirty(); render(); renderProps(false);
      }, () => {
        if (shiftClick && !dragMoved) {
          // Umschalt+Klick ohne Bewegung: Objekt aus der Auswahl nehmen
          toggleMultiSelect({ kind, ref: item });
          return;
        }
        if (multiSelection.some((s) => s.ref._invalid)) {
          applyMultiDelta(starts, lastValid.dx, lastValid.dy);
        }
        for (const s of multiSelection) delete s.ref._invalid;
        render(); renderProps(false);
      });
      return;
    }
    if (shiftClick) {
      // Umschalt: Auswahl unverändert lassen – ein Klick ohne Bewegung wählt
      // beim Loslassen an/ab, Ziehen verschiebt ohne Magnet
      flushPendingPropEdit();
    } else {
      select({ kind, ref: item });
    }
    pushUndo();
    let shiftMoved = false;
    const shiftClickEnd = () => {
      if (shiftClick && !shiftMoved) toggleMultiSelect({ kind, ref: item });
    };
    const origin = svgPoint(event);
    if (item.type === "corridor" && item.corners?.length) {
      // Viereck-Gangabschnitte: alle Ecken gemeinsam verschieben,
      // bündig-magnetisch an anderen Gangabschnitten und Wänden
      const startCorners = item.corners.map((p) => ({ ...p }));
      startDrag(event, (pos, evt) => {
        const dx = snap(pos.x - origin.x);
        const dy = snap(pos.y - origin.y);
        let cand = startCorners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
        const candSegs = cand.map((p, k) => [p, cand[(k + 1) % cand.length]]);
        // Shift gedrückt = Magnet aus (bewusst versatzt platzieren)
        const flush = evt?.shiftKey ? null : flushSnapDelta(cand, flushSnapTargets(item, "outline"),
          snapToleranceWorld(14), snapToleranceWorld(9), candSegs);
        if (flush) {
          cand = cand.map((p) => ({
            x: Math.round(p.x + flush.dx),
            y: Math.round(p.y + flush.dy),
          }));
        }
        if (dx || dy) shiftMoved = true;
        item.corners = cand;
        syncCorridorBBox(item);
        markDirty(); render(); renderProps(false);
      }, shiftClickEnd);
      return;
    }
    if ((item.type === "corridor" || item.type === "room") && item.points?.length) {
      // Polylinien-Flure und Polygon-Zimmer: alle Punkte gemeinsam verschieben
      const startPoints = item.points.map((p) => ({ ...p }));
      const startLabel = { x: item.label_x, y: item.label_y };
      startDrag(event, (pos, evt) => {
        let dx = snap(pos.x - origin.x);
        let dy = snap(pos.y - origin.y);
        if (item.type === "room" && !evt?.shiftKey) {
          const cand = startPoints.map((p) => ({ x: p.x + dx, y: p.y + dy }));
          const flush = roomSnapDelta(item, cand);
          if (flush) {
            dx = Math.round(dx + flush.dx);
            dy = Math.round(dy + flush.dy);
          }
        }
        if (dx || dy) shiftMoved = true;
        item.points = startPoints.map((p) => ({ x: p.x + dx, y: p.y + dy }));
        if (item.type === "room" && startLabel.x != null && startLabel.y != null) {
          item.label_x = startLabel.x + dx;
          item.label_y = startLabel.y + dy;
        }
        if (item.type === "room") syncRoomBBox(item);
        markDirty(); render(); renderProps(false);
      }, shiftClickEnd);
      return;
    }
    const start = { x: item.x, y: item.y };
    const startLabel = { x: item.label_x, y: item.label_y };
    const applyLabel = () => {
      if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
          && startLabel.x != null && startLabel.y != null) {
        item.label_x = startLabel.x + (item.x - start.x);
        item.label_y = startLabel.y + (item.y - start.y);
      }
    };
    let lastValid = { x: item.x, y: item.y };
    let magnetOff = false;  // Shift beim letzten Move gedrückt (auch fürs Tür-Docking)
    startDrag(event, (pos, evt) => {
      magnetOff = Boolean(evt?.shiftKey);
      const candidate = { ...item };
      candidate.x = snap(start.x + pos.x - origin.x);
      candidate.y = snap(start.y + pos.y - origin.y);
      // Wände rasten bündig an anderen Wänden/Zimmerwänden ein (Endpunkt-Magnet)
      // – mit gedrückter Shift-Taste ist der Magnet aus
      if (item.type === "wall" && !magnetOff) {
        const flush = wallSnapDelta(item, candidate.x, candidate.y);
        if (flush) {
          candidate.x = Math.round(candidate.x + flush.dx);
          candidate.y = Math.round(candidate.y + flush.dy);
        }
      }
      // Zimmer: an andere Zimmer (Wände überlagern sich), Wände und Gangkanten
      if (item.type === "room" && !magnetOff) {
        const shifted = roomCorners(item).map((p) => ({
          x: p.x + candidate.x - item.x,
          y: p.y + candidate.y - item.y,
        }));
        const flush = roomSnapDelta(item, shifted);
        if (flush) {
          candidate.x = Math.round(candidate.x + flush.dx);
          candidate.y = Math.round(candidate.y + flush.dy);
        }
      }
      if (candidate.x !== start.x || candidate.y !== start.y) shiftMoved = true;
      const valid = placementValid(candidate, kind, item);
      if (valid) lastValid = { x: candidate.x, y: candidate.y };
      // Auch ungültige Positionen anzeigen (rot markiert), beim Loslassen zurücksetzen
      item.x = candidate.x;
      item.y = candidate.y;
      applyLabel();
      item._invalid = !valid;
      markDirty(); render(); renderProps(false);
    }, () => {
      if (shiftClick && !shiftMoved) {
        delete item._invalid;
        shiftClickEnd();
        return;
      }
      if (item._invalid) {
        item.x = lastValid.x;
        item.y = lastValid.y;
        applyLabel();
      }
      delete item._invalid;
      // Türen und Fenster docken an der nächstgelegenen Wand an
      // (Dicke, Ausrichtung, deckend) – nicht bei gedrückter Shift-Taste
      if (!magnetOff && (item.type === "door" || item.type === "window")
          && snapOpeningToWall(item)) {
        markDirty();
      }
      render(); renderProps(false);
    });
  });
}

/* ---------- Inline-Längenfeld für angeklickte Zimmerwände ---------- */

let wallEditorEl = null;

function hideWallEditor() {
  if (wallEditorEl) wallEditorEl.hidden = true;
  hideCornerEditor();
}

/** Weltpunkt → Bildschirmkoordinaten (inkl. Ansicht-Drehung und Zoom). */
function worldToScreen(point) {
  const svg = el("editor-svg");
  const rotated = worldTransform.transformPoint(new DOMPoint(point.x, point.y));
  const screen = new DOMPoint(rotated.x, rotated.y).matrixTransform(svg.getScreenCTM());
  return { x: screen.x, y: screen.y };
}

/* ---------- Live-Grad-Anzeige beim Drehen ---------- */

let rotateIndicatorEl = null;

/** Kleine Grad-Anzeige neben dem Mauszeiger, solange gedreht wird. */
function showRotateIndicator(worldPoint, degrees) {
  if (!rotateIndicatorEl) {
    rotateIndicatorEl = document.createElement("div");
    rotateIndicatorEl.id = "rotate-indicator";
    document.body.appendChild(rotateIndicatorEl);
  }
  const screen = worldToScreen(worldPoint);
  rotateIndicatorEl.style.left = `${Math.round(screen.x + 16)}px`;
  rotateIndicatorEl.style.top = `${Math.round(screen.y - 30)}px`;
  rotateIndicatorEl.textContent = `${Math.round(degrees)}°`;
  rotateIndicatorEl.hidden = false;
}

function hideRotateIndicator() {
  if (rotateIndicatorEl) rotateIndicatorEl.hidden = true;
}

/** Wandlänge anwenden: verschiebt die Folge-Ecken; die schließende Wand gleicht aus. */
function applyWallLength(item, index, meters) {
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

/** Kleines schwebendes Feld an der angeklickten Wand: Länge in Metern eingeben.
 *  Verschwindet, sobald die Wand abgewählt wird. */
function showWallEditor(item, index) {
  if (!wallEditorEl) {
    wallEditorEl = document.createElement("div");
    wallEditorEl.id = "wall-editor";
    wallEditorEl.innerHTML = `
      <label for="wall-editor-input">Wand <span id="wall-editor-nr"></span> (m)</label>
      <input type="number" id="wall-editor-input" step="0.1" min="0.2">`;
    document.body.appendChild(wallEditorEl);
    wallEditorEl.addEventListener("pointerdown", (event) => event.stopPropagation());
  }
  const corners = roomCorners(item);
  const a = corners[index];
  const b = corners[(index + 1) % corners.length];
  const isClosing = index === corners.length - 1;
  const input = wallEditorEl.querySelector("#wall-editor-input");
  wallEditorEl.querySelector("#wall-editor-nr").textContent = String(index + 1)
    + (isClosing ? " – schließend, ergibt sich" : "");
  input.value = toM(Math.hypot(b.x - a.x, b.y - a.y));
  input.disabled = isClosing;
  input.onchange = () => {
    applyWallLength(item, index, Number(input.value));
    if (!wallEditorEl.hidden) showWallEditor(item, index);  // neu positionieren
  };
  input.onkeydown = (event) => {
    if (event.key === "Escape") { selectedWallIndex = null; hideWallEditor(); render(); }
  };
  const mid = worldToScreen(midPt(a, b));
  wallEditorEl.style.left = `${Math.max(4, Math.min(mid.x + 12, window.innerWidth - 180))}px`;
  wallEditorEl.style.top = `${Math.max(4, mid.y + 12)}px`;
  wallEditorEl.hidden = false;
  input.focus();
  input.select();
}

/* ---------- Eckwinkel-Popup für Zimmerecken ---------- */

let cornerEditorEl = null;
let cornerEditorHideTimer = null;

function hideCornerEditor() {
  if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
  if (cornerEditorEl) cornerEditorEl.hidden = true;
}

/** Verzögertes Ausblenden: lässt dem Mauszeiger Zeit, vom Eckgriff in das
 *  Fensterchen zu wechseln (dort wird der Timer wieder abgebrochen). */
function scheduleCornerEditorHide() {
  if (cornerEditorHideTimer) clearTimeout(cornerEditorHideTimer);
  cornerEditorHideTimer = setTimeout(() => {
    cornerEditorHideTimer = null;
    if (cornerEditorEl) cornerEditorEl.hidden = true;
  }, 350);
}

/** Umlaufrichtung des Polygons (Vorzeichen der Schuhbandformel). */
function polygonWinding(points) {
  let sum = 0;
  for (let i = 0; i < points.length; i += 1) {
    const a = points[i];
    const b = points[(i + 1) % points.length];
    sum += a.x * b.y - b.x * a.y;
  }
  return sum >= 0 ? 1 : -1;
}

/** Vorzeichenbehafteter Winkel (Grad, (-180, 180]) zwischen den Kanten
 *  Ecke→Vorgänger und Ecke→Nachfolger. */
function signedCornerAngle(points, index) {
  const n = points.length;
  const p = points[index];
  const prev = points[(index + n - 1) % n];
  const next = points[(index + 1) % n];
  const u = { x: prev.x - p.x, y: prev.y - p.y };
  const v = { x: next.x - p.x, y: next.y - p.y };
  return (Math.atan2(u.x * v.y - u.y * v.x, u.x * v.x + u.y * v.y) * 180) / Math.PI;
}

/** Innenwinkel (0–360°) an einer Zimmerecke, unabhängig von der Umlaufrichtung. */
function cornerInteriorAngle(points, index) {
  const w = polygonWinding(points);
  return (((360 - w * signedCornerAngle(points, index)) % 360) + 360) % 360;
}

/** Setzt den Innenwinkel an einer Ecke: dreht die auslaufende Wand samt aller
 *  Folge-Ecken starr um die Ecke (Wandlängen bleiben erhalten); die schließende
 *  Wand zum Vorgänger gleicht aus – wie bei der Längeneingabe. */
function applyCornerAngle(item, index, targetDeg) {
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
function applyFixedCornerAngles(item) {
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
function shiftCornerAngles(item, { removed = null, inserted = null }) {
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

/** Kleines schwebendes Feld nahe einer Zimmerecke: Innenwinkel anzeigen und
 *  fest vorgeben oder wieder auf Automatisch stellen. Öffnet sich, sobald der
 *  Mauszeiger in die Nähe des Eckgriffs kommt. */
function showCornerEditor(item, index) {
  if (!cornerEditorEl) {
    cornerEditorEl = document.createElement("div");
    cornerEditorEl.id = "corner-editor";
    cornerEditorEl.innerHTML = `
      <label for="corner-editor-input">Ecke <span id="corner-editor-nr"></span> – Winkel (°)</label>
      <input type="number" id="corner-editor-input" step="0.1" min="1" max="359">
      <button type="button" id="corner-editor-auto" class="secondary">Automatisch</button>
      <span id="corner-editor-state"></span>`;
    document.body.appendChild(cornerEditorEl);
    cornerEditorEl.addEventListener("pointerdown", (event) => event.stopPropagation());
    cornerEditorEl.addEventListener("pointerenter", () => {
      if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
    });
    cornerEditorEl.addEventListener("pointerleave", scheduleCornerEditorHide);
  }
  if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
  const points = roomPolygon(item) ? item.points : roomCorners(item);
  if (index >= points.length) return;
  const input = cornerEditorEl.querySelector("#corner-editor-input");
  const state = cornerEditorEl.querySelector("#corner-editor-state");
  const fixedValue = item.corner_angles ? item.corner_angles[index] : undefined;
  cornerEditorEl.querySelector("#corner-editor-nr").textContent = String(index + 1);
  input.value = fixedValue != null
    ? Number(fixedValue)
    : Math.round(cornerInteriorAngle(points, index) * 10) / 10;
  state.textContent = fixedValue != null ? "fest" : "automatisch";
  input.onchange = () => {
    const value = Number(input.value);
    if (!Number.isFinite(value) || value < 1 || value > 359) return;
    pushUndo();
    if (!item.corner_angles) item.corner_angles = {};
    item.corner_angles[index] = value;
    applyCornerAngle(item, index, value);
    markDirty(); render(); renderProps(false);
    showCornerEditor(item, index);  // Zustand und Position aktualisieren
  };
  input.onkeydown = (event) => {
    if (event.key === "Escape") hideCornerEditor();
  };
  cornerEditorEl.querySelector("#corner-editor-auto").onclick = () => {
    pushUndo();
    if (item.corner_angles) delete item.corner_angles[index];
    markDirty(); render(); renderProps(false);
    showCornerEditor(item, index);
  };
  const screen = worldToScreen(points[index]);
  cornerEditorEl.style.left = `${Math.max(4, Math.min(screen.x + 14, window.innerWidth - 300))}px`;
  cornerEditorEl.style.top = `${Math.max(4, screen.y + 14)}px`;
  cornerEditorEl.hidden = false;
}

/* ---------- Auswahl-Griffe (Rotation, Größe, Wände, Flur-Eckpunkte) ---------- */

function handleCircle(svg, x, y, title, className = "handle") {
  const circle = document.createElementNS(SVG_NS, "circle");
  circle.setAttribute("cx", x);
  circle.setAttribute("cy", y);
  circle.setAttribute("r", "9");
  circle.setAttribute("class", className);
  const t = document.createElementNS(SVG_NS, "title");
  t.textContent = title;
  circle.appendChild(t);
  svg.appendChild(circle);
  return circle;
}

/** Auswahl-Rahmen eines Objekts als SVG in der Weltgruppe zeichnen. */
function drawSelOutline(svg, item, invalid = false) {
  let outline;
  if (item.type === "room") {
    outline = document.createElementNS(SVG_NS, "polygon");
    outline.setAttribute("points", roomCorners(item).map((p) => `${p.x},${p.y}`).join(" "));
  } else if (item.type === "corridor" && item.corners?.length) {
    outline = document.createElementNS(SVG_NS, "polygon");
    outline.setAttribute("points", item.corners.map((p) => `${p.x},${p.y}`).join(" "));
  } else {
    // Rechteck des Objekts, um seinen Mittelpunkt gedreht (hugt das Objekt)
    outline = document.createElementNS(SVG_NS, "rect");
    outline.setAttribute("x", item.x);
    outline.setAttribute("y", item.y);
    outline.setAttribute("width", item.w);
    outline.setAttribute("height", item.h);
    if (item.rotation) {
      const rcx = item.x + item.w / 2;
      const rcy = item.y + item.h / 2;
      outline.setAttribute("transform", `rotate(${item.rotation} ${rcx} ${rcy})`);
    }
  }
  outline.setAttribute("class", "sel-outline");
  svg.appendChild(outline);
  if (invalid) {
    const warn = document.createElementNS(SVG_NS, "polygon");
    warn.setAttribute("points",
      (item.type === "room" ? roomCorners(item)
        : item.corners?.length ? item.corners
        : rotatedCorners(item)).map((p) => `${p.x},${p.y}`).join(" "));
    warn.setAttribute("class", "invalid-marker");
    svg.appendChild(warn);
  }
}

function renderHandles(svg) {
  // Mehrfachauswahl: nur die Umrisse aller gewählten Objekte, keine Griffe
  // (Eigenschaften sind ausgegraut – nur gemeinsames Verschieben ist möglich)
  if (multiSelection.length > 1) {
    for (const entry of multiSelection) drawSelOutline(svg, entry.ref, entry.ref._invalid);
    return;
  }
  if (!selected) return;
  const item = selected.ref;
  const kind = selected.kind;
  const invalid = item._invalid;

  // Auswahl-Rahmen als SVG in der Weltgruppe (dreht mit der Ansicht mit –
  // eine CSS-outline wäre bildschirm-achsenparallel und bei Drehung falsch)
  if (kind === "desk" || kind === "element") {
    drawSelOutline(svg, item);
  }

  if (item.type === "corridor" && kind === "element") {
    const quad = corridorQuad(item);
    if (!quad) return;  // Altformat wird beim Laden konvertiert
    // Eck-Griffe: frei ziehbar (auch trapezförmig); rasten magnetisch exakt auf
    // Ecken anderer Gangabschnitte (nahtloses Ankoppeln) sowie an Wänden ein
    quad.forEach((corner, index) => {
      const cls = index === selectedCorridorVertex ? "handle vertex selected" : "handle vertex";
      const handle = handleCircle(svg, corner.x, corner.y,
        `Ecke ${index + 1} ziehen (rastet an anderen Gangabschnitten ein) / als Abzweig-Ecke wählen`, cls);
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        selectedCorridorVertex = index;  // Ecke merken (für Abzweig)
        startDrag(event, (pos, evt) => {
          dragCorridorCorner(item, index, pos, Boolean(evt?.shiftKey));
          markDirty(); render(); renderProps(false);
        }, () => { render(); renderProps(); });
      });
    });
    // Rotationsgriff ZUERST zeichnen (liegt unter den Kanten-/Eckgriffen):
    // bei schmalen Abschnitten überlappen die Griffe auf dem Bildschirm –
    // die zuletzt gezeichneten Kantengriffe bleiben so greifbar
    // Rotationsgriff: dreht den ganzen Abschnitt um seinen Mittelpunkt (15°-Raster).
    // Bewusst nah am Zentrum platziert (fester Abstand), damit der Griff bei
    // langen Abschnitten nicht weit wegwandert.
    {
      const centroid = quadCentroid(quad);
      // Abstand so begrenzen, dass der Griff bei schmalen Abschnitten nicht
      // auf dem Kantengriff der Oberkante liegt (und ihn verdeckt)
      const spanToTop = Math.hypot(
        midPt(quad[1], quad[2]).x - midPt(quad[3], quad[0]).x,
        midPt(quad[1], quad[2]).y - midPt(quad[3], quad[0]).y) / 2;
      const radius = Math.max(16, Math.min(45, spanToTop - 14));
      const hx = centroid.x;
      const hy = centroid.y - radius;
      const line = document.createElementNS(SVG_NS, "line");
      line.setAttribute("x1", centroid.x); line.setAttribute("y1", centroid.y);
      line.setAttribute("x2", hx); line.setAttribute("y2", hy);
      line.setAttribute("class", "handle-line");
      svg.appendChild(line);
      const rotateHandle = handleCircle(svg, hx, hy, "Drehen (15°-Schritte; mit Shift/Strg gradgenau)", "handle rotate");
      rotateHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const startCorners = quad.map((p) => ({ ...p }));
        const startPos = svgPoint(event);
        const startAngle = Math.atan2(startPos.y - centroid.y, startPos.x - centroid.x);
        startDrag(event, (pos, evt) => {
          const degrees = (Math.atan2(pos.y - centroid.y, pos.x - centroid.x) - startAngle) * 180 / Math.PI;
          // Standard: 15°-Schritte; Shift/Strg = gradgenau
          const fine = evt?.shiftKey || evt?.ctrlKey;
          const snappedDeg = fine ? Math.round(degrees) : Math.round(degrees / 15) * 15;
          const snapped = (snappedDeg * Math.PI) / 180;
          const cos = Math.cos(snapped);
          const sin = Math.sin(snapped);
          item.corners = startCorners.map((p) => ({
            x: Math.round(centroid.x + (p.x - centroid.x) * cos - (p.y - centroid.y) * sin),
            y: Math.round(centroid.y + (p.x - centroid.x) * sin + (p.y - centroid.y) * cos),
          }));
          syncCorridorBBox(item);
          showRotateIndicator(pos, snappedDeg);
          markDirty(); render(); renderProps(false);
        }, () => { hideRotateIndicator(); renderProps(); });
      });
    }

    // Kanten-Griffe: jede Seite einzeln senkrecht verschieben (wie Zimmerwände);
    // damit ist die Breite je Abschnitt individuell und einseitig änderbar
    for (let i = 0; i < 4; i += 1) {
      const a = quad[i];
      const b = quad[(i + 1) % 4];
      const mid = midPt(a, b);
      const along = unitVec(b.x - a.x, b.y - a.y);
      let n = { x: -along.y, y: along.x };
      const centroid = quadCentroid(quad);
      if ((mid.x - centroid.x) * n.x + (mid.y - centroid.y) * n.y < 0) n = { x: -n.x, y: -n.y };
      const edgeHandle = handleCircle(svg, mid.x, mid.y,
        "Diese Seite verschieben (nur diese Kante)", "handle edge");
      edgeHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const startA = { ...a };
        const startB = { ...b };
        const startMid = { ...mid };
        // Ziele und Fangradius einmal je Drag ermitteln (kein Reflow pro Move)
        const dragTargets = flushSnapTargets(item, "outline");
        const dragTol = snapToleranceWorld(8);
        startDrag(event, (pos, evt) => {
          let dist = snap((pos.x - startMid.x) * n.x + (pos.y - startMid.y) * n.y);
          if (evt?.shiftKey) {
            // Shift gedrückt: Magnet aus, Kante folgt exakt der Maus
            item.corners[i] = movePt(startA, n, dist);
            item.corners[(i + 1) % 4] = movePt(startB, n, dist);
            syncCorridorBBox(item);
            markDirty(); render(); renderProps(false);
            return;
          }
          // Bündig-Magnet: liegt eine Ecke von Zimmern, Wänden (Außenkante) oder
          // anderen Gangabschnitten nahe der verschobenen Kante, wird die Kante
          // exakt durch diese Ecke gelegt (Ganglänge schließt bündig ab)
          const movedCorners = [movePt(startA, n, dist), movePt(startB, n, dist)];
          let best = null;
          // Versatz entlang der Normalen, der den Zielpunkt auf die Kante legt;
          // (startB-startA) steht senkrecht auf n, daher genügt startA als Basis
          const consider = (score, target) => {
            const t = (target.x - startA.x) * n.x + (target.y - startA.y) * n.y;
            if (!best || score < best.score) best = { score, t };
          };
          for (const [ta, tb] of dragTargets) {
            // 1. Ecken (bevorzugt): Kante exakt durch die Ziel-Ecke legen
            for (const tp of [ta, tb]) {
              for (const mp of movedCorners) {
                const d = Math.hypot(tp.x - mp.x, tp.y - mp.y);
                if (d <= dragTol) consider(d, tp);
              }
            }
            // 2. Linien: Kante bündig an eine Ziel-Kante anlegen
            //    (z. B. Gang-Oberkante an die Außenkante einer Wand).
            //    Ziellinien (nahezu) parallel zur Bewegungsrichtung liefern
            //    keine Ausrichtung (die Ecke gleitet nur an ihnen entlang)
            //    und wuerden echte Ziele dauerhaft verdraengen
            const segDir = unitVec(tb.x - ta.x, tb.y - ta.y);
            if (Math.abs(segDir.x * n.x + segDir.y * n.y) < 0.5) {
              for (const mp of movedCorners) {
                const cp = closestPointOnSegment(ta, tb, mp);
                const d = Math.hypot(cp.x - mp.x, cp.y - mp.y);
                if (d <= dragTol) consider(d + 2, cp);
              }
              // Umkehr-Regel: Ziel-Ecke liegt mitten vor der bewegten Kante
              // (z. B. kurze Wand mitten am Gangende)
              for (const tp of [ta, tb]) {
                const cp = closestPointOnSegment(movedCorners[0], movedCorners[1], tp);
                const d = Math.hypot(cp.x - tp.x, cp.y - tp.y);
                if (d <= dragTol) consider(d + 2, tp);
              }
            }
          }
          if (best) dist = Math.round(best.t);
          item.corners[i] = movePt(startA, n, dist);
          item.corners[(i + 1) % 4] = movePt(startB, n, dist);
          syncCorridorBBox(item);
          markDirty(); render(); renderProps(false);
        }, () => renderProps());
      });
    }
    return;
  }

  if (item.type === "room" && kind === "element") {
    // Wand-Griffe für ALLE Zimmerformen: Ziehen verschiebt die ganze Wand
    // senkrecht (Größe ändern an der Kante); ein Klick ohne Ziehen wählt die
    // Wand aus und öffnet das Inline-Längenfeld
    const wallCorners = roomCorners(item);
    const centroid = quadCentroid(wallCorners);
    wallCorners.forEach((a, i) => {
      const b = wallCorners[(i + 1) % wallCorners.length];
      const mid = midPt(a, b);
      const along = unitVec(b.x - a.x, b.y - a.y);
      let n = { x: -along.y, y: along.x };
      if ((mid.x - centroid.x) * n.x + (mid.y - centroid.y) * n.y < 0) n = { x: -n.x, y: -n.y };
      // Gewählte Wand hervorheben
      if (i === selectedWallIndex) {
        const mark = document.createElementNS(SVG_NS, "line");
        mark.setAttribute("x1", a.x); mark.setAttribute("y1", a.y);
        mark.setAttribute("x2", b.x); mark.setAttribute("y2", b.y);
        mark.setAttribute("class", "wall-selected");
        svg.appendChild(mark);
      }
      const handle = handleCircle(svg, mid.x, mid.y,
        "Wand senkrecht verschieben / anklicken für Längeneingabe", "handle edge");
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        if (!roomPolygon(item)) item.points = roomCorners(item);
        const startA = { ...item.points[i] };
        const startB = { ...item.points[(i + 1) % item.points.length] };
        const startMid = midPt(startA, startB);
        let moved = false;
        startDrag(event, (pos) => {
          const dist = snap((pos.x - startMid.x) * n.x + (pos.y - startMid.y) * n.y);
          if (dist !== 0) moved = true;
          item.points[i] = movePt(startA, n, dist);
          item.points[(i + 1) % item.points.length] = movePt(startB, n, dist);
          syncRoomBBox(item);
          markDirty(); render(); renderProps(false);
        }, () => {
          if (!moved) {
            // Klick: Wand auswählen und Längenfeld anzeigen
            selectedWallIndex = i;
            render();
            showWallEditor(item, i);
          } else {
            if (applyFixedCornerAngles(item)) { markDirty(); render(); }
            renderProps();
          }
        });
      });
    });

    // Beschriftungsblock (Name/Raumnummer/m²): frei verschiebbar
    const labelAnchor = roomLabelAnchor(item);
    const labelHandle = handleCircle(svg, labelAnchor.x, labelAnchor.y - 18,
      "Beschriftung verschieben", "handle label-handle");
    labelHandle.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      pushUndo();
      startDrag(event, (pos) => {
        item.label_x = snap(pos.x);
        item.label_y = snap(pos.y) + 18;
        markDirty(); render();
      }, () => renderProps(false));
    });

    // Eck-Griffe: Ecken ziehen formt das Zimmer (auch trapezförmig).
    // Snap: 90°-Winkel zu den Nachbarecken sowie Wände anderer Zimmer und Gänge.
    const corners = roomCorners(item);
    corners.forEach((corner, index) => {
      const fixedAngle = item.corner_angles ? item.corner_angles[index] : undefined;
      const handle = handleCircle(
        svg, corner.x, corner.y,
        fixedAngle != null
          ? `Ecke mit festem Winkel ${fixedAngle}° – Mauszeiger hierher für die Winkel-Eingabe`
          : "Ecke ziehen (rastet auf 90° sowie an Wänden und Gängen ein) – Mauszeiger hierher für die Winkel-Eingabe",
        fixedAngle != null ? "handle corner fixed-angle" : "handle corner",
      );
      // In der Nähe der Ecke öffnet sich das Winkel-Fensterchen
      handle.addEventListener("pointerenter", () => showCornerEditor(item, index));
      handle.addEventListener("pointerleave", scheduleCornerEditorHide);
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        hideCornerEditor();
        pushUndo();
        // Rechteck beim ersten Eckzug in ein Polygon umwandeln
        if (!roomPolygon(item)) item.points = roomCorners(item);
        startDrag(event, (pos, evt) => {
          dragRoomCorner(item, index, pos, Boolean(evt?.shiftKey));
          markDirty(); render(); renderProps(false);
        }, () => {
          // Fest vorgegebene Eckwinkel bleiben auch nach dem Ziehen erhalten
          if (applyFixedCornerAngles(item)) { markDirty(); render(); renderProps(false); }
        });
      });
      // Rechtsklick auf den Eckgriff: Ecke entfernen (Zimmer bleibt geschlossen)
      handle.addEventListener("contextmenu", (event) => {
        event.preventDefault();
        event.stopPropagation();
        if (!roomPolygon(item) || item.points.length <= 3) {
          showStatus(status(), "Ein Zimmer braucht mindestens drei Ecken – es bleibt immer geschlossen.", "error");
          return;
        }
        pushUndo();
        item.points.splice(index, 1);
        shiftCornerAngles(item, { removed: index });
        syncRoomBBox(item);
        markDirty(); render(); renderProps();
      });
    });
  }

  const rotatable = kind === "desk" || ROTATABLE_TYPES.has(item.type);
  const box = rotatedAabb(item);

  if (rotatable) {
    // Rotationsgriff oberhalb des Objekts
    const cx = item.x + item.w / 2;
    const cy = item.y + item.h / 2;
    const distance = Math.max(item.w, item.h) / 2 + 28;
    const rad = (((item.rotation || 0) - 90) * Math.PI) / 180;
    const hx = cx + distance * Math.cos(rad);
    const hy = cy + distance * Math.sin(rad);
    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("x1", cx); line.setAttribute("y1", cy);
    line.setAttribute("x2", hx); line.setAttribute("y2", hy);
    line.setAttribute("class", "handle-line");
    svg.appendChild(line);
    const handle = handleCircle(svg, hx, hy, "Drehen (15°-Schritte; mit Shift/Strg gradgenau)", "handle rotate");
    handle.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      pushUndo();
      startDrag(event, (pos, evt) => {
        const angle = (Math.atan2(pos.y - cy, pos.x - cx) * 180) / Math.PI + 90;
        // Standard: 15°-Schritte; Shift/Strg = gradgenau
        const fine = evt?.shiftKey || evt?.ctrlKey;
        const snapped = fine ? Math.round(angle) : Math.round(angle / 15) * 15;
        const candidate = { ...item, rotation: ((snapped % 360) + 360) % 360 };
        if (!placementValid(candidate, kind, item)) return;
        item.rotation = candidate.rotation;
        showRotateIndicator(pos, item.rotation);
        markDirty(); render(); renderProps(false);
      }, () => { hideRotateIndicator(); renderProps(false); });
    });

    if (item.type === "wall") {
      // Wände: getrennte Griffe für LÄNGE (am Wandende, zieht entlang der
      // Wand) und BREITE/Dicke (an der Langseite, zieht senkrecht dazu) –
      // der kombinierte Eck-Griff verstellte immer beides gleichzeitig
      const wallSizeHandle = (localPoint, title, applySize) => {
        const pos = rotatePointAround(localPoint, { x: cx, y: cy }, item.rotation || 0);
        const handle = handleCircle(svg, pos.x, pos.y, title, "handle resize");
        handle.addEventListener("pointerdown", (event) => {
          if (event.button !== 0) return;
          pushUndo();
          const start = svgPoint(event);
          const startW = item.w;
          const startH = item.h;
          const rot = ((item.rotation || 0) * Math.PI) / 180;
          startDrag(event, (pos2) => {
            const dx = pos2.x - start.x;
            const dy = pos2.y - start.y;
            const localDx = dx * Math.cos(rot) + dy * Math.sin(rot);
            const localDy = -dx * Math.sin(rot) + dy * Math.cos(rot);
            const candidate = { ...item };
            applySize(candidate, startW, startH, localDx, localDy);
            if (!placementValid(candidate, kind, item)) return;
            item.w = candidate.w;
            item.h = candidate.h;
            item.x = candidate.x;
            item.y = candidate.y;
            markDirty(); render(); renderProps(true);
          });
        });
      };
      wallSizeHandle({ x: item.x + item.w, y: item.y + item.h / 2 }, "Länge ändern",
        (candidate, startW, startH, localDx) => {
          resizeKeepingAnchor(candidate, Math.max(GRID, snap(startW + localDx)), startH);
        });
      wallSizeHandle({ x: item.x + item.w / 2, y: item.y + item.h }, "Breite (Dicke) ändern",
        (candidate, startW, startH, localDx, localDy) => {
          // Wände dürfen dünner als das Tastatur-Raster sein (Standard 8 cm)
          resizeKeepingAnchor(candidate, startW, Math.max(2, snap(startH + localDy)));
        });
    } else {
      // Größen-Ziehgriff an der ECHTEN Objektecke (unten rechts, um die
      // Objekt-Rotation gedreht) – nicht am Welt-Hüllrechteck, das bei
      // gedrehten Objekten/Ansichten daneben läge
      const resizeCorner = rotatePointAround(
        { x: item.x + item.w, y: item.y + item.h },
        { x: cx, y: cy }, item.rotation || 0);
      const resize = handleCircle(svg, resizeCorner.x, resizeCorner.y, "Größe ändern (mit Shift: Seitenverhältnis beibehalten)", "handle resize");
      resize.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const start = svgPoint(event);
        const startW = item.w;
        const startH = item.h;
        const rot = ((item.rotation || 0) * Math.PI) / 180;
        startDrag(event, (pos, evt) => {
          const dx = pos.x - start.x;
          const dy = pos.y - start.y;
          const localDx = dx * Math.cos(rot) + dy * Math.sin(rot);
          const localDy = -dx * Math.sin(rot) + dy * Math.cos(rot);
          let newW = Math.max(GRID * 2, snap(startW + localDx));
          let newH = Math.max(GRID, snap(startH + localDy));
          if (evt?.shiftKey && startW > 0 && startH > 0) {
            // Shift: Seitenverhältnis beibehalten – die stärker gezogene
            // Achse führt, die andere folgt im Ausgangsverhältnis
            if (Math.abs(newW / startW - 1) >= Math.abs(newH / startH - 1)) {
              newH = Math.max(GRID, Math.round(newW * (startH / startW)));
            } else {
              newW = Math.max(GRID * 2, Math.round(newH * (startW / startH)));
            }
          }
          const candidate = { ...item };
          // Anker (obere linke Ecke) festhalten, damit rotierte Objekte
          // beim Größenändern nicht wandern
          resizeKeepingAnchor(candidate, newW, newH);
          if (!placementValid(candidate, kind, item)) return;
          item.w = candidate.w;
          item.h = candidate.h;
          item.x = candidate.x;
          item.y = candidate.y;
          markDirty(); render(); renderProps(true);
        });
      });
    }

    // Frei verschieb- und drehbare Beschriftung (Büromittelschrank, Spind):
    // gelber Griff verschiebt den Anker, kleiner Drehgriff rotiert um ihn
    if (FREE_LABEL_TYPES.has(item.type) && item.text) {
      const anchor = elementLabelAnchor(item);
      const labelHandle = handleCircle(svg, anchor.x, anchor.y - 14,
        "Beschriftung verschieben", "handle label-handle");
      labelHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        startDrag(event, (pos) => {
          item.label_x = snap(pos.x);
          item.label_y = snap(pos.y) + 14;
          markDirty(); render();
        }, () => renderProps(false));
      });
      const rotPos = rotatePointAround(
        { x: anchor.x + 28, y: anchor.y }, anchor, item.label_rotation || 0);
      const labelRotate = handleCircle(svg, rotPos.x, rotPos.y,
        "Beschriftung drehen (15°-Schritte; mit Shift/Strg gradgenau)", "handle rotate");
      labelRotate.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        startDrag(event, (pos, evt) => {
          const angle = (Math.atan2(pos.y - anchor.y, pos.x - anchor.x) * 180) / Math.PI;
          // Standard: 15°-Schritte; Shift/Strg = gradgenau
          const fine = evt?.shiftKey || evt?.ctrlKey;
          const snapped = fine ? Math.round(angle) : Math.round(angle / 15) * 15;
          item.label_rotation = ((snapped % 360) + 360) % 360;
          showRotateIndicator(pos, item.label_rotation);
          markDirty(); render();
        }, () => { hideRotateIndicator(); renderProps(false); });
      });
    }
  }

  if (invalid) {
    // Roter Rahmen folgt der ECHTEN (gedrehten) Objektform, nicht dem
    // achsenparallelen Hüllrechteck
    const warn = document.createElementNS(SVG_NS, "polygon");
    warn.setAttribute("points",
      rotatedCorners(item).map((p) => `${p.x},${p.y}`).join(" "));
    warn.setAttribute("class", "invalid-marker");
    svg.appendChild(warn);
  }
}

/** Snap-Kandidaten: Wandkoordinaten anderer Zimmer und Gangkanten. */
function wallSnapCandidates(excludeRoom) {
  const xs = [];
  const ys = [];
  for (const room of roomsOf()) {
    if (room === excludeRoom) continue;
    const polygon = roomPolygon(room);
    if (polygon) {
      for (const p of polygon) { xs.push(p.x); ys.push(p.y); }
    } else {
      xs.push(room.x, room.x + room.w);
      ys.push(room.y, room.y + room.h);
    }
  }
  // Gangkanten als Snap-Ziele
  for (const corridor of layout.elements.filter((e) => e.type === "corridor")) {
    if (corridor.corners?.length) {
      for (const p of corridor.corners) { xs.push(p.x); ys.push(p.y); }
      continue;
    }
    // Altformat: je Segment die beiden Außenkanten (Mittellinie ± halbe Breite)
    const half = (corridor.h || 100) / 2;
    const pts = corridorPoints(corridor);
    for (let i = 0; i < pts.length - 1; i += 1) {
      const a = pts[i];
      const b = pts[i + 1];
      if (a.y === b.y) ys.push(a.y - half, a.y + half);   // horizontales Segment
      if (a.x === b.x) xs.push(a.x - half, a.x + half);   // vertikales Segment
    }
  }
  return { xs, ys };
}

function snapToCandidates(value, candidates) {
  let best = snap(value);
  let bestDist = EDGE_SNAP + 1;
  for (const candidate of candidates) {
    const dist = Math.abs(value - candidate);
    if (dist <= EDGE_SNAP && dist < bestDist) {
      best = candidate;
      bestDist = dist;
    }
  }
  return best;
}

function roomCorners(item) {
  const polygon = roomPolygon(item);
  if (polygon) return polygon.map((p) => ({ ...p }));
  return [
    { x: item.x, y: item.y },
    { x: item.x + item.w, y: item.y },
    { x: item.x + item.w, y: item.y + item.h },
    { x: item.x, y: item.y + item.h },
  ];
}

/** Ecke eines (Polygon-)Zimmers ziehen: rastet auf 90°-Winkel zu den Nachbarecken
 *  sowie an Wänden anderer Zimmer und an Gangkanten ein. */
function dragRoomCorner(item, index, pos, magnetOff = false) {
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

function dragRoomEdge(item, edgeKey, pos) {
  const walls = wallSnapCandidates(item);
  const snapValue = (value, axis) =>
    snapToCandidates(value, axis === "x" ? walls.xs : walls.ys);
  const MIN = SCALE; // Mindestmaß 1 m
  if (edgeKey === "e") {
    item.w = Math.max(MIN, snapValue(pos.x, "x") - item.x);
  } else if (edgeKey === "s") {
    item.h = Math.max(MIN, snapValue(pos.y, "y") - item.y);
  } else if (edgeKey === "w") {
    const newX = Math.min(snapValue(pos.x, "x"), item.x + item.w - MIN);
    item.w = item.x + item.w - newX;
    item.x = newX;
  } else if (edgeKey === "n") {
    const newY = Math.min(snapValue(pos.y, "y"), item.y + item.h - MIN);
    item.h = item.y + item.h - newY;
    item.y = newY;
  }
}

/* ---------- Auswahl & Eigenschaften-Panel ---------- */

/** Noch nicht übernommene Eingabe im Eigenschaften-Panel anwenden, bevor das
 *  Panel neu aufgebaut wird: Beim Klick auf ein anderes Objekt feuert dessen
 *  pointerdown VOR dem blur/change des Eingabefelds – ohne diesen Flush ginge
 *  der eingegebene Wert (z. B. ein Tischname) verloren. */
function flushPendingPropEdit() {
  const active = document.activeElement;
  if (active && (active.tagName === "INPUT" || active.tagName === "SELECT"
      || active.tagName === "TEXTAREA") && active.closest("#props-panel")) {
    active.dispatchEvent(new Event("change", { bubbles: false }));
  }
}

/** Mehrfachauswahl per Strg+Klick: Objekt hinzufügen bzw. wieder abwählen. */
function toggleMultiSelect(entry) {
  flushPendingPropEdit();
  const index = multiSelection.findIndex((s) => s.ref === entry.ref);
  if (index >= 0) {
    multiSelection.splice(index, 1);
  } else {
    if (!multiSelection.length && selected?.ref && selected.ref !== entry.ref) {
      multiSelection.push(selected);  // bisherige Einzelauswahl übernehmen
    }
    multiSelection.push(entry);
  }
  if (multiSelection.length <= 1) {
    const only = multiSelection[0] || entry;
    multiSelection = [];
    select(only);
    return;
  }
  selected = entry;
  selectedCorridorVertex = null;
  selectedWallIndex = null;
  hideWallEditor();
  render();
  renderProps();
}

/** Positions-Momentaufnahme eines Objekts (für gemeinsames Verschieben). */
function positionSnapshot(item) {
  // Wichtig: .length prüfen – geladene Layouts enthalten für JEDES Element
  // leere points-/corners-Listen (Schema-Default des Backends); ein leeres
  // Array ist truthy und führte sonst in den falschen Verschiebe-Zweig
  // (syncCorridorBBox über null Ecken ergab Infinity/NaN – Objekt verschwand)
  return {
    x: item.x, y: item.y,
    points: item.points?.length ? item.points.map((p) => ({ ...p })) : null,
    corners: item.corners?.length ? item.corners.map((p) => ({ ...p })) : null,
    label: { x: item.label_x, y: item.label_y },
  };
}

/** Verschiebt ein Objekt um (dx, dy) relativ zu seiner Momentaufnahme. */
function applySnapshotDelta(item, start, dx, dy) {
  if (start.corners?.length) {
    item.corners = start.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    syncCorridorBBox(item);
  } else if (start.points?.length) {
    item.points = start.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    if (item.type === "room") syncRoomBBox(item);
  } else {
    item.x = start.x + dx;
    item.y = start.y + dy;
  }
  if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
      && start.label.x != null && start.label.y != null) {
    item.label_x = start.label.x + dx;
    item.label_y = start.label.y + dy;
  }
}

/** Verschiebt die gesamte Mehrfachauswahl; ungültige Positionen (z. B. Tisch
 *  außerhalb eines Zimmers) werden rot markiert und nur als Ganzes übernommen. */
function applyMultiDelta(starts, dx, dy) {
  multiSelection.forEach((s, i) => applySnapshotDelta(s.ref, starts[i], dx, dy));
  let valid = true;
  for (const s of multiSelection) {
    const ok = placementValid(s.ref, s.kind, s.ref);
    s.ref._invalid = !ok;
    if (!ok) valid = false;
  }
  return valid;
}

function select(sel) {
  flushPendingPropEdit();
  multiSelection = [];
  // Eckpunkt-/Wand-Merker zurücksetzen, wenn ein anderes Element gewählt wird
  if (!sel || sel.ref !== selected?.ref) {
    selectedCorridorVertex = null;
    selectedWallIndex = null;
    hideWallEditor();
  }
  selected = sel;
  render();
  renderProps();
}

function numField(id, label, value, step = 0.1) {
  return `
    <div class="field">
      <label for="${id}">${label}</label>
      <input type="number" id="${id}" value="${value}" step="${step}">
    </div>`;
}

function renderProps(rebuild = true) {
  const form = el("props-form");
  el("props-empty").hidden = Boolean(selected);
  if (!selected) { form.innerHTML = ""; return; }
  const isMulti = multiSelection.length > 1;
  const item = selected.ref;
  const isDesk = selected.kind === "desk";
  const isCorridor = !isDesk && item.type === "corridor";
  const isRoom = !isDesk && item.type === "room";

  if (!rebuild) {
    const xInput = el("prop-x");
    const yInput = el("prop-y");
    if (xInput && item.x !== undefined) xInput.value = toM(item.x);
    if (yInput && item.y !== undefined) yInput.value = toM(item.y);
    const wInput = el("prop-w");
    const hInput = el("prop-h");
    if (wInput) wInput.value = toM(item.w);
    if (hInput) hInput.value = toM(item.type === "corridor" ? corridorWidth(item) : item.h);
    const rotInput = el("prop-rotation");
    if (rotInput) rotInput.value = item.rotation || 0;
    if (item.type === "room") {
      const corners = roomCorners(item);
      corners.forEach((a, i) => {
        const b = corners[(i + 1) % corners.length];
        const wallInput = el(`prop-wall-${i}`);
        if (wallInput) wallInput.value = toM(Math.hypot(b.x - a.x, b.y - a.y));
      });
    }
    return;
  }

  let html = `<p><strong>${isDesk ? (item.desk_type === "meeting" ? "Besprechungstisch" : "Schreibtisch") : escapeHtml(TYPE_LABELS[item.type] || item.type)}</strong></p>`;
  if (isDesk) {
    html += `<div class="field"><label for="prop-name">Name</label>
      <input type="text" id="prop-name" value="${escapeHtml(item.name)}" required></div>`;
  } else {
    if (isRoom) {
      // Wichtigstes Zimmer-Feld zuerst: die Raumnummer
      html += `<div class="field">
        <label for="prop-room-number">Raumnummer</label>
        <input type="text" id="prop-room-number" value="${escapeHtml(item.room_number || "")}"
               maxlength="64" placeholder="z. B. 1.014">
      </div>`;
    }
    html += `<div class="field"><label for="prop-text">Beschriftung</label>
      <input type="text" id="prop-text" value="${escapeHtml(item.text || "")}"></div>`;
  }

  const isPolygonRoom = isRoom && Boolean(roomPolygon(item));
  if (isCorridor) {
    html += numField("prop-h", "Gangbreite (m)", toM(corridorWidth(item)));
    html += `<p class="hint">Jeder Gangabschnitt ist ein <strong>eigenes Element</strong>:
        einzeln löschbar (Entf), an- und abkoppelbar, mit <strong>eigener Breite</strong>.
        <strong>Eckgriffe</strong> formen den Abschnitt frei (auch trapezförmig) und rasten
        magnetisch an den Ecken anderer Gangabschnitte ein; <strong>Kantengriffe</strong>
        verschieben jede Seite einzeln (wie bei Zimmern); der <strong>Rotationsgriff</strong>
        (Kreis oberhalb) dreht den Abschnitt in 15°-Schritten.</p>
      <button type="button" class="secondary small" id="prop-add-start">Gangabschnitt anfügen (Anfang)</button>
      <button type="button" class="secondary small" id="prop-add-end">Gangabschnitt anfügen (Ende)</button>
      <button type="button" class="secondary small" id="prop-branch">Abzweig ab gewählter Ecke</button>
      <button type="button" class="secondary small" id="prop-couple">Ankoppeln an nächsten Gangabschnitt</button>
      <button type="button" class="secondary small" id="prop-decouple">Abkoppeln (freistellen)</button>
      <p class="hint">Angefügte Abschnitte teilen sich die Kante mit dem bestehenden –
        die Verbindung ist nahtlos, bleibt aber trennbar (Abschnitt wählen und löschen
        oder abkoppeln).</p>`;
  } else if (isRoom) {
    html += numField("prop-x", "X-Position (m)", toM(item.x));
    html += numField("prop-y", "Y-Position (m)", toM(item.y));
    // Wandabschnitte einzeln konfigurieren (statt Länge/Breite); die letzte Wand
    // schließt das Zimmer und ergibt sich aus den übrigen (immer geschlossen)
    const wallCorners = roomCorners(item);
    html += `<p class="hint"><strong>Wandabschnitte:</strong> Länge je Wand in Metern.
        Eine Änderung verschiebt die folgenden Ecken mit; die letzte Wand schließt das
        Zimmer. Neue Ecke: <strong>Rechtsklick auf eine Wand</strong>; Ecke entfernen:
        <strong>Rechtsklick auf den Eckgriff</strong>. Eckgriffe rasten auf 90° sowie an
        Wänden und Gängen ein.</p>`;
    for (let i = 0; i < wallCorners.length; i += 1) {
      const a = wallCorners[i];
      const b = wallCorners[(i + 1) % wallCorners.length];
      const len = toM(Math.hypot(b.x - a.x, b.y - a.y));
      if (i === wallCorners.length - 1) {
        html += `<div class="field"><label for="prop-wall-${i}">Wand ${i + 1} (m, schließend)</label>
          <input type="number" id="prop-wall-${i}" value="${len}" disabled></div>`;
      } else {
        html += numField(`prop-wall-${i}`, `Wand ${i + 1} (m)`, len);
      }
    }
    if (isPolygonRoom) {
      html += `<button type="button" class="secondary small" id="prop-rectify">In Rechteckform umwandeln</button>`;
    }
  } else {
    html += numField("prop-x", "X-Position (m)", toM(item.x));
    html += numField("prop-y", "Y-Position (m)", toM(item.y));
    html += numField("prop-w", "Länge (m)", toM(item.w));
    html += numField("prop-h", "Tiefe (m)", toM(item.h));
    html += numField("prop-rotation", "Drehung (Grad)", item.rotation || 0, 1);
  }
  // Sicherheits-Icons (Feuerlöscher, Defi, Erste-Hilfe) haben eine feste,
  // genormte Symbolik – keine Farbwahl
  // Feste Schilderfarben: keine Farbwahl (inkl. Fluchtweg-Rettungszeichen)
  const SAFETY_TYPES = new Set(["fire_extinguisher", "defibrillator", "first_aid",
    "escape_route_left", "escape_route_right",
    "wc_women", "wc_men", "wc_accessible"]);
  if (isDesk || !SAFETY_TYPES.has(item.type)) {
    html += `<div class="field"><label for="prop-color">Farbe</label>
      <input type="color" id="prop-color" value="${item.color || "#e5e7eb"}"></div>`;
  }
  if (item.type === "label") {
    html += numField("prop-font-size", "Schriftgröße", item.font_size || 14, 1);
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-bold" ${item.bold ? "checked" : ""}>
        <label for="prop-bold">Fett</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-italic" ${item.italic ? "checked" : ""}>
        <label for="prop-italic">Kursiv</label>
      </div>`;
  }

  if (!isDesk) {
    // Mouseover im Buchungsplan: Standard laut Administration ("Objekte"),
    // je Objekt übersteuerbar
    html += `<div class="field">
      <label for="prop-hover">Mouseover im Buchungsplan</label>
      <select id="prop-hover">
        <option value=""${!item.hover ? " selected" : ""}>Standard (laut „Objekte")</option>
        <option value="on"${item.hover === "on" ? " selected" : ""}>Anzeigen</option>
        <option value="off"${item.hover === "off" ? " selected" : ""}>Nicht anzeigen</option>
      </select>
    </div>`;
  }

  if (item.type === "stairs") {
    // Treppenhaus: Richtung des Pfeils (rauf/runter)
    html += `<div class="field">
      <label for="prop-direction">Treppenrichtung</label>
      <select id="prop-direction">
        <option value=""${item.direction !== "down" ? " selected" : ""}>Hinauf ↑</option>
        <option value="down"${item.direction === "down" ? " selected" : ""}>Hinab ↓</option>
      </select>
    </div>`;
  }

  if (isRoom) {
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-beamer" ${item.beamer ? "checked" : ""}>
        <label for="prop-beamer">Beamer vorhanden</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-viko" ${item.viko ? "checked" : ""}>
        <label for="prop-viko">Viko-Anlage vorhanden</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-show-area" ${item.show_area !== false ? "checked" : ""}>
        <label for="prop-show-area">Raumgröße (m²) anzeigen</label>
      </div>`;
    // Schriftbild der drei Textausgaben (Beschriftung/Raumnummer/Fläche)
    html += `<h4 class="props-subheading">Schriftbild</h4>`;
    for (const [key, label] of [["name", "Beschriftung"], ["number", "Raumnummer"], ["area", "Fläche"]]) {
      const style = roomTextStyle(item, key);
      html += `
        <div class="field"><label for="prop-ts-${key}-size">${label}: Schriftgröße</label>
          <input type="number" id="prop-ts-${key}-size" min="6" max="80" step="1"
                 value="${style.font_size}" class="w-6"></div>
        <div class="field"><label for="prop-ts-${key}-color">${label}: Schriftfarbe</label>
          <input type="color" id="prop-ts-${key}-color" value="${style.color}"></div>
        <div class="checkbox-row">
          <input type="checkbox" id="prop-ts-${key}-bold" ${style.bold ? "checked" : ""}>
          <label for="prop-ts-${key}-bold">${label}: Fett</label>
        </div>
        <div class="checkbox-row">
          <input type="checkbox" id="prop-ts-${key}-italic" ${style.italic ? "checked" : ""}>
          <label for="prop-ts-${key}-italic">${label}: Kursiv</label>
        </div>`;
    }
  }

  if (isDesk) {
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-active" ${item.is_active !== false ? "checked" : ""}>
        <label for="prop-active">Buchbar (aktiv)</label>
      </div>
      <div class="field">
        <label for="prop-assigned">Fest zugewiesen an <span class="hint">(Benutzername, leer = Shared Desk)</span></label>
        <input type="text" id="prop-assigned" value="${escapeHtml(item.assigned_username || "")}"
               placeholder="z. B. mmuster" list="user-suggestions">
        <datalist id="user-suggestions"></datalist>
        ${item.assigned_display_name ? `<span class="hint">Aktuell: ${escapeHtml(item.assigned_display_name)}</span>` : ""}
      </div>
      <fieldset><legend>Ausstattung</legend>`;
    for (const def of paramDefs.filter((d) => d.applies_to === "desk" || d.applies_to === "both")) {
      const value = item.params?.[def.name] ?? "";
      const fieldId = `deskparam-${def.id}`;
      if (def.value_type === "bool") {
        html += `<div class="checkbox-row">
          <input type="checkbox" id="${fieldId}" data-param="${escapeHtml(def.name)}" ${value === "true" ? "checked" : ""}>
          <label for="${fieldId}">${escapeHtml(def.name)}</label></div>`;
      } else {
        html += `<div class="field"><label for="${fieldId}">${escapeHtml(def.name)}</label>
          <input type="${def.value_type === "int" ? "number" : "text"}" id="${fieldId}"
                 data-param="${escapeHtml(def.name)}" value="${escapeHtml(value)}"></div>`;
      }
    }
    html += `</fieldset>`;
  }
  html += `<button type="button" class="danger" id="prop-delete">Objekt löschen (Entf)</button>`;
  if (isMulti) {
    // Mehrfachauswahl: Eigenschaften des zuletzt gewählten Objekts anzeigen,
    // aber AUSGEGRAUT (nicht bearbeitbar) – gemeinsames Bearbeiten wäre
    // mehrdeutig; Verschieben geht per Maus und Pfeiltasten
    html = `<p class="hint" id="multi-hint"><strong>${multiSelection.length} Objekte ausgewählt</strong>
      (Strg/Umschalt+Klick wählt an und ab). Gemeinsames Verschieben mit Maus
      oder Pfeiltasten; Entf löscht alle. Eigenschaften sind bei
      Mehrfachauswahl nicht bearbeitbar.</p>` + html;
  }
  form.innerHTML = html;
  if (isMulti) {
    for (const control of form.querySelectorAll("input, select, button")) {
      control.disabled = true;
    }
    return;
  }

  const applyChecked = (candidate, kind) => {
    if (!placementValid(candidate, kind, item)) {
      showStatus(status(), "Ungültige Position/Größe: Tische müssen in einem Zimmer liegen und dürfen andere Einrichtung nicht überlappen.", "error");
      renderProps();
      return false;
    }
    return true;
  };
  const bind = (id, apply, live = false) => {
    const input = el(id);
    if (!input) return;
    let sessionUndo = false;  // Live-Felder: ein Undo-Schritt je Bearbeitung
    const run = (event, once) => {
      const candidate = { ...item };
      apply(candidate, event.target);
      if (!applyChecked(candidate, selected.kind)) return;
      if (!once || !sessionUndo) {
        pushUndo();
        sessionUndo = true;
      }
      Object.assign(item, candidate);
      markDirty(); render();
    };
    input.addEventListener("change", (event) => run(event, live));
    if (live) {
      // Beschriftungen sofort bei jedem Tastendruck übernehmen – so geht
      // nichts verloren, wenn direkt danach ein anderes Objekt angeklickt wird
      input.addEventListener("input", (event) => run(event, true));
      input.addEventListener("focus", () => { sessionUndo = false; });
    }
  };
  bind("prop-name", (c, input) => { c.name = input.value.trim() || c.name; }, true);
  bind("prop-text", (c, input) => { c.text = input.value; }, true);
  bind("prop-x", (c, input) => {
    const newX = toPx(Number(input.value));
    const dx = newX - c.x;
    if (roomPolygon(c)) {
      c.points = c.points.map((p) => ({ x: p.x + dx, y: p.y }));
    }
    shiftRoomLabel(c, dx, 0);
    c.x = newX;
  });
  bind("prop-y", (c, input) => {
    const newY = toPx(Number(input.value));
    const dy = newY - c.y;
    if (roomPolygon(c)) {
      c.points = c.points.map((p) => ({ x: p.x, y: p.y + dy }));
    }
    shiftRoomLabel(c, 0, dy);
    c.y = newY;
  });
  bind("prop-w", (c, input) => {
    resizeKeepingAnchor(c, Math.max(GRID, toPx(Number(input.value))), c.h);
  });
  bind("prop-h", (c, input) => {
    const newH = Math.max(GRID, toPx(Number(input.value)));
    if (c.type === "corridor") {
      // Gangbreite exakt setzen (Anker: Seite 0-1 bleibt stehen)
      if (corridorQuad(c)) setCorridorWidth(c, newH);
      else c.h = newH;
      return;
    }
    resizeKeepingAnchor(c, c.w, newH);
  });
  bind("prop-rotation", (c, input) => { c.rotation = Number(input.value) % 360; });
  bind("prop-color", (c, input) => { c.color = input.value; });
  bind("prop-hover", (c, input) => { c.hover = input.value; });
  bind("prop-direction", (c, input) => { c.direction = input.value; });
  bind("prop-font-size", (c, input) => {
    c.font_size = Math.max(6, Math.min(80, Number(input.value) || 14));
  });
  bind("prop-bold", (c, input) => { c.bold = input.checked; });
  bind("prop-italic", (c, input) => { c.italic = input.checked; });
  // Zimmer: Schriftbild je Textausgabe (liest alle vier Felder der Gruppe)
  for (const key of ["name", "number", "area"]) {
    const applyStyle = (c) => {
      c.text_styles = {
        ...(item.text_styles || {}),
        [key]: {
          font_size: Math.max(6, Math.min(80, Number(el(`prop-ts-${key}-size`)?.value) || 12)),
          color: el(`prop-ts-${key}-color`)?.value || "",
          bold: !!el(`prop-ts-${key}-bold`)?.checked,
          italic: !!el(`prop-ts-${key}-italic`)?.checked,
        },
      };
    };
    for (const suffix of ["size", "color", "bold", "italic"]) {
      bind(`prop-ts-${key}-${suffix}`, applyStyle);
    }
  }
  bind("prop-active", (c, input) => { c.is_active = input.checked; });
  bind("prop-beamer", (c, input) => { c.beamer = input.checked; });
  bind("prop-viko", (c, input) => { c.viko = input.checked; });
  bind("prop-show-area", (c, input) => { c.show_area = input.checked; });
  bind("prop-room-number", (c, input) => { c.room_number = input.value.trim(); }, true);
  bind("prop-assigned", (c, input) => { c.assigned_username = input.value.trim().toLowerCase(); });
  // Vorschläge für die feste Zuweisung (Benutzersuche)
  el("prop-assigned")?.addEventListener("input", async (event) => {
    const query = event.target.value.trim();
    if (query.length < 2) return;
    try {
      const results = await api(`/api/users/search?q=${encodeURIComponent(query)}`);
      el("user-suggestions").innerHTML = results
        .map((u) => `<option value="${escapeHtml(u.username)}">${escapeHtml(u.display_name)}</option>`)
        .join("");
    } catch { /* Suche optional */ }
  });
  for (const input of form.querySelectorAll("[data-param]")) {
    input.addEventListener("change", () => {
      pushUndo();
      item.params = item.params || {};
      item.params[input.dataset.param] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty(); render();
    });
  }
  if (isRoom) {
    roomCorners(item).forEach((_, i) => {
      const input = el(`prop-wall-${i}`);
      if (!input || input.disabled) return;
      input.addEventListener("change", () => {
        const corners = roomCorners(item);
        const a = corners[i];
        const b = corners[(i + 1) % corners.length];
        const current = Math.hypot(b.x - a.x, b.y - a.y) || 1;
        const target = Math.max(0.2, Number(input.value)) * SCALE;
        pushUndo();
        if (!roomPolygon(item)) item.points = roomCorners(item);
        const factor = target / current;
        const moved = {
          x: Math.round(a.x + (b.x - a.x) * factor),
          y: Math.round(a.y + (b.y - a.y) * factor),
        };
        const dx = moved.x - item.points[i + 1].x;
        const dy = moved.y - item.points[i + 1].y;
        // Folge-Ecken mitverschieben; die schließende Wand gleicht aus
        for (let k = i + 1; k < item.points.length; k += 1) {
          item.points[k] = { x: item.points[k].x + dx, y: item.points[k].y + dy };
        }
        syncRoomBBox(item);
        markDirty(); render(); renderProps();
      });
    });
  }
  el("prop-rectify")?.addEventListener("click", () => {
    // Polygon-Zimmer zurück in ein Rechteck (Hüllrechteck) wandeln
    pushUndo();
    delete item.points;
    markDirty();
    select({ kind: "element", ref: item });
  });
  el("prop-add-end")?.addEventListener("click", () => addCorridorSegment(item, "end"));
  el("prop-add-start")?.addEventListener("click", () => addCorridorSegment(item, "start"));
  el("prop-branch")?.addEventListener("click", () => {
    if (selectedCorridorVertex === null || selectedCorridorVertex === undefined) {
      showStatus(status(), "Bitte zuerst im Plan eine Ecke des Gangabschnitts anklicken – dort beginnt der Abzweig.", "error");
      return;
    }
    branchCorridorAt(item, Math.min(selectedCorridorVertex, 3));
  });
  el("prop-couple")?.addEventListener("click", () => coupleCorridor(item));
  el("prop-decouple")?.addEventListener("click", () => decoupleCorridor(item));
  el("prop-delete").addEventListener("click", deleteSelected);
}

function deleteSelected() {
  if (multiSelection.length > 1) {
    if (!confirm(`${multiSelection.length} ausgewählte Objekte löschen?`)) return;
    for (const s of multiSelection) {
      if (s.ref.type === "room"
          && desks.some((d) => d.is_active !== false && centerInRect(d, s.ref))) {
        showStatus(status(), "In einem der Zimmer stehen noch Schreibtische. Bitte zuerst verschieben oder löschen.", "error");
        return;
      }
    }
    pushUndo();
    const refs = new Set(multiSelection.map((s) => s.ref));
    desks = desks.filter((d) => !refs.has(d));
    layout.elements = layout.elements.filter((e) => !refs.has(e));
    markDirty();
    select(null);
    return;
  }
  if (!selected) return;
  const item = selected.ref;
  if (selected.kind === "desk") {
    if (!confirm(`Schreibtisch '${item.name}' entfernen?`)) return;
    pushUndo();
    desks = desks.filter((d) => d !== item);
  } else {
    if (item.type === "room" && desks.some((d) => d.is_active !== false && centerInRect(d, item))) {
      showStatus(status(), "In diesem Zimmer stehen noch Schreibtische. Bitte zuerst verschieben oder löschen.", "error");
      return;
    }
    pushUndo();
    layout.elements = layout.elements.filter((e) => e !== item);
  }
  markDirty();
  select(null);
}

function centerInRect(desk, rect) {
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  return rect.x <= cx && cx <= rect.x + rect.w && rect.y <= cy && cy <= rect.y + rect.h;
}

function renderRoomParams() {
  const box = el("room-params");
  const defs = paramDefs.filter((d) => d.applies_to === "room" || d.applies_to === "both");
  if (!defs.length) {
    box.innerHTML = '<p class="hint">Keine Bereichs-Parameter definiert.</p>';
    return;
  }
  box.innerHTML = defs
    .map((def) => {
      const value = roomParams[def.name] ?? "";
      const fieldId = `roomparam-${def.id}`;
      if (def.value_type === "bool") {
        return `<div class="checkbox-row">
          <input type="checkbox" id="${fieldId}" data-roomparam="${escapeHtml(def.name)}" ${value === "true" ? "checked" : ""}>
          <label for="${fieldId}">${escapeHtml(def.name)}</label></div>`;
      }
      return `<div class="field"><label for="${fieldId}">${escapeHtml(def.name)}</label>
        <input type="${def.value_type === "int" ? "number" : "text"}" id="${fieldId}"
               data-roomparam="${escapeHtml(def.name)}" value="${escapeHtml(value)}"></div>`;
    })
    .join("");
  for (const input of box.querySelectorAll("[data-roomparam]")) {
    input.addEventListener("change", () => {
      pushUndo();
      roomParams[input.dataset.roomparam] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty();
    });
  }
}

/* ---------- Objekte hinzufügen ---------- */

function nextDeskName() {
  const base = room.room_number || "T";
  let n = desks.length + 1;
  const names = new Set(desks.map((d) => d.name));
  while (names.has(`${base}-${String(n).padStart(2, "0")}`)) n += 1;
  return `${base}-${String(n).padStart(2, "0")}`;
}

function findFreeSpotInRooms(w, h) {
  for (const zimmer of roomsOf()) {
    for (let y = zimmer.y + GRID; y + h < zimmer.y + zimmer.h; y += GRID * 2) {
      for (let x = zimmer.x + GRID; x + w < zimmer.x + zimmer.w; x += GRID * 2) {
        const candidate = { x, y, w, h, rotation: 0, is_active: true };
        // Bei Polygon-Zimmern (Trapez) muss der Mittelpunkt in der Form liegen
        if (!overlapsOther(candidate) && centerInAnyRoom(x, y, w, h)) return { x, y };
      }
    }
  }
  return null;
}

function findFreeSpotNearViewCenter(w, h) {
  const center = worldViewCenter();
  const baseX = snap(center.x - w / 2);
  const baseY = snap(center.y - h / 2);
  for (let ring = 0; ring < 60; ring += 1) {
    const y = baseY + ring * GRID * 2;
    for (let dx = 0; dx <= ring; dx += 1) {
      for (const x of [baseX + dx * GRID * 2, baseX - dx * GRID * 2]) {
        const candidate = { x, y, w, h, rotation: 0, type: "cabinet" };
        if (!overlapsOther(candidate)) return { x, y };
      }
    }
  }
  return { x: baseX, y: baseY };
}

/** Dreht einen Punkt um ein Zentrum (Grad). */
function rotatePointAround(point, center, degrees) {
  const rad = (degrees * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const dx = point.x - center.x;
  const dy = point.y - center.y;
  return {
    x: Math.round(center.x + dx * cos - dy * sin),
    y: Math.round(center.y + dx * sin + dy * cos),
  };
}

/** Fügt ein Objekt hinzu. Mit `at` (Plan-Koordinate, z. B. vom Rechtsklick)
 *  wird es an dieser Stelle platziert, sonst nahe der Bildmitte.
 *  Ist die Ansicht gedreht, werden neue Objekte passend zum Drehwinkel
 *  eingefügt (sie erscheinen auf dem Bildschirm achsenparallel). */
function addObject(type, at = null) {
  const defaults = typeDefaults(type);
  const origin = at || worldViewCenter();
  let x = snap(origin.x - defaults.w / 2);
  let y = snap(origin.y - defaults.h / 2);
  // Gegendrehung zum Ansichtswinkel: Objekt erscheint bildschirm-gerade
  const insertRotation = ((Math.round(-currentViewAngle()) % 360) + 360) % 360;

  const isDeskType = type === "desk" || type === "meeting";
  if (isDeskType) {
    if (!roomsOf().length) {
      showStatus(status(), "Bitte zuerst ein Zimmer anlegen – Tische können nur in Zimmern platziert werden.", "error");
      return;
    }
    if (at) {
      // Rechtsklick-Position: Platzierungsregeln direkt prüfen
      const candidate = { x, y, w: defaults.w, h: defaults.h, rotation: 0 };
      if (!centerInAnyRoom(x, y, defaults.w, defaults.h) || overlapsOther(candidate)) {
        showStatus(status(), "An dieser Stelle nicht möglich: Tische müssen in einem Zimmer liegen und dürfen nichts überlappen.", "error");
        return;
      }
    } else {
      const spot = findFreeSpotInRooms(defaults.w, defaults.h);
      if (!spot) {
        showStatus(status(), "Kein freier Platz in den Zimmern gefunden. Bitte Zimmer vergrößern oder Objekte verschieben.", "error");
        return;
      }
      x = spot.x;
      y = spot.y;
    }
  } else if (FURNITURE_TYPES.has(type)) {
    if (at) {
      const candidate = { x, y, w: defaults.w, h: defaults.h, rotation: 0, type };
      if (overlapsOther(candidate)) {
        showStatus(status(), "An dieser Stelle nicht möglich: Das Objekt würde andere Einrichtung überlappen.", "error");
        return;
      }
    } else {
      const spot = findFreeSpotNearViewCenter(defaults.w, defaults.h);
      x = spot.x;
      y = spot.y;
    }
  }

  pushUndo();
  if (isDeskType) {
    const desk = {
      id: null, name: nextDeskName(), desk_type: type === "meeting" ? "meeting" : "desk",
      x, y, w: defaults.w, h: defaults.h,
      rotation: insertRotation, color: type === "meeting" ? "#c7d2fe" : "#d9c8a9",
      is_active: true, assigned_username: "", params: {}, _key: `new-${keyCounter++}`,
    };
    desks.push(desk);
    select({ kind: "desk", ref: desk });
    if (!at) centerViewOn(desk);
  } else if (type === "corridor") {
    // Eigenständiger Viereck-Abschnitt (Anfang links, Ende links, Ende rechts, Anfang rechts)
    const width = defaults.h || 150;
    const length = 300;
    const center = { x: x + length / 2, y: y + width / 2 };
    const element = {
      id: `el-${keyCounter++}-${desks.length}-${layout.elements.length}`, type,
      x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: defaults.color,
      corners: [
        { x, y }, { x: x + length, y },
        { x: x + length, y: y + width }, { x, y: y + width },
      ].map((c) => (insertRotation ? rotatePointAround(c, center, insertRotation) : c)),
    };
    syncCorridorBBox(element);
    layout.elements.push(element);
    select({ kind: "element", ref: element });
    if (!at) centerViewOn(element);
  } else {
    const element = {
      id: `el-${keyCounter++}-${desks.length}-${layout.elements.length}`, type, x, y,
      w: defaults.w, h: defaults.h,
      rotation: type === "room" ? 0 : insertRotation,
      text: type === "label" ? "Beschriftung"
        : type === "room" ? `Zimmer ${roomsOf().length + 1}`
        : type === "locker" ? "Spinde" : "",
      color: defaults.color,
    };
    if (type === "label") {
      // Standard-Schriftbild laut Administration ("Objekte")
      const style = adminSettings["editor.label_style"] || {};
      element.font_size = Number(style.font_size) || 14;
      element.bold = !!style.bold;
      element.italic = !!style.italic;
      if (!element.color) element.color = style.color || "#334155";
    }
    if (type === "room" && adminSettings["editor.room_text_styles"]) {
      // Standard-Schriftbild der Zimmer-Textausgaben laut Administration
      element.text_styles = JSON.parse(JSON.stringify(adminSettings["editor.room_text_styles"]));
    }
    if (type === "door" || type === "window") snapOpeningToWall(element);
    if (type === "room" && insertRotation) {
      // Zimmer haben keine Rotation – gedreht als geschlossenes Polygon einfügen
      const center = { x: x + defaults.w / 2, y: y + defaults.h / 2 };
      element.points = [
        { x, y }, { x: x + defaults.w, y },
        { x: x + defaults.w, y: y + defaults.h }, { x, y: y + defaults.h },
      ].map((c) => rotatePointAround(c, center, insertRotation));
      element.label_rotation = insertRotation;
      syncRoomBBox(element);
    }
    layout.elements.push(element);
    select({ kind: "element", ref: element });
    if (!at) centerViewOn(element);
  }
  markDirty();
}

/* ---------- Speichern & Laden ---------- */

function normalizeForSave() {
  // Inhalt in den positiven Koordinatenbereich verschieben und die
  // gespeicherte Grundfläche auf den Inhalt zuschneiden (Auto-Größe).
  const M = 40;
  const box = contentBBox();
  const dx = M - box.x;
  const dy = M - box.y;
  if (dx !== 0 || dy !== 0) {
    for (const element of layout.elements) {
      element.x = (element.x || 0) + dx;
      element.y = (element.y || 0) + dy;
      if (element.points?.length) {
        element.points = element.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
      }
      if (element.corners?.length) {
        element.corners = element.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
      }
      shiftRoomLabel(element, dx, dy);
    }
    for (const desk of desks) {
      desk.x += dx;
      desk.y += dy;
    }
  }
  layout.width = Math.max(200, Math.round(box.w + 2 * M));
  layout.height = Math.max(200, Math.round(box.h + 2 * M));
}

function layoutPayload(confirmDeletion = false) {
  return {
    layout: {
      width: layout.width,
      height: layout.height,
      elements: layout.elements.map(({ _invalid, ...e }) => e),
    },
    desks: desks.map((d) => ({
      id: d.id, name: d.name, desk_type: d.desk_type || "desk",
      x: d.x, y: d.y, w: d.w, h: d.h,
      rotation: d.rotation, color: d.color, is_active: d.is_active !== false,
      assigned_username: d.assigned_username || "",
      params: d.params || {},
    })),
    room_params: roomParams,
    confirm_desk_deletion: confirmDeletion,
  };
}

/** Entwurf speichern: Stand bleibt unveröffentlicht, "Buchen" zeigt weiterhin
 *  den zuletzt veröffentlichten Stand. */
async function saveDraft() {
  const button = el("draft-btn");
  button.disabled = true;
  try {
    normalizeForSave();
    await api(`/api/admin/rooms/${roomId}/draft`, { method: "PUT", body: layoutPayload() });
    dirty = false;
    render();
    showStatus(status(), "Entwurf gespeichert – unter „Buchen“ ist er noch nicht sichtbar.", "success");
  } catch (err) {
    showStatus(status(), err.message, "error");
    render();
  } finally {
    button.disabled = false;
  }
}

/** Entwurf veröffentlichen: Stand wird live geschaltet (ersetzt den bisherigen
 *  Speichern-Knopf); der gespeicherte Entwurf ist damit abgelöst. */
async function publish(confirmDeletion = false) {
  const button = el("publish-btn");
  button.disabled = true;
  try {
    normalizeForSave();
    const data = await api(`/api/admin/rooms/${roomId}/layout`, {
      method: "PUT", body: layoutPayload(confirmDeletion),
    });
    applyRoom(data);
    dirty = false;
    const notices = data.notices?.length ? " " + data.notices.join(" ") : "";
    showStatus(status(), "Entwurf veröffentlicht – die Änderungen sind jetzt unter „Buchen“ sichtbar." + notices, "success");
  } catch (err) {
    // Warnung: entfernte Tische haben aktuelle/zukünftige Buchungen
    if (err.status === 409 && err.message.startsWith("BESTAETIGUNG_ERFORDERLICH")) {
      const detail = err.message.replace("BESTAETIGUNG_ERFORDERLICH: ", "");
      if (confirm(`${detail}\n\nWirklich löschen? Alle betroffenen Buchungen werden dabei entfernt.`)) {
        button.disabled = false;
        await publish(true);
        return;
      }
    } else {
      showStatus(status(), err.message, "error");
    }
    render();
  } finally {
    button.disabled = false;
  }
}

/** Letzten veröffentlichten Stand wiederherstellen: verwirft Entwurf und
 *  aktuelle Bearbeitung. */
async function restorePublished() {
  if (!confirm("Aktuelle Bearbeitung verwerfen und den zuletzt veröffentlichten Stand wiederherstellen?")) return;
  try {
    await api(`/api/admin/rooms/${roomId}/draft`, { method: "DELETE" });
    applyRoom(await api(`/api/admin/rooms/${roomId}`));
    dirty = false;
    showStatus(status(), "Der zuletzt veröffentlichte Stand wurde wiederhergestellt.", "success");
  } catch (err) {
    showStatus(status(), err.message, "error");
  }
}

function applyRoom(data) {
  room = data;
  // Liegt ein gespeicherter Entwurf vor, wird dieser bearbeitet; "Buchen" zeigt
  // weiterhin den zuletzt veröffentlichten Stand (data.layout/desks)
  const draft = data.draft;
  const sourceLayout = (draft?.layout?.width ? draft.layout : null)
    || (data.layout && data.layout.width ? data.layout : null)
    || { width: 1000, height: 600, elements: [] };
  layout = sourceLayout;
  // Altformat-Gänge (Polylinie) in einzelne, eigenständige Viereck-Abschnitte zerlegen
  layout.elements = upgradeCorridors(layout.elements || []);
  const sourceDesks = draft ? (draft.desks || []) : (data.desks || []);
  desks = sourceDesks.map((d, index) => ({ ...d, _key: d.id ? `d-${d.id}` : `draft-${index}` }));
  roomParams = (draft ? draft.room_params : data.params) || {};
  el("editor-title").textContent = `Raumeditor: ${data.name} (${data.room_number})`;
  if (draft) {
    showStatus(status(), "Gespeicherter Entwurf geladen – unter „Buchen“ ist weiterhin der zuletzt veröffentlichte Stand sichtbar.", "info");
  }
  undoStack = [];
  updateUndoButton();
  selected = null;
  worldTransform = new DOMMatrix();
  updateRotationLabel();
  fitView();
  render();
  renderProps();
  renderRoomParams();
}

function isEditingText() {
  const active = document.activeElement;
  return active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA" || active.tagName === "SELECT");
}

async function init() {
  await initAdmin("raeume", "admin.rooms");
  roomId = Number(new URLSearchParams(location.search).get("id"));
  if (!roomId) {
    showStatus(status(), "Kein Bereich angegeben. Bitte über die Raumliste öffnen.", "error");
    return;
  }
  [paramDefs, adminSettings] = await Promise.all([
    api("/api/admin/parameters"),
    api("/api/admin/settings"),
  ]);

  setupNavigation();
  applyRoom(await api(`/api/admin/rooms/${roomId}`));

  for (const button of document.querySelectorAll("[data-add]")) {
    button.addEventListener("click", () => addObject(button.dataset.add));
  }
  el("draft-btn").addEventListener("click", saveDraft);
  el("publish-btn").addEventListener("click", () => publish(false));
  el("restore-btn").addEventListener("click", restorePublished);
  el("undo-btn").addEventListener("click", undo);
  el("discard-btn").addEventListener("click", () => {
    if (dirty && !confirm("Alle nicht gespeicherten Änderungen verwerfen?")) return;
    dirty = false;  // beforeunload-Nachfrage unterdrücken – Verwerfen ist gewollt
    location.href = "/admin/raeume.html";
  });

  window.addEventListener("keydown", (event) => {
    if (isEditingText()) return;
    // Pfeiltasten verschieben das ausgewählte Objekt (0,1 m; Shift: 0,01 m) –
    // unabhängig vom Fokus, damit die Seite nicht scrollt
    const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (arrows[event.key] && selected) {
      event.preventDefault();
      const step = event.shiftKey ? 1 : GRID;
      // Bildschirm-Richtung in Welt-Koordinaten drehen: bei gedrehter Ansicht
      // soll "Pfeil rechts" das Objekt nach rechts IM BILD verschieben
      const [sx, sy] = arrows[event.key];
      const rad = (-currentViewAngle() * Math.PI) / 180;
      const cos = Math.cos(rad);
      const sin = Math.sin(rad);
      const dx = Math.round((sx * cos - sy * sin) * step);
      const dy = Math.round((sx * sin + sy * cos) * step);
      pushUndo();
      if (multiSelection.length > 1) {
        // Mehrfachauswahl gemeinsam verschieben; ungültig => Schritt verwerfen
        const starts = multiSelection.map((s) => positionSnapshot(s.ref));
        if (!applyMultiDelta(starts, dx, dy)) {
          applyMultiDelta(starts, 0, 0);
        }
        for (const s of multiSelection) delete s.ref._invalid;
        markDirty(); render(); renderProps(false);
        return;
      }
      moveItem(selected.ref, selected.kind, dx, dy);
      return;
    }
    if (event.key === "Delete") {
      event.preventDefault();
      deleteSelected();
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
      event.preventDefault();
      undo();
    }
  });

  window.addEventListener("beforeunload", (event) => {
    if (dirty) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
}

init().catch((err) => showStatus(status(), err.message, "error"));

/* Gangabschnitte als eigenständige Vierecke (ab 0.6).
   Jeder Gangabschnitt ist ein eigenes Element mit vier Eckpunkten (corners):
   [0] Anfang links, [1] Ende links, [2] Ende rechts, [3] Anfang rechts.
   Seiten: 0-1 und 2-3; Endkanten: 1-2 (Ende) und 3-0 (Anfang).
   Abschnitte werden über exakt gemeinsame Eckkoordinaten "angekoppelt" –
   ohne Rand gezeichnet entsteht so ein nahtloser Übergang. */
import { showStatus } from "../common.js";
import { closestPointOnSegment, midPt, movePt, quadCentroid, unitVec } from "../geometry.js";
import { t } from "../i18n.js";
import { corridorPoints } from "../plan-render.js";
import { snapToleranceWorld } from "./camera.js";
import { typeDefaults } from "./objects.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { select } from "./selection.js";
import { flushSnapDelta, flushSnapTargets, snapPointToAxes } from "./snapping.js";
import { EDGE_SNAP, GRID, markDirty, snap, state, status } from "./state.js";
import { pushUndo } from "./undo.js";

export const corridorQuad = (item) => (item.corners?.length >= 3 ? item.corners : null);

/** Hüllrechteck in x/y/w/h nachführen (für Grundflächen- und Kompatibilitätslogik). */
export function syncCorridorBBox(item) {
  const xs = item.corners.map((p) => p.x);
  const ys = item.corners.map((p) => p.y);
  item.x = Math.min(...xs);
  item.y = Math.min(...ys);
  item.w = Math.max(...xs) - item.x;
  item.h = Math.max(...ys) - item.y;
}

/** Breite des Abschnitts: Abstand der Mitten beider Seiten (bei Trapez der Mittelwert). */
export function corridorWidth(item) {
  const quad = corridorQuad(item);
  if (!quad) return item.h || 100;
  const m0 = midPt(quad[0], quad[1]);
  const m2 = midPt(quad[3], quad[2]);
  return Math.hypot(m0.x - m2.x, m0.y - m2.y);
}

/** Setzt die Breite exakt: Seite 2-3 wird parallel zur Seite 0-1 gelegt
 *  (Anker: Seite 0-1 bleibt stehen); ein Trapez wird dabei zum Parallelogramm. */
export function setCorridorWidth(c, newWidth) {
  const quad = c.corners;
  if (quad[0].x === quad[1].x && quad[0].y === quad[1].y) {
    // Dreieck: Seite 0-1 hat keine Richtung. Die Gegenseite verschieben, sonst fiele alles auf einen Punkt
    const from = quad[0];
    const to = midPt(quad[3], quad[2]);
    const distance = Math.hypot(to.x - from.x, to.y - from.y);
    if (!distance) return;
    const away = unitVec(to.x - from.x, to.y - from.y);
    c.corners = [{ ...quad[0] }, { ...quad[1] },
      movePt(quad[2], away, newWidth - distance), movePt(quad[3], away, newWidth - distance)];
    syncCorridorBBox(c);
    return;
  }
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
export function corridorQuadsFromPolyline(pts, width) {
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
export function upgradeCorridors(elements) {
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

export function nearestOtherCorridorCorner(item, pos) {
  let best = null;
  let bestDist = Math.max(EDGE_SNAP, snapToleranceWorld(12)) + 1;
  for (const other of state.layout.elements) {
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
 *  exakt mit Wänden ab), sonst achsweise an Nachbarecken/Wänden. Mit gedrückter
 *  Shift-Taste ist der Magnet aus (nur 1-cm-Raster). */
export function dragCorridorCorner(item, index, pos, magnetOff = false) {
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
  } else if (magnetOff) {
    corners[index] = { x: snap(pos.x), y: snap(pos.y) };
  } else {
    corners[index] = snapPointToAxes(pos, corners, index, item);
  }
  syncCorridorBBox(item);
}

/** Nächster Punkt auf dem Umriss eines Abschnitts; nahe Ecken werden bevorzugt. */
export function closestPointOnQuadOutline(other, p) {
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
export function coupleCorridor(item) {
  const quad = corridorQuad(item);
  const others = state.layout.elements.filter(
    (e) => e !== item && e.type === "corridor" && corridorQuad(e)
  );
  if (!quad || !others.length) {
    showStatus(status(), t("Kein anderer Gangabschnitt zum Ankoppeln vorhanden."), "error");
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
  const ia = best.edge;
  const ib = (best.edge + 1) % 4;
  const a = closestPointOnQuadOutline(best.other, quad[ia]);
  const b = closestPointOnQuadOutline(best.other, quad[ib]);
  if (Math.hypot(a.x - b.x, a.y - b.y) < GRID) {
    // Beide Ecken landeten auf derselben Stelle: aus dem Abschnitt würde ein Dreieck
    showStatus(status(), t("Ankoppeln hier nicht möglich: Der nächste Gangabschnitt liegt nur über Eck. Bitte den Abschnitt näher heranrücken oder passend drehen."), "error");
    return;
  }
  pushUndo();
  item.corners = quad.map((p, i) => (i === ia ? a : i === ib ? b : p));
  syncCorridorBBox(item);
  markDirty(); render(); renderProps(false);
  showStatus(status(), t("Gangabschnitt angekoppelt."), "success");
}

/** Abkoppeln: Abschnitt freistellen (leicht versetzen), danach frei verschiebbar. */
export function decoupleCorridor(item) {
  pushUndo();
  item.corners = item.corners.map((p) => ({ x: p.x + GRID * 3, y: p.y + GRID * 3 }));
  syncCorridorBBox(item);
  markDirty(); render(); renderProps(false);
  showStatus(status(), t("Gangabschnitt abgekoppelt (versetzt) – er lässt sich jetzt frei verschieben."), "info");
}

/** Neuen, eigenständigen Abschnitt an einer Endkante anfügen; die geteilte
 *  Kante macht die Verbindung nahtlos, trennbar bleibt er trotzdem. */
export function addCorridorSegment(item, where) {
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
    id: `el-${state.keyCounter++}-seg`, type: "corridor",
    x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: item.color, corners,
  };
  syncCorridorBBox(segment);
  state.layout.elements.push(segment);
  markDirty();
  select({ kind: "element", ref: segment });
}

/** Abzweig: neuer Abschnitt, dessen Anfangskante bündig auf der Seite des
 *  gewählten Abschnitts liegt (ab der gewählten Ecke) und senkrecht abgeht. */
export function branchCorridorAt(item, cornerIndex) {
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
    id: `el-${state.keyCounter++}-branch`, type: "corridor",
    x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: item.color,
    corners: [{ ...corner }, movePt(corner, n, length), movePt(second, n, length), second],
  };
  syncCorridorBBox(segment);
  state.layout.elements.push(segment);
  markDirty();
  select({ kind: "element", ref: segment });
}

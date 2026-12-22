/** Nächstes Wandsegment (freistehende Wand oder Zimmerwand) zu einem Punkt.
 *  Liefert Mittellinien-Endpunkte, Dicke und den projizierten Punkt. */
import { closestPointOnSegment, movePt, outerOutline, roomCorners, rotatePointAround, unitVec } from "../geometry.js";
import { ROOM_WALL_STROKE, corridorPoints } from "../plan-render.js";
import { currentViewAngle, snapToleranceWorld } from "./camera.js";
import { roomsOf } from "./placement.js";
import { EDGE_SNAP, snap, state } from "./state.js";

export function nearestWallSegment(pos, tolerance = 40) {
  let best = null;
  const consider = (a, b, thickness) => {
    const cp = closestPointOnSegment(a, b, pos);
    const dist = Math.hypot(cp.x - pos.x, cp.y - pos.y);
    if (dist <= tolerance && (!best || dist < best.dist)) {
      best = { a, b, thickness, point: cp, dist };
    }
  };
  for (const wall of state.layout.elements.filter((e) => e.type === "wall")) {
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
export function wallEndpoints(wall, x = wall.x, y = wall.y) {
  const cx = x + wall.w / 2;
  const cy = y + wall.h / 2;
  return [
    rotatePointAround({ x, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
    rotatePointAround({ x: x + wall.w, y: cy }, { x: cx, y: cy }, wall.rotation || 0),
  ];
}

/** Umriss-Ecken einer (ggf. rotierten) Wand – die sichtbaren Außenkanten;
 *  optional an einer Kandidaten-Position statt der aktuellen. */
export function wallOutlineCorners(wall, x = wall.x, y = wall.y) {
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
export function roomOuterCorners(room) {
  return outerOutline(roomCorners(room), ROOM_WALL_STROKE / 2);
}

/** Ziel-Segmente für den Bündig-Magneten: freistehende Wände, Kanten von
 *  Gangabschnitten und Zimmerwände (jeweils ohne das Element selbst).
 *  wallSurface: "center" = Wand-Mittellinie (für Wand-an-Wand-Stöße wie im
 *  Grundriss üblich), "outline" = sichtbarer Wand-Umriss (Gänge und andere
 *  Flächen schließen an der Außenkante der Wand ab, nicht an ihrer Mitte). */
export function flushSnapTargets(exclude, wallSurface = "center") {
  const segments = [];
  for (const other of state.layout.elements) {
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
export function flushSnapDelta(myPoints, targets,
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
export function snapRank(c) {
  if (c.corner && c.dist <= snapToleranceWorld(5)) return c.dist - 1000000;
  return c.dist;
}

/** Magnet für gezogene Wände: An andere Wände und Zimmerwände stößt die Wand
 *  mit ihrer MITTELLINIE (bündiger Wandstoß wie im Grundriss üblich); an
 *  Gangkanten dockt sie dagegen mit ihrem sichtbaren UMRISS an, damit die
 *  wandzugewandte Gangkante an der Wand-Außenkante abschließt. */
export function wallSnapDelta(wall, candX, candY) {
  const centerSegs = [];
  const corridorSegs = [];
  for (const other of state.layout.elements) {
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
 *  eigenen Wandstrichs an. `carried`: mitgenommener Inhalt, kein Fangziel. */
export function roomSnapDelta(room, candCorners, carried = []) {
  const centerSegs = [];
  const corridorSegs = [];
  for (const other of state.layout.elements) {
    if (other === room || carried.includes(other)) continue;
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
  const myOuter = outerOutline(candCorners, ROOM_WALL_STROKE / 2);
  const myOuterSegs = myOuter.map((p, i) => [p, myOuter[(i + 1) % myOuter.length]]);
  const byOuter = flushSnapDelta(myOuter, corridorSegs,
    snapToleranceWorld(14), snapToleranceWorld(9), myOuterSegs);
  if (byCenter && byOuter) return snapRank(byCenter) <= snapRank(byOuter) ? byCenter : byOuter;
  return byCenter || byOuter;
}

/** Bündig-Magnet für eine gezogene Kante (Gangseite, Zimmerwand), die sich von
 *  startA–startB senkrecht um `dist` entlang n verschoben hat: liefert
 *  {score, t} mit dem Versatz t, der sie exakt durch eine nahe Ziel-Ecke legt
 *  oder an eine Ziel-Linie anlegt, sonst null. */
export function edgeSnap(startA, startB, n, dist, targets, tolerance) {
  const movedCorners = [movePt(startA, n, dist), movePt(startB, n, dist)];
  let best = null;
  // Versatz entlang der Normalen, der den Zielpunkt auf die Kante legt;
  // (startB-startA) steht senkrecht auf n, daher genügt startA als Basis
  const consider = (score, target) => {
    const t = (target.x - startA.x) * n.x + (target.y - startA.y) * n.y;
    if (!best || score < best.score) best = { score, t };
  };
  for (const [ta, tb] of targets) {
    // 1. Ecken (bevorzugt): Kante exakt durch die Ziel-Ecke legen
    for (const tp of [ta, tb]) {
      for (const mp of movedCorners) {
        const d = Math.hypot(tp.x - mp.x, tp.y - mp.y);
        if (d <= tolerance) consider(d, tp);
      }
    }
    // 2. Linien: Kante bündig an eine Ziel-Kante anlegen (z. B. Gang-Oberkante
    //    an die Außenkante einer Wand). Ziellinien (nahezu) parallel zur
    //    Bewegungsrichtung liefern keine Ausrichtung (die Ecke gleitet nur an
    //    ihnen entlang) und würden echte Ziele dauerhaft verdrängen
    const segDir = unitVec(tb.x - ta.x, tb.y - ta.y);
    if (Math.abs(segDir.x * n.x + segDir.y * n.y) >= 0.5) continue;
    for (const mp of movedCorners) {
      const cp = closestPointOnSegment(ta, tb, mp);
      const d = Math.hypot(cp.x - mp.x, cp.y - mp.y);
      if (d <= tolerance) consider(d + 2, cp);
    }
    // Umkehr-Regel: Ziel-Ecke liegt mitten vor der bewegten Kante
    // (z. B. kurze Wand mitten am Gangende)
    for (const tp of [ta, tb]) {
      const cp = closestPointOnSegment(movedCorners[0], movedCorners[1], tp);
      const d = Math.hypot(cp.x - tp.x, cp.y - tp.y);
      if (d <= tolerance) consider(d + 2, tp);
    }
  }
  return best;
}

/** Fangziele für eine gezogene Zimmerwand: Zimmer und Wände mit der
 *  Mittellinie, Gangkanten für den sichtbaren Außenrand des Wandstrichs. */
export function roomEdgeTargets(room) {
  const center = [];
  const corridors = [];
  const outline = (points) => points.map((a, i) => [a, points[(i + 1) % points.length]]);
  for (const other of state.layout.elements) {
    if (other === room) continue;
    if (other.type === "room") center.push(...outline(roomCorners(other)));
    else if (other.type === "wall") center.push(wallEndpoints(other));
    else if (other.type === "corridor" && other.corners?.length) corridors.push(...outline(other.corners));
  }
  return { center, corridors };
}

/** Dockt eine Wandöffnung (Tür oder Fenster) an die nächstgelegene Wand an:
 *  Dicke = Wanddicke, parallel ausgerichtet und deckend auf der
 *  Wand-Mittellinie (steht vorne/hinten nicht über); die Position entlang
 *  der Wand (links/rechts) bleibt erhalten. */
export function snapOpeningToWall(opening) {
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

/** Nächste Zimmerwand (Kante) zu einem Punkt – für "Eckpunkt hinzufügen". */
export function nearestRoomEdge(pos, tolerance) {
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

/** Snap-Kandidaten: Wandkoordinaten anderer Zimmer und Gangkanten (ohne das
 *  bearbeitete Element `exclude` – sonst rastete eine gezogene Ecke auf ihre
 *  eigene vorige Lage ein und bliebe hinter dem Zeiger zurück) – in
 *  Weltkoordinaten oder, mit toFrame, in einem gedrehten Achsensystem. */
export function wallSnapCandidates(exclude, toFrame = null) {
  const xs = [];
  const ys = [];
  const add = (p) => {
    const q = toFrame ? toFrame(p) : p;
    xs.push(q.x); ys.push(q.y);
  };
  for (const room of roomsOf()) {
    if (room !== exclude) roomCorners(room).forEach(add);
  }
  // Gangkanten als Snap-Ziele
  for (const corridor of state.layout.elements.filter((e) => e.type === "corridor" && e !== exclude)) {
    if (corridor.corners?.length) {
      corridor.corners.forEach(add);
      continue;
    }
    if (toFrame) continue;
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

/** Nächster Kandidat innerhalb der Fangweite (sonst null). */
function nearestCandidate(value, candidates) {
  let best = null;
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

/** Liegen alle Kanten (auf 2° genau) achsenparallel, nachdem sie um `degrees`
 *  gedreht wurden (0 = Welt, Ansichtswinkel = Bildschirm)? */
function axisAligned(edges, degrees) {
  return edges.every(([a, b]) => {
    const turns = ((Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI + degrees) / 90;
    return Math.abs(turns - Math.round(turns)) * 90 <= 2;
  });
}

/** Achsweises Einrasten der gezogenen Ecke `index` eines Zimmers oder
 *  Gangabschnitts: auf die X/Y-Koordinaten der Nachbarecken (die angrenzenden
 *  Wände werden achsenparallel, die Ecke rechtwinklig) sowie auf fremde Zimmer-
 *  und Gangecken. Achsen sind die der Welt – oder die des Bildschirms, wenn die
 *  Ansicht schräg gedreht ist und die an die Nachbarecken anschließenden Wände
 *  dazu parallel liegen: Ein in der gedrehten Ansicht gerade gezeichneter (real
 *  schräg stehender) Gebäudeteil rastet so ein wie ein ungedrehter bei 0°. */
export function snapPointToAxes(pos, points, index, exclude) {
  const n = points.length;
  const prev = points[(index + n - 1) % n];
  const next = points[(index + 1) % n];
  const fixedEdges = [[points[(index + n - 2) % n], prev], [next, points[(index + 2) % n]]];
  const viewAngle = currentViewAngle();
  const degrees = axisAligned(fixedEdges, viewAngle) && !axisAligned(fixedEdges, 0) ? viewAngle : 0;
  const rad = (degrees * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const toFrame = (p) => ({ x: p.x * cos - p.y * sin, y: p.x * sin + p.y * cos });
  const local = toFrame(pos);
  const near = [toFrame(prev), toFrame(next)];
  const far = wallSnapCandidates(exclude, degrees ? toFrame : null);
  const x = nearestCandidate(local.x, [...near.map((p) => p.x), ...far.xs]) ?? local.x;
  const y = nearestCandidate(local.y, [...near.map((p) => p.y), ...far.ys]) ?? local.y;
  return { x: snap(x * cos + y * sin), y: snap(-x * sin + y * cos) };
}

/* Reine Geometrie-Hilfsfunktionen (ohne Seiteneffekte, ohne DOM) für
   Buchungsplan und Raumeditor. Koordinaten in Welt-px (1 px = 1 cm). */

/** Punkt-in-Polygon (Strahlverfahren). */
export function pointInPolygon(px, py, points) {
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

/** Polygon-Eckpunkte eines Zimmers (null bei klassischem Rechteck). */
export function roomPolygon(element) {
  return element.points?.length >= 3 ? element.points : null;
}

/** Umriss-Ecken eines Zimmers (Polygon oder Rechteck) als Kopie. */
export function roomCorners(item) {
  const polygon = roomPolygon(item);
  if (polygon) return polygon.map((p) => ({ ...p }));
  return [
    { x: item.x, y: item.y },
    { x: item.x + item.w, y: item.y },
    { x: item.x + item.w, y: item.y + item.h },
    { x: item.x, y: item.y + item.h },
  ];
}

/** Liegt der Punkt im Zimmer (Polygon bzw. Rechteck, Rand inklusive)? */
export function pointInRoom(roomEl, px, py) {
  const polygon = roomPolygon(roomEl);
  if (polygon) return pointInPolygon(px, py, polygon);
  return roomEl.x <= px && px <= roomEl.x + roomEl.w && roomEl.y <= py && py <= roomEl.y + roomEl.h;
}

/** Mittelpunkt eines (ungedrehten oder um seinen Mittelpunkt gedrehten) Objekts. */
export function itemCenter(item) {
  return { x: item.x + item.w / 2, y: item.y + item.h / 2 };
}

export function closestPointOnSegment(a, b, p) {
  const abx = b.x - a.x;
  const aby = b.y - a.y;
  const lenSq = abx * abx + aby * aby || 1;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * abx + (p.y - a.y) * aby) / lenSq));
  return { x: a.x + abx * t, y: a.y + aby * t };
}

/** Dreht einen Punkt um ein Zentrum (Grad); Ergebnis auf ganze px gerundet. */
export function rotatePointAround(point, center, degrees) {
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

/** Achsenparalleles Hüllrechteck [x0, y0, x1, y1] eines gedrehten Rechtecks. */
export function rotatedAabb(item) {
  const rad = ((item.rotation || 0) * Math.PI) / 180;
  const cx = item.x + item.w / 2;
  const cy = item.y + item.h / 2;
  const hw = (Math.abs(item.w * Math.cos(rad)) + Math.abs(item.h * Math.sin(rad))) / 2;
  const hh = (Math.abs(item.w * Math.sin(rad)) + Math.abs(item.h * Math.cos(rad))) / 2;
  return [cx - hw, cy - hh, cx + hw, cy + hh];
}

/** Eck-Punkte eines (ggf. rotierten) Rechteck-Objekts (Tisch, Schrank …), ungerundet:
 *  Gerundet überlappten sich bündig stehende Tische schräg scheinbar. */
export function rotatedCorners(item) {
  const center = itemCenter(item);
  const rad = ((item.rotation || 0) * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  return [
    { x: item.x, y: item.y },
    { x: item.x + item.w, y: item.y },
    { x: item.x + item.w, y: item.y + item.h },
    { x: item.x, y: item.y + item.h },
  ].map(({ x, y }) => ({
    x: center.x + (x - center.x) * cos - (y - center.y) * sin,
    y: center.y + (x - center.x) * sin + (y - center.y) * cos,
  }));
}

/** Exakte Überlappungsprüfung zweier (rotierter) Rechtecke über die
 *  Trennachsen (SAT) – Hüllrechtecke wären bei gedrehten Tischen zu grob
 *  und melden Kollisionen, wo gar keine sind. 1,6 px Toleranz, damit bündig anliegende
 *  Kanten auch bei auf ganze px gerundeter Lage nicht als Überlappung zählen (bewusst kein
 *  Vielfaches von 0,5: Sonst entschiede bei Gleichstand das Rechenrauschen). */
export function rotatedRectsOverlap(cornersA, cornersB) {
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
      if (maxA <= minB + 1.6 || maxB <= minA + 1.6) return false;
    }
  }
  return true;
}

/** Kürzester Abstand eines Punkts zum Rand (Umriss) eines Polygons. */
export function distanceToOutline(points, p) {
  let best = Infinity;
  for (let i = 0; i < points.length; i += 1) {
    const cp = closestPointOnSegment(points[i], points[(i + 1) % points.length], p);
    best = Math.min(best, Math.hypot(cp.x - p.x, cp.y - p.y));
  }
  return best;
}

/** Innerer Punkt eines Polygons mit möglichst großem Wandabstand (Näherung über
 *  ein schrittweise verfeinertes Raster): für Beschriftung und Symbole in L-,
 *  U- und T-förmigen Zimmern, deren Eckenmittel außerhalb oder auf einer Wand
 *  liegen kann. Mit `near` gewinnt unter den Stellen, die mindestens `enough`
 *  Wandabstand haben (oder fast den größten), die nächstgelegene – so bleibt
 *  die Beschriftung mittig, statt in eine geräumige Ecke zu wandern.
 *  Liefert {x, y, dist} oder null (entartetes Polygon). */
export function polygonInnerPoint(points, near = null, enough = Infinity) {
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  let x0 = Math.min(...xs);
  let y0 = Math.min(...ys);
  let w = Math.max(...xs) - x0;
  let h = Math.max(...ys) - y0;
  const STEPS = 16;
  let best = null;
  for (let round = 0; round < 4; round += 1) {
    const found = [];
    for (let i = 0; i <= STEPS; i += 1) {
      for (let j = 0; j <= STEPS; j += 1) {
        const p = { x: x0 + (w * i) / STEPS, y: y0 + (h * j) / STEPS };
        if (pointInPolygon(p.x, p.y, points)) found.push({ ...p, dist: distanceToOutline(points, p) });
      }
    }
    if (!found.length) break;
    const top = Math.max(...found.map((p) => p.dist));
    // Erste Runde: unter den ausreichend guten Stellen die mittigste wählen
    const pool = found.filter((p) => p.dist >= (round === 0 && near ? Math.min(top * 0.9, enough) : top));
    const off = (p) => (near ? Math.hypot(p.x - near.x, p.y - near.y) : 0);
    const pick = pool.reduce((a, b) => (off(b) < off(a) ? b : a));
    if (!best || pick.dist > best.dist || round === 0) best = pick;
    w /= 4;
    h /= 4;
    x0 = best.x - w / 2;
    y0 = best.y - h / 2;
  }
  return best;
}

/** Überschneiden sich zwei Wände des Polygons (z. B. Ecke über die
 *  gegenüberliegende Wand gezogen)? Benachbarte Wände zählen nicht. */
export function polygonSelfIntersects(points) {
  const n = points.length;
  const side = (a, b, c) => Math.sign((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x));
  for (let i = 0; i < n; i += 1) {
    for (let j = i + 2; j < n; j += 1) {
      if (i === 0 && j === n - 1) continue;  // schließende Wand grenzt an die erste
      const [a, b, c, d] = [points[i], points[i + 1], points[j], points[(j + 1) % n]];
      if (side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0) return true;
    }
  }
  return false;
}

/** Kreuzen sich die Umrisse zweier Polygone (Berührung zählt nicht)? */
export function outlinesCross(a, b) {
  const side = (p, q, r) => Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
  return a.some((p, i) => {
    const q = a[(i + 1) % a.length];
    return b.some((r, j) => {
      const s = b[(j + 1) % b.length];
      return side(p, q, r) * side(p, q, s) < 0 && side(r, s, p) * side(r, s, q) < 0;
    });
  });
}

/** Überlagern sich zwei Polygone (beliebige Form)? Berührung an Kanten oder
 *  Ecken zählt nicht; exakt gleiche Polygone vorher leicht verkleinern. */
export function polygonsOverlap(a, b) {
  const range = (points, key) => [Math.min(...points.map((p) => p[key])), Math.max(...points.map((p) => p[key]))];
  for (const key of ["x", "y"]) {
    const [minA, maxA] = range(a, key);
    const [minB, maxB] = range(b, key);
    if (maxA <= minB || maxB <= minA) return false;
  }
  return a.some((p) => pointInPolygon(p.x, p.y, b)) || b.some((p) => pointInPolygon(p.x, p.y, a))
    || outlinesCross(a, b);
}

/** Schnittpunkt zweier Geraden (je Punkt + Richtung); null bei (fast) parallelen. */
export function lineIntersection(p, u, q, v) {
  const det = u.x * v.y - u.y * v.x;
  if (Math.abs(det) < 1e-3 * Math.hypot(u.x, u.y) * Math.hypot(v.x, v.y)) return null;
  const t = ((q.x - p.x) * v.y - (q.y - p.y) * v.x) / det;
  return { x: p.x + u.x * t, y: p.y + u.y * t };
}

export const midPt = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

export const unitVec = (dx, dy) => {
  const len = Math.hypot(dx, dy) || 1;
  return { x: dx / len, y: dy / len };
};

/** Punkt p um len in Richtung d verschieben (gerundet). */
export const movePt = (p, d, len) => ({ x: Math.round(p.x + d.x * len), y: Math.round(p.y + d.y * len) });

/** Schwerpunkt (Mittel der Eckpunkte). */
export function quadCentroid(quad) {
  return {
    x: quad.reduce((s, p) => s + p.x, 0) / quad.length,
    y: quad.reduce((s, p) => s + p.y, 0) / quad.length,
  };
}

/** Umlaufrichtung des Polygons (Vorzeichen der Schuhbandformel). */
export function polygonWinding(points) {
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
export function signedCornerAngle(points, index) {
  const n = points.length;
  const p = points[index];
  const prev = points[(index + n - 1) % n];
  const next = points[(index + 1) % n];
  const u = { x: prev.x - p.x, y: prev.y - p.y };
  const v = { x: next.x - p.x, y: next.y - p.y };
  return (Math.atan2(u.x * v.y - u.y * v.x, u.x * v.x + u.y * v.y) * 180) / Math.PI;
}

/** Innenwinkel (0–360°) an einer Zimmerecke, unabhängig von der Umlaufrichtung. */
export function cornerInteriorAngle(points, index) {
  const w = polygonWinding(points);
  return (((360 - w * signedCornerAngle(points, index)) % 360) + 360) % 360;
}

/** Außenrand zu einem (geschlossenen) Umriss-Polygon: jede Kante um halfWall
 *  nach außen versetzt, Ecken gemitert. */
export function outerOutline(corners, halfWall) {
  let area = 0;
  for (let i = 0; i < corners.length; i += 1) {
    const a = corners[i];
    const b = corners[(i + 1) % corners.length];
    area += a.x * b.y - b.x * a.y;
  }
  const sign = area > 0 ? 1 : -1;  // Normale zeigt nach außen (y wächst nach unten)
  const normals = corners.map((a, i) => {
    const b = corners[(i + 1) % corners.length];
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    return { x: (sign * (b.y - a.y)) / len, y: (sign * (a.x - b.x)) / len };
  });
  return corners.map((c, i) => {
    const n1 = normals[(i - 1 + corners.length) % corners.length];
    const n2 = normals[i];
    const dot = Math.max(-0.9, n1.x * n2.x + n1.y * n2.y);
    const f = halfWall / (1 + dot);
    return { x: c.x + f * (n1.x + n2.x), y: c.y + f * (n1.y + n2.y) };
  });
}

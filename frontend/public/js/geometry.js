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

/** Eck-Punkte eines (ggf. rotierten) Rechteck-Objekts (Tisch, Schrank …). */
export function rotatedCorners(item) {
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
      if (maxA <= minB + 1 || maxB <= minA + 1) return false;
    }
  }
  return true;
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

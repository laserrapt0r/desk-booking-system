/* Gemeinsames SVG-Rendering für Buchungsplan und Editor:
   Zimmer, Wände, Gänge (Polylinien, auch ums Eck), Türen, Fenster, Schränke,
   Beschriftungen sowie Schreibtische mit Monitoren und Höhenverstellbar-Icon. */

import { fmtNumber } from "./common.js";
import { t } from "./i18n.js";
import { CUSTOM_TYPES, ELEMENT_COLORS, TYPE_LABELS, ROOM_TEXT_DEFAULTS, typeName } from "./object-types.js";
import { PICTOGRAMS } from "./pictograms.js";
import { distanceToOutline, roomCorners, pointInPolygon, polygonInnerPoint, roomPolygon, rotatedAabb } from "./geometry.js";

// Katalogwerte zentral in object-types.js; hier für bestehende Importe weitergereicht
export { ELEMENT_COLORS, TYPE_LABELS, ROOM_TEXT_DEFAULTS, roomPolygon };

export const SVG_NS = "http://www.w3.org/2000/svg";

/** Strichstärke der Zimmerwände (px = cm); auch Basis für das bündige
 *  Andocken im Editor (sichtbarer Außenrand = Umriss + halbe Strichstärke). */
export const ROOM_WALL_STROKE = 8;

/* Schilder als eingebettete Vektorgrafiken. Presentation-Attribute statt style, da die
   strikte CSP Inline-Styles verbietet. Vorlagen von Wikimedia Commons, vereinfacht:
     escape         ISO 7010 E002, MaxxL (gemeinfrei), mit Elementen aus E062, Clemenspool (CC0);
                    Pfeilfeld selbst gezeichnet
     first_aid      ISO 7010 E003, MaxxL/AnonMoos (gemeinfrei)
     fire           ISO 7010 F001, MaxxL (gemeinfrei)
     defibrillator  ISO 7010 E010, M!dgard (CC0)
   Die WC-Schilder sind für dieses Projekt gezeichnet. Links: docs/LIZENZEN.md */
export const RESCUE_SIGNS = {
  ...PICTOGRAMS,
  escape: { viewBox: "0 0 420 200", markup: "<rect x=\"0\" y=\"0\" width=\"200\" height=\"200\" fill=\"#ffffff\"/><rect x=\"5\" y=\"5\" width=\"195\" height=\"190\" fill=\"#237F52\"/><path fill=\"#ffffff\" transform=\"scale(1.889764) translate(-65.6167,-71.9667)\" d=\"m 88.898,80.71 v 60.716 c -6.316,0.482 -10.531,5.635 -10.531,10.315 v 2.469 l 2.469,-0.006 8.062,-0.018 v 12.739 l -6.082,5.985 h 40.129 l 7.432,-7.119 h 9.239 l -7.433,7.119 h 11.456 l 6.082,-5.985 V 125.174 h -10.665 c -0.083,0.001 -0.162,0.004 -0.246,0.004 -0.056,0 -0.083,-0.007 -0.136,-0.008 -0.035,-0.001 -0.069,-0.002 -0.103,-0.004 -1.438,-0.027 -1.75,-0.282 -2.779,-1.31 l -6.241,-7.378 c -1.731,3.786 -3.361,7.004 -5.085,10.66 -0.195,0.374 -0.654,1.213 -0.31,1.867 l 17.153,34.636 -6.293,-0.021 c -3.29,0.073 -4.661,-2.198 -5.818,-4.231 -4.64,-9.352 -9.302,-18.697 -13.949,-28.049 l -0.877,16.643 c -0.23,2.88 -2.176,3.612 -4.726,3.691 l -28.817,0.066 c 0,-3.312 3.282,-7.687 8.627,-7.895 0,0 10.292,0.116 15.673,0.137 0.682,0 0.869,-0.381 0.948,-0.948 0.25,-4.282 0.488,-8.591 0.753,-12.872 0.166,-2.125 0.353,-3.598 0.969,-5.207 2.011,-4.31 4.022,-8.6 6.035,-12.894 l -7.364,-0.086 c -0.193,-0.007 -0.344,0.036 -0.444,0.208 l -5.33,9.338 c -2.198,4.009 -8.138,1.085 -6.148,-3.167 l 6.536,-10.932 c 1.149,-1.709 1.675,-2.299 4.661,-2.392 0,0 13.956,-0.022 20.945,-0.022 v -0.001 c 2.27,-0.05 2.529,0.662 3.614,1.818 2.916,3.598 6.105,7.435 8.95,10.789 0.395,0.474 0.617,0.676 1.558,0.668 1.742,-0.029 3.27,0.002 4.619,0.081 h 4.288 V 80.709 Z m 38.649,8.337 c 4.001,0 7.068,3.075 7.068,7.097 0,4.03 -3.067,7.104 -7.068,7.104 -4,0 -7.075,-3.074 -7.075,-7.104 0,-4.022 3.074,-7.097 7.075,-7.097 z\"/><rect x=\"200\" y=\"0\" width=\"220\" height=\"200\" fill=\"#ffffff\"/><rect x=\"205\" y=\"5\" width=\"210\" height=\"190\" fill=\"#237F52\"/><path fill=\"#ffffff\" d=\"M235 82h82l-46-46h50l64 64-64 64h-50l46-46h-82z\"/>" },
  first_aid: { viewBox: "0 0 200 200", markup: "<rect x=\"0\" y=\"0\" width=\"200\" height=\"200\" fill=\"#ffffff\"/><rect x=\"5\" y=\"5\" width=\"190\" height=\"190\" fill=\"#237F52\"/><rect x=\"75\" y=\"25\" width=\"50\" height=\"150\" fill=\"#ffffff\"/><rect x=\"25\" y=\"75\" width=\"150\" height=\"50\" fill=\"#ffffff\"/>" },
  fire: { viewBox: "0 0 200 200", markup: "<rect x=\"0\" y=\"0\" width=\"200\" height=\"200\" fill=\"#ffffff\"/><path fill=\"#9B2423\" fill-rule=\"evenodd\" d=\"m5.419,5.423,189.16,0,0,189.15-189.16,0,0-189.15z\"/><path fill=\"#ffffff\" d=\"m50,50,0-12-5,0c-16.763,17.711-15,11-15.935,25.799l-6.388,0.024c0.323-24.823-1.677-17.823,21.782-38.958l8.541,0.135v-5h16v6c4.563,0.101,8.964,0.601,13,2v9c-3.045,0.877-6.865,1.305-11,2l-0.208,10.963c10.633,3.325,17.309,7.857,17.208,19.037l-1,111h-54v-111c1.982-15.259,9.445-18.737,17-19z\"/><path fill=\"#ffffff\" d=\"M140.84,85.974c-6.68-14.582-5.84-27.467-15.84-33.587,22.31-2.387,22.11,14.733,34.2,34.732,6.161,10.209,9.296,12.113,19.261,19.134-10.883,1.114-23.49,2.754-37.621-20.278z\"/><path fill=\"#ffffff\" d=\"m178.22,148.83c-10.099,8.964-25.395,7.83-35.73,0.123-9.084-9.199-13.227-19.521-28.507-22.043,24.088-14.798,35.883,7.031,42.401,12.638,8.527,6.854,14.675,6.432,21.836,9.282z\"/><path fill=\"#ffffff\" d=\"m178.54,116.43,0,22.555c-33.72-6.904-47.46-29.05-47.786-53.98,18.753,20.208,21.384,26.81,47.786,31.426z\"/><path fill=\"#ffffff\" d=\"m178.4,180.29c-28.332,0.93-42.124-5.754-47.35-30.64,22.613,15.749,29.453,12.343,46.581,10.089,0.736,6.764,0.769,13.754,0.769,20.551z\"/><path fill=\"#ffffff\" d=\"m177.52,73.365,0.757,21.609c-20.65-11.003-28.25-32.075-21.28-51.974,7.01,16.483,7.135,23.157,20.522,30.365z\"/><rect x=\"40\" y=\"80\" width=\"40\" height=\"25\" fill=\"#9B2423\"/>" },
  defibrillator: { viewBox: "0 0 200 200", markup: "<rect x=\"0\" y=\"0\" width=\"200\" height=\"200\" fill=\"#ffffff\"/><rect x=\"5\" y=\"5\" width=\"190\" height=\"190\" fill=\"#237F52\"/><path fill=\"#ffffff\" d=\"m132.73 36.116h47.168v15.723h-47.168zm15.723-15.723h15.723v47.168h-15.723z\"/><path fill=\"#ffffff\" d=\"m56.258 65.861c-18.603 0.19378-35.268 18.7-30.23 43.116 3.7787 18.7 23.641 42.922 58.231 66.37 34.59-23.544 54.452-47.767 58.231-66.37 5.0383-24.513-11.53-42.922-30.23-43.116-9.5921-0.19378-21.607 4.9414-28.001 17.15-6.3948-12.208-18.409-17.343-28.001-17.15zm42.922 14.824-16.278 33.427h20.638l-36.14 42.05 13.952-32.943h-20.056z\"/>" },
  wc_men: { viewBox: "0 0 200 200", markup: "<rect x=\"4\" y=\"4\" width=\"192\" height=\"192\" rx=\"22\" fill=\"#ffffff\" stroke=\"#000000\" stroke-width=\"8\"/><circle cx=\"100\" cy=\"41\" r=\"15\"/><path d=\"M82 61h36a14 14 0 0 1 14 14v43a6 6 0 0 1-12 0V80h-3v90a7.5 7.5 0 0 1-15 0v-51h-4v51a7.5 7.5 0 0 1-15 0V80h-3v38a6 6 0 0 1-12 0V75a14 14 0 0 1 14-14z\"/>" },
  wc_women: { viewBox: "0 0 200 200", markup: "<rect x=\"4\" y=\"4\" width=\"192\" height=\"192\" rx=\"22\" fill=\"#ffffff\" stroke=\"#000000\" stroke-width=\"8\"/><circle cx=\"100\" cy=\"41\" r=\"15\"/><path d=\"M86 61h28a14 14 0 0 1 13 10l13 42a6 6 0 0 1-11.500 3.5L118 82h-2l17 54h-16v35a7 7 0 0 1-14 0v-35h-6v35a7 7 0 0 1-14 0v-35H67l17-54h-2l-10.5 34.500A6 6 0 0 1 60 113l13-42a14 14 0 0 1 13-10z\"/>" },
  wc_accessible: { viewBox: "0 0 200 200", markup: "<rect x=\"4\" y=\"4\" width=\"192\" height=\"192\" rx=\"22\" fill=\"#ffffff\" stroke=\"#000000\" stroke-width=\"8\"/><circle cx=\"84\" cy=\"38\" r=\"14\"/><g fill=\"none\" stroke=\"#000000\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path stroke-width=\"17\" d=\"M85 66v45h38l20 45\"/><path stroke-width=\"10\" d=\"M88 84h32M143 157l14-6\"/><path stroke-width=\"10\" d=\"M70 96a40 40 0 1 0 56 52\"/></g>" },
};

/** Zeichnung eines Schildtyps für die Legende. */
export function signFor(type) {
  if (!type.startsWith("escape_route_")) return RESCUE_SIGNS[type];
  const { viewBox, markup } = RESCUE_SIGNS.escape;
  return { viewBox, markup: type === "escape_route_left" ? mirroredMarkup(RESCUE_SIGNS.escape) : markup };
}

const mirroredMarkup = ({ viewBox, markup }) => `<g transform="translate(${viewBox.split(" ")[2]},0) scale(-1,1)">${markup}</g>`;

/** Rettungszeichen in die Objektfläche einpassen (Seitenverhältnis bleibt
 *  erhalten); mirrored spiegelt horizontal (Fluchtweg links). */
function rescueSignIcon(element, key, mirrored = false) {
  const group = svgEl("g");
  const sign = RESCUE_SIGNS[key];
  const nested = svgEl("svg", {
    x: element.x, y: element.y, width: element.w, height: element.h,
    viewBox: sign.viewBox, preserveAspectRatio: "xMidYMid meet",
  });
  nested.innerHTML = mirrored ? mirroredMarkup(sign) : sign.markup;
  group.appendChild(nested);
  if (element.text) {
    const label = svgEl("text", {
      x: element.x + element.w / 2, y: element.y - 5, "text-anchor": "middle",
      "font-size": "12", fill: "#334155", "pointer-events": "none",
    });
    label.textContent = element.text;
    group.appendChild(label);
  }
  return group;
}

/* Dusche: weißes Piktogramm (Brausekopf an Wandarm mit Wasserstrahlen)
   auf blauem Quadrat – im Stil der WC-Schilder. */
function showerIcon(element) {
  const group = svgEl("g");
  const s = Math.max(20, Math.min(element.w, element.h));
  const x = element.x + element.w / 2 - s / 2;
  const y = element.y + element.h / 2 - s / 2;
  group.appendChild(svgEl("rect", {
    x, y, width: s, height: s, rx: s * 0.12,
    fill: element.color || "#1d4ed8", stroke: "#ffffff", "stroke-width": "2",
  }));
  // Wandarm mit Bogen zum Brausekopf
  group.appendChild(svgEl("path", {
    d: `M ${x + s * 0.18} ${y + s * 0.20} H ${x + s * 0.46} Q ${x + s * 0.56} ${y + s * 0.20} ${x + s * 0.56} ${y + s * 0.30} V ${y + s * 0.34}`,
    fill: "none", stroke: "#ffffff", "stroke-width": s * 0.07,
    "stroke-linecap": "round", "pointer-events": "none",
  }));
  // Brausekopf (breites, flaches Trapez)
  group.appendChild(svgEl("path", {
    d: `M ${x + s * 0.44} ${y + s * 0.34} H ${x + s * 0.68} L ${x + s * 0.72} ${y + s * 0.44} H ${x + s * 0.40} Z`,
    fill: "#ffffff", "pointer-events": "none",
  }));
  // Wasserstrahlen (leicht auffächernd)
  const jets = [
    [0.46, 0.52, 0.42, 0.80],
    [0.56, 0.52, 0.55, 0.82],
    [0.66, 0.52, 0.68, 0.80],
  ];
  for (const [x1, y1, x2, y2] of jets) {
    group.appendChild(svgEl("line", {
      x1: x + s * x1, y1: y + s * y1, x2: x + s * x2, y2: y + s * y2,
      stroke: "#ffffff", "stroke-width": s * 0.05,
      "stroke-linecap": "round", "stroke-dasharray": `${s * 0.10} ${s * 0.07}`,
      "pointer-events": "none",
    }));
  }
  if (element.text) {
    const label = svgEl("text", {
      x: x + s / 2, y: y - 5, "text-anchor": "middle", "font-size": "12",
      fill: "#334155", "pointer-events": "none",
    });
    label.textContent = element.text;
    group.appendChild(label);
  }
  return group;
}


function svgEl(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}


// Aus der Form abgeleitete Lagen (Beschriftung, Symbole) je Zimmerform merken:
// der Plan wird beim Ziehen mit jedem Bild neu gezeichnet
const shapeCache = new Map();
function cachedForShape(polygon, tag, compute) {
  const key = `${tag}|${polygon.map((p) => `${p.x},${p.y}`).join(";")}`;
  if (!shapeCache.has(key)) {
    if (shapeCache.size > 2000) shapeCache.clear();
    shapeCache.set(key, compute());
  }
  return shapeCache.get(key);
}

// Wandabstand, ab dem das Eckenmittel als Platz für die Beschriftung taugt,
// und Wandabstand, der dem Beschriftungsblock bequem reicht
const LABEL_CLEARANCE = 30;
const LABEL_ROOMY = 50;

/** Mitte eines Polygon-Zimmers für die Beschriftung: das Mittel der Ecken,
 *  solange es mit Abstand zu den Wänden im Zimmer liegt. Bei L-, U- oder
 *  T-Form liegt es außerhalb oder auf einer Wand – dann der innere Punkt mit
 *  dem größten Wandabstand. */
function polygonLabelCenter(polygon) {
  return cachedForShape(polygon, "label", () => {
    const mean = {
      x: polygon.reduce((s, p) => s + p.x, 0) / polygon.length,
      y: polygon.reduce((s, p) => s + p.y, 0) / polygon.length,
    };
    const clearance = pointInPolygon(mean.x, mean.y, polygon) ? distanceToOutline(polygon, mean) : -1;
    if (clearance >= LABEL_CLEARANCE) return mean;
    const inner = polygonInnerPoint(polygon, mean, LABEL_ROOMY);
    // Schmale Zimmer: mehr Abstand als in der Mitte gibt es nirgends
    return !inner || clearance >= inner.dist * 0.9 ? mean : { x: inner.x, y: inner.y };
  });
}

/** Anker des Zimmer-Beschriftungsblocks (Name/Raumnummer/m²):
 *  gespeicherte Position oder automatisch (Rechteck: oben Mitte, Polygon: Mitte im Zimmer). */
export function roomLabelAnchor(element) {
  if (element.label_x != null && element.label_y != null) {
    return { x: element.label_x, y: element.label_y };
  }
  const polygon = roomPolygon(element);
  if (polygon) {
    const center = polygonLabelCenter(polygon);
    return { x: center.x, y: center.y - 10 };
  }
  return { x: element.x + element.w / 2, y: element.y + 24 };
}

/** Höhe des Beschriftungsblocks eines Zimmers (Summe der Zeilenabstände). */
export function roomLabelHeight(element) {
  let height = 0;
  if (element.text) height += roomTextStyle(element, "name").font_size + 3;
  if (element.room_number) height += roomTextStyle(element, "number").font_size + 3;
  if (element.show_area !== false) height += roomTextStyle(element, "area").font_size + 3;
  return height;
}

const ICON_STEP = 26;  // je Symbol 18 px breit + 8 px Abstand

/** Bezugsecke der Zimmer-Symbole (Beamer, Viko): Sie stehen links unterhalb
 *  davon. Rechteck: Ecke oben rechts. Polygon: die Ecke, die der oberen
 *  rechten Ecke des Hüllrechtecks am nächsten liegt und an der die Symbole im
 *  Zimmer Platz haben (bei L-Form oder schräger Wand läge die Ecke des
 *  Hüllrechtecks außerhalb); passt keine, über der Zimmermitte. */
function roomIconOrigin(element, count) {
  const polygon = roomPolygon(element);
  if (!polygon) return { x: element.x + element.w, y: element.y };
  return cachedForShape(polygon, `icons${count}`, () => {
    const topRight = {
      x: Math.max(...polygon.map((p) => p.x)),
      y: Math.min(...polygon.map((p) => p.y)),
    };
    const left = -ICON_STEP * count;
    const fits = (c) => [[left, 12], [left / 2 - 4, 12], [-8, 12], [left, 22], [left / 2 - 4, 22], [-8, 22]]
      .every(([dx, dy]) => pointInPolygon(c.x + dx, c.y + dy, polygon)
        && distanceToOutline(polygon, { x: c.x + dx, y: c.y + dy }) >= ROOM_WALL_STROKE / 2);
    const away = (c) => Math.hypot(c.x - topRight.x, c.y - topRight.y);
    const corner = [...polygon].sort((a, b) => away(a) - away(b)).find(fits);
    if (corner) return { x: corner.x, y: corner.y };
    const center = polygonLabelCenter(polygon);
    return { x: center.x - left / 2 + 4, y: center.y - 50 };
  });
}

/** Fläche eines Zimmers in px² – Rechteck oder Polygon (Shoelace-Formel). */
export function roomArea(element) {
  const polygon = roomPolygon(element);
  if (!polygon) return element.w * element.h;
  let sum = 0;
  for (let i = 0; i < polygon.length; i += 1) {
    const a = polygon[i];
    const b = polygon[(i + 1) % polygon.length];
    sum += a.x * b.y - b.x * a.y;
  }
  return Math.abs(sum) / 2;
}

export function corridorPoints(element) {
  // Legacy-Rechteck-Gänge in eine Polylinie umrechnen
  if (element.points?.length >= 2) return element.points;
  return [
    { x: element.x, y: element.y + element.h / 2 },
    { x: element.x + element.w, y: element.y + element.h / 2 },
  ];
}


/** Wirksames Schriftbild einer Zimmer-Textausgabe (Zimmerwert oder Standard). */
export function roomTextStyle(element, key) {
  const d = ROOM_TEXT_DEFAULTS[key];
  const s = element.text_styles?.[key] || {};
  return {
    font_size: Number(s.font_size) || d.font_size,
    color: s.color || d.color,
    bold: s.bold ?? d.bold,
    italic: s.italic ?? d.italic,
  };
}

function roomText(element, key, x, y, content) {
  const style = roomTextStyle(element, key);
  return svgEl("text", {
    x, y, "text-anchor": "middle",
    "font-size": String(style.font_size),
    fill: style.color, "pointer-events": "none",
    ...(style.bold ? { "font-weight": "bold" } : {}),
    ...(style.italic ? { "font-style": "italic" } : {}),
  });
}

/** Anker der frei platzierbaren Element-Beschriftung (Weltkoordinaten). */
export function elementLabelAnchor(element) {
  if (element.label_x != null && element.label_y != null) {
    return { x: element.label_x, y: element.label_y };
  }
  return { x: element.x + element.w / 2, y: element.y - 5 };
}

/* Beschriftung für Objekte (nur wenn Text eingegeben): frei verschiebbar
   (label_x/label_y in Weltkoordinaten – die Objekt-Rotation der Gruppe wird
   neutralisiert) und um label_rotation um den Anker drehbar. */
function elementTextLabel(element, fontSize = 11) {
  if (!element.text) return null;
  const a = elementLabelAnchor(element);
  const cx = element.x + element.w / 2;
  const cy = element.y + element.h / 2;
  const transforms = [];
  if (element.rotation) transforms.push(`rotate(${-element.rotation} ${cx} ${cy})`);
  if (element.label_rotation) transforms.push(`rotate(${element.label_rotation} ${a.x} ${a.y})`);
  const label = svgEl("text", {
    x: a.x, y: a.y, "text-anchor": "middle", "font-size": String(fontSize),
    fill: "#334155", "pointer-events": "none",
    ...(transforms.length ? { transform: transforms.join(" ") } : {}),
  });
  label.textContent = element.text;
  return label;
}

/** Schwarze oder weiße Schrift, je nachdem, was auf der Farbe besser lesbar ist. */
function textColorOn(color) {
  const [r, g, b] = [1, 3, 5].map((i) => (parseInt(color.slice(i, i + 2), 16) / 255) ** 2.2);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 ? "#000000" : "#ffffff";
}

/** Eigene Objektart: ihr Bild, ohne Bild eine Farbfläche mit Namen; gestrichelt, wenn es die Art nicht gibt. */
function customShape(group, element, color) {
  const kind = CUSTOM_TYPES.get(element.type);
  const box = { x: element.x, y: element.y, width: element.w, height: element.h };
  if (kind?.image) {
    group.appendChild(svgEl("rect", { ...box, fill: "#ffffff", "fill-opacity": "0" }));  // Klickfläche auch neben dem Motiv
    group.appendChild(svgEl("image", { ...box, href: kind.image, preserveAspectRatio: "xMidYMid meet", "pointer-events": "none" }));
    const label = elementTextLabel(element, 12);
    if (label) group.appendChild(label);
    return group;
  }
  const fill = kind && /^#[\da-f]{6}$/i.test(color) ? color : "#f1f5f9";
  group.appendChild(svgEl("rect", {
    ...box, rx: "3", fill, stroke: "#374151", "stroke-width": "1.5", ...(kind ? {} : { "stroke-dasharray": "6 4" }),
  }));
  let name = element.text || typeName(element.type);
  const room = (element.w - 6) / 0.58;  // Breite in Zeichen der Schriftgröße 1
  const size = Math.max(5, Math.min(14, element.h * 0.8, room / name.length));
  if (name.length * size > room) name = `${name.slice(0, Math.max(1, Math.floor(room / size) - 1))}…`;
  const text = svgEl("text", {
    x: element.x + element.w / 2, y: element.y + element.h / 2 + size * 0.36, "text-anchor": "middle",
    "font-size": String(size), fill: textColorOn(fill), "pointer-events": "none",
  });
  text.textContent = name;
  group.appendChild(text);
  keepTextReadable(group, 0, true);
  return group;
}

/** Visuelle Darstellung eines Layout-Elements (ohne Interaktion). `desks`: Tische
 *  des Plans, denen automatisch platzierte Zimmer-Beschriftungen ausweichen. */
export function elementShape(element, desks = []) {
  const group = svgEl("g");
  const color = element.color || ELEMENT_COLORS[element.type] || "#e5e7eb";
  const cx = element.x + element.w / 2;
  const cy = element.y + element.h / 2;
  if (element.rotation && element.type !== "corridor" && element.type !== "room") {
    group.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
  }

  if (element.type === "corridor") {
    const corners = element.corners || [];
    if (corners.length >= 3) {
      // Neues Format (ab 0.6): Gangabschnitt als freies Viereck (auch trapezförmig).
      // Ohne Rand gezeichnet, damit angekoppelte Abschnitte nahtlos ineinander übergehen.
      group.appendChild(svgEl("polygon", {
        points: corners.map((p) => `${p.x},${p.y}`).join(" "),
        fill: color, stroke: "none", opacity: "0.9",
      }));
      if (element.text) {
        const mx = corners.reduce((s, p) => s + p.x, 0) / corners.length;
        const my = corners.reduce((s, p) => s + p.y, 0) / corners.length;
        const text = svgEl("text", {
          x: mx, y: my + 5,
          "text-anchor": "middle", "font-size": "15", fill: "#4b5563", "pointer-events": "none",
        });
        text.textContent = element.text;
        group.appendChild(text);
      }
      return group;
    }
    // Altes Format: Mittellinien-Polylinie mit Dicke h
    const pts = corridorPoints(element);
    group.appendChild(svgEl("polyline", {
      points: pts.map((p) => `${p.x},${p.y}`).join(" "),
      fill: "none", stroke: color, "stroke-width": element.h || 100,
      // Winkel (miter) statt Bogen: Gänge gehen an den Ecken bis an die Wand ins Eck
      "stroke-linejoin": "miter", "stroke-miterlimit": "10",
      "stroke-linecap": "butt", opacity: "0.9",
    }));
    if (element.text) {
      const mid = pts[Math.floor((pts.length - 1) / 2)];
      const text = svgEl("text", {
        x: (mid.x + pts[Math.min(pts.length - 1, Math.floor(pts.length / 2))].x) / 2,
        y: (mid.y + pts[Math.min(pts.length - 1, Math.floor(pts.length / 2))].y) / 2 + 5,
        "text-anchor": "middle", "font-size": "15", fill: "#4b5563", "pointer-events": "none",
      });
      text.textContent = element.text;
      group.appendChild(text);
    }
    return group;
  }

  if (element.type === "room") {
    // Zimmer: Boden + Wände (dicker Rahmen); mit points als Polygon (z. B. Trapez)
    const polygon = roomPolygon(element);
    if (polygon) {
      group.appendChild(svgEl("polygon", {
        points: polygon.map((p) => `${p.x},${p.y}`).join(" "),
        fill: color, stroke: "#334155", "stroke-width": String(ROOM_WALL_STROKE), "stroke-linejoin": "miter",
      }));
    } else {
      group.appendChild(svgEl("rect", {
        x: element.x, y: element.y, width: element.w, height: element.h,
        fill: color, stroke: "#334155", "stroke-width": String(ROOM_WALL_STROKE),
      }));
    }
    // Beschriftungsblock: frei positionierbar (label_x/label_y) und rotierbar
    // (label_rotation), damit er auch bei gedrehten/L-förmigen Zimmern im
    // Zimmer liegt und mitrotiert
    const anchor = roomLabelAnchor(element);
    const labels = svgEl("g", { class: "text-block", ...(element.label_rotation
      ? { transform: `rotate(${element.label_rotation} ${anchor.x} ${anchor.y})` } : {}) });
    group.appendChild(labels);
    let textY = anchor.y;
    if (element.text) {
      const text = roomText(element, "name", anchor.x, textY);
      text.textContent = element.text;
      labels.appendChild(text);
      textY += roomTextStyle(element, "name").font_size + 3;
    }
    if (element.room_number) {
      // Raumnummer des Zimmers (Raumnummern gehören an Zimmer, nicht an Gänge)
      const nr = roomText(element, "number", anchor.x, textY);
      nr.textContent = t("Raum {number}", { number: element.room_number });
      labels.appendChild(nr);
      textY += roomTextStyle(element, "number").font_size + 3;
    }
    if (element.show_area !== false) {
      // Raumgröße in m² (1 m = 100 px), abschaltbar je Zimmer; Polygone via Shoelace
      const area = Math.round((roomArea(element) / 10000) * 10) / 10;
      const areaText = roomText(element, "area", anchor.x, textY);
      areaText.textContent = `${fmtNumber(area, 1)} m²`;
      labels.appendChild(areaText);
    }
    fitRoomLabel(element, labels, desks);
    const icons = element.viko || element.beamer
      ? roomIconOrigin(element, Number(Boolean(element.viko)) + Number(Boolean(element.beamer))) : null;
    if (element.viko) {
      // Viko-Symbol (Kamera) oben rechts; rückt nach links, wenn auch ein
      // Beamer-Symbol angezeigt wird
      const vx = icons.x - ICON_STEP * (element.beamer ? 2 : 1);
      const vy = icons.y + 12;
      group.appendChild(svgEl("rect", {
        x: vx, y: vy, width: 18, height: 10, rx: "2",
        fill: "#0e7490", "pointer-events": "none",
      }));
      group.appendChild(svgEl("circle", {
        cx: vx + 6, cy: vy + 5, r: "3", fill: "#ffffff", "pointer-events": "none",
      }));
      group.appendChild(svgEl("circle", {
        cx: vx + 6, cy: vy + 5, r: "1.4", fill: "#0e7490", "pointer-events": "none",
      }));
      group.appendChild(svgEl("path", {
        d: `M ${vx + 11} ${vy + 3.5} L ${vx + 15} ${vy + 1.5} V ${vy + 8.5} L ${vx + 11} ${vy + 6.5} Z`,
        fill: "#ffffff", "pointer-events": "none",
      }));
    }
    if (element.beamer) {
      // Beamer-Symbol oben rechts im Zimmer
      const bx = icons.x - ICON_STEP;
      const by = icons.y + 12;
      group.appendChild(svgEl("rect", {
        x: bx, y: by, width: 18, height: 10, rx: "2",
        fill: "#334155", "pointer-events": "none",
      }));
      group.appendChild(svgEl("circle", {
        cx: bx + 13, cy: by + 5, r: "3", fill: "#fbbf24", "pointer-events": "none",
      }));
    }
    if (icons) {  // nur der erste <title> einer Gruppe zählt
      const title = svgEl("title", {});
      title.textContent = [element.viko && t("Viko-Anlage vorhanden"), element.beamer && t("Beamer vorhanden")].filter(Boolean).join(", ");
      group.appendChild(title);
    }
    return group;
  }

  if (element.type.startsWith("custom:")) return customShape(group, element, color);

  if (element.type in PICTOGRAMS) {
    group.removeAttribute("transform");
    const icon = rescueSignIcon(element, element.type);
    if (element.rotation) icon.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
    return icon;
  }

  if (element.type === "fire_extinguisher" || element.type === "defibrillator"
      || element.type === "first_aid") {
    const key = element.type === "fire_extinguisher" ? "fire" : element.type;
    const icon = rescueSignIcon(element, key);
    if (element.rotation) {
      icon.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
    }
    return icon;
  }

  if (element.type === "server") {
    // Serverschrank: dunkles Rack mit Einschüben und LEDs
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#0f172a", "stroke-width": "2", rx: "3",
    }));
    const slots = Math.max(2, Math.floor(element.h / 16));
    for (let i = 1; i < slots; i += 1) {
      const sy = element.y + (element.h / slots) * i;
      group.appendChild(svgEl("line", {
        x1: element.x + 3, y1: sy, x2: element.x + element.w - 3, y2: sy,
        stroke: "#475569", "stroke-width": "1", "pointer-events": "none",
      }));
      group.appendChild(svgEl("circle", {
        cx: element.x + element.w - 8, cy: sy - 5, r: "2",
        fill: i % 2 ? "#22c55e" : "#f59e0b", "pointer-events": "none",
      }));
    }
    const label = svgEl("text", {
      x: cx, y: element.y - 5, "text-anchor": "middle", "font-size": "11",
      fill: "#334155", "pointer-events": "none",
    });
    label.textContent = element.text || t("Server");
    group.appendChild(label);
    return group;
  }

  if (element.type === "copier") {
    // Kopierer: Korpus mit Ablage und Bedienfeld
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#374151", "stroke-width": "2", rx: "4",
    }));
    group.appendChild(svgEl("rect", {
      x: element.x + element.w * 0.15, y: element.y - 5, width: element.w * 0.7, height: 6,
      fill: "#e5e7eb", stroke: "#374151", "stroke-width": "1", "pointer-events": "none",
    }));
    group.appendChild(svgEl("rect", {
      x: element.x + element.w - 16, y: element.y + 4, width: 10, height: 6, rx: "1",
      fill: "#93c5fd", "pointer-events": "none",
    }));
    if (element.text) {
      const label = svgEl("text", {
        x: cx, y: cy + 5, "text-anchor": "middle", "font-size": "11",
        fill: "#ffffff", "pointer-events": "none",
      });
      label.textContent = element.text;
      group.appendChild(label);
    }
    return group;
  }

  if (element.type === "supply_cabinet") {
    // Büromittelschrank: Schrank mit zwei Türen und Griffen
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#374151", "stroke-width": "2", rx: "2",
    }));
    group.appendChild(svgEl("line", {
      x1: cx, y1: element.y + 2, x2: cx, y2: element.y + element.h - 2,
      stroke: "#374151", "stroke-width": "1.5", "pointer-events": "none",
    }));
    for (const gx of [cx - 6, cx + 6]) {
      group.appendChild(svgEl("circle", {
        cx: gx, cy, r: "2", fill: "#1f2937", "pointer-events": "none",
      }));
    }
    const label = elementTextLabel(element);
    if (label) group.appendChild(label);
    return group;
  }

  if (element.type === "stairs") {
    // Treppenhaus: Rahmen mit Stufenlinien
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#334155", "stroke-width": "4",
    }));
    const steps = Math.max(3, Math.floor(element.h / 22));
    for (let i = 1; i < steps; i += 1) {
      const sy = element.y + (element.h / steps) * i;
      group.appendChild(svgEl("line", {
        x1: element.x + 4, y1: sy, x2: element.x + element.w - 4, y2: sy,
        stroke: "#64748b", "stroke-width": "2", "pointer-events": "none",
      }));
    }
    // Mittiger Richtungspfeil (rauf/runter) statt Beschriftung "Treppenhaus"
    const down = element.direction === "down";
    const pad = Math.min(element.h * 0.18, 22);
    const topY = element.y + pad;
    const botY = element.y + element.h - pad;
    const tipY = down ? botY : topY;
    const tailY = down ? topY : botY;
    const head = Math.max(8, Math.min(element.w, element.h) * 0.16);
    group.appendChild(svgEl("line", {
      x1: cx, y1: tailY, x2: cx, y2: tipY,
      stroke: "#1e293b", "stroke-width": "3.5", "pointer-events": "none",
    }));
    group.appendChild(svgEl("polyline", {
      points: `${cx - head},${tipY + (down ? -head : head)} ${cx},${tipY} ${cx + head},${tipY + (down ? -head : head)}`,
      fill: "none", stroke: "#1e293b", "stroke-width": "3.5",
      "stroke-linejoin": "round", "stroke-linecap": "round", "pointer-events": "none",
    }));
    if (element.text) {
      const text = svgEl("text", {
        x: cx, y: element.y - 6, "text-anchor": "middle", "font-size": "13",
        fill: "#334155", "pointer-events": "none",
      });
      text.textContent = element.text;
      group.appendChild(text);
    }
    return group;
  }

  if (element.type === "elevator") {
    // Aufzug: Schacht mit gekreuzten Diagonalen (Grundriss-Symbol) und Tür unten
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#334155", "stroke-width": "4",
    }));
    const corners = [[element.x, element.y], [element.x + element.w, element.y + element.h],
      [element.x + element.w, element.y], [element.x, element.y + element.h]];
    for (const [[x1, y1], [x2, y2]] of [[corners[0], corners[1]], [corners[2], corners[3]]]) {
      group.appendChild(svgEl("line", {
        x1, y1, x2, y2, stroke: "#64748b", "stroke-width": "2", "pointer-events": "none",
      }));
    }
    group.appendChild(svgEl("line", {
      x1: cx - element.w * 0.3, y1: element.y + element.h, x2: cx + element.w * 0.3, y2: element.y + element.h,
      stroke: "#f8fafc", "stroke-width": "3", "pointer-events": "none",
    }));
    if (element.text) {
      const text = svgEl("text", {
        x: cx, y: element.y - 6, "text-anchor": "middle", "font-size": "13",
        fill: "#334155", "pointer-events": "none",
      });
      text.textContent = element.text;
      group.appendChild(text);
    }
    return group;
  }

  if (element.type === "locker") {
    // Spind-Schrank: Rahmen mit einzelnen Fächern
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      fill: color, stroke: "#334155", "stroke-width": "2", rx: "2",
    }));
    const compartments = Math.max(2, Math.round(element.w / 30));
    for (let i = 1; i < compartments; i += 1) {
      const lx = element.x + (element.w / compartments) * i;
      group.appendChild(svgEl("line", {
        x1: lx, y1: element.y + 2, x2: lx, y2: element.y + element.h - 2,
        stroke: "#334155", "stroke-width": "1.5", "pointer-events": "none",
      }));
    }
    const lockerLabel = elementTextLabel(element, 12);
    if (lockerLabel) group.appendChild(lockerLabel);
    return group;
  }

  if (element.type === "wc_women" || element.type === "wc_men"
      || element.type === "wc_accessible") {
    // WC-Schilder (schwarz auf weißem Grund, abgerundeter Rahmen)
    const icon = rescueSignIcon(element, element.type);
    if (element.rotation) {
      icon.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
    }
    return icon;
  }
  if (element.type === "shower") {
    const icon = showerIcon(element);
    if (element.rotation) {
      icon.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
    }
    return icon;
  }
  if (element.type === "viko_system") {
    // Viko-System: Videokonferenz-Bar mit Kameralinse und Lautsprecher-Punkten
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: Math.min(6, element.h / 2), fill: color, stroke: "#334155", "stroke-width": "1.5",
    }));
    const lensR = Math.min(element.h * 0.32, 6);
    group.appendChild(svgEl("circle", {
      cx, cy, r: lensR, fill: "#38bdf8", "pointer-events": "none",
    }));
    group.appendChild(svgEl("circle", {
      cx, cy, r: lensR * 0.45, fill: "#0f172a", "pointer-events": "none",
    }));
    for (const side of [-1, 1]) {
      for (const k of [0.22, 0.32]) {
        group.appendChild(svgEl("circle", {
          cx: cx + side * element.w * k, cy, r: Math.min(element.h * 0.12, 2),
          fill: "#94a3b8", "pointer-events": "none",
        }));
      }
    }
    if (element.text) {
      const label = svgEl("text", {
        x: cx, y: element.y - 5, "text-anchor": "middle", "font-size": "12",
        fill: "#334155", "pointer-events": "none",
      });
      label.textContent = element.text;
      group.appendChild(label);
    }
    return group;
  }

  if (element.type === "kicker") {
    // Tischkicker: Rahmen, grünes Spielfeld, Mittellinie/-kreis und Stangen
    // (der Rahmen ist die Klickfläche – nur die Deko-Teile sind durchlässig)
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "4", fill: "#92400e",
    }));
    const inset = Math.min(6, element.w * 0.06, element.h * 0.1);
    const fx = element.x + inset;
    const fy = element.y + inset;
    const fw = element.w - inset * 2;
    const fh = element.h - inset * 2;
    group.appendChild(svgEl("rect", {
      x: fx, y: fy, width: fw, height: fh, fill: color, "pointer-events": "none",
    }));
    group.appendChild(svgEl("line", {
      x1: cx, y1: fy, x2: cx, y2: fy + fh,
      stroke: "#ffffff", "stroke-width": "1.5", "pointer-events": "none",
    }));
    group.appendChild(svgEl("circle", {
      cx, cy, r: Math.min(fh * 0.18, 8), fill: "none",
      stroke: "#ffffff", "stroke-width": "1.5", "pointer-events": "none",
    }));
    // Spielstangen mit Figuren-Punkten
    for (const t of [0.2, 0.4, 0.6, 0.8]) {
      const rx2 = fx + fw * t;
      group.appendChild(svgEl("line", {
        x1: rx2, y1: element.y - 3, x2: rx2, y2: element.y + element.h + 3,
        stroke: "#94a3b8", "stroke-width": "2", "pointer-events": "none",
      }));
      for (const p of [0.3, 0.5, 0.7]) {
        group.appendChild(svgEl("circle", {
          cx: rx2, cy: fy + fh * p, r: Math.min(fh * 0.07, 3),
          fill: t < 0.5 ? "#1d4ed8" : "#dc2626", "pointer-events": "none",
        }));
      }
    }
    if (element.text) {
      const label = svgEl("text", {
        x: cx, y: element.y - 8, "text-anchor": "middle", "font-size": "12",
        fill: "#334155", "pointer-events": "none",
      });
      label.textContent = element.text;
      group.appendChild(label);
    }
    return group;
  }

  if (element.type === "escape_route_left" || element.type === "escape_route_right") {
    // Vorlage zeigt nach rechts – für "links" horizontal gespiegelt
    const icon = rescueSignIcon(element, "escape", element.type === "escape_route_left");
    if (element.rotation) {
      icon.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);
    }
    return icon;
  }
  if (element.type === "shredder") {
    // Aktenvernichter: dunkles Gehäuse mit Einwurfschlitz und Papierstreifen
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "5", fill: color, stroke: "#27272a", "stroke-width": "1.5",
    }));
    group.appendChild(svgEl("line", {
      x1: element.x + element.w * 0.18, y1: element.y + element.h * 0.22,
      x2: element.x + element.w * 0.82, y2: element.y + element.h * 0.22,
      stroke: "#fafafa", "stroke-width": "2.5", "pointer-events": "none",
    }));
    for (const fx of [0.3, 0.45, 0.6, 0.7]) {
      group.appendChild(svgEl("line", {
        x1: element.x + element.w * fx, y1: element.y + element.h * 0.38,
        x2: element.x + element.w * fx, y2: element.y + element.h * 0.72,
        stroke: "#a1a1aa", "stroke-width": "1.5", "pointer-events": "none",
      }));
    }
    return group;
  }
  if (element.type === "water_dispenser") {
    // Wasserspender: heller Korpus mit blauer "Flasche"
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "4", fill: color, stroke: "#60a5fa", "stroke-width": "2",
    }));
    group.appendChild(svgEl("circle", {
      cx, cy: element.y + element.h * 0.35, r: Math.min(element.w, element.h) * 0.26,
      fill: "#3b82f6", opacity: "0.85", "pointer-events": "none",
    }));
    return group;
  }
  if (element.type === "kitchen") {
    // Küchenzeile: Arbeitsplatte mit Spüle und zwei Kochfeldern
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "3", fill: color, stroke: "#78716c", "stroke-width": "2",
    }));
    const sinkW = Math.min(element.w * 0.25, 60);
    group.appendChild(svgEl("rect", {
      x: element.x + element.w * 0.08, y: element.y + element.h * 0.22,
      width: sinkW, height: element.h * 0.56, rx: "6",
      fill: "#cbd5e1", stroke: "#64748b", "stroke-width": "1.5", "pointer-events": "none",
    }));
    const hobR = Math.min(element.h * 0.2, 12);
    for (const fx of [0.62, 0.82]) {
      group.appendChild(svgEl("circle", {
        cx: element.x + element.w * fx, cy, r: hobR,
        fill: "#1f2937", "pointer-events": "none",
      }));
    }
    return group;
  }
  if (element.type === "coffee_machine") {
    // Kaffeemaschine: dunkles Gehäuse mit heller Tasse
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "5", fill: color, stroke: "#1c1917", "stroke-width": "1.5",
    }));
    group.appendChild(svgEl("circle", {
      cx, cy: element.y + element.h * 0.62, r: Math.min(element.w, element.h) * 0.22,
      fill: "#fef3c7", stroke: "#92400e", "stroke-width": "1.5", "pointer-events": "none",
    }));
    return group;
  }
  if (element.type === "fridge") {
    // Kühlschrank: heller Korpus mit Türfuge und Griff
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "4", fill: color, stroke: "#475569", "stroke-width": "2",
    }));
    group.appendChild(svgEl("line", {
      x1: element.x, y1: element.y + element.h * 0.33,
      x2: element.x + element.w, y2: element.y + element.h * 0.33,
      stroke: "#94a3b8", "stroke-width": "1.5", "pointer-events": "none",
    }));
    group.appendChild(svgEl("line", {
      x1: element.x + element.w * 0.82, y1: element.y + element.h * 0.08,
      x2: element.x + element.w * 0.82, y2: element.y + element.h * 0.28,
      stroke: "#475569", "stroke-width": "3", "pointer-events": "none",
    }));
    return group;
  }
  if (element.type === "dishwasher") {
    // Spülmaschine: Front mit runder Tür
    group.appendChild(svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h,
      rx: "4", fill: color, stroke: "#64748b", "stroke-width": "2",
    }));
    group.appendChild(svgEl("circle", {
      cx, cy: cy + element.h * 0.06, r: Math.min(element.w, element.h) * 0.3,
      fill: "none", stroke: "#64748b", "stroke-width": "2", "pointer-events": "none",
    }));
    group.appendChild(svgEl("line", {
      x1: element.x + element.w * 0.15, y1: element.y + element.h * 0.14,
      x2: element.x + element.w * 0.85, y2: element.y + element.h * 0.14,
      stroke: "#64748b", "stroke-width": "2", "pointer-events": "none",
    }));
    return group;
  }

  if (element.type !== "label") {
    const rect = svgEl("rect", {
      x: element.x, y: element.y, width: element.w, height: element.h, fill: color,
    });
    if (element.type === "zone") {
      rect.setAttribute("stroke", "#9ca3af");
      rect.setAttribute("stroke-dasharray", "6 4");
      rect.setAttribute("rx", "6");
    }
    if (element.type === "cabinet") {
      rect.setAttribute("stroke", "#374151");
      rect.setAttribute("rx", "3");
    }
    group.appendChild(rect);
  }
  if (element.text) {
    const isLabel = element.type === "label";
    const text = svgEl("text", {
      x: cx, y: cy + 5, "text-anchor": "middle",
      "font-size": String(isLabel ? (element.font_size || 14) : 14),
      fill: isLabel ? color : "#1f2937",
      // Beschriftungen MÜSSEN Zeiger-Ereignisse annehmen – sie bestehen nur
      // aus diesem Text und wären sonst im Editor nicht mehr anklickbar
      ...(isLabel ? {} : { "pointer-events": "none" }),
      ...(isLabel && element.bold ? { "font-weight": "bold" } : {}),
      ...(isLabel && element.italic ? { "font-style": "italic" } : {}),
    });
    text.textContent = element.text;
    group.appendChild(text);
  }
  return group;
}

/** Höhenbereich der Zeilen eines Textblocks {top, bottom}. */
function textExtent(texts) {
  const num = (text, name) => Number(text.getAttribute(name));
  return {
    top: Math.min(...texts.map((text) => num(text, "y") - 0.72 * num(text, "font-size"))),
    bottom: Math.max(...texts.map((text) => num(text, "y"))),
  };
}

/** Platz für einen mittigen Text am Punkt c: doppelter Abstand zur näheren Wand
 *  entlang der Achse ("x" oder "y"); null, wenn c nicht im Zimmer liegt. */
function roomSpan(corners, c, axis) {
  const cross = axis === "x" ? "y" : "x";
  let before = Infinity;
  let after = Infinity;
  corners.forEach((a, i) => {
    const b = corners[(i + 1) % corners.length];
    if ((a[cross] > c[cross]) === (b[cross] > c[cross])) return;
    const hit = a[axis] + ((c[cross] - a[cross]) / (b[cross] - a[cross])) * (b[axis] - a[axis]);
    if (hit < c[axis]) before = Math.min(before, c[axis] - hit);
    else after = Math.min(after, hit - c[axis]);
  });
  return Number.isFinite(before) && Number.isFinite(after) ? 2 * Math.min(before, after) - 14 : null;
}

// Zuletzt gezeichnete Zimmer, deren Beschriftung verschoben gezeichnet ist (hochkant oder wegen Tischen)
const labelShifts = new WeakMap();

/** Wie weit die Beschriftung unter ihrem Ankerpunkt gezeichnet wurde (für den Griff). */
export const roomLabelShift = (element) => labelShifts.get(element) || 0;

const LABEL_GAP = 4;          // Abstand der Beschriftung zu Tischen und Wänden
const LABEL_MIN_SCALE = 0.6;  // kleiner wird sie beim Ausweichen nicht

/** Ausweichlage {y, scale} (y = Mitte des Blocks) für eine mittige Beschriftung, die
 *  Tische verdecken würden: der oberste freie Streifen in voller Größe, sonst der mit
 *  dem meisten Platz. null, wenn nichts im Weg steht oder nirgends genug Platz ist. */
function labelBesideDesks(element, desks, center, width, height) {
  const near = desks.filter((d) => {
    const reach = Math.max(d.w, d.h);
    return Math.abs(d.x + d.w / 2 - center.x) < (width + reach) / 2 + LABEL_GAP
      && d.y + d.h / 2 > element.y - reach && d.y + d.h / 2 < element.y + element.h + reach;
  });
  const blocked = near.map(rotatedAabb)
    .filter(([x0, , x1]) => x0 < center.x + width / 2 && x1 > center.x - width / 2)
    .map(([, y0, , y1]) => [y0 - LABEL_GAP, y1 + LABEL_GAP])
    .sort((a, b) => a[0] - b[0]);
  if (!blocked.some(([top, bottom]) => top < center.y + height / 2 && bottom > center.y - height / 2)) return null;
  const wall = ROOM_WALL_STROKE / 2 + LABEL_GAP;
  const end = element.y + element.h - wall;
  let from = element.y + wall;
  let best = null;
  for (const [top, bottom] of [...blocked, [end, end]]) {
    const to = Math.min(top, end);
    const scale = Math.min(1, (to - from) / height);
    if (scale >= LABEL_MIN_SCALE && scale > (best?.scale ?? 0)) {
      const half = (height * scale) / 2;
      best = { y: Math.max(from + half, Math.min(to - half, center.y)), scale };
    }
    from = Math.max(from, bottom);
  }
  return best;
}

/** Beschriftungsblock einpassen: Tischen ausweichen; in schmalen Zimmern hochkant
 *  stellen, wenn das mehr Platz bietet, sonst verkleinern (höchstens auf 40 %). */
function fitRoomLabel(element, block, desks) {
  labelShifts.delete(element);
  const texts = [...block.children];
  if (!texts.length || element.label_rotation) return;
  const width = Math.max(...texts.map((text) =>
    text.textContent.length * Number(text.getAttribute("font-size")) * (text.getAttribute("font-weight") ? 0.7 : 0.6)));
  const { top, bottom } = textExtent(texts);
  const corners = roomCorners(element);
  const from = { x: Number(texts[0].getAttribute("x")), y: (top + bottom) / 2 };
  const across = roomSpan(corners, from, "x");
  const free = element.label_x == null && !roomPolygon(element);
  if (across === null) return;
  const place = (at, scale, turn = "") => block.setAttribute("transform",
    `translate(${at.x} ${at.y})${turn} scale(${scale}) translate(${-from.x} ${-from.y})`);
  const flat = Math.min(1, across / width);
  if (flat < 1) {
    const to = free ? { x: from.x, y: element.y + element.h / 2 } : from;
    const upright = Math.min(1, (roomSpan(corners, to, "y") ?? 0) / width, (roomSpan(corners, to, "x") ?? 0) / (bottom - top));
    const covered = () => free && flat >= 0.4 && desks.map(rotatedAabb).some(([x0, y0, x1, y1]) =>
      Math.abs((x0 + x1) / 2 - to.x) < (x1 - x0 + (bottom - top) * upright) / 2
      && Math.abs((y0 + y1) / 2 - to.y) < (y1 - y0 + width * upright) / 2);
    if (upright > flat * 1.3 && !covered()) {
      labelShifts.set(element, to.y - from.y);
      place(to, Math.max(0.4, upright), " rotate(-90)");
      return;
    }
  }
  const size = Math.max(0.4, flat);
  const spot = free ? labelBesideDesks(element, desks, from, width * size, (bottom - top) * size) : null;
  if (spot) {
    const anchorY = roomLabelAnchor(element).y;
    labelShifts.set(element, spot.y + (anchorY - from.y) * size * spot.scale - anchorY);
    place({ x: from.x, y: spot.y }, size * spot.scale);
  } else if (flat < 1) place(from, size);
}

/** Dreht Beschriftungen, die durch die gedrehte Ansicht (viewAngle in Grad) auf
 *  dem Kopf stünden, an Ort und Stelle um 180° – mehrzeilige Blöcke als Ganzes.
 *  `always`: auch Texte, die durch die Drehung des Objekts selbst kopfstehen
 *  (Tischnamen gegenüberstehender Tische). */
export function keepTextReadable(shape, viewAngle, always = false) {
  const upsideDown = (degrees) => {
    const d = ((degrees % 360) + 360) % 360;
    return d > 91 && d < 269;
  };
  if (!always && Math.abs(viewAngle) < 1) return;
  for (const node of shape.querySelectorAll(".text-block, text")) {
    const texts = node.localName === "text" ? [node] : [...node.children];
    if (!texts.length || (node.localName === "text" && node.closest(".text-block"))) continue;
    let own = 0;
    for (let n = node; n; n = n === shape ? null : n.parentNode) {
      for (const [, degrees] of (n.getAttribute("transform") || "").matchAll(/rotate\(([-\d.e]+)/g)) own += Number(degrees);
    }
    if (!upsideDown(own + viewAngle) || (!always && upsideDown(own))) continue;
    const { top, bottom } = textExtent(texts);
    node.setAttribute("transform",
      `${node.getAttribute("transform") || ""} rotate(180 ${texts[0].getAttribute("x")} ${(top + bottom) / 2})`.trim());
  }
}

/** Beschreibung der Ausstattung eines Schreibtischs (für aria-Labels). */
export function deskFeatureText(desk) {
  const parts = [];
  const monitors = parseInt(desk.params?.["Anzahl Bildschirme"] || "0", 10);
  if (monitors > 0) parts.push(monitors === 1 ? t("1 Bildschirm") : t("{n} Bildschirme", { n: monitors }));
  const hv = desk.params?.["Höhenverstellbar"];
  if (hv === "true") parts.push(t("höhenverstellbar"));
  else if (hv === "false") parts.push(t("nicht höhenverstellbar"));
  if (desk.params?.["Webcam"] === "true") parts.push(t("Webcam"));
  return parts.join(", ");
}

/** Visuelle Darstellung eines Schreibtischs bzw. Besprechungstischs. */
export function deskVisual(desk, { fill } = {}) {
  const group = svgEl("g");
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  if (desk.rotation) group.setAttribute("transform", `rotate(${desk.rotation} ${cx} ${cy})`);

  const isMeeting = desk.desk_type === "meeting";
  const rect = svgEl("rect", {
    x: desk.x, y: desk.y, width: desk.w, height: desk.h, rx: isMeeting ? "18" : "8",
    fill: fill || desk.color || "#d9c8a9", stroke: "#374151",
    "stroke-width": isMeeting ? "2.5" : "1.5",
  });
  rect.classList.add("desk-rect");
  group.appendChild(rect);

  if (isMeeting) {
    // Besprechungstisch: Stühle rundherum
    const chairs = [
      [cx - desk.w / 4, desk.y - 11], [cx + desk.w / 4, desk.y - 11],
      [cx - desk.w / 4, desk.y + desk.h + 11], [cx + desk.w / 4, desk.y + desk.h + 11],
      [desk.x - 11, cy], [desk.x + desk.w + 11, cy],
    ];
    for (const [chx, chy] of chairs) {
      group.appendChild(svgEl("circle", {
        cx: chx, cy: chy, r: "7", fill: "#94a3b8", "pointer-events": "none",
      }));
    }
  } else {
    // Stuhl
    group.appendChild(svgEl("circle", {
      cx, cy: desk.y + desk.h + 12, r: "8", fill: "#94a3b8", "pointer-events": "none",
    }));
  }

  // Monitore an der Tischoberkante
  const monitors = Math.min(4, parseInt(desk.params?.["Anzahl Bildschirme"] || "0", 10));
  if (monitors > 0) {
    const monitorW = 26;
    const total = monitors * monitorW + (monitors - 1) * 6;
    let mx = cx - total / 2;
    for (let i = 0; i < monitors; i += 1) {
      group.appendChild(svgEl("rect", {
        x: mx, y: desk.y + 5, width: monitorW, height: 9, rx: "2",
        fill: "#1f2937", "pointer-events": "none",
      }));
      group.appendChild(svgEl("rect", {
        x: mx + monitorW / 2 - 2, y: desk.y + 14, width: 4, height: 3,
        fill: "#1f2937", "pointer-events": "none",
      }));
      mx += monitorW + 6;
    }
  }

  // Icon: höhenverstellbar (↕ grün) bzw. nicht höhenverstellbar (↕ grau, durchgestrichen)
  // Webcam-Icon (Linse), wenn das Merkmal gesetzt ist
  if (desk.params?.["Webcam"] === "true") {
    const wx = desk.x + desk.w - 13;
    const wy = desk.y + desk.h - 13;
    group.appendChild(svgEl("circle", {
      cx: wx, cy: wy, r: "9", fill: "#ffffff", stroke: "#0f766e",
      "stroke-width": "1.5", "pointer-events": "none",
    }));
    group.appendChild(svgEl("circle", {
      cx: wx, cy: wy, r: "4.5", fill: "#0f766e", "pointer-events": "none",
    }));
    group.appendChild(svgEl("circle", {
      cx: wx - 1.5, cy: wy - 1.5, r: "1.3", fill: "#99f6e4", "pointer-events": "none",
    }));
  }
  const hv = desk.params?.["Höhenverstellbar"];
  if (hv === "true" || hv === "false") {
    const ix = desk.x + 13;
    const iy = desk.y + desk.h - 13;
    group.appendChild(svgEl("circle", {
      cx: ix, cy: iy, r: "9", fill: "#ffffff", "pointer-events": "none",
      stroke: hv === "true" ? "#166534" : "#9ca3af", "stroke-width": "1.5",
    }));
    const arrow = svgEl("text", {
      x: ix, y: iy + 4.5, "text-anchor": "middle", "font-size": "12", "font-weight": "700",
      fill: hv === "true" ? "#166534" : "#9ca3af", "pointer-events": "none",
    });
    arrow.textContent = "↕";
    group.appendChild(arrow);
    if (hv === "false") {
      group.appendChild(svgEl("line", {
        x1: ix - 6, y1: iy + 6, x2: ix + 6, y2: iy - 6,
        stroke: "#9ca3af", "stroke-width": "1.5", "pointer-events": "none",
      }));
    }
  }
  return group;
}

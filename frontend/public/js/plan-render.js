/* Gemeinsames SVG-Rendering für Buchungsplan und Editor:
   Zimmer, Wände, Gänge (Polylinien, auch ums Eck), Türen, Fenster, Schränke,
   Beschriftungen sowie Schreibtische mit Monitoren und Höhenverstellbar-Icon. */

export const SVG_NS = "http://www.w3.org/2000/svg";

export const ELEMENT_COLORS = {
  room: "#f8fafc", wall: "#334155", corridor: "#e5e7eb", door: "#b45309",
  window: "#7dd3fc", cabinet: "#a16207", locker: "#94a3b8", stairs: "#cbd5e1",
  label: "#374151", zone: "#f1f5f9",
  server: "#1e293b", copier: "#6b7280", supply_cabinet: "#7c6f5a",
  fire_extinguisher: "#dc2626", defibrillator: "#16a34a", first_aid: "#16a34a",
  water_dispenser: "#bfdbfe", kitchen: "#e7e5e4", coffee_machine: "#44403c",
  fridge: "#f1f5f9", dishwasher: "#e2e8f0",
  wc_women: "#1d4ed8", wc_men: "#1d4ed8", shower: "#1d4ed8", shredder: "#52525b",
  escape_route_left: "#15803d", escape_route_right: "#15803d",
};

/** Strichstärke der Zimmerwände (px = cm); auch Basis für das bündige
 *  Andocken im Editor (sichtbarer Außenrand = Umriss + halbe Strichstärke). */
export const ROOM_WALL_STROKE = 8;

export const TYPE_LABELS = {
  room: "Zimmer", wall: "Wand", corridor: "Gangabschnitt", door: "Tür",
  window: "Fenster", cabinet: "Schrank", locker: "Spind-Schrank", stairs: "Treppenhaus",
  label: "Beschriftung", zone: "Zone",
  server: "Server", copier: "Kopierer", supply_cabinet: "Büromittelschrank",
  fire_extinguisher: "Feuerlöscher", defibrillator: "Defibrillator (Defi)",
  first_aid: "Erste-Hilfe-Koffer",
  water_dispenser: "Wasserspender", kitchen: "Küchenzeile",
  coffee_machine: "Kaffeemaschine", fridge: "Kühlschrank", dishwasher: "Spülmaschine",
  wc_women: "Damen-WC", wc_men: "Herren-WC", shower: "Dusche", shredder: "Aktenvernichter",
  escape_route_left: "Fluchtweg links", escape_route_right: "Fluchtweg rechts",
};

/* WC-Piktogramme (in Deutschland übliche Figuren: weiß auf blauem Quadrat) */
/* Fluchtweg-Schild: grünes Rettungszeichen (laufende Figur + Richtungspfeil
   nach links bzw. rechts), weiß auf grünem Grund. */
function escapeRouteIcon(element, right) {
  const group = svgEl("g");
  const { x, y, w, h } = element;
  const dir = right ? 1 : -1;
  group.appendChild(svgEl("rect", {
    x, y, width: w, height: h, rx: Math.min(4, h * 0.15),
    fill: element.color || "#15803d", stroke: "#ffffff", "stroke-width": "1.5",
  }));
  const cy = y + h / 2;
  const sw = h * 0.09;
  // Laufende Figur in der pfeilabgewandten Hälfte
  const fx = x + w / 2 - dir * w * 0.22;
  group.appendChild(svgEl("circle", {
    cx: fx - dir * h * 0.06, cy: y + h * 0.20, r: h * 0.11,
    fill: "#ffffff", "pointer-events": "none",
  }));
  group.appendChild(svgEl("line", {
    x1: fx - dir * h * 0.12, y1: y + h * 0.32, x2: fx + dir * h * 0.06, y2: y + h * 0.56,
    stroke: "#ffffff", "stroke-width": sw * 1.4, "stroke-linecap": "round",
    "pointer-events": "none",
  }));
  for (const [dx2, dy2] of [[0.30, 0.80], [-0.14, 0.86]]) {
    group.appendChild(svgEl("line", {
      x1: fx + dir * h * 0.06, y1: y + h * 0.56,
      x2: fx + dir * h * dx2, y2: y + h * dy2,
      stroke: "#ffffff", "stroke-width": sw, "stroke-linecap": "round",
      "pointer-events": "none",
    }));
  }
  // Richtungspfeil in der Zielhälfte
  const ax1 = x + w / 2 + dir * w * 0.08;
  const ax2 = x + w / 2 + dir * w * 0.40;
  group.appendChild(svgEl("line", {
    x1: ax1, y1: cy, x2: ax2, y2: cy,
    stroke: "#ffffff", "stroke-width": sw * 1.4, "stroke-linecap": "round",
    "pointer-events": "none",
  }));
  group.appendChild(svgEl("polyline", {
    points: `${ax2 - dir * h * 0.2},${cy - h * 0.2} ${ax2},${cy} ${ax2 - dir * h * 0.2},${cy + h * 0.2}`,
    fill: "none", stroke: "#ffffff", "stroke-width": sw * 1.4,
    "stroke-linecap": "round", "stroke-linejoin": "round", "pointer-events": "none",
  }));
  if (element.text) {
    const label = svgEl("text", {
      x: x + w / 2, y: y - 5, "text-anchor": "middle", "font-size": "12",
      fill: "#334155", "pointer-events": "none",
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

function wcIcon(element, female) {
  const group = svgEl("g");
  const s = Math.max(20, Math.min(element.w, element.h));
  const x = element.x + element.w / 2 - s / 2;
  const y = element.y + element.h / 2 - s / 2;
  const cx = x + s / 2;
  group.appendChild(svgEl("rect", {
    x, y, width: s, height: s, rx: s * 0.12,
    fill: element.color || "#1d4ed8", stroke: "#ffffff", "stroke-width": "2",
  }));
  // Kopf
  group.appendChild(svgEl("circle", {
    cx, cy: y + s * 0.22, r: s * 0.10, fill: "#ffffff", "pointer-events": "none",
  }));
  if (female) {
    // Kleid als Dreieck + Beine
    group.appendChild(svgEl("path", {
      d: `M ${cx} ${y + s * 0.34} L ${cx - s * 0.20} ${y + s * 0.68} H ${cx + s * 0.20} Z`,
      fill: "#ffffff", "pointer-events": "none",
    }));
    for (const dx of [-0.07, 0.07]) {
      group.appendChild(svgEl("line", {
        x1: cx + s * dx, y1: y + s * 0.68, x2: cx + s * dx, y2: y + s * 0.86,
        stroke: "#ffffff", "stroke-width": s * 0.07, "pointer-events": "none",
      }));
    }
  } else {
    // Rumpf + Beine
    group.appendChild(svgEl("rect", {
      x: cx - s * 0.13, y: y + s * 0.34, width: s * 0.26, height: s * 0.30,
      rx: s * 0.05, fill: "#ffffff", "pointer-events": "none",
    }));
    for (const dx of [-0.07, 0.07]) {
      group.appendChild(svgEl("line", {
        x1: cx + s * dx, y1: y + s * 0.64, x2: cx + s * dx, y2: y + s * 0.86,
        stroke: "#ffffff", "stroke-width": s * 0.08, "pointer-events": "none",
      }));
    }
  }
  if (element.text) {
    const label = svgEl("text", {
      x: cx, y: y + s + 13, "text-anchor": "middle", "font-size": "11",
      fill: "#334155", "pointer-events": "none",
    });
    label.textContent = element.text;
    group.appendChild(label);
  }
  return group;
}

/* Kleine Sicherheits-/Geräte-Icons (wandmontiert, feste Symbolik) */
function safetyIcon(element, symbol, bg, fg) {
  const group = svgEl("g");
  const cx = element.x + element.w / 2;
  const cy = element.y + element.h / 2;
  const r = Math.max(10, Math.min(element.w, element.h) / 2);
  group.appendChild(svgEl("circle", {
    cx, cy, r, fill: bg, stroke: "#ffffff", "stroke-width": "2",
  }));
  if (symbol === "+") {
    // Kreuz als Grafik statt Textzeichen: Das +-Glyph ist typografisch klein
    // und füllte den Kreis nicht – zwei Balken sind deutlich besser erkennbar
    const arm = r * 0.62;
    const thickness = Math.max(3, r * 0.42);
    for (const [x1, y1, x2, y2] of [[cx - arm, cy, cx + arm, cy], [cx, cy - arm, cx, cy + arm]]) {
      group.appendChild(svgEl("line", {
        x1, y1, x2, y2, stroke: fg, "stroke-width": thickness, "pointer-events": "none",
      }));
    }
  } else {
    const text = svgEl("text", {
      x: cx, y: cy + r * 0.5, "text-anchor": "middle",
      // Symbol füllt den Kreis weitgehend aus (gut erkennbar auch bei kleinem Zoom)
      "font-size": String(r * 1.4), "font-weight": "700", fill: fg, "pointer-events": "none",
    });
    text.textContent = symbol;
    group.appendChild(text);
  }
  if (element.text) {
    const label = svgEl("text", {
      x: cx, y: cy + r + 14, "text-anchor": "middle", "font-size": "11",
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

/** Polygon-Eckpunkte eines Zimmers (null bei klassischem Rechteck). */
export function roomPolygon(element) {
  return element.points?.length >= 3 ? element.points : null;
}

/** Anker des Zimmer-Beschriftungsblocks (Name/Raumnummer/m²):
 *  gespeicherte Position oder automatisch (Rechteck: oben Mitte, Polygon: Schwerpunkt). */
export function roomLabelAnchor(element) {
  if (element.label_x != null && element.label_y != null) {
    return { x: element.label_x, y: element.label_y };
  }
  const polygon = roomPolygon(element);
  if (polygon) {
    return {
      x: polygon.reduce((s, p) => s + p.x, 0) / polygon.length,
      y: polygon.reduce((s, p) => s + p.y, 0) / polygon.length - 10,
    };
  }
  return { x: element.x + element.w / 2, y: element.y + 24 };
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

/** Standard-Schriftbild der drei Zimmer-Textausgaben (Beschriftung,
 *  Raumnummer, Fläche); je Zimmer über element.text_styles übersteuerbar. */
export const ROOM_TEXT_DEFAULTS = {
  name: { font_size: 15, color: "#334155", bold: true, italic: false },
  number: { font_size: 13, color: "#1d4ed8", bold: true, italic: false },
  area: { font_size: 12, color: "#64748b", bold: false, italic: false },
};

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

/** Visuelle Darstellung eines Layout-Elements (ohne Interaktion). */
export function elementShape(element) {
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
          "text-anchor": "middle", "font-size": "15", fill: "#6b7280", "pointer-events": "none",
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
        "text-anchor": "middle", "font-size": "15", fill: "#6b7280", "pointer-events": "none",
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
    const labels = svgEl("g", element.label_rotation
      ? { transform: `rotate(${element.label_rotation} ${anchor.x} ${anchor.y})` } : {});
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
      nr.textContent = `Raum ${element.room_number}`;
      labels.appendChild(nr);
      textY += roomTextStyle(element, "number").font_size + 3;
    }
    if (element.show_area !== false) {
      // Raumgröße in m² (1 m = 100 px), abschaltbar je Zimmer; Polygone via Shoelace
      const area = Math.round((roomArea(element) / 10000) * 10) / 10;
      const areaText = roomText(element, "area", anchor.x, textY);
      areaText.textContent = `${String(area).replace(".", ",")} m²`;
      labels.appendChild(areaText);
    }
    if (element.beamer) {
      // Beamer-Symbol oben rechts im Zimmer
      const bx = element.x + element.w - 26;
      const by = element.y + 12;
      group.appendChild(svgEl("rect", {
        x: bx, y: by, width: 18, height: 10, rx: "2",
        fill: "#334155", "pointer-events": "none",
      }));
      group.appendChild(svgEl("circle", {
        cx: bx + 13, cy: by + 5, r: "3", fill: "#fbbf24", "pointer-events": "none",
      }));
      const title = svgEl("title", {});
      title.textContent = "Beamer vorhanden";
      group.appendChild(title);
    }
    return group;
  }

  if (element.type === "fire_extinguisher") return safetyIcon(element, "F", "#dc2626", "#ffffff");
  if (element.type === "defibrillator") return safetyIcon(element, "⚡", "#16a34a", "#ffffff");
  if (element.type === "first_aid") return safetyIcon(element, "+", "#16a34a", "#ffffff");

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
    label.textContent = element.text || "Server";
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
    const label = svgEl("text", {
      x: cx, y: cy + 5, "text-anchor": "middle", "font-size": "11",
      fill: "#ffffff", "pointer-events": "none",
    });
    label.textContent = element.text || "Kopierer";
    group.appendChild(label);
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

  if (element.type === "wc_women" || element.type === "wc_men") {
    const icon = wcIcon(element, element.type === "wc_women");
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
  if (element.type === "escape_route_left" || element.type === "escape_route_right") {
    const icon = escapeRouteIcon(element, element.type === "escape_route_right");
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

/** Beschreibung der Ausstattung eines Schreibtischs (für aria-Labels). */
export function deskFeatureText(desk) {
  const parts = [];
  const monitors = parseInt(desk.params?.["Anzahl Bildschirme"] || "0", 10);
  if (monitors > 0) parts.push(`${monitors} Bildschirm${monitors > 1 ? "e" : ""}`);
  const hv = desk.params?.["Höhenverstellbar"];
  if (hv === "true") parts.push("höhenverstellbar");
  else if (hv === "false") parts.push("nicht höhenverstellbar");
  if (desk.params?.["Webcam"] === "true") parts.push("Webcam");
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

/** Zoom-Steuerung: verdrahtet +/−/Reset-Buttons und Strg+Mausrad. */
export function setupZoom({ plusBtn, minusBtn, resetBtn, wheelTarget, apply }) {
  let zoom = 1;
  const clamp = (value) => Math.min(4, Math.max(0.25, value));
  const set = (value) => {
    zoom = clamp(value);
    apply(zoom);
  };
  plusBtn?.addEventListener("click", () => set(zoom * 1.25));
  minusBtn?.addEventListener("click", () => set(zoom / 1.25));
  resetBtn?.addEventListener("click", () => set(1));
  wheelTarget?.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    set(zoom * (event.deltaY < 0 ? 1.15 : 1 / 1.15));
  }, { passive: false });
  return { get: () => zoom, set };
}

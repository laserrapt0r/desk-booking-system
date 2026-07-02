/* Grafischer Raumeditor.

   Funktionen:
   - Zimmer (Räume) als Elemente mit Wänden; Maße (Wandlängen) numerisch UND durch
     Ziehen der Wandlinien einstellbar (Snap-in: Raster 10 cm + Kanten anderer Zimmer)
   - Schreibtische/Schränke etc. per Drag & Drop verschieben – nur innerhalb von Zimmern,
     ohne Überlappung anderer Einrichtung
   - Rotationsgriff (Maus) und Größen-Ziehgriff an ausgewählten Objekten
   - Gänge als Polylinien mit verschiebbaren Eckpunkten (können "ums Eck" gehen)
   - Zoom (+/−/100 % und Strg+Mausrad)
   - Monitore und Höhenverstellbar-Icon werden auf Tischen dargestellt
   - Default-Maße neuer Objekte kommen aus der Administration (Einstellungen)

   Maßstab: 1 m = 100 px. Eigenschaften-Panel arbeitet in Metern. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";
import {
  SVG_NS, ELEMENT_COLORS, TYPE_LABELS, elementShape, deskVisual, corridorPoints, setupZoom,
} from "./plan-render.js";

const SCALE = 100;   // px pro Meter
const GRID = 10;     // Raster 10 cm
const EDGE_SNAP = 12; // Snap-in-Toleranz an fremde Zimmerkanten (px)

let roomId = null;
let room = null;
let layout = { width: 1000, height: 600, elements: [] };
let desks = [];
let paramDefs = [];
let roomParams = {};
let adminSettings = {};
let selected = null;   // {kind:"element"|"desk", ref}
let keyCounter = 0;
let dirty = false;
let zoomCtl = null;

const el = (id) => document.getElementById(id);
const status = () => el("page-status");
const toM = (px) => Math.round((px / SCALE) * 100) / 100;
const toPx = (m) => Math.round(m * SCALE);
const snap = (value) => Math.round(value / GRID) * GRID;
const markDirty = () => { dirty = true; };

function typeDefaults(type) {
  const s = adminSettings;
  const sizes = {
    desk: [s["editor.desk_default_w"] || 140, s["editor.desk_default_h"] || 80],
    cabinet: [s["editor.cabinet_default_w"] || 120, s["editor.cabinet_default_h"] || 45],
    room: [s["editor.room_default_w"] || 300, s["editor.room_default_h"] || 400],
    wall: [200, 12], corridor: [300, 100], door: [90, 12], window: [160, 12],
    stairs: [250, 300], label: [160, 30],
  };
  const [w, h] = sizes[type] || [100, 100];
  return { w, h, color: ELEMENT_COLORS[type] || "#e5e7eb" };
}

/* ---------- Platzierungsregeln (Spiegel der Server-Validierung) ---------- */

const roomsOf = () => layout.elements.filter((e) => e.type === "room");

function centerInAnyRoom(x, y, w, h) {
  const cx = x + w / 2;
  const cy = y + h / 2;
  return roomsOf().some((r) => r.x <= cx && cx <= r.x + r.w && r.y <= cy && cy <= r.y + r.h);
}

function rotatedAabb(item) {
  const rad = ((item.rotation || 0) * Math.PI) / 180;
  const cx = item.x + item.w / 2;
  const cy = item.y + item.h / 2;
  const hw = (Math.abs(item.w * Math.cos(rad)) + Math.abs(item.h * Math.sin(rad))) / 2;
  const hh = (Math.abs(item.w * Math.sin(rad)) + Math.abs(item.h * Math.cos(rad))) / 2;
  return [cx - hw, cy - hh, cx + hw, cy + hh];
}

function furnitureItems() {
  return [
    ...desks.filter((d) => d.is_active !== false),
    ...layout.elements.filter((e) => e.type === "cabinet"),
  ];
}

function overlapsOther(item) {
  const a = rotatedAabb(item);
  return furnitureItems().some((other) => {
    if (other === item) return false;
    const b = rotatedAabb(other);
    return a[0] < b[2] - 1 && a[2] > b[0] + 1 && a[1] < b[3] - 1 && a[3] > b[1] + 1;
  });
}

function placementValid(item, kind) {
  if (kind === "desk") {
    return centerInAnyRoom(item.x, item.y, item.w, item.h) && !overlapsOther(item);
  }
  if (item.type === "cabinet") return !overlapsOther(item);
  return true;
}

/* ---------- Rendering ---------- */

function render() {
  const svg = el("editor-svg");
  svg.innerHTML = "";
  svg.setAttribute("viewBox", `0 0 ${layout.width} ${layout.height}`);
  applyZoom();

  const defs = document.createElementNS(SVG_NS, "defs");
  defs.innerHTML = `
    <pattern id="grid" width="${SCALE}" height="${SCALE}" patternUnits="userSpaceOnUse">
      <path d="M ${SCALE} 0 L 0 0 0 ${SCALE}" fill="none" stroke="#e2e8f0" stroke-width="1"/>
    </pattern>`;
  svg.appendChild(defs);
  const bg = document.createElementNS(SVG_NS, "rect");
  bg.setAttribute("width", layout.width);
  bg.setAttribute("height", layout.height);
  bg.setAttribute("fill", "#fafaf9");
  svg.appendChild(bg);
  const grid = document.createElementNS(SVG_NS, "rect");
  grid.setAttribute("width", layout.width);
  grid.setAttribute("height", layout.height);
  grid.setAttribute("fill", "url(#grid)");
  grid.addEventListener("pointerdown", () => select(null));
  svg.appendChild(grid);

  // Reihenfolge: Zimmer → Gänge → sonstige Elemente → Tische
  const order = { room: 0, corridor: 1 };
  const sortedElements = [...layout.elements]
    .sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sortedElements) {
    const shape = elementShape(element);
    makeInteractive(shape, element, "element");
    svg.appendChild(shape);
  }
  for (const desk of desks) {
    const shape = deskVisual(desk, { fill: desk.is_active === false ? "#e5e7eb" : desk.color });
    makeInteractive(shape, desk, "desk");
    svg.appendChild(shape);
  }
  renderHandles(svg);
}

function applyZoom() {
  const svg = el("editor-svg");
  const zoom = zoomCtl ? zoomCtl.get() : 1;
  svg.setAttribute("width", layout.width * zoom);
  svg.setAttribute("height", layout.height * zoom);
  el("zoom-level").textContent = `${Math.round(zoom * 100)} %`;
}

function makeInteractive(shape, item, kind) {
  shape.classList.add("desk-shape");
  shape.setAttribute("tabindex", "0");
  shape.setAttribute("role", "button");
  const label = kind === "desk"
    ? `Schreibtisch ${item.name}`
    : `${TYPE_LABELS[item.type] || item.type}${item.text ? " " + item.text : ""}`;
  shape.setAttribute("aria-label", label);
  if (selected && selected.ref === item) shape.classList.add("el-selected");

  enableMoveDrag(shape, item, kind);
  shape.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? GRID * 5 : GRID;
    let dx = 0;
    let dy = 0;
    if (event.key === "ArrowLeft") dx = -step;
    else if (event.key === "ArrowRight") dx = step;
    else if (event.key === "ArrowUp") dy = -step;
    else if (event.key === "ArrowDown") dy = step;
    else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      select({ kind, ref: item });
      return;
    } else return;
    event.preventDefault();
    moveItem(item, kind, dx, dy);
  });
}

function moveItem(item, kind, dx, dy) {
  if (item.type === "corridor" && item.points?.length) {
    item.points = item.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    markDirty(); render(); renderProps(false);
    return;
  }
  const candidate = { ...item, x: item.x + dx, y: item.y + dy };
  candidate.x = Math.min(Math.max(0, candidate.x), layout.width - item.w);
  candidate.y = Math.min(Math.max(0, candidate.y), layout.height - item.h);
  if (!placementValid(candidate, kind)) return;
  item.x = candidate.x;
  item.y = candidate.y;
  markDirty(); render(); renderProps(false);
}

/* ---------- Drag-Infrastruktur ---------- */

function svgPoint(event) {
  const svg = el("editor-svg");
  const point = svg.createSVGPoint();
  point.x = event.clientX;
  point.y = event.clientY;
  return point.matrixTransform(svg.getScreenCTM().inverse());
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
    select({ kind, ref: item });
    const origin = svgPoint(event);
    if (item.type === "corridor" && item.points?.length) {
      const startPoints = item.points.map((p) => ({ ...p }));
      startDrag(event, (pos) => {
        const dx = snap(pos.x - origin.x);
        const dy = snap(pos.y - origin.y);
        item.points = startPoints.map((p) => ({ x: p.x + dx, y: p.y + dy }));
        markDirty(); render(); renderProps(false);
      });
      return;
    }
    const start = { x: item.x, y: item.y };
    let lastValid = { x: item.x, y: item.y };
    startDrag(event, (pos) => {
      const candidate = { ...item };
      candidate.x = snap(Math.min(Math.max(0, start.x + pos.x - origin.x), layout.width - item.w));
      candidate.y = snap(Math.min(Math.max(0, start.y + pos.y - origin.y), layout.height - item.h));
      const valid = placementValid(candidate, kind);
      if (valid) lastValid = { x: candidate.x, y: candidate.y };
      // Auch ungültige Positionen anzeigen (rot markiert), beim Loslassen zurücksetzen
      item.x = candidate.x;
      item.y = candidate.y;
      item._invalid = !valid;
      markDirty(); render(); renderProps(false);
    }, () => {
      if (item._invalid) {
        item.x = lastValid.x;
        item.y = lastValid.y;
      }
      delete item._invalid;
      render(); renderProps(false);
    });
  });
}

/* ---------- Auswahl-Griffe (Rotation, Größe, Wände, Gang-Eckpunkte) ---------- */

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

function renderHandles(svg) {
  if (!selected) return;
  const item = selected.ref;
  const kind = selected.kind;
  const invalid = item._invalid;

  if (item.type === "corridor" && kind === "element") {
    // Eckpunkt-Griffe der Gang-Polylinie
    corridorPoints(item).forEach((point, index) => {
      const handle = handleCircle(svg, point.x, point.y, `Eckpunkt ${index + 1} verschieben`, "handle vertex");
      handle.addEventListener("pointerdown", (event) => {
        if (!item.points?.length) item.points = corridorPoints(item).map((p) => ({ ...p }));
        startDrag(event, (pos) => {
          item.points[index] = { x: snap(pos.x), y: snap(pos.y) };
          markDirty(); render(); renderProps(false);
        });
      });
    });
    return;
  }

  if (item.type === "room" && kind === "element") {
    // Wand-Griffe: Kanten ziehen mit Snap-in (Raster + Kanten anderer Zimmer)
    const edges = [
      { key: "n", x: item.x + item.w / 2, y: item.y, cursor: "ns-resize" },
      { key: "s", x: item.x + item.w / 2, y: item.y + item.h, cursor: "ns-resize" },
      { key: "w", x: item.x, y: item.y + item.h / 2, cursor: "ew-resize" },
      { key: "e", x: item.x + item.w, y: item.y + item.h / 2, cursor: "ew-resize" },
    ];
    for (const edge of edges) {
      const handle = handleCircle(svg, edge.x, edge.y, "Wand ziehen (rastet an Kanten ein)", "handle edge");
      handle.style.cursor = edge.cursor;
      handle.addEventListener("pointerdown", (event) => {
        startDrag(event, (pos) => {
          dragRoomEdge(item, edge.key, pos);
          markDirty(); render(); renderProps(false);
        });
      });
    }
  }

  const rotatable = kind === "desk" || ["cabinet", "wall", "window", "door", "label", "zone"].includes(item.type);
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
    const handle = handleCircle(svg, hx, hy, "Drehen (rastet alle 15° ein)", "handle rotate");
    handle.addEventListener("pointerdown", (event) => {
      startDrag(event, (pos) => {
        const angle = (Math.atan2(pos.y - cy, pos.x - cx) * 180) / Math.PI + 90;
        const snapped = Math.round(angle / 15) * 15;
        const candidate = { ...item, rotation: ((snapped % 360) + 360) % 360 };
        if (kind === "desk" || item.type === "cabinet") {
          if (!placementValid(candidate, kind)) return;
        }
        item.rotation = candidate.rotation;
        markDirty(); render(); renderProps(false);
      });
    });

    // Größen-Ziehgriff an der Ecke (arbeitet in Objekt-Koordinaten, rotationsbewusst)
    const resize = handleCircle(svg, box[2], box[3], "Größe ändern", "handle resize");
    resize.addEventListener("pointerdown", (event) => {
      const start = svgPoint(event);
      const startW = item.w;
      const startH = item.h;
      const rot = ((item.rotation || 0) * Math.PI) / 180;
      startDrag(event, (pos) => {
        const dx = pos.x - start.x;
        const dy = pos.y - start.y;
        const localDx = dx * Math.cos(rot) + dy * Math.sin(rot);
        const localDy = -dx * Math.sin(rot) + dy * Math.cos(rot);
        const candidate = {
          ...item,
          w: Math.max(GRID * 2, snap(startW + localDx)),
          h: Math.max(GRID, snap(startH + localDy)),
        };
        if ((kind === "desk" || item.type === "cabinet") && !placementValid(candidate, kind)) return;
        item.w = candidate.w;
        item.h = candidate.h;
        markDirty(); render(); renderProps(true);
      });
    });
  }

  // Ungültige Position rot markieren
  if (invalid) {
    const warn = document.createElementNS(SVG_NS, "rect");
    warn.setAttribute("x", box[0]); warn.setAttribute("y", box[1]);
    warn.setAttribute("width", box[2] - box[0]);
    warn.setAttribute("height", box[3] - box[1]);
    warn.setAttribute("class", "invalid-marker");
    svg.appendChild(warn);
  }
}

function dragRoomEdge(item, edgeKey, pos) {
  // Snap: Raster + Kanten anderer Zimmer
  const others = roomsOf().filter((r) => r !== item);
  const snapValue = (value, axis) => {
    let best = snap(value);
    for (const other of others) {
      const candidates = axis === "x" ? [other.x, other.x + other.w] : [other.y, other.y + other.h];
      for (const candidate of candidates) {
        if (Math.abs(value - candidate) <= EDGE_SNAP) best = candidate;
      }
    }
    return best;
  };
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

function select(sel) {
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
    if (hInput) hInput.value = toM(item.h);
    const rotInput = el("prop-rotation");
    if (rotInput) rotInput.value = item.rotation || 0;
    return;
  }

  let html = `<p><strong>${isDesk ? "Schreibtisch" : escapeHtml(TYPE_LABELS[item.type] || item.type)}</strong></p>`;
  if (isDesk) {
    html += `<div class="field"><label for="prop-name">Name</label>
      <input type="text" id="prop-name" value="${escapeHtml(item.name)}" required></div>`;
  } else {
    html += `<div class="field"><label for="prop-text">Beschriftung</label>
      <input type="text" id="prop-text" value="${escapeHtml(item.text || "")}"></div>`;
  }

  if (isCorridor) {
    html += numField("prop-h", "Gangbreite (m)", toM(item.h));
    html += `<p class="hint">Eckpunkte im Plan ziehen, um den Gang zu formen (auch ums Eck).</p>
      <button type="button" class="secondary small" id="prop-add-point">Eckpunkt hinzufügen</button>
      <button type="button" class="secondary small" id="prop-remove-point">Letzten Eckpunkt entfernen</button>`;
  } else {
    html += numField("prop-x", "X-Position (m)", toM(item.x));
    html += numField("prop-y", "Y-Position (m)", toM(item.y));
    html += numField("prop-w", isRoom ? "Wandlänge horizontal (m)" : "Länge (m)", toM(item.w));
    html += numField("prop-h", isRoom ? "Wandlänge vertikal (m)" : "Tiefe (m)", toM(item.h));
    if (!isRoom) html += numField("prop-rotation", "Drehung (Grad)", item.rotation || 0, 15);
  }
  html += `<div class="field"><label for="prop-color">Farbe</label>
    <input type="color" id="prop-color" value="${item.color || "#e5e7eb"}"></div>`;

  if (isDesk) {
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-active" ${item.is_active !== false ? "checked" : ""}>
        <label for="prop-active">Buchbar (aktiv)</label>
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
  html += `<button type="button" class="danger" id="prop-delete">Objekt löschen</button>`;
  form.innerHTML = html;

  const applyChecked = (candidate, kind) => {
    if ((kind === "desk" || candidate.type === "cabinet") && !placementValid(candidate, kind)) {
      showStatus(status(), "Ungültige Position/Größe: Tische müssen in einem Zimmer liegen und dürfen andere Einrichtung nicht überlappen.", "error");
      renderProps();
      return false;
    }
    return true;
  };
  const bind = (id, apply) => {
    el(id)?.addEventListener("change", (event) => {
      const candidate = { ...item };
      apply(candidate, event.target);
      if (!applyChecked(candidate, selected.kind)) return;
      Object.assign(item, candidate);
      markDirty(); render();
    });
  };
  bind("prop-name", (c, input) => { c.name = input.value.trim() || c.name; });
  bind("prop-text", (c, input) => { c.text = input.value; });
  bind("prop-x", (c, input) => { c.x = Math.max(0, toPx(Number(input.value))); });
  bind("prop-y", (c, input) => { c.y = Math.max(0, toPx(Number(input.value))); });
  bind("prop-w", (c, input) => { c.w = Math.max(GRID, toPx(Number(input.value))); });
  bind("prop-h", (c, input) => { c.h = Math.max(GRID, toPx(Number(input.value))); });
  bind("prop-rotation", (c, input) => { c.rotation = Number(input.value) % 360; });
  bind("prop-color", (c, input) => { c.color = input.value; });
  bind("prop-active", (c, input) => { c.is_active = input.checked; });
  for (const input of form.querySelectorAll("[data-param]")) {
    input.addEventListener("change", () => {
      item.params = item.params || {};
      item.params[input.dataset.param] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty(); render();
    });
  }
  el("prop-add-point")?.addEventListener("click", () => {
    if (!item.points?.length) item.points = corridorPoints(item).map((p) => ({ ...p }));
    const last = item.points[item.points.length - 1];
    item.points.push({ x: last.x, y: Math.min(layout.height - GRID, last.y + 100) });
    markDirty(); render();
  });
  el("prop-remove-point")?.addEventListener("click", () => {
    if (item.points?.length > 2) {
      item.points.pop();
      markDirty(); render();
    }
  });
  el("prop-delete").addEventListener("click", () => {
    if (isDesk) {
      if (!confirm(`Schreibtisch '${item.name}' entfernen?`)) return;
      desks = desks.filter((d) => d !== item);
    } else {
      if (isRoom && desks.some((d) => d.is_active !== false &&
          centerInRect(d, item))) {
        showStatus(status(), "In diesem Zimmer stehen noch Schreibtische. Bitte zuerst verschieben oder löschen.", "error");
        return;
      }
      layout.elements = layout.elements.filter((e) => e !== item);
    }
    markDirty();
    select(null);
  });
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
  // Erste freie (nicht überlappende) Position in einem Zimmer suchen
  for (const zimmer of roomsOf()) {
    for (let y = zimmer.y + GRID; y + h < zimmer.y + zimmer.h; y += GRID * 2) {
      for (let x = zimmer.x + GRID; x + w < zimmer.x + zimmer.w; x += GRID * 2) {
        const candidate = { x, y, w, h, rotation: 0, is_active: true };
        if (!overlapsOther(candidate)) return { x, y };
      }
    }
  }
  return null;
}

function addObject(type) {
  const defaults = typeDefaults(type);
  let x = snap(layout.width / 2 - defaults.w / 2);
  let y = snap(layout.height / 2 - defaults.h / 2);

  if (type === "desk" || type === "cabinet") {
    if (!roomsOf().length) {
      showStatus(status(), "Bitte zuerst ein Zimmer anlegen – Einrichtung kann nur in Zimmern platziert werden.", "error");
      return;
    }
    const spot = findFreeSpotInRooms(defaults.w, defaults.h);
    if (!spot) {
      showStatus(status(), "Kein freier Platz in den Zimmern gefunden. Bitte Zimmer vergrößern oder Objekte verschieben.", "error");
      return;
    }
    x = spot.x;
    y = spot.y;
  }

  if (type === "desk") {
    const desk = {
      id: null, name: nextDeskName(), x, y, w: defaults.w, h: defaults.h,
      rotation: 0, color: "#d9c8a9", is_active: true, params: {}, _key: `new-${keyCounter++}`,
    };
    desks.push(desk);
    select({ kind: "desk", ref: desk });
  } else if (type === "corridor") {
    const element = {
      id: `el-${keyCounter++}-${desks.length}-${layout.elements.length}`, type,
      x: 0, y: 0, w: 0, h: defaults.h, rotation: 0, text: "Gang", color: defaults.color,
      points: [{ x, y }, { x: Math.min(layout.width - GRID, x + 300), y }],
    };
    layout.elements.push(element);
    select({ kind: "element", ref: element });
  } else {
    const element = {
      id: `el-${keyCounter++}-${desks.length}-${layout.elements.length}`, type, x, y,
      w: defaults.w, h: defaults.h, rotation: 0,
      text: type === "label" ? "Beschriftung" : (type === "room" ? `Zimmer ${roomsOf().length + 1}` : ""),
      color: defaults.color,
    };
    layout.elements.push(element);
    select({ kind: "element", ref: element });
  }
  markDirty();
}

/* ---------- Speichern & Laden ---------- */

async function save() {
  const button = el("save-btn");
  button.disabled = true;
  try {
    const payload = {
      layout: {
        width: layout.width,
        height: layout.height,
        elements: layout.elements.map(({ _invalid, ...e }) => e),
      },
      desks: desks.map((d) => ({
        id: d.id, name: d.name, x: d.x, y: d.y, w: d.w, h: d.h,
        rotation: d.rotation, color: d.color, is_active: d.is_active !== false,
        params: d.params || {},
      })),
      room_params: roomParams,
    };
    const data = await api(`/api/admin/rooms/${roomId}/layout`, { method: "PUT", body: payload });
    applyRoom(data);
    dirty = false;
    const notices = data.notices?.length ? " " + data.notices.join(" ") : "";
    showStatus(status(), "Raumkonfiguration gespeichert." + notices, "success");
  } catch (err) {
    showStatus(status(), err.message, "error");
  } finally {
    button.disabled = false;
  }
}

function applyRoom(data) {
  room = data;
  layout = data.layout && data.layout.width ? data.layout : { width: 1000, height: 600, elements: [] };
  layout.elements = layout.elements || [];
  desks = (data.desks || []).map((d) => ({ ...d, _key: `d-${d.id}` }));
  roomParams = data.params || {};
  el("editor-title").textContent = `Raumeditor: ${data.name} (${data.room_number})`;
  el("room-length").value = toM(layout.width);
  el("room-width").value = toM(layout.height);
  select(null);
  renderRoomParams();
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

  zoomCtl = setupZoom({
    plusBtn: el("zoom-in"),
    minusBtn: el("zoom-out"),
    resetBtn: el("zoom-reset"),
    wheelTarget: el("editor-svg").parentElement,
    apply: () => applyZoom(),
  });

  applyRoom(await api(`/api/admin/rooms/${roomId}`));

  for (const button of document.querySelectorAll("[data-add]")) {
    button.addEventListener("click", () => addObject(button.dataset.add));
  }
  el("save-btn").addEventListener("click", save);

  const resize = () => {
    layout.width = Math.max(200, toPx(Number(el("room-length").value)));
    layout.height = Math.max(200, toPx(Number(el("room-width").value)));
    markDirty();
    render();
  };
  el("room-length").addEventListener("change", resize);
  el("room-width").addEventListener("change", resize);

  window.addEventListener("beforeunload", (event) => {
    if (dirty) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
}

init().catch((err) => showStatus(status(), err.message, "error"));

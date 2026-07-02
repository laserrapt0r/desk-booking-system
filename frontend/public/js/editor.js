/* Grafischer Raumeditor: Objekte (Schreibtische, Wände, Gänge, Türen, Fenster,
   Schränke, Beschriftungen) platzieren, verschieben, drehen, färben und speichern.
   Maßstab: 1 m = 100 px; Eingaben in den Eigenschaften erfolgen in Metern. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const SCALE = 100; // px pro Meter
const GRID = 10;   // Raster in px (= 10 cm)

const TYPE_DEFAULTS = {
  desk:     { w: 140, h: 80,  color: "#d9c8a9", label: "Schreibtisch" },
  wall:     { w: 200, h: 12,  color: "#4b5563", label: "Wand" },
  corridor: { w: 300, h: 100, color: "#e5e7eb", label: "Gang" },
  door:     { w: 90,  h: 14,  color: "#b45309", label: "Tür" },
  window:   { w: 160, h: 12,  color: "#7dd3fc", label: "Fenster" },
  cabinet:  { w: 120, h: 45,  color: "#a16207", label: "Schrank" },
  label:    { w: 160, h: 30,  color: "#374151", label: "Beschriftung" },
};

let roomId = null;
let room = null;
let layout = { width: 1000, height: 600, elements: [] };
let desks = [];            // {id?, name, x, y, w, h, rotation, color, is_active, params, _key}
let paramDefs = [];
let roomParams = {};
let selected = null;       // {kind: "element"|"desk", ref}
let keyCounter = 0;
let dirty = false;

const el = (id) => document.getElementById(id);
const status = () => el("page-status");
const toM = (px) => Math.round((px / SCALE) * 100) / 100;
const toPx = (m) => Math.round(m * SCALE);
const snap = (v) => Math.round(v / GRID) * GRID;

function markDirty() { dirty = true; }

/* ---------- Rendering ---------- */

function renderGrid(svg) {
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
}

function shapeFor(item, kind) {
  const group = document.createElementNS(SVG_NS, "g");
  group.classList.add("desk-shape");
  const cx = item.x + item.w / 2;
  const cy = item.y + item.h / 2;
  if (item.rotation) group.setAttribute("transform", `rotate(${item.rotation} ${cx} ${cy})`);

  const isLabel = kind === "element" && item.type === "label";
  if (!isLabel) {
    const rect = document.createElementNS(SVG_NS, "rect");
    rect.setAttribute("x", item.x);
    rect.setAttribute("y", item.y);
    rect.setAttribute("width", item.w);
    rect.setAttribute("height", item.h);
    rect.setAttribute("fill", item.color || "#e5e7eb");
    rect.setAttribute("stroke", "#374151");
    rect.setAttribute("stroke-width", "1");
    if (kind === "desk") {
      rect.setAttribute("rx", "8");
      if (item.is_active === false) rect.setAttribute("fill-opacity", "0.35");
    }
    if (kind === "element" && (item.type === "corridor" || item.type === "zone")) {
      rect.setAttribute("stroke-dasharray", "6 4");
      rect.setAttribute("rx", "6");
    }
    group.appendChild(rect);
  }

  const textContent = kind === "desk" ? item.name : (item.text || (isLabel ? "Text" : ""));
  if (textContent) {
    const text = document.createElementNS(SVG_NS, "text");
    text.setAttribute("x", cx);
    text.setAttribute("y", cy + 5);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("font-size", "15");
    text.setAttribute("font-weight", kind === "desk" ? "600" : "400");
    text.setAttribute("fill", isLabel ? (item.color || "#374151") : "#1f2937");
    text.setAttribute("pointer-events", "none");
    text.textContent = textContent;
    group.appendChild(text);
  }

  const isSelected = selected &&
    ((selected.kind === "desk" && kind === "desk" && selected.ref === item) ||
     (selected.kind === "element" && kind === "element" && selected.ref === item));
  if (isSelected) group.classList.add("el-selected");

  group.setAttribute("tabindex", "0");
  group.setAttribute("role", "button");
  group.setAttribute(
    "aria-label",
    kind === "desk"
      ? `Schreibtisch ${item.name}`
      : `${TYPE_DEFAULTS[item.type]?.label || item.type}${item.text ? " " + item.text : ""}`
  );

  enableDrag(group, item, kind);
  group.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? GRID * 5 : GRID;
    let handled = true;
    if (event.key === "ArrowLeft") item.x -= step;
    else if (event.key === "ArrowRight") item.x += step;
    else if (event.key === "ArrowUp") item.y -= step;
    else if (event.key === "ArrowDown") item.y += step;
    else if (event.key === "Enter" || event.key === " ") select({ kind, ref: item });
    else handled = false;
    if (handled) {
      event.preventDefault();
      markDirty();
      render();
      renderProps();
    }
  });
  return group;
}

function render() {
  const svg = el("editor-svg");
  svg.innerHTML = "";
  svg.setAttribute("viewBox", `0 0 ${layout.width} ${layout.height}`);
  svg.setAttribute("width", layout.width);
  svg.setAttribute("height", layout.height);
  renderGrid(svg);
  for (const element of layout.elements) svg.appendChild(shapeFor(element, "element"));
  for (const desk of desks) svg.appendChild(shapeFor(desk, "desk"));
}

/* ---------- Drag & Drop ---------- */

function enableDrag(group, item, kind) {
  let start = null;
  group.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    event.stopPropagation();
    select({ kind, ref: item });
    const svg = el("editor-svg");
    const point = svg.createSVGPoint();
    const toSvg = (evt) => {
      point.x = evt.clientX;
      point.y = evt.clientY;
      return point.matrixTransform(svg.getScreenCTM().inverse());
    };
    const origin = toSvg(event);
    start = { x: item.x, y: item.y, px: origin.x, py: origin.y };
    group.setPointerCapture(event.pointerId);

    const move = (evt) => {
      if (!start) return;
      const pos = toSvg(evt);
      item.x = snap(Math.min(Math.max(0, start.x + pos.x - start.px), layout.width - item.w));
      item.y = snap(Math.min(Math.max(0, start.y + pos.y - start.py), layout.height - item.h));
      markDirty();
      render();
      renderProps(false);
    };
    const up = () => {
      start = null;
      group.removeEventListener("pointermove", move);
      group.removeEventListener("pointerup", up);
    };
    group.addEventListener("pointermove", move);
    group.addEventListener("pointerup", up);
  });
}

/* ---------- Auswahl & Eigenschaften ---------- */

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

  if (!rebuild) {
    // Nur Positionsfelder aktualisieren (während des Ziehens)
    const xInput = el("prop-x"); const yInput = el("prop-y");
    if (xInput) xInput.value = toM(item.x);
    if (yInput) yInput.value = toM(item.y);
    return;
  }

  let html = `<p><strong>${isDesk ? "Schreibtisch" : escapeHtml(TYPE_DEFAULTS[item.type]?.label || item.type)}</strong></p>`;
  if (isDesk) {
    html += `
      <div class="field">
        <label for="prop-name">Name</label>
        <input type="text" id="prop-name" value="${escapeHtml(item.name)}" required>
      </div>`;
  } else {
    html += `
      <div class="field">
        <label for="prop-text">Beschriftung</label>
        <input type="text" id="prop-text" value="${escapeHtml(item.text || "")}">
      </div>`;
  }
  html += numField("prop-x", "X-Position (m)", toM(item.x));
  html += numField("prop-y", "Y-Position (m)", toM(item.y));
  html += numField("prop-w", "Länge (m)", toM(item.w));
  html += numField("prop-h", "Tiefe (m)", toM(item.h));
  html += numField("prop-rotation", "Drehung (Grad)", item.rotation || 0, 15);
  html += `
    <div class="field">
      <label for="prop-color">Farbe</label>
      <input type="color" id="prop-color" value="${item.color || "#e5e7eb"}">
    </div>`;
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
        html += `
          <div class="checkbox-row">
            <input type="checkbox" id="${fieldId}" data-param="${escapeHtml(def.name)}" ${value === "true" ? "checked" : ""}>
            <label for="${fieldId}">${escapeHtml(def.name)}</label>
          </div>`;
      } else {
        html += `
          <div class="field">
            <label for="${fieldId}">${escapeHtml(def.name)}</label>
            <input type="${def.value_type === "int" ? "number" : "text"}" id="${fieldId}"
                   data-param="${escapeHtml(def.name)}" value="${escapeHtml(value)}">
          </div>`;
      }
    }
    html += `</fieldset>`;
  }
  html += `<button type="button" class="danger" id="prop-delete">Objekt löschen</button>`;
  form.innerHTML = html;

  const bind = (id, apply) => {
    const input = el(id);
    if (!input) return;
    input.addEventListener("change", () => { apply(input); markDirty(); render(); });
  };
  bind("prop-name", (input) => { item.name = input.value.trim() || item.name; });
  bind("prop-text", (input) => { item.text = input.value; });
  bind("prop-x", (input) => { item.x = Math.max(0, toPx(Number(input.value))); });
  bind("prop-y", (input) => { item.y = Math.max(0, toPx(Number(input.value))); });
  bind("prop-w", (input) => { item.w = Math.max(GRID, toPx(Number(input.value))); });
  bind("prop-h", (input) => { item.h = Math.max(GRID, toPx(Number(input.value))); });
  bind("prop-rotation", (input) => { item.rotation = Number(input.value) % 360; });
  bind("prop-color", (input) => { item.color = input.value; });
  bind("prop-active", (input) => { item.is_active = input.checked; });
  for (const input of form.querySelectorAll("[data-param]")) {
    input.addEventListener("change", () => {
      item.params = item.params || {};
      item.params[input.dataset.param] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty();
    });
  }
  el("prop-delete").addEventListener("click", () => {
    if (isDesk) {
      if (!confirm(`Schreibtisch '${item.name}' entfernen?`)) return;
      desks = desks.filter((d) => d !== item);
    } else {
      layout.elements = layout.elements.filter((e) => e !== item);
    }
    markDirty();
    select(null);
  });
}

function renderRoomParams() {
  const box = el("room-params");
  const defs = paramDefs.filter((d) => d.applies_to === "room" || d.applies_to === "both");
  if (!defs.length) {
    box.innerHTML = '<p class="hint">Keine Raum-Parameter definiert.</p>';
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
      return `<div class="field">
        <label for="${fieldId}">${escapeHtml(def.name)}</label>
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

function addObject(type) {
  const defaults = TYPE_DEFAULTS[type];
  const x = snap(layout.width / 2 - defaults.w / 2);
  const y = snap(layout.height / 2 - defaults.h / 2);
  if (type === "desk") {
    const desk = {
      id: null, name: nextDeskName(), x, y, w: defaults.w, h: defaults.h,
      rotation: 0, color: defaults.color, is_active: true, params: {}, _key: `new-${keyCounter++}`,
    };
    desks.push(desk);
    select({ kind: "desk", ref: desk });
  } else {
    const element = {
      id: `el-${Date.now()}-${keyCounter++}`, type, x, y,
      w: defaults.w, h: defaults.h, rotation: 0,
      text: type === "label" ? "Beschriftung" : (type === "corridor" ? "Gang" : ""),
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
        elements: layout.elements,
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
    showStatus(status(), "Kein Raum angegeben. Bitte über die Raumliste öffnen.", "error");
    return;
  }
  paramDefs = await api("/api/admin/parameters");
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

/* Buchungsseite: Raumplan (SVG, zoombar) mit Zimmern, Gängen, Monitoren und
   Höhenverstellbar-Icons, durchsuch- und filterbare Schreibtisch-Liste sowie
   Buchungsdialog (Zeitraumwahl) inkl. Buchung für Dritte. */
import { api } from "./api.js";
import { initShell, showStatus, clearStatus, escapeHtml, todayIso, addDaysIso } from "./common.js";
import { elementShape, deskVisual, deskFeatureText, roomPolygon, TYPE_LABELS, RESCUE_SIGNS } from "./plan-render.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const STATE_COLORS = { free: "#bbf7d0", partial: "#fde68a", booked: "#fecaca", assigned: "#ddd6fe", inactive: "#e2e8f0" };
const STATE_LABELS = { free: "frei", partial: "teilweise belegt", booked: "ganztägig belegt", assigned: "fester Arbeitsplatz", inactive: "nicht buchbar" };


let me;
let rooms = [];
let currentRoom = null;
let availability = {};
let selectedDesk = null;
let selectedUser = null;
let planView = null;   // Kamera des Buchungsplans (viewBox {x,y,w,h})
let roomNumbers = [];  // Autocomplete-Quelle

const el = (id) => document.getElementById(id);
const status = () => el("page-status");

/* ---------- Geometrie: Zimmer eines Schreibtischs finden ---------- */

function pointInPolygon(px, py, points) {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i, i += 1) {
    const a = points[i];
    const b = points[j];
    if ((a.y > py) !== (b.y > py) && px < ((b.x - a.x) * (py - a.y)) / (b.y - a.y) + a.x) {
      inside = !inside;
    }
  }
  return inside;
}

function zimmerElements() {
  return (currentRoom?.layout?.elements || []).filter((e) => e.type === "room");
}

function zimmerContaining(cx, cy) {
  return zimmerElements().find((z) => {
    const polygon = roomPolygon(z);
    if (polygon) return pointInPolygon(cx, cy, polygon);
    return z.x <= cx && cx <= z.x + z.w && z.y <= cy && cy <= z.y + z.h;
  });
}

/** Raumnummer (ersatzweise Beschriftung) des Zimmers, in dem ein Tisch steht. */
function deskZimmerLabel(desk) {
  const zimmer = zimmerContaining(desk.x + desk.w / 2, desk.y + desk.h / 2);
  if (!zimmer) return "";
  return (zimmer.room_number || "").trim() || (zimmer.text || "").trim();
}

function settings() { return me.settings; }

/** Zeitraum aus dem Buchungsdialog (dort wird er erst nach Tischwahl festgelegt). */
function dialogInterval() {
  if (el("booking-mode").value === "day") return { fullDay: true };
  return {
    fullDay: false,
    from: Number(el("hour-from").value),
    to: Number(el("hour-to").value),
  };
}

/** Tagesbasierter Zustand eines Schreibtischs für den gewählten Tag:
 *  grün = frei, gelb = teilweise belegt, rot = ganztägig belegt,
 *  lila = fester Arbeitsplatz. */
function deskState(desk) {
  // Deaktivierte Tische werden angezeigt, sind aber nicht buchbar
  if (desk.is_active === false) return "inactive";
  if (desk.assigned_to) return "assigned";
  const bookings = availability.bookings?.[desk.id] || [];
  if (!bookings.length) return "free";
  if (bookings.some((b) => b.is_full_day)) return "booked";
  // rot nur, wenn Stundenbuchungen das gesamte Buchungsfenster lückenlos abdecken
  const cfg = settings();
  const date = el("booking-date").value;
  const windowStart = new Date(`${date}T00:00:00`);
  windowStart.setHours(cfg.day_start, 0, 0, 0);
  const windowEnd = new Date(`${date}T00:00:00`);
  windowEnd.setHours(cfg.day_end, 0, 0, 0);
  const sorted = [...bookings].sort((a, b) => new Date(a.start) - new Date(b.start));
  let cursor = windowStart;
  for (const b of sorted) {
    if (new Date(b.start) > cursor) break;  // Lücke im Tagesverlauf
    const end = new Date(b.end);
    if (end > cursor) cursor = end;
  }
  return cursor >= windowEnd ? "booked" : "partial";
}

/* ---------- Feiertage & Arbeitstag-Vorauswahl ---------- */

let holidayMap = {};

async function loadHolidays() {
  const today = todayIso();
  const end = addDaysIso(today, Math.max(60, settings().horizon_days + 7));
  try {
    const entries = await api(`/api/holidays?start=${today}&end=${end}`);
    holidayMap = Object.fromEntries(entries.map((e) => [e.date, e.name]));
  } catch { holidayMap = {}; }
}

function updateHolidayHint() {
  const hint = el("holiday-hint");
  const name = holidayMap[el("booking-date").value];
  hint.textContent = name ? `Feiertag: ${name} (Buchung trotzdem möglich)` : "";
}

/** Nächster Arbeitstag (Mo–Fr; heute zählt, Feiertage zählen als Arbeitstag). */
function nextWorkingDayIso() {
  let iso = todayIso();
  let day = new Date(iso + "T12:00:00").getDay();
  while (day === 0 || day === 6) {
    iso = addDaysIso(iso, 1);
    day = new Date(iso + "T12:00:00").getDay();
  }
  return iso;
}

/* ---------- Startseite: Heutige Reservierungen & Anwesenheit ---------- */

async function loadTodayBookings() {
  const box = el("today-bookings");
  try {
    const data = await api("/api/bookings/mine");
    const today = todayIso();
    const todays = data.bookings.filter((b) => b.start.slice(0, 10) === today);
    if (!todays.length) {
      box.innerHTML = '<p class="hint">Keine Reservierungen für heute.</p>';
      return;
    }
    box.innerHTML = "";
    const list = document.createElement("ul");
    list.style.paddingLeft = "1.2rem";
    for (const b of todays) {
      const item = document.createElement("li");
      const time = b.is_full_day
        ? "ganzer Tag"
        : `${new Date(b.start).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })}–${new Date(b.end).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr`;
      const forWhom = b.for_me ? "" : ` – für ${escapeHtml(b.booked_for)}`;
      const place = b.zimmer ? `Raum ${escapeHtml(b.zimmer)}` : `Bereich ${escapeHtml(b.room_number)}`;
      item.innerHTML = `${place}, ${escapeHtml(b.desk_name)} (${time})${forWhom} `;
      const release = document.createElement("button");
      release.type = "button";
      release.className = "small danger";
      release.textContent = "Freigeben";
      release.addEventListener("click", async () => {
        if (!confirm(`Reservierung für ${b.desk_name} (${time}) freigeben?`)) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          showStatus(status(), "Die Reservierung wurde freigegeben.", "success");
          await Promise.all([loadTodayBookings(), loadAvailability()]);
        } catch (err) {
          showStatus(status(), err.message, "error");
        }
      });
      item.appendChild(release);
      list.appendChild(item);
    }
    box.appendChild(list);
  } catch (err) {
    box.innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
  }
}

async function loadPresence() {
  try {
    const data = await api("/api/presence");
    const present = data.me.present;
    el("presence-me").textContent = present
      ? `Sie sind als anwesend gebucht${data.me.room_number ? ` (Raum ${data.me.room_number})` : ""}.`
      : "Sie sind aktuell als abwesend gebucht.";
    // Nur die jeweils sinnvolle Aktion anbieten:
    // anwesend buchen nur wenn abwesend, abwesend buchen nur wenn anwesend
    el("presence-in").hidden = present;
    el("presence-room-field").hidden = present;
    el("presence-out").hidden = !present;
    el("presence-count").textContent = String(data.present.length);
    const tbody = el("presence-table").querySelector("tbody");
    tbody.innerHTML = data.present
      .map((p) => `<tr><td>${escapeHtml(p.display_name)}</td><td>${escapeHtml(p.room_number || "–")}</td></tr>`)
      .join("") || '<tr><td colspan="2">Niemand als anwesend gebucht.</td></tr>';
  } catch { /* Anzeige optional */ }
}

async function loadRoomNumbers() {
  try {
    roomNumbers = await api("/api/room-numbers");
  } catch { roomNumbers = []; }
}

/** Eigene Autocomplete-Liste für das Raumnummern-Feld:
 *  Klick ins leere Feld zeigt alle Räume, Tippen filtert. */
function setupRoomAutocomplete() {
  const input = el("presence-room");
  const listEl = el("room-ac-list");

  function renderOptions() {
    const query = input.value.trim().toLowerCase();
    if (!roomNumbers.length) {
      // Keine Datenbasis: erklären statt schweigen
      listEl.innerHTML = '<li class="ac-empty" aria-disabled="true">Keine Raumnummern vorhanden – '
        + "im Raumeditor je Zimmer eine Raumnummer vergeben.</li>";
      listEl.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }
    const matches = roomNumbers.filter((n) => n.toLowerCase().includes(query));
    if (!matches.length) {
      listEl.innerHTML = '<li class="ac-empty" aria-disabled="true">Keine passende Raumnummer.</li>';
      listEl.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }
    listEl.innerHTML = matches
      .map((n) => `<li role="option" tabindex="-1">${escapeHtml(n)}</li>`)
      .join("");
    listEl.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  input.addEventListener("focus", renderOptions);
  input.addEventListener("input", renderOptions);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { listEl.hidden = true; input.setAttribute("aria-expanded", "false"); }
  });
  listEl.addEventListener("mousedown", (event) => {
    // mousedown statt click, damit der Blur des Feldes die Auswahl nicht verhindert
    const li = event.target.closest("li");
    if (!li || li.classList.contains("ac-empty")) return;
    event.preventDefault();
    input.value = li.textContent;
    listEl.hidden = true;
    input.setAttribute("aria-expanded", "false");
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#presence-room-field")) {
      listEl.hidden = true;
      input.setAttribute("aria-expanded", "false");
    }
  });
}

function setupPresence() {
  const presenceStatus = el("presence-status");
  el("presence-in").addEventListener("click", async () => {
    clearStatus(presenceStatus);
    try {
      await api("/api/presence", {
        method: "POST",
        body: { present: true, room_number: el("presence-room").value.trim() },
      });
      el("presence-room").value = "";
      await loadPresence();
    } catch (err) {
      showStatus(presenceStatus, err.message, "error");
    }
  });
  el("presence-out").addEventListener("click", async () => {
    clearStatus(presenceStatus);
    try {
      await api("/api/presence", { method: "POST", body: { present: false } });
      await loadPresence();
    } catch (err) {
      showStatus(presenceStatus, err.message, "error");
    }
  });
}

/* ---------- Raumplan (Kamera: Pan + Zoom) ---------- */

function planLayout() {
  return currentRoom?.layout || { width: 1000, height: 600, elements: [] };
}

function updatePlanView() {
  const svg = el("plan-svg");
  if (!planView) return;
  svg.setAttribute("viewBox", `${planView.x} ${planView.y} ${planView.w} ${planView.h}`);
  const layout = planLayout();
  el("zoom-level").textContent = `${Math.round((layout.width / planView.w) * 100)} %`;
}

function fitPlanView() {
  const layout = planLayout();
  planView = { x: 0, y: 0, w: layout.width, h: layout.height };
  updatePlanView();
}

function zoomPlanAt(point, factor) {
  if (!planView) fitPlanView();
  const layout = planLayout();
  const newW = Math.min(layout.width * 4, Math.max(layout.width / 8, planView.w * factor));
  const scale = newW / planView.w;
  planView.x = point.x - (point.x - planView.x) * scale;
  planView.y = point.y - (point.y - planView.y) * scale;
  planView.w *= scale;
  planView.h *= scale;
  updatePlanView();
}

function planSvgPoint(event) {
  const svg = el("plan-svg");
  const p = svg.createSVGPoint();
  p.x = event.clientX;
  p.y = event.clientY;
  return p.matrixTransform(svg.getScreenCTM().inverse());
}

/** Zentriert den Plan auf ein Zimmer (behält den aktuellen Zoom bei). */
function centerPlanOnZimmer(zimmer) {
  if (!zimmer) return;
  if (!planView) fitPlanView();
  const cx = zimmer.x + zimmer.w / 2;
  const cy = zimmer.y + zimmer.h / 2;
  planView.x = cx - planView.w / 2;
  planView.y = cy - planView.h / 2;
  updatePlanView();
}

/* Tooltip beim Überfahren eines Schreibtischs: wer hat wann gebucht */

let tooltipEl = null;

function deskTooltip() {
  if (!tooltipEl) {
    tooltipEl = document.createElement("div");
    tooltipEl.className = "desk-tooltip";
    tooltipEl.hidden = true;
    tooltipEl.setAttribute("aria-hidden", "true");  // Screenreader nutzen das aria-label des Tischs
    document.body.appendChild(tooltipEl);
  }
  return tooltipEl;
}

function deskTooltipHtml(desk) {
  const state = deskState(desk);
  const lines = [];
  if (state === "inactive") {
    lines.push("Dieser Schreibtisch ist nicht buchbar.");
  } else if (state === "assigned") {
    lines.push(`Fester Arbeitsplatz${desk.assigned_to ? `: ${escapeHtml(desk.assigned_to)}` : ""}`);
  } else {
    const bookings = availability.bookings?.[desk.id] || [];
    if (!bookings.length) {
      lines.push("Keine Buchungen am gewählten Tag.");
    }
    for (const b of bookings) {
      const time = b.is_full_day
        ? "Ganzer Tag"
        : `${new Date(b.start).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })}–${new Date(b.end).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr`;
      // Ist "Buchende anzeigen" deaktiviert, liefert die API keinen Namen
      lines.push(`${time}: ${b.booked_for ? escapeHtml(b.booked_for) : "belegt"}`);
    }
  }
  return `<strong>${escapeHtml(desk.name)}</strong> – ${STATE_LABELS[state]}<br>${lines.join("<br>")}`;
}

function moveDeskTooltip(event) {
  const tip = deskTooltip();
  const pad = 14;
  const rect = tip.getBoundingClientRect();
  let x = event.clientX + pad;
  let y = event.clientY + pad;
  if (x + rect.width > window.innerWidth - 8) x = event.clientX - rect.width - pad;
  if (y + rect.height > window.innerHeight - 8) y = event.clientY - rect.height - pad;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}

function hideDeskTooltip() {
  if (tooltipEl) tooltipEl.hidden = true;
}

/** Zeigt ein Layout-Objekt ein Mouseover? Objekt-Einstellung ("on"/"off")
 *  übersteuert das Standardverhalten aus Administration → Objekte. */
function elementHoverEnabled(element) {
  if (element.hover === "on") return true;
  if (element.hover === "off") return false;
  return Boolean(settings().object_hover?.[element.type]);
}

function attachElementTooltip(shape, element) {
  const label = TYPE_LABELS[element.type] || element.type;
  const text = element.text && element.text !== label
    ? `${escapeHtml(label)} – ${escapeHtml(element.text)}`
    : escapeHtml(label);
  shape.addEventListener("pointerenter", (event) => {
    const tip = deskTooltip();
    tip.innerHTML = text;
    tip.hidden = false;
    moveDeskTooltip(event);
  });
  shape.addEventListener("pointermove", moveDeskTooltip);
  shape.addEventListener("pointerleave", hideDeskTooltip);
}

function renderPlan() {
  const svg = el("plan-svg");
  svg.innerHTML = "";
  if (!currentRoom) return;
  const layout = planLayout();
  if (!planView) fitPlanView();
  else updatePlanView();

  // a11y-Name als aria-label statt <title>-Element: ein <title> erzeugt beim
  // Hovern einen nativen Browser-Tooltip („Raumplan …“), der die eigenen
  // Schreibtisch-/Objekt-Tooltips nach kurzer Zeit überblendet
  svg.setAttribute("aria-label", `Raumplan ${currentRoom.name} (${currentRoom.room_number})`);

  // Boden; das Verschieben (Pan) fängt der pointerdown-Handler des SVG ab
  const floor = document.createElementNS(SVG_NS, "rect");
  floor.setAttribute("x", -10000);
  floor.setAttribute("y", -10000);
  floor.setAttribute("width", 20000 + layout.width);
  floor.setAttribute("height", 20000 + layout.height);
  floor.setAttribute("fill", "#fafaf9");
  floor.classList.add("pan-surface");
  svg.appendChild(floor);

  // Gangabschnitte immer zuunterst, dann Zimmer, dann alles andere
  const order = { corridor: 0, room: 1 };
  const sorted = [...(layout.elements || [])].sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sorted) {
    const shape = elementShape(element);
    if (elementHoverEnabled(element)) attachElementTooltip(shape, element);
    svg.appendChild(shape);
  }

  for (const desk of currentRoom.desks) {
    const state = deskState(desk);
    const bookings = availability.bookings?.[desk.id] || [];
    // Anwählbar nur, wenn buchbar: feste Plätze nie; ganztägig belegte nur,
    // wenn man selbst gebucht hat oder für einen gebucht wurde (zum Stornieren)
    const selectable = state !== "assigned" && state !== "inactive"
      && (state !== "booked" || bookings.some((b) => b.mine));
    const shape = deskVisual(desk, { fill: STATE_COLORS[state] });
    const features = deskFeatureText(desk);
    const baseLabel = `Schreibtisch ${desk.name}, ${STATE_LABELS[state]}${features ? ", " + features : ""}`;
    if (selectable) {
      shape.classList.add("desk-shape");
      shape.setAttribute("tabindex", "0");
      shape.setAttribute("role", "button");
      shape.setAttribute("aria-label", baseLabel);
    } else {
      // Nicht anwählbar: kein Klickziel (Pan funktioniert darüber), nur Anzeige
      shape.setAttribute("role", "img");
      shape.setAttribute("aria-label", `${baseLabel} – nicht anwählbar`);
    }

    const cx = desk.x + desk.w / 2;
    const cy = desk.y + desk.h / 2;
    const name = document.createElementNS("http://www.w3.org/2000/svg", "text");
    name.classList.add("desk-label");
    name.setAttribute("x", cx);
    name.setAttribute("y", cy + 2);
    name.setAttribute("text-anchor", "middle");
    name.textContent = desk.name;
    const stateText = document.createElementNS("http://www.w3.org/2000/svg", "text");
    stateText.classList.add("desk-state");
    stateText.setAttribute("x", cx);
    stateText.setAttribute("y", cy + 18);
    stateText.setAttribute("text-anchor", "middle");
    stateText.textContent = state === "assigned" ? (desk.assigned_to || STATE_LABELS[state]) : STATE_LABELS[state];
    // Texte innerhalb der (ggf. rotierten) Gruppe anhängen, damit sie mitdrehen
    shape.appendChild(name);
    shape.appendChild(stateText);

    if (selectable) {
      const open = () => { hideDeskTooltip(); openDialog(desk); };
      shape.addEventListener("click", open);
      shape.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          open();
        }
      });
    }
    // Tooltip: Buchungen (wer, wann) beim Überfahren mit der Maus
    shape.addEventListener("pointerenter", (event) => {
      const tip = deskTooltip();
      tip.innerHTML = deskTooltipHtml(desk);
      tip.hidden = false;
      moveDeskTooltip(event);
    });
    shape.addEventListener("pointermove", moveDeskTooltip);
    shape.addEventListener("pointerleave", hideDeskTooltip);
    svg.appendChild(shape);
  }
}

/** Ansicht verschieben (Pan). Ein reiner Klick auf die Fläche bleibt wirkungslos;
 *  Tische bleiben klickbar, da sie über der Fangfläche liegen. */
function startPlanPan(event) {
  event.preventDefault();
  const svg = el("plan-svg");
  const startView = { ...planView };
  const rect = svg.getBoundingClientRect();
  const unitPerPxX = startView.w / rect.width;
  const unitPerPxY = startView.h / rect.height;
  const startClient = { x: event.clientX, y: event.clientY };
  svg.classList.add("panning");
  const move = (evt) => {
    planView.x = startView.x - (evt.clientX - startClient.x) * unitPerPxX;
    planView.y = startView.y - (evt.clientY - startClient.y) * unitPerPxY;
    updatePlanView();
  };
  const up = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    svg.classList.remove("panning");
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

/* ---------- Listenansicht ---------- */

function paramsText(params) {
  return Object.entries(params || {})
    .map(([k, v]) => `${k}: ${v === "true" ? "ja" : v === "false" ? "nein" : v}`)
    .join(", ") || "–";
}

/** Wechselt zur Planansicht und zentriert das Zimmer des Schreibtischs. */
function showDeskInPlan(desk) {
  setView("plan");
  const zimmer = zimmerContaining(desk.x + desk.w / 2, desk.y + desk.h / 2);
  centerPlanOnZimmer(zimmer);
}

/** Such- und Ausstattungsfilter der Schreibtisch-Liste: Die Suche greift nur
 *  auf Schreibtisch und Raum; die Checkboxen filtern nach Ausstattung.
 *  Raum-Gruppenzeilen bleiben nur sichtbar, solange sie sichtbare Tische haben. */
function applyDeskSearch() {
  const query = el("desk-search").value.trim().toLowerCase();
  const needMin2 = el("filter-min2").checked;
  const needDock = el("filter-dock").checked;
  const needHeight = el("filter-height").checked;
  const needSingle = el("filter-single").checked;
  const needBeamer = el("filter-beamer").checked;
  const needWebcam = el("filter-webcam").checked;
  const rows = el("desk-table").querySelectorAll("tbody tr");
  let visible = 0;
  const groupHasVisible = {};
  rows.forEach((row) => {
    if (row.classList.contains("desk-group")) return;
    const match = (!query || (row.dataset.search || "").includes(query))
      && (!needMin2 || row.dataset.min2 === "1")
      && (!needDock || row.dataset.dock === "1")
      && (!needHeight || row.dataset.height === "1")
      && (!needSingle || row.dataset.single === "1")
      && (!needBeamer || row.dataset.beamer === "1")
      && (!needWebcam || row.dataset.webcam === "1");
    row.hidden = !match;
    if (match) {
      visible += 1;
      groupHasVisible[row.dataset.group] = true;
    }
  });
  rows.forEach((row) => {
    if (row.classList.contains("desk-group")) {
      row.hidden = !groupHasVisible[row.dataset.group];
    }
  });
  el("desk-search-empty").hidden = visible > 0 || rows.length === 0;
}

function renderList() {
  const tbody = el("desk-table").querySelector("tbody");
  tbody.innerHTML = "";
  if (!currentRoom) return;

  // Nach Raum gruppieren; Gruppen aufsteigend nach Raumnummer sortiert,
  // Tische innerhalb der Gruppe aufsteigend nach Name
  const groups = new Map();
  const zimmerOf = new Map();  // Tisch -> Zimmer-Element (für Beamer-Filter)
  for (const desk of currentRoom.desks) {
    const zimmerEl = zimmerContaining(desk.x + desk.w / 2, desk.y + desk.h / 2);
    zimmerOf.set(desk, zimmerEl || null);
    const zimmer = zimmerEl
      ? ((zimmerEl.room_number || "").trim() || (zimmerEl.text || "").trim()) : "";
    if (!groups.has(zimmer)) groups.set(zimmer, []);
    groups.get(zimmer).push(desk);
  }
  const sortedGroups = [...groups.keys()].sort((a, b) => {
    if (!a) return 1;   // Tische ohne Zimmer ("Raum –") ans Ende
    if (!b) return -1;
    return a.localeCompare(b, "de", { numeric: true });
  });

  for (const zimmer of sortedGroups) {
    const groupRow = document.createElement("tr");
    groupRow.className = "desk-group";
    groupRow.dataset.group = zimmer;
    groupRow.innerHTML = `<th scope="colgroup" colspan="5">Raum ${escapeHtml(zimmer || "–")}</th>`;
    tbody.appendChild(groupRow);

    const desks = groups.get(zimmer)
      .sort((a, b) => a.name.localeCompare(b.name, "de", { numeric: true }));
    for (const desk of desks) {
      const state = deskState(desk);
      const stateLabel = state === "assigned" && desk.assigned_to
        ? `fest: ${desk.assigned_to}` : STATE_LABELS[state];
      const badge = state === "free" ? "green"
        : state === "partial" || state === "inactive" ? "gray"
        : state === "assigned" ? "blue" : "red";
      const typeHint = desk.desk_type === "meeting" ? " (Besprechungstisch)" : "";
      const row = document.createElement("tr");
      row.innerHTML = `
        <th scope="row">${escapeHtml(desk.name)}${typeHint}</th>
        <td>${escapeHtml(zimmer || "–")}</td>
        <td>${escapeHtml(paramsText(desk.params))}</td>
        <td><span class="badge ${badge}">${escapeHtml(stateLabel)}</span></td>
        <td></td>`;
      // Suchtext (nur Schreibtisch + Raum) und Ausstattungs-Flags für die Filter
      const params = desk.params || {};
      row.dataset.group = zimmer;
      row.dataset.search = `${desk.name} ${zimmer}`.toLowerCase();
      row.dataset.min2 = Number(params["Anzahl Bildschirme"] || 0) >= 2 ? "1" : "0";
      row.dataset.dock = params["Dockingstation"] === "true" ? "1" : "0";
      row.dataset.height = params["Höhenverstellbar"] === "true" ? "1" : "0";
      // Einzelbüro: der Tisch steht alleine in seinem Zimmer
      row.dataset.single = zimmer && groups.get(zimmer).length === 1 ? "1" : "0";
      // Beamer: Eigenschaft des Zimmers, in dem der Tisch steht
      row.dataset.beamer = zimmerOf.get(desk)?.beamer ? "1" : "0";
      row.dataset.webcam = params["Webcam"] === "true" ? "1" : "0";
      const actions = row.lastElementChild;
      if (state !== "inactive") {
        // Nicht buchbare Tische: kein Buchen-Knopf (nur Anzeige + "Zum Raumplan")
        const details = document.createElement("button");
        details.type = "button";
        details.className = "small";
        details.textContent = "Details / Buchen";
        details.addEventListener("click", () => openDialog(desk));
        actions.append(details);
      }
      const toPlan = document.createElement("button");
      toPlan.type = "button";
      toPlan.className = "small secondary";
      toPlan.style.marginLeft = "0.3rem";
      toPlan.textContent = "Zum Raumplan";
      toPlan.addEventListener("click", () => showDeskInPlan(desk));
      actions.append(toPlan);
      tbody.appendChild(row);
    }
  }
  applyDeskSearch();
}

/* ---------- Daten laden / Navigation ---------- */

/** Legenden-Symbole für Sicherheits-Schilder aus den ECHTEN Piktogrammen des
 *  Plans befüllen (RESCUE_SIGNS), damit Legende und Plan identisch aussehen. */
function fillLegendSigns() {
  document.querySelectorAll("#symbol-legend svg[data-sign]").forEach((svg) => {
    const sign = RESCUE_SIGNS[svg.dataset.sign];
    if (!sign) return;
    svg.setAttribute("viewBox", sign.viewBox);
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    svg.innerHTML = sign.markup;
  });
}

/** Symbol-Legende: nur Symbole zeigen, die im angezeigten Bereich vorkommen. */
function updateSymbolLegend() {
  const elements = currentRoom?.layout?.elements || [];
  const desks = currentRoom?.desks || [];
  const present = {
    height: desks.some((d) => ["true", "false"].includes(d.params?.["Höhenverstellbar"])),
    webcam: desks.some((d) => d.params?.["Webcam"] === "true"),
    beamer: elements.some((e) => e.type === "room" && e.beamer),
    viko: elements.some((e) => e.type === "room" && e.viko),
    first_aid: elements.some((e) => e.type === "first_aid"),
    fire: elements.some((e) => e.type === "fire_extinguisher"),
    defi: elements.some((e) => e.type === "defibrillator"),
  };
  const row = el("symbol-legend");
  let any = false;
  row.querySelectorAll("[data-symbol]").forEach((span) => {
    const show = Boolean(present[span.dataset.symbol]);
    span.hidden = !show;
    if (show) any = true;
  });
  row.hidden = !any;
}

function renderAll() {
  renderPlan();
  renderList();
  updateSymbolLegend();
  el("room-info").textContent = currentRoom
    ? `${currentRoom.name} (Raumnummer ${currentRoom.room_number})${currentRoom.description ? " – " + currentRoom.description : ""}`
    : "";
}

async function loadAvailability() {
  if (!currentRoom) return;
  clearStatus(status());
  try {
    availability = await api(`/api/availability?date=${el("booking-date").value}&room_id=${currentRoom.id}`);
  } catch (err) {
    availability = { bookings: {} };
    showStatus(status(), err.message, "error");
  }
  renderAll();
}

function renderRoomTabs() {
  const tabs = el("room-tabs");
  tabs.innerHTML = "";
  rooms.forEach((room) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(room === currentRoom));
    const prefix = [room.location, room.floor].filter(Boolean).join(" · ");
    button.textContent = `${prefix ? prefix + " – " : ""}${room.name} (${room.room_number})`;
    button.addEventListener("click", () => {
      currentRoom = room;
      planView = null;  // Kamera an den neuen Bereich anpassen
      renderRoomTabs();
      loadAvailability();
    });
    tabs.appendChild(button);
  });
}

/* ---------- Dialog ---------- */

function bookingListHtml(deskId) {
  const bookings = availability.bookings?.[deskId] || [];
  if (!bookings.length) return "<p>Keine Buchungen an diesem Tag.</p>";
  const items = bookings
    .map((b) => {
      const time = b.is_full_day
        ? "Ganzer Tag"
        : `${new Date(b.start).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })}–${new Date(b.end).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr`;
      const who = b.booked_for ? ` – ${escapeHtml(b.booked_for)}` : "";
      const mine = b.mine ? ' <span class="badge blue">eigene</span>' : "";
      const cancel = b.can_cancel && b.id
        ? ` <button type="button" class="small danger" data-cancel="${b.id}">Stornieren</button>`
        : "";
      return `<li>${time}${who}${mine}${cancel}</li>`;
    })
    .join("");
  return `<ul>${items}</ul>`;
}

function openDialog(desk) {
  selectedDesk = desk;
  selectedUser = null;
  const dialog = el("desk-dialog");
  el("dialog-title").textContent = `Schreibtisch ${desk.name} – ${currentRoom.name}`;
  const params = Object.entries(desk.params || {})
    .map(([k, v]) => `<li>${escapeHtml(k)}: ${v === "true" ? "ja" : v === "false" ? "nein" : escapeHtml(v)}</li>`)
    .join("");
  el("dialog-body").innerHTML = `
    ${params ? `<h3>Ausstattung</h3><ul>${params}</ul>` : ""}
    <h3>Buchungen am ${el("booking-date").value.split("-").reverse().join(".")}</h3>
    ${bookingListHtml(desk.id)}`;

  el("dialog-body").querySelectorAll("[data-cancel]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!confirm("Diese Buchung wirklich stornieren?")) return;
      try {
        await api(`/api/bookings/${button.dataset.cancel}`, { method: "DELETE" });
        await loadAvailability();
        openDialog(desk);
      } catch (err) {
        showStatus(el("dialog-status"), err.message, "error");
      }
    });
  });

  const canBookOthers = me.user.permissions.includes("booking.others");
  el("for-whom-box").hidden = !canBookOthers;
  el("for-self").checked = true;
  el("user-search-box").hidden = true;
  el("extern-box").hidden = true;
  el("user-results").innerHTML = "";
  el("user-selected").textContent = "";
  el("user-search").value = "";
  el("extern-name").value = "";
  el("auto-presence").checked = false;  // Privacy by default
  el("auto-presence-box").hidden = false;  // Standard: Buchung für mich selbst
  el("auto-presence-time-box").hidden = true;
  el("auto-presence-time").value = "8";
  // Zeitraum-Wahl zurücksetzen: Standard "Ganzer Tag" (falls erlaubt)
  const modeSelect = el("booking-mode");
  modeSelect.value = settings().allow_daily ? "day" : "hours";
  syncDialogHourFields();
  clearStatus(el("dialog-status"));

  const state = deskState(desk);
  if (state === "assigned") {
    showStatus(el("dialog-status"),
      `Fester Arbeitsplatz${desk.assigned_to ? ` von ${desk.assigned_to}` : ""} – nicht frei buchbar.`, "info");
  }
  el("dialog-book").disabled = state === "booked" || state === "assigned"
    || !me.user.permissions.includes("booking.create");
  dialog.showModal();
}

/** Von/Bis-Felder im Dialog nur bei Buchungsart "Zeitspanne" zeigen. */
function syncDialogHourFields() {
  const hourly = el("booking-mode").value === "hours";
  el("hour-from-field").hidden = !hourly;
  el("hour-to-field").hidden = !hourly;
}

function setupDialog() {
  el("dialog-close").addEventListener("click", () => el("desk-dialog").close());

  // Zeitraum-Wahl (Ganzer Tag / Zeitspanne) – erst nach Auswahl eines Tischs im Dialog
  const cfg = settings();
  const modeSelect = el("booking-mode");
  if (!cfg.allow_daily) {
    modeSelect.querySelector('option[value="day"]').remove();
    modeSelect.value = "hours";
  }
  if (!cfg.allow_hourly) {
    modeSelect.querySelector('option[value="hours"]')?.remove();
    modeSelect.value = "day";
  }
  modeSelect.addEventListener("change", syncDialogHourFields);
  fillHourSelects();
  syncDialogHourFields();

  // Auto-Anwesenheit: Uhrzeitwahl (Default 8 Uhr), nur sichtbar wenn aktiviert
  const timeSelect = el("auto-presence-time");
  for (let h = 0; h < 24; h += 1) {
    timeSelect.insertAdjacentHTML("beforeend",
      `<option value="${h}" ${h === 8 ? "selected" : ""}>${String(h).padStart(2, "0")}:00</option>`);
  }
  el("auto-presence").addEventListener("change", (event) => {
    el("auto-presence-time-box").hidden = !event.target.checked;
  });

  document.querySelectorAll('input[name="for-whom"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      el("user-search-box").hidden = radio.value !== "user" || !radio.checked;
      el("extern-box").hidden = radio.value !== "extern" || !radio.checked;
      // Anwesenheitsanzeige gilt nur für die eigene Person
      const forSelf = document.querySelector('input[name="for-whom"]:checked')?.value === "self";
      el("auto-presence-box").hidden = !forSelf;
      if (!forSelf) {
        el("auto-presence").checked = false;
        el("auto-presence-time-box").hidden = true;
      }
    });
  });

  let searchTimer = null;
  el("user-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    const query = el("user-search").value.trim();
    if (query.length < 2) { el("user-results").innerHTML = ""; return; }
    searchTimer = setTimeout(async () => {
      try {
        const results = await api(`/api/users/search?q=${encodeURIComponent(query)}`);
        const box = el("user-results");
        box.innerHTML = "";
        results.forEach((entry) => {
          const option = document.createElement("button");
          option.type = "button";
          option.className = "secondary small";
          option.setAttribute("role", "option");
          option.style.margin = "0.15rem 0.15rem 0 0";
          option.textContent = `${entry.display_name} (${entry.username}, ${entry.source === "ldap" ? "AD" : "lokal"})`;
          option.addEventListener("click", () => {
            selectedUser = entry;
            el("user-selected").textContent = `Ausgewählt: ${entry.display_name} (${entry.username})`;
            clearStatus(el("dialog-status"));  // z. B. "Bitte zuerst einen Benutzer auswählen."
          });
          box.appendChild(option);
        });
        if (!results.length) box.textContent = "Keine Treffer.";
      } catch (err) {
        showStatus(el("dialog-status"), err.message, "error");
      }
    }, 300);
  });

  el("booking-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const interval = dialogInterval();
    const payload = {
      desk_id: selectedDesk.id,
      date: el("booking-date").value,
      full_day: interval.fullDay,
      auto_presence: el("auto-presence").checked,
      auto_presence_hour: Number(el("auto-presence-time").value),
    };
    if (!interval.fullDay) {
      payload.start_hour = interval.from;
      payload.end_hour = interval.to;
    }
    const mode = document.querySelector('input[name="for-whom"]:checked')?.value || "self";
    if (mode !== "self") payload.auto_presence = false;  // Anwesenheit nur für sich selbst
    if (mode === "user") {
      if (!selectedUser) {
        showStatus(el("dialog-status"), "Bitte zuerst einen Benutzer auswählen.", "error");
        return;
      }
      payload.for_username = selectedUser.username;
    } else if (mode === "extern") {
      const name = el("extern-name").value.trim();
      if (!name) {
        showStatus(el("dialog-status"), "Bitte den Namen der externen Person eingeben.", "error");
        return;
      }
      payload.external_name = name;
    }
    try {
      await api("/api/bookings", { method: "POST", body: payload });
      el("desk-dialog").close();
      showStatus(status(), `Buchung für Schreibtisch ${selectedDesk.name} wurde angelegt.`, "success");
      await Promise.all([loadAvailability(), loadTodayBookings()]);
    } catch (err) {
      showStatus(el("dialog-status"), err.message, "error");
    }
  });
}

/* ---------- Steuerelemente ---------- */

function fillHourSelects() {
  const cfg = settings();
  const from = el("hour-from");
  const to = el("hour-to");
  from.innerHTML = "";
  to.innerHTML = "";
  for (let h = cfg.day_start; h < cfg.day_end; h += 1) {
    from.insertAdjacentHTML("beforeend", `<option value="${h}">${String(h).padStart(2, "0")}:00</option>`);
  }
  for (let h = cfg.day_start + 1; h <= cfg.day_end; h += 1) {
    to.insertAdjacentHTML("beforeend", `<option value="${h}">${String(h).padStart(2, "0")}:00</option>`);
  }
  from.value = String(Math.max(cfg.day_start, 8));
  to.value = String(Math.min(cfg.day_end, 17));
}

function setView(which) {
  el("plan-view").hidden = which !== "plan";
  el("list-view").hidden = which !== "list";
  el("view-plan").setAttribute("aria-pressed", String(which === "plan"));
  el("view-list").setAttribute("aria-pressed", String(which === "list"));
}

function setupControls() {
  const cfg = settings();
  const dateInput = el("booking-date");
  // Standard: nächster Arbeitstag (Mo–Fr; Feiertage zählen als Arbeitstag)
  dateInput.value = nextWorkingDayIso();
  dateInput.max = addDaysIso(todayIso(), cfg.horizon_days);
  if (!cfg.history_enabled) dateInput.min = todayIso();
  dateInput.addEventListener("change", () => {
    updateHolidayHint();
    loadAvailability();
  });

  el("view-plan").addEventListener("click", () => setView("plan"));
  el("view-list").addEventListener("click", () => setView("list"));
  el("desk-search").addEventListener("input", applyDeskSearch);
  for (const id of ["filter-min2", "filter-dock", "filter-height", "filter-single", "filter-beamer", "filter-webcam"]) {
    el(id).addEventListener("change", applyDeskSearch);
  }

  // Zoom des Buchungsplans (viewBox-Kamera)
  const planCenter = () => ({ x: planView.x + planView.w / 2, y: planView.y + planView.h / 2 });
  el("zoom-in").addEventListener("click", () => zoomPlanAt(planCenter(), 1 / 1.25));
  el("zoom-out").addEventListener("click", () => zoomPlanAt(planCenter(), 1.25));
  el("zoom-reset").addEventListener("click", fitPlanView);
  el("plan-svg").addEventListener("wheel", (event) => {
    event.preventDefault();
    zoomPlanAt(planSvgPoint(event), event.deltaY < 0 ? 1 / 1.15 : 1.15);
  }, { passive: false });
  // Verschieben von überall in der Zeichnung aus – nicht nur von der freien Fläche.
  // Tische bleiben Klickziele (dort startet kein Pan).
  el("plan-svg").addEventListener("pointerdown", (event) => {
    if (event.button !== 0 && event.button !== 1) return;
    if (event.target.closest(".desk-shape")) return;
    startPlanPan(event);
  });
}

async function init() {
  me = await initShell("buchen");
  fillLegendSigns();
  setupControls();
  setupDialog();
  setupPresence();
  setupRoomAutocomplete();
  rooms = await api("/api/rooms");
  loadHolidays().then(updateHolidayHint);
  loadTodayBookings();
  loadPresence();
  loadRoomNumbers();
  if (!rooms.length) {
    showStatus(status(), "Es sind noch keine Räume angelegt.", "info");
    return;
  }
  currentRoom = rooms[0];
  renderRoomTabs();
  await loadAvailability();
}

init().catch((err) => showStatus(status(), err.message, "error"));

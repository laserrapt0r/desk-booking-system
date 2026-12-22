/* Buchungsseite – Einstiegspunkt: Raumplan (SVG, zoombar) mit Zimmern,
   Gängen, Monitoren und Höhenverstellbar-Icons, durchsuch- und filterbare
   Schreibtisch-Liste sowie Buchungsdialog (Zeitraumwahl) inkl. Buchung für
   Dritte.

   Module: state (Zustand), plan (Raumplan & Tooltips), list (Liste),
   dialog (Buchungsdialog), presence (heutige Reservierungen, Anwesenheit). */
import { api } from "../api.js";
import { addDaysIso, clearStatus, el, initShell, latestOnly, showStatus, todayIso, weekdayIso } from "../common.js";
import { setupDialog } from "./dialog.js";
import { applyDeskSearch, renderList, setView } from "./list.js";
import { fillLegendSigns, fitPlanView, planSvgPoint, renderPlan, startPlanPan, updateSymbolLegend, zoomPlanAt } from "./plan.js";
import { loadPresence, loadRoomNumbers, loadTodayBookings, setupPresence, setupRoomAutocomplete } from "./presence.js";
import { settings, state, status } from "./state.js";

export async function loadHolidays() {
  const today = todayIso();
  const end = addDaysIso(today, Math.max(60, settings().horizon_days + 7));
  try {
    const entries = await api(`/api/holidays?start=${today}&end=${end}`);
    state.holidayMap = Object.fromEntries(entries.map((e) => [e.date, e.name]));
  } catch { state.holidayMap = {}; }
}

export function updateHolidayHint() {
  const hint = el("holiday-hint");
  const name = state.holidayMap[el("booking-date").value];
  hint.textContent = name ? `Feiertag: ${name} (Buchung trotzdem möglich)` : "";
}

/** Nächster Arbeitstag (Mo–Fr; heute zählt, Feiertage zählen als Arbeitstag). */
export function nextWorkingDayIso() {
  let iso = todayIso();
  while ([0, 6].includes(weekdayIso(iso))) iso = addDaysIso(iso, 1);
  return iso;
}

export function renderAll() {
  renderPlan();
  renderList();
  updateSymbolLegend();
  el("room-info").textContent = state.currentRoom
    ? `${state.currentRoom.name} (Raumnummer ${state.currentRoom.room_number})${state.currentRoom.description ? " – " + state.currentRoom.description : ""}`
    : "";
}

// Schnelles Umschalten von Bereich/Datum: nur die Antwort der zuletzt
// gestellten Anfrage zählt (eine langsamere ältere darf sie nicht überschreiben)
const fetchAvailability = latestOnly((date, roomId) =>
  api(`/api/availability?date=${date}&room_id=${roomId}`));

export async function loadAvailability() {
  if (!state.currentRoom) return;
  clearStatus(status());
  try {
    const response = await fetchAvailability(el("booking-date").value, state.currentRoom.id);
    if (response.stale) return;
    state.availability = response.value;
  } catch (err) {
    state.availability = { bookings: {} };
    showStatus(status(), err.message, "error");
  }
  renderAll();
}

export function renderRoomTabs() {
  const tabs = el("room-tabs");
  tabs.innerHTML = "";
  state.rooms.forEach((room) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(room === state.currentRoom));
    const prefix = [room.location, room.floor].filter(Boolean).join(" · ");
    button.textContent = `${prefix ? prefix + " – " : ""}${room.name} (${room.room_number})`;
    button.addEventListener("click", () => {
      state.currentRoom = room;
      state.planView = null;  // Kamera an den neuen Bereich anpassen
      renderRoomTabs();
      loadAvailability();
    });
    tabs.appendChild(button);
  });
}

export function setupControls() {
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
  // (ohne Bereiche gibt es keinen Plan – dann nichts tun)
  const zoomCenter = (factor) => {
    if (!state.currentRoom) return;
    if (!state.planView) fitPlanView();
    const v = state.planView;
    zoomPlanAt({ x: v.x + v.w / 2, y: v.y + v.h / 2 }, factor);
  };
  el("zoom-in").addEventListener("click", () => zoomCenter(1 / 1.25));
  el("zoom-out").addEventListener("click", () => zoomCenter(1.25));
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

export async function init() {
  state.me = await initShell("buchen");
  fillLegendSigns();
  setupControls();
  setupDialog();
  setupPresence();
  setupRoomAutocomplete();
  state.rooms = await api("/api/rooms");
  loadHolidays().then(updateHolidayHint);
  loadTodayBookings();
  loadPresence();
  loadRoomNumbers();
  if (!state.rooms.length) {
    showStatus(status(), "Es sind noch keine Räume angelegt.", "info");
    return;
  }
  state.currentRoom = state.rooms[0];
  renderRoomTabs();
  await loadAvailability();
}

init().catch((err) => showStatus(status(), err.message, "error"));

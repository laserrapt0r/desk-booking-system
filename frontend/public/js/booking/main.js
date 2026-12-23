/* Buchungsseite – Einstiegspunkt: Raumplan (SVG, zoombar) mit Zimmern,
   Gängen, Monitoren und Höhenverstellbar-Icons, durchsuch- und filterbare
   Schreibtisch-Liste sowie Buchungsdialog (Zeitraumwahl) inkl. Buchung für
   Dritte.

   Module: state (Zustand), plan (Raumplan & Tooltips), list (Liste),
   dialog (Buchungsdialog), presence (heutige Reservierungen, Anwesenheit). */
import { api } from "../api.js";
import { addDaysIso, clearStatus, el, initShell, latestOnly, showStatus, todayIso, weekdayIso } from "../common.js";
import { t } from "../i18n.js";
import { setupDialog } from "./dialog.js";
import { applyDeskSearch, renderList, setView } from "./list.js";
import { fillLegendSigns, fitPlanView, planSvgPoint, renderPlan, startPlanPan, updateSymbolLegend, zoomPlanAt } from "./plan.js";
import { loadPresence, loadRoomNumbers, loadTodayBookings, setupPresence, setupRoomAutocomplete } from "./presence.js";
import { settings, state, status } from "./state.js";

// Feiertage jahresweise nachladen – so gilt die Anzeige auch für beliebig weit
// zurückliegende Tage der Vergangenheitsansicht
const holidayYears = new Map();  // Jahr -> laufende/erledigte Anfrage

export function loadHolidays(year) {
  if (!holidayYears.has(year)) {
    const request = api(`/api/holidays?start=${year}-01-01&end=${year}-12-31`)
      .then((entries) => {
        for (const { date, name } of entries) {
          state.holidayMap[date] = state.holidayMap[date] ? `${state.holidayMap[date]}, ${name}` : name;
        }
      })
      .catch(() => { holidayYears.delete(year); });  // Hinweis optional; beim nächsten Mal erneut versuchen
    holidayYears.set(year, request);
  }
  return holidayYears.get(year);
}

export async function updateHolidayHint() {
  const hint = el("holiday-hint");
  const date = el("booking-date").value;
  hint.textContent = "";
  if (!date) return;
  await loadHolidays(date.slice(0, 4));
  if (el("booking-date").value !== date) return;  // inzwischen anderes Datum gewählt
  const name = state.holidayMap[date];
  if (!name) return;
  hint.textContent = date >= todayIso()
    ? t("Feiertag: {name} (Buchung trotzdem möglich)", { name }) : t("Feiertag: {name}", { name });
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
    ? t("{name} (Kennung {number})", { name: state.currentRoom.name, number: state.currentRoom.room_number })
      + (state.currentRoom.description ? ` – ${state.currentRoom.description}` : "")
    : "";
}

// Schnelles Umschalten von Bereich/Datum: nur die Antwort der zuletzt
// gestellten Anfrage zählt (eine langsamere ältere darf sie nicht überschreiben)
const fetchAvailability = latestOnly((date, roomId) =>
  api(`/api/availability?date=${date}&room_id=${roomId}`));

/** Plan und Liste sperren, solange sie noch zum vorigen Datum oder Bereich gehören. */
function setPlanBusy(busy) {
  document.querySelector(".plan-wrap").inert = busy;
  el("desk-table").inert = busy;
}

export async function loadAvailability() {
  if (!state.currentRoom) return;
  clearStatus(status());
  // überdauert mehrere kurz aufeinanderfolgende Ladevorgänge
  state.focusKey = document.activeElement?.dataset?.focusKey || state.focusKey;
  setPlanBusy(true);
  try {
    const date = el("booking-date").value;
    if (!date) {
      fetchAvailability.invalidate();
      throw new Error(t("Bitte ein Datum wählen."));
    }
    const response = await fetchAvailability(date, state.currentRoom.id);
    if (response.stale) return;
    state.availability = response.value;
  } catch (err) {
    state.availability = {};  // ohne "bookings": Belegung unbekannt
    showStatus(status(), err.message, "error");
  }
  setPlanBusy(false);
  renderAll();
  restoreFocus(state.focusKey);
  state.focusKey = null;
}

/** Das Neuzeichnen hat das fokussierte Element ersetzt (Tastaturbedienung). */
function restoreFocus(key) {
  // Der Knopf eines gerade geschlossenen Dialogs gilt bis zum nächsten Bild noch als fokussiert
  const active = document.activeElement;
  if (key && (active === document.body || active.closest("dialog:not([open])"))) {
    document.querySelector(`[data-focus-key="${key}"]`)?.focus({ preventScroll: true });
  }
}

/** Nach dem Schließen des Dialogs zurück zu dem Tisch, über den er geöffnet wurde. */
function setupDialogFocus() {
  el("desk-dialog").addEventListener("close", () => {
    if (document.querySelector(".plan-wrap").inert) state.focusKey = state.dialogKey;  // nach dem Laden
    else restoreFocus(state.dialogKey);
  });
}

/** Bereiche samt Tischen neu laden (Tisch inzwischen deaktiviert, fest vergeben oder
 *  gelöscht); der angezeigte Bereich und Ausschnitt bleiben. */
export async function reloadRooms() {
  let rooms;
  try { rooms = await api("/api/rooms"); } catch { return; }  // Meldung zeigt loadAvailability
  if (!rooms.length) return;
  const same = rooms.find((room) => room.id === state.currentRoom?.id);
  if (!same) state.planView = null;
  state.rooms = rooms;
  state.currentRoom = same || rooms[0];
  renderRoomTabs();
}

export function renderRoomTabs() {
  const tabs = el("room-tabs");
  tabs.innerHTML = "";
  const marks = [];
  state.rooms.forEach((room) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    const markSelected = () => button.setAttribute("aria-selected", String(room === state.currentRoom));
    markSelected();
    marks.push(markSelected);
    const prefix = [room.location, room.floor].filter(Boolean).join(" · ");
    button.textContent = `${prefix ? prefix + " – " : ""}${room.name} (${room.room_number})`;
    button.addEventListener("click", () => {
      state.currentRoom = room;
      state.planView = null;  // Kamera an den neuen Bereich anpassen
      marks.forEach((mark) => mark());  // nicht neu aufbauen: der Fokus bliebe nicht erhalten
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
  // Zoom nur mit Strg (bzw. Cmd) + Mausrad: ohne Taste scrollt die Seite normal
  el("plan-svg").addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    if (!event.deltaY) return;
    zoomPlanAt(planSvgPoint(event), event.deltaY < 0 ? 1 / 1.15 : 1.15);
  }, { passive: false });
  // Verschieben von überall in der Zeichnung aus – nicht nur von der freien Fläche.
  // Tische bleiben Klickziele: mit der Maus startet dort kein Pan; ein Finger darf dort
  // ansetzen (Antippen öffnet weiterhin den Dialog, der Browser unterscheidet beides).
  el("plan-svg").addEventListener("pointerdown", (event) => {
    if (event.button !== 0 && event.button !== 1) return;
    if (event.pointerType !== "touch") {
      if (event.target.closest(".desk-shape")) return;
      event.preventDefault();
    }
    startPlanPan(event);
  });
}

export async function init() {
  state.me = await initShell("buchen");
  fillLegendSigns();
  setupControls();
  setupDialog();
  setupDialogFocus();
  setupPresence();
  setupRoomAutocomplete();
  state.rooms = await api("/api/rooms");
  updateHolidayHint();
  loadTodayBookings();
  loadPresence();
  loadRoomNumbers();
  if (!state.rooms.length) {
    showStatus(status(), t("Es sind noch keine Räume angelegt."), "info");
    return;
  }
  state.currentRoom = state.rooms[0];
  renderRoomTabs();
  await loadAvailability();
}

init().catch((err) => showStatus(status(), err.message, "error"));

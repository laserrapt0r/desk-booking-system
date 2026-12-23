/* Buchungsseite – Einstiegspunkt: Raumplan (SVG, zoombar) mit Zimmern,
   Gängen, Monitoren und Höhenverstellbar-Icons, durchsuch- und filterbare
   Schreibtisch-Liste sowie Buchungsdialog (Zeitraumwahl) inkl. Buchung für
   Dritte.

   Module: state (Zustand), plan (Raumplan & Tooltips), list (Liste),
   dialog (Buchungsdialog), presence (heutige Reservierungen, Anwesenheit). */
import { api } from "../api.js";
import { addDaysIso, clearStatus, el, initShell, latestOnly, showStatus, todayIso, weekdayIso, zoneNote, setupTabs } from "../common.js";
import { loadCustomTypes } from "../custom-types.js";
import { t } from "../i18n.js";
import { setupDialog } from "./dialog.js";
import { applyDeskSearch, renderList, setView } from "./list.js";
import { fillLegendSigns, fitPlanView, planSvgPoint, renderPlan, startPlanPan, updatePlanView, updateSymbolLegend, zoomPlanAt, panPlan } from "./plan.js";
import { loadPresence, loadRoomNumbers, loadTodayBookings, reloadBookings, setupPresence, setupRoomAutocomplete } from "./presence.js";
import { roomZone, settings, state, status } from "./state.js";

// Feiertage je Standort und Jahr nachladen – so gilt die Anzeige auch für beliebig weit
// zurückliegende Tage der Vergangenheitsansicht
const holidayYears = new Map();  // Standort und Jahr -> laufende/erledigte Anfrage

export function loadHolidays(year, location) {
  const key = `${location}/${year}`;
  if (!holidayYears.has(key)) {
    const request = api(`/api/holidays?start=${year}-01-01&end=${year}-12-31${location ? `&location_id=${location}` : ""}`)
      .then((entries) => {
        for (const { date, name } of entries) {
          const day = `${location}/${date}`;
          state.holidayMap[day] = state.holidayMap[day] ? `${state.holidayMap[day]}, ${name}` : name;
        }
      })
      .catch(() => { holidayYears.delete(key); });  // Hinweis optional; beim nächsten Mal erneut versuchen
    holidayYears.set(key, request);
  }
  return holidayYears.get(key);
}

/** Hinweise unter dem Datum: abweichende Ortszeit und Feiertag. */
export async function updateDateHints() {
  const hint = el("holiday-hint");
  const date = el("booking-date").value;
  hint.textContent = "";
  el("zone-hint").textContent = zoneNote(roomZone(), date);
  if (!date) return;
  const location = state.currentRoom?.location_id ?? 0;
  await loadHolidays(date.slice(0, 4), location);
  // inzwischen anderes Datum oder anderer Standort gewählt
  if (el("booking-date").value !== date || (state.currentRoom?.location_id ?? 0) !== location) return;
  const name = state.holidayMap[`${location}/${date}`];
  if (!name) return;
  hint.textContent = date >= todayIso(roomZone())
    ? t("Feiertag: {name} (Buchung trotzdem möglich)", { name }) : t("Feiertag: {name}", { name });
}

/** Nächster Arbeitstag (Mo–Fr; heute zählt, Feiertage zählen als Arbeitstag). */
export function nextWorkingDayIso() {
  let iso = todayIso(roomZone());
  while ([0, 6].includes(weekdayIso(iso))) iso = addDaysIso(iso, 1);
  return iso;
}

/** Wählbare Tage und Hinweise nach dem Standort des angezeigten Bereichs: Dort kann schon
 *  morgen oder noch gestern sein. */
export function applyLocation() {
  const cfg = settings();
  const today = todayIso(roomZone());
  const dateInput = el("booking-date");
  dateInput.max = addDaysIso(today, cfg.horizon_days);
  if (!cfg.history_enabled) dateInput.min = today;
  // Vom gewünschten Tag aus begrenzen: Zurück am ersten Standort gilt er wieder
  dateInput.value = state.wantedDate;
  if (dateInput.value && dateInput.value < dateInput.min) dateInput.value = dateInput.min;
  if (dateInput.value > dateInput.max) dateInput.value = dateInput.max;
  updateDateHints();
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

/** Bereiche und eigene Objektarten. Fehlen nur die Arten, bleibt der Plan benutzbar (gestrichelte Platzhalter). */
async function loadRooms() {
  const [rooms] = await Promise.all([api("/api/rooms"), loadCustomTypes().catch(() => {})]);
  return rooms;
}

/** Bereiche samt Tischen neu laden (Tisch inzwischen deaktiviert, fest vergeben oder
 *  gelöscht); der angezeigte Bereich und Ausschnitt bleiben. */
export async function reloadRooms() {
  let rooms;
  try { rooms = await loadRooms(); } catch { return; }  // Meldung zeigt loadAvailability
  if (!rooms.length) return;
  const same = rooms.find((room) => room.id === state.currentRoom?.id);
  if (!same) state.planView = null;
  state.rooms = rooms;
  state.currentRoom = same || rooms[0];
  applyLocation();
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
      applyLocation();
      marks.forEach((mark) => mark());  // nicht neu aufbauen: der Fokus bliebe nicht erhalten
      loadAvailability();
    });
    tabs.appendChild(button);
  });
  setupTabs(tabs, el("room-panel"));
}

export function setupControls() {
  new ResizeObserver(updatePlanView).observe(el("plan-svg"));  // Fenstergröße, Drehen des Handys, Wechsel aus der Liste
  const dateInput = el("booking-date");
  dateInput.addEventListener("change", () => {
    state.wantedDate = dateInput.value;
    updateDateHints();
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
  for (const button of document.querySelectorAll("[data-pan]")) {
    button.addEventListener("click", () => panPlan(...button.dataset.pan.split(",").map(Number)));
  }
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
  state.rooms = await loadRooms();
  state.currentRoom = state.rooms[0] ?? null;
  // Standard: nächster Arbeitstag (Mo–Fr; Feiertage zählen als Arbeitstag)
  state.wantedDate = nextWorkingDayIso();
  applyLocation();
  loadTodayBookings();
  loadPresence();
  loadRoomNumbers();
  if (!state.rooms.length) {
    showStatus(status(), t("Es sind noch keine Räume angelegt."), "info");
    return;
  }
  renderRoomTabs();
  await loadAvailability();
  window.addEventListener("restored", reloadBookings);
}

init().catch((err) => showStatus(status(), err.message, "error"));

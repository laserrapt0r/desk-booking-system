/* Buchungsseite: Raumplan (SVG, zoombar) mit Zimmern, Gängen, Monitoren und
   Höhenverstellbar-Icons, Listenansicht, Liste freier Zimmer (filterbar) sowie
   Buchungsdialog inkl. Buchung für Dritte. */
import { api } from "./api.js";
import { initShell, showStatus, clearStatus, escapeHtml, fmtDateTime, todayIso, addDaysIso } from "./common.js";
import { elementShape, deskVisual, deskFeatureText, setupZoom } from "./plan-render.js";

const STATE_COLORS = { free: "#bbf7d0", partial: "#fde68a", booked: "#fecaca", assigned: "#ddd6fe" };
const STATE_LABELS = { free: "frei", partial: "teilweise belegt", booked: "belegt", assigned: "fester Arbeitsplatz" };

let me;
let rooms = [];
let currentRoom = null;
let availability = {};
let selectedDesk = null;
let selectedUser = null;
let paramDefs = [];
let zoomCtl = null;

const el = (id) => document.getElementById(id);
const status = () => el("page-status");

function settings() { return me.settings; }

function selectedInterval() {
  const date = el("booking-date").value;
  const mode = el("booking-mode").value;
  if (mode === "day") {
    return { start: new Date(`${date}T00:00:00`), end: new Date(addDaysIso(date, 1) + "T00:00:00"), fullDay: true };
  }
  const from = Number(el("hour-from").value);
  const to = Number(el("hour-to").value);
  return {
    start: new Date(`${date}T${String(from).padStart(2, "0")}:00:00`),
    end: to === 24 ? new Date(addDaysIso(date, 1) + "T00:00:00") : new Date(`${date}T${String(to).padStart(2, "0")}:00:00`),
    fullDay: false,
    from, to,
  };
}

function deskState(desk) {
  if (typeof desk === "object" && desk.assigned_to) return "assigned";
  const deskId = typeof desk === "object" ? desk.id : desk;
  const bookings = availability.bookings?.[deskId] || [];
  const { start, end } = selectedInterval();
  const overlapping = bookings.filter((b) => new Date(b.start) < end && new Date(b.end) > start);
  if (overlapping.length) return "booked";
  return bookings.length ? "partial" : "free";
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
      item.innerHTML = `Raum ${escapeHtml(b.room_number)}, ${escapeHtml(b.desk_name)} (${time}) `;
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
      .map((p) => `<tr><td>${escapeHtml(p.display_name)}</td><td>${escapeHtml(p.room_number || "–")}</td><td>${escapeHtml(p.since)} Uhr</td></tr>`)
      .join("") || '<tr><td colspan="3">Niemand als anwesend gebucht.</td></tr>';
  } catch { /* Anzeige optional */ }
}

async function loadRoomNumberList() {
  // Autocomplete: vorhandene Zimmer-Raumnummern
  try {
    const numbers = await api("/api/room-numbers");
    el("room-number-list").innerHTML = numbers
      .map((n) => `<option value="${escapeHtml(n)}"></option>`)
      .join("");
  } catch { /* Autocomplete optional */ }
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

/* ---------- Raumplan ---------- */

function renderPlan() {
  const svg = el("plan-svg");
  svg.querySelectorAll("g, rect").forEach((node) => node.remove());
  if (!currentRoom) return;
  const layout = currentRoom.layout || { width: 1000, height: 600, elements: [] };
  svg.setAttribute("viewBox", `0 0 ${layout.width} ${layout.height}`);
  el("plan-title").textContent = `Raumplan ${currentRoom.name} (${currentRoom.room_number})`;

  const floor = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  floor.setAttribute("width", layout.width);
  floor.setAttribute("height", layout.height);
  floor.setAttribute("fill", "#fafaf9");
  svg.appendChild(floor);

  const order = { room: 0, corridor: 1 };
  const sorted = [...(layout.elements || [])].sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sorted) svg.appendChild(elementShape(element));

  for (const desk of currentRoom.desks) {
    const state = deskState(desk);
    const shape = deskVisual(desk, { fill: STATE_COLORS[state] });
    shape.classList.add("desk-shape");
    shape.setAttribute("tabindex", "0");
    shape.setAttribute("role", "button");
    const features = deskFeatureText(desk);
    shape.setAttribute(
      "aria-label",
      `Schreibtisch ${desk.name}, ${STATE_LABELS[state]}${features ? ", " + features : ""}`
    );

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

    const open = () => openDialog(desk);
    shape.addEventListener("click", open);
    shape.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
    svg.appendChild(shape);
  }
}

/* ---------- Listenansicht ---------- */

function paramsText(params) {
  return Object.entries(params || {})
    .map(([k, v]) => `${k}: ${v === "true" ? "ja" : v === "false" ? "nein" : v}`)
    .join(", ") || "–";
}

function renderList() {
  const tbody = el("desk-table").querySelector("tbody");
  tbody.innerHTML = "";
  if (!currentRoom) return;
  for (const desk of currentRoom.desks) {
    const state = deskState(desk);
    const stateLabel = state === "assigned" && desk.assigned_to
      ? `fest: ${desk.assigned_to}` : STATE_LABELS[state];
    const badge = state === "free" ? "green" : state === "partial" ? "gray" : state === "assigned" ? "blue" : "red";
    const typeHint = desk.desk_type === "meeting" ? " (Besprechungstisch)" : "";
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(desk.name)}${typeHint}</th>
      <td>${escapeHtml(paramsText(desk.params))}</td>
      <td><span class="badge ${badge}">${escapeHtml(stateLabel)}</span></td>
      <td></td>`;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "small";
    button.textContent = "Details / Buchen";
    button.addEventListener("click", () => openDialog(desk));
    row.lastElementChild.appendChild(button);
    tbody.appendChild(row);
  }
}

/* ---------- Liste freier Zimmer (filterbar) ---------- */

function renderFilterControls() {
  const box = el("free-filters");
  box.innerHTML = "";
  for (const def of paramDefs) {
    const fieldId = `filter-${def.id}`;
    const wrap = document.createElement("div");
    if (def.value_type === "bool") {
      wrap.className = "checkbox-row";
      wrap.innerHTML = `
        <input type="checkbox" id="${fieldId}" data-filter-name="${escapeHtml(def.name)}" data-filter-type="bool">
        <label for="${fieldId}">${escapeHtml(def.name)}</label>`;
    } else if (def.value_type === "int") {
      wrap.className = "field";
      wrap.innerHTML = `
        <label for="${fieldId}">${escapeHtml(def.name)} (mind.)</label>
        <input type="number" id="${fieldId}" min="0" style="width:6rem"
               data-filter-name="${escapeHtml(def.name)}" data-filter-type="int">`;
    } else {
      wrap.className = "field";
      wrap.innerHTML = `
        <label for="${fieldId}">${escapeHtml(def.name)}</label>
        <input type="text" id="${fieldId}" style="width:10rem"
               data-filter-name="${escapeHtml(def.name)}" data-filter-type="text">`;
    }
    box.appendChild(wrap);
  }
  box.querySelectorAll("[data-filter-name]").forEach((input) =>
    input.addEventListener("change", loadFreeRooms));
}

function activeFilters() {
  const filters = [];
  for (const input of el("free-filters").querySelectorAll("[data-filter-name]")) {
    const name = input.dataset.filterName;
    if (input.dataset.filterType === "bool") {
      if (input.checked) filters.push(`${name}=true`);
    } else if (input.value.trim() !== "" && input.value !== "0") {
      filters.push(`${name}=${input.value.trim()}`);
    }
  }
  return filters;
}

async function loadFreeRooms() {
  const interval = selectedInterval();
  const params = new URLSearchParams({ date: el("booking-date").value });
  if (!interval.fullDay) {
    params.set("start_hour", interval.from);
    params.set("end_hour", interval.to);
  }
  for (const filter of activeFilters()) params.append("filter", filter);
  const tbody = el("free-rooms-table").querySelector("tbody");
  try {
    const data = await api(`/api/free-rooms?${params}`);
    tbody.innerHTML = "";
    el("free-rooms-empty").hidden = data.rooms.length > 0;
    for (const entry of data.rooms) {
      const row = document.createElement("tr");
      row.innerHTML = `
        <th scope="row">${escapeHtml(entry.zimmer)}${entry.room_number ? ` <span class="badge blue">Raum ${escapeHtml(entry.room_number)}</span>` : ""}</th>
        <td>${escapeHtml(entry.area_name)} (${escapeHtml(entry.area_number)})</td>
        <td>${entry.desks_free} von ${entry.desks_total}</td>
        <td>${entry.free_desks.map((d) => `${escapeHtml(d.name)}${deskFeatureText(d) ? ` <span class="hint">(${escapeHtml(deskFeatureText(d))})</span>` : ""}`).join("<br>")}</td>
        <td></td>`;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "small";
      button.textContent = "Zum Raumplan";
      button.addEventListener("click", () => {
        const area = rooms.find((r) => r.id === entry.area_id);
        if (area) {
          currentRoom = area;
          renderRoomTabs();
          setView("plan");
          loadAvailability();
        }
      });
      row.lastElementChild.appendChild(button);
      tbody.appendChild(row);
    }
  } catch (err) {
    showStatus(status(), err.message, "error");
  }
}

/* ---------- Daten laden / Navigation ---------- */

function renderAll() {
  renderPlan();
  renderList();
  el("room-info").textContent = currentRoom
    ? `${currentRoom.name} (Raumnummer ${currentRoom.room_number})${currentRoom.description ? " – " + currentRoom.description : ""}`
    : "";
  if (!el("free-view").hidden) loadFreeRooms();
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
  const { start, end, fullDay } = selectedInterval();
  const range = fullDay
    ? `${el("booking-date").value.split("-").reverse().join(".")} (ganzer Tag)`
    : `${fmtDateTime(start.toISOString())} – ${end.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr`;
  el("dialog-body").innerHTML = `
    ${params ? `<h3>Ausstattung</h3><ul>${params}</ul>` : ""}
    <h3>Buchungen am gewählten Tag</h3>
    ${bookingListHtml(desk.id)}
    <p><strong>Gewählter Zeitraum:</strong> ${range}</p>`;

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
  el("auto-presence-time-box").hidden = true;
  el("auto-presence-time").value = "8";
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

function setupDialog() {
  el("dialog-close").addEventListener("click", () => el("desk-dialog").close());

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
    const interval = selectedInterval();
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
  el("free-view").hidden = which !== "free";
  el("view-plan").setAttribute("aria-pressed", String(which === "plan"));
  el("view-list").setAttribute("aria-pressed", String(which === "list"));
  el("view-free").setAttribute("aria-pressed", String(which === "free"));
  if (which === "free") loadFreeRooms();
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

  const modeSelect = el("booking-mode");
  if (!cfg.allow_daily) {
    modeSelect.querySelector('option[value="day"]').remove();
    modeSelect.value = "hours";
  }
  if (!cfg.allow_hourly) {
    modeSelect.querySelector('option[value="hours"]')?.remove();
    modeSelect.value = "day";
  }
  const syncHourFields = () => {
    const hourly = modeSelect.value === "hours";
    el("hour-from-field").hidden = !hourly;
    el("hour-to-field").hidden = !hourly;
    renderAll();
  };
  modeSelect.addEventListener("change", syncHourFields);
  fillHourSelects();
  el("hour-from").addEventListener("change", renderAll);
  el("hour-to").addEventListener("change", renderAll);
  syncHourFields();

  el("view-plan").addEventListener("click", () => setView("plan"));
  el("view-list").addEventListener("click", () => setView("list"));
  el("view-free").addEventListener("click", () => setView("free"));

  zoomCtl = setupZoom({
    plusBtn: el("zoom-in"),
    minusBtn: el("zoom-out"),
    resetBtn: el("zoom-reset"),
    wheelTarget: el("plan-svg").parentElement,
    apply: (zoom) => {
      el("plan-svg").style.width = `${zoom * 100}%`;
      el("plan-svg").style.maxHeight = zoom > 1 ? "none" : "70vh";
      el("zoom-level").textContent = `${Math.round(zoom * 100)} %`;
    },
  });
}

async function init() {
  me = await initShell("buchen");
  setupControls();
  setupDialog();
  setupPresence();
  [rooms, paramDefs] = await Promise.all([api("/api/rooms"), api("/api/parameters")]);
  renderFilterControls();
  loadHolidays().then(updateHolidayHint);
  loadTodayBookings();
  loadPresence();
  loadRoomNumberList();
  if (!rooms.length) {
    showStatus(status(), "Es sind noch keine Räume angelegt.", "info");
    return;
  }
  currentRoom = rooms[0];
  renderRoomTabs();
  await loadAvailability();
}

init().catch((err) => showStatus(status(), err.message, "error"));

/* Buchungsseite: Raumplan (SVG) + Listenansicht, Buchungsdialog inkl. Buchung für Dritte. */
import { api } from "./api.js";
import { initShell, showStatus, clearStatus, escapeHtml, fmtDateTime, todayIso, addDaysIso } from "./common.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const STATE_COLORS = { free: "#bbf7d0", partial: "#fde68a", booked: "#fecaca" };
const STATE_LABELS = { free: "frei", partial: "teilweise belegt", booked: "belegt" };
const ELEMENT_COLORS = {
  wall: "#4b5563", corridor: "#e5e7eb", door: "#b45309",
  window: "#7dd3fc", cabinet: "#a16207", label: "none", zone: "#f1f5f9",
};

let me, rooms = [], currentRoom = null, availability = {}, selectedDesk = null, selectedUser = null;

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

function deskState(deskId) {
  const bookings = availability.bookings?.[deskId] || [];
  const { start, end } = selectedInterval();
  const overlapping = bookings.filter((b) => new Date(b.start) < end && new Date(b.end) > start);
  if (overlapping.length) return "booked";
  return bookings.length ? "partial" : "free";
}

/* ---------- Rendering: Raumplan ---------- */

function renderElement(svg, element) {
  const color = element.color || ELEMENT_COLORS[element.type] || "#e5e7eb";
  const group = document.createElementNS(SVG_NS, "g");
  const cx = element.x + element.w / 2;
  const cy = element.y + element.h / 2;
  if (element.rotation) group.setAttribute("transform", `rotate(${element.rotation} ${cx} ${cy})`);

  if (element.type !== "label") {
    const rect = document.createElementNS(SVG_NS, "rect");
    rect.setAttribute("x", element.x);
    rect.setAttribute("y", element.y);
    rect.setAttribute("width", element.w);
    rect.setAttribute("height", element.h);
    rect.setAttribute("fill", color);
    if (element.type === "corridor" || element.type === "zone") {
      rect.setAttribute("stroke", "#9ca3af");
      rect.setAttribute("stroke-dasharray", "6 4");
      rect.setAttribute("rx", "6");
    }
    group.appendChild(rect);
  }
  if (element.text) {
    const text = document.createElementNS(SVG_NS, "text");
    text.setAttribute("x", cx);
    text.setAttribute("y", cy + 5);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("font-size", "15");
    text.setAttribute("fill", element.type === "label" ? (element.color || "#374151") : "#374151");
    text.textContent = element.text;
    group.appendChild(text);
  }
  svg.appendChild(group);
}

function renderDesk(svg, desk) {
  const state = deskState(desk.id);
  const group = document.createElementNS(SVG_NS, "g");
  group.classList.add("desk-shape");
  group.setAttribute("tabindex", "0");
  group.setAttribute("role", "button");
  group.setAttribute("aria-label", `Schreibtisch ${desk.name}, ${STATE_LABELS[state]}`);
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  if (desk.rotation) group.setAttribute("transform", `rotate(${desk.rotation} ${cx} ${cy})`);

  const rect = document.createElementNS(SVG_NS, "rect");
  rect.classList.add("desk-rect");
  rect.setAttribute("x", desk.x);
  rect.setAttribute("y", desk.y);
  rect.setAttribute("width", desk.w);
  rect.setAttribute("height", desk.h);
  rect.setAttribute("rx", "8");
  rect.setAttribute("fill", STATE_COLORS[state]);
  group.appendChild(rect);

  // Stuhl-Andeutung
  const chair = document.createElementNS(SVG_NS, "circle");
  chair.setAttribute("cx", cx);
  chair.setAttribute("cy", desk.y + desk.h + 12);
  chair.setAttribute("r", "8");
  chair.setAttribute("fill", "#94a3b8");
  group.appendChild(chair);

  const name = document.createElementNS(SVG_NS, "text");
  name.classList.add("desk-label");
  name.setAttribute("x", cx);
  name.setAttribute("y", cy);
  name.setAttribute("text-anchor", "middle");
  name.textContent = desk.name;
  group.appendChild(name);

  const stateText = document.createElementNS(SVG_NS, "text");
  stateText.classList.add("desk-state");
  stateText.setAttribute("x", cx);
  stateText.setAttribute("y", cy + 16);
  stateText.setAttribute("text-anchor", "middle");
  stateText.textContent = STATE_LABELS[state];
  group.appendChild(stateText);

  const open = () => openDialog(desk);
  group.addEventListener("click", open);
  group.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      open();
    }
  });
  svg.appendChild(group);
}

function renderPlan() {
  const svg = el("plan-svg");
  svg.querySelectorAll("g").forEach((g) => g.remove());
  if (!currentRoom) return;
  const layout = currentRoom.layout || { width: 1000, height: 600, elements: [] };
  svg.setAttribute("viewBox", `0 0 ${layout.width} ${layout.height}`);
  el("plan-title").textContent = `Raumplan ${currentRoom.name} (${currentRoom.room_number})`;

  const bg = document.createElementNS(SVG_NS, "g");
  const floor = document.createElementNS(SVG_NS, "rect");
  floor.setAttribute("x", 0); floor.setAttribute("y", 0);
  floor.setAttribute("width", layout.width); floor.setAttribute("height", layout.height);
  floor.setAttribute("fill", "#fafaf9");
  bg.appendChild(floor);
  svg.appendChild(bg);

  (layout.elements || []).forEach((element) => renderElement(svg, element));
  currentRoom.desks.forEach((desk) => renderDesk(svg, desk));
}

/* ---------- Rendering: Liste ---------- */

function renderList() {
  const tbody = el("desk-table").querySelector("tbody");
  tbody.innerHTML = "";
  if (!currentRoom) return;
  for (const desk of currentRoom.desks) {
    const state = deskState(desk.id);
    const params = Object.entries(desk.params || {})
      .map(([k, v]) => `${k}: ${v === "true" ? "ja" : v === "false" ? "nein" : v}`)
      .join(", ") || "–";
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(desk.name)}</th>
      <td>${escapeHtml(params)}</td>
      <td><span class="badge ${state === "free" ? "green" : state === "partial" ? "gray" : "red"}">${STATE_LABELS[state]}</span></td>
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

function renderAll() {
  renderPlan();
  renderList();
  el("room-info").textContent = currentRoom
    ? `${currentRoom.name} (Raumnummer ${currentRoom.room_number})${currentRoom.description ? " – " + currentRoom.description : ""}`
    : "";
}

/* ---------- Daten laden ---------- */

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
    button.textContent = `${room.name} (${room.room_number})`;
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
  clearStatus(el("dialog-status"));

  const state = deskState(desk.id);
  el("dialog-book").disabled = state === "booked" || !me.user.permissions.includes("booking.create");
  dialog.showModal();
}

function setupDialog() {
  el("dialog-close").addEventListener("click", () => el("desk-dialog").close());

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
      await loadAvailability();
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

function setupControls() {
  const cfg = settings();
  const dateInput = el("booking-date");
  dateInput.value = todayIso();
  dateInput.max = addDaysIso(todayIso(), cfg.horizon_days);
  if (!cfg.history_enabled) dateInput.min = todayIso();
  dateInput.addEventListener("change", loadAvailability);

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

  const planButton = el("view-plan");
  const listButton = el("view-list");
  const setView = (plan) => {
    el("plan-view").hidden = !plan;
    el("list-view").hidden = plan;
    planButton.setAttribute("aria-pressed", String(plan));
    listButton.setAttribute("aria-pressed", String(!plan));
  };
  planButton.addEventListener("click", () => setView(true));
  listButton.addEventListener("click", () => setView(false));
}

async function init() {
  me = await initShell("buchen");
  setupControls();
  setupDialog();
  rooms = await api("/api/rooms");
  if (!rooms.length) {
    showStatus(status(), "Es sind noch keine Räume angelegt.", "info");
    return;
  }
  currentRoom = rooms[0];
  renderRoomTabs();
  await loadAvailability();
}

init().catch((err) => showStatus(status(), err.message, "error"));

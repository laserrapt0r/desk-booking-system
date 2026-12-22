/* Startseite: heutige Reservierungen, Anwesenheit und
   Raumnummern-Autovervollständigung. */
import { api } from "../api.js";
import { canCancel, clearStatus, el, escapeHtml, fmtBookingTime, showStatus, todayIso } from "../common.js";
import { loadAvailability } from "./main.js";
import { state, status } from "./state.js";

export async function loadTodayBookings() {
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
      const time = fmtBookingTime(b, "ganzer Tag");
      const forWhom = b.for_me ? "" : ` – für ${escapeHtml(b.booked_for)}`;
      const place = b.zimmer ? `Raum ${escapeHtml(b.zimmer)}` : `Bereich ${escapeHtml(b.room_number)}`;
      item.innerHTML = `${place}, ${escapeHtml(b.desk_name)} (${time})${forWhom} `;
      list.appendChild(item);
      if (!canCancel(b)) continue;
      const release = document.createElement("button");
      release.type = "button";
      release.className = "small danger";
      release.textContent = "Freigeben";
      release.addEventListener("click", async () => {
        if (!confirm(`Reservierung für ${b.desk_name} (${time}) freigeben?`)) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          // Erst neu laden (loadAvailability leert die Statuszeile), dann melden
          await Promise.all([loadTodayBookings(), loadAvailability()]);
          showStatus(status(), "Die Reservierung wurde freigegeben.", "success");
        } catch (err) {
          showStatus(status(), err.message, "error");
        }
      });
      item.appendChild(release);
    }
    box.appendChild(list);
  } catch (err) {
    box.innerHTML = `<p class="hint">${escapeHtml(err.message)}</p>`;
  }
}

export async function loadPresence() {
  try {
    const data = await api("/api/presence");
    // Zwischenzeitlich in der Administration umgestellt: Dialog zieht mit
    state.me.settings.presence_visibility = data.visibility;
    el("presence-card").hidden = data.visibility === "off";
    el("presence-details").hidden = !data.can_view;
    el("presence-audience").textContent = data.visibility === "permission"
      ? `Ihre Angabe sehen nur Personen mit folgenden Rollen: ${data.audience.join(", ") || "derzeit keine"}.`
      : "Ihre Angabe sehen alle angemeldeten Personen.";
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

export async function loadRoomNumbers() {
  try {
    state.roomNumbers = await api("/api/room-numbers");
  } catch { state.roomNumbers = []; }
}

/** Eigene Autocomplete-Liste für das Raumnummern-Feld:
 *  Klick ins leere Feld zeigt alle Räume, Tippen filtert. */
export function setupRoomAutocomplete() {
  const input = el("presence-room");
  const listEl = el("room-ac-list");

  function renderOptions() {
    const query = input.value.trim().toLowerCase();
    if (!state.roomNumbers.length) {
      // Keine Datenbasis: erklären statt schweigen
      listEl.innerHTML = '<li class="ac-empty" aria-disabled="true">Keine Raumnummern vorhanden – '
        + "im Raumeditor je Zimmer eine Raumnummer vergeben.</li>";
      listEl.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }
    const matches = state.roomNumbers.filter((n) => n.toLowerCase().includes(query));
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

export function setupPresence() {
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

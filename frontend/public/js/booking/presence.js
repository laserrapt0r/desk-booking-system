/* Startseite: heutige Reservierungen, Anwesenheit und
   Raumnummern-Autovervollständigung. */
import { api } from "../api.js";
import { clearStatus, el, escapeHtml, fmtBookingTime, latestOnly, nameAction, refocus, setText, showStatus, todayIso } from "../common.js";
import { t, tName } from "../i18n.js";
import { loadAvailability } from "./main.js";
import { state, status } from "./state.js";

/** Nach Buchung oder Storno alles erneuern, was davon abhängt: Plan, heutige
 *  Reservierungen und die daraus automatisch gesetzte Anwesenheit. */
export async function reloadBookings() {
  await Promise.all([loadAvailability(), loadTodayBookings(), loadPresence()]);
}

// Zwei Freigaben kurz nacheinander: Die ältere Antwort darf die neuere nicht überschreiben
const fetchMine = latestOnly(() => api("/api/bookings/mine"));
const fetchPresence = latestOnly(() => api("/api/presence"));

export async function loadTodayBookings() {
  const box = el("today-bookings");
  try {
    const { stale, value: data } = await fetchMine();
    if (stale) return;
    const todays = data.bookings.filter((b) => b.start.slice(0, 10) === todayIso(b.timezone));
    if (!todays.length) {
      box.innerHTML = `<p class="hint">${t("Keine Reservierungen für heute.")}</p>`;
      return;
    }
    box.innerHTML = "";
    const list = document.createElement("ul");
    list.className = "today-list";
    list.setAttribute("role", "list"); // ohne Aufzählungspunkte sagt Safari sonst keine Liste an
    for (const b of todays) {
      const item = document.createElement("li");
      const time = fmtBookingTime(b, t("ganzer Tag"));
      const forWhom = b.for_me ? "" : ` · ${t("für {name}", { name: escapeHtml(b.booked_for) })}`;
      const place = b.zimmer ? t("Raum {room}", { room: escapeHtml(b.zimmer) })
        : t("Bereich {area}", { area: escapeHtml(b.room_number) });
      item.innerHTML = `<div class="today-text"><strong>${escapeHtml(b.desk_name)}</strong> <span>${place}</span>
        <div class="hint">${escapeHtml(time)}${forWhom}</div></div>`;
      list.appendChild(item);
      if (!b.can_cancel) continue;
      const release = document.createElement("button");
      release.type = "button";
      release.className = "small danger outline";
      release.textContent = t("Freigeben");
      nameAction(release, `${b.desk_name}, ${time}`);
      release.addEventListener("click", async () => {
        if (!confirm(t("Reservierung für {desk} ({time}) freigeben?", { desk: b.desk_name, time }))) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          // Erst neu laden (loadAvailability leert die Statuszeile), dann melden
          await reloadBookings();
          showStatus(status(), t("Die Reservierung wurde freigegeben."), "success");
        } catch (err) {
          if (err.status === 404) await reloadBookings();  // anderswo schon storniert
          showStatus(status(), err.message, "error");
        } finally {
          refocus();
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
    const { stale, value: data } = await fetchPresence();
    if (stale) return;
    // Zwischenzeitlich in der Administration umgestellt: Dialog zieht mit
    state.me.settings.presence_visibility = data.visibility;
    state.presenceShown = { visibility: data.visibility, audience: data.audience };
    el("presence-card").hidden = data.visibility === "off";
    el("presence-details").hidden = !data.can_view;
    el("presence-audience").textContent = data.visibility === "permission"
      ? t("Ihre Angabe sehen nur Personen mit folgenden Rollen: {roles}.", { roles: data.audience.map(tName).join(", ") || t("derzeit keine") })
      : t("Ihre Angabe sehen alle angemeldeten Personen.");
    const present = data.me.present;
    let mine = t("Sie sind aktuell als abwesend gebucht.");
    if (present) {
      mine = data.me.room_number
        ? t("Sie sind als anwesend gebucht (Raum {room}).", { room: data.me.room_number })
        : t("Sie sind als anwesend gebucht.");
    }
    setText(el("presence-me"), mine);
    // Nur die jeweils sinnvolle Aktion anbieten:
    // anwesend buchen nur wenn abwesend, abwesend buchen nur wenn anwesend
    el("presence-in").hidden = present;
    el("presence-room-field").hidden = present;
    el("presence-out").hidden = !present;
    el("presence-count").textContent = String(data.present.length);
    const tbody = el("presence-table").querySelector("tbody");
    tbody.innerHTML = data.present
      .map((p) => `<tr><td>${escapeHtml(p.display_name)}</td><td>${escapeHtml(p.room_number || "–")}</td></tr>`)
      .join("") || `<tr><td colspan="2">${t("Niemand als anwesend gebucht.")}</td></tr>`;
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

  function close() {
    listEl.hidden = true;
    setText(el("room-ac-status"), "");
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  /** Markierung per Pfeiltaste weiterbewegen (am Ende von vorn). */
  function moveActive(step) {
    if (listEl.hidden) renderOptions();
    const options = [...listEl.querySelectorAll('[role="option"]')];
    if (!options.length) return;
    const current = options.findIndex((o) => o.getAttribute("aria-selected") === "true");
    const next = current < 0 ? (step > 0 ? 0 : options.length - 1) : (current + step + options.length) % options.length;
    options.forEach((o, i) => o.setAttribute("aria-selected", String(i === next)));
    options[next].scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", options[next].id);
  }

  /** Hinweis statt Vorschlägen: in der Liste zu sehen, vorgelesen aus der Statuszeile. */
  function showNote(text) {
    listEl.innerHTML = `<li class="ac-empty" aria-hidden="true">${text}</li>`;
    listEl.hidden = false;
    input.setAttribute("aria-expanded", "false");
    setText(el("room-ac-status"), text);
  }

  function renderOptions() {
    input.removeAttribute("aria-activedescendant");
    const query = input.value.trim().toLowerCase();
    if (!state.roomNumbers.length) {
      // Keine Datenbasis: erklären statt schweigen
      showNote(t("Keine Raumnummern vorhanden – im Raumeditor je Zimmer eine Raumnummer vergeben."));
      return;
    }
    const matches = state.roomNumbers.filter((n) => n.toLowerCase().includes(query));
    if (!matches.length) {
      showNote(t("Keine passende Raumnummer."));
      return;
    }
    setText(el("room-ac-status"), "");
    listEl.innerHTML = matches
      .map((n, i) => `<li role="option" id="room-ac-${i}" aria-selected="false">${escapeHtml(n)}</li>`)
      .join("");
    listEl.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  input.addEventListener("focus", renderOptions);
  input.addEventListener("input", renderOptions);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
    else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      moveActive(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Enter" && !listEl.hidden) {
      const active = listEl.querySelector('[aria-selected="true"]');
      if (!active) return;
      event.preventDefault();
      input.value = active.textContent;
      close();
    }
  });
  input.addEventListener("blur", close);
  listEl.addEventListener("mousedown", (event) => {
    // mousedown statt click, damit der Blur des Feldes die Auswahl nicht verhindert
    event.preventDefault();  // auch beim Greifen der Bildlaufleiste
    const li = event.target.closest('[role="option"]');
    if (!li) return;
    input.value = li.textContent;
    close();
  });
  input.addEventListener("click", () => { if (listEl.hidden) renderOptions(); });
}

export function setupPresence() {
  const presenceStatus = el("presence-status");
  el("presence-in").addEventListener("click", async () => {
    clearStatus(presenceStatus);
    try {
      await api("/api/presence", {
        method: "POST",
        body: {
          present: true, room_number: el("presence-room").value.trim(), shown: state.presenceShown,
          location_id: state.currentRoom?.location_id ?? null,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone ?? "",
        },
      });
      el("presence-room").value = "";
      await loadPresence();
      el("presence-out").focus();  // der gedrückte Knopf ist jetzt ausgeblendet
    } catch (err) {
      if (err.status === 409) await loadPresence();  // zeigt den jetzigen Personenkreis
      showStatus(presenceStatus, err.message, "error");
    }
  });
  el("presence-out").addEventListener("click", async () => {
    clearStatus(presenceStatus);
    try {
      await api("/api/presence", { method: "POST", body: { present: false } });
      await loadPresence();
      el("presence-in").focus();
    } catch (err) {
      showStatus(presenceStatus, err.message, "error");
    }
  });
}

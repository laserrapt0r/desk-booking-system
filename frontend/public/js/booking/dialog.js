/** Zeitraum aus dem Buchungsdialog (dort wird er erst nach Tischwahl festgelegt). */
import { api } from "../api.js";
import { clearFieldError, clearStatus, el, escapeHtml, fieldError, fmtBookingTime, fmtDate, latestOnly, setText, showStatus, todayIso, zoneNote } from "../common.js";
import { t, tName } from "../i18n.js";
import { reloadRooms } from "./main.js";
import { reloadBookings } from "./presence.js";
import { resetSeries, seriesActive, seriesFields, seriesProblem, setupSeries } from "./series.js";
import { deskState, roomZone, settings, state, status } from "./state.js";

export function dialogInterval() {
  if (el("booking-mode").value === "day") return { fullDay: true };
  return {
    fullDay: false,
    from: Number(el("hour-from").value),
    to: Number(el("hour-to").value),
  };
}

export function bookingListHtml(deskId) {
  const bookings = state.availability.bookings?.[deskId] || [];
  if (!bookings.length) return `<p>${t("Keine Buchungen an diesem Tag.")}</p>`;
  const items = bookings
    .map((b) => {
      const time = fmtBookingTime(b);
      const who = b.booked_for ? ` – ${escapeHtml(b.booked_for)}` : "";
      const mine = b.mine ? ` <span class="badge blue">${t("eigene")}</span>` : "";
      const cancel = b.can_cancel && b.id
        ? ` <button type="button" class="small danger" data-cancel="${b.id}" aria-label="${t("Stornieren")}: ${time}${who}">${t("Stornieren")}</button>`
        : "";
      return `<li>${time}${who}${mine}${cancel}</li>`;
    })
    .join("");
  return `<ul>${items}</ul>`;
}

/** Vorschau der Serie und Knopf "Buchen" an die Eingaben anpassen. */
const formChanged = () => el("booking-form").dispatchEvent(new Event("change"));

/** Vergangenheitsansicht: Dort lässt sich nachsehen, aber nichts mehr buchen. */
const isPast = () => el("booking-date").value < todayIso(roomZone());

/** "Buchen" nur, wenn noch etwas frei ist – bei einer Serie können andere Tage frei sein. */
function syncBookButton() {
  const occupancy = deskState(state.selectedDesk);
  el("dialog-book").disabled = ["assigned", "inactive", "unknown"].includes(occupancy)
    || (occupancy === "booked" && !seriesActive())
    || isPast() || !state.me.user.permissions.includes("booking.create");
}

/** Buchungen des Tischs samt Storno-Knöpfen. */
function renderDialogBookings(desk) {
  const occupancy = deskState(desk);
  el("dialog-bookings").innerHTML = occupancy === "unknown"
    ? `<p>${t("Die Belegung konnte nicht geladen werden.")}</p>` : bookingListHtml(desk.id);
  syncBookButton();
  el("dialog-bookings").querySelectorAll("[data-cancel]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!confirm(t("Diese Buchung wirklich stornieren?"))) return;
      try {
        await api(`/api/bookings/${button.dataset.cancel}`, { method: "DELETE" });
        await reloadBookings();
        if (isShown(desk)) {  // Eingaben bleiben stehen
          clearStatus(el("dialog-status"));
          renderDialogBookings(desk);
          formChanged();
          el("dialog-close").focus();
        }
      } catch (err) {
        await showOutdated(desk, err);
      }
    });
  });
}

/** Zeigt der Dialog noch diesen Tisch? Während einer Anfrage kann er geschlossen
 *  oder für einen anderen Tisch geöffnet worden sein. */
const isShown = (desk) => el("desk-dialog").open && state.selectedDesk?.id === desk.id;

/** Meldung im Dialog; war der angezeigte Stand überholt (inzwischen gebucht, storniert,
 *  fest vergeben oder deaktiviert), alles erneuern – die Eingaben bleiben stehen. */
async function showOutdated(desk, err) {
  if ([404, 409].includes(err.status)) {
    await reloadRooms();
    await reloadBookings();
    if (isShown(desk)) {
      const current = state.currentRoom.desks.find((d) => d.id === desk.id);
      if (current) {
        state.selectedDesk = current;
        const focused = el("dialog-bookings").contains(document.activeElement);
        renderDialogBookings(current);
        formChanged();
        if (focused) el("dialog-close").focus();
      } else {
        el("desk-dialog").close();  // Tisch gibt es nicht mehr
      }
    }
  }
  if (isShown(desk)) showStatus(el("dialog-status"), err.message, "error");
  else showStatus(status(), t("Schreibtisch {desk}: {message}", { desk: desk.name, message: err.message }), "error");
}

export function openDialog(desk) {
  state.selectedDesk = desk;
  state.selectedUser = null;
  clearTimeout(searchTimer);
  searchUsers.invalidate();
  const dialog = el("desk-dialog");
  if (!dialog.open) state.dialogKey = document.activeElement?.dataset?.focusKey || null;
  el("dialog-title").textContent = t("Schreibtisch {desk} – {area}", { desk: desk.name, area: state.currentRoom.name });
  const params = Object.entries(desk.params || {})
    .map(([k, v]) => `<li>${escapeHtml(tName(k))}: ${v === "true" ? t("ja") : v === "false" ? t("nein") : escapeHtml(v)}</li>`)
    .join("");
  el("dialog-body").innerHTML = `
    ${params ? `<h3>${t("Ausstattung")}</h3><ul>${params}</ul>` : ""}
    <h3>${t("Buchungen am {date}", { date: fmtDate(el("booking-date").value) })}</h3>
    ${zoneNote(roomZone(), el("booking-date").value) ? `<p class="hint">${escapeHtml(zoneNote(roomZone(), el("booking-date").value))}</p>` : ""}
    <div id="dialog-bookings"></div>`;
  renderDialogBookings(desk);

  const canBookOthers = state.me.user.permissions.includes("booking.others");
  el("for-whom-box").hidden = !canBookOthers;
  el("for-self").checked = true;
  el("user-search-box").hidden = true;
  el("extern-box").hidden = true;
  el("user-results").innerHTML = "";
  el("user-selected").textContent = "";
  el("user-count").textContent = "";
  el("user-search").value = "";
  el("extern-name").value = "";
  el("auto-presence").checked = false;  // Privacy by default
  el("auto-presence-box").hidden = settings().presence_visibility === "off";  // Standard: Buchung für mich selbst
  el("auto-presence-time-box").hidden = true;
  el("auto-presence-time").value = "8";
  // Zeitraum-Wahl zurücksetzen: Standard "Ganzer Tag" (falls erlaubt)
  const modeSelect = el("booking-mode");
  modeSelect.value = settings().allow_daily ? "day" : "hours";
  syncDialogHourFields();
  resetSeries();
  el("timeframe-box").hidden = isPast();
  if (isPast()) for (const id of ["series-box", "for-whom-box", "auto-presence-box"]) el(id).hidden = true;
  syncBookButton();
  clearStatus(el("dialog-status"));

  const occupancy = deskState(desk);
  if (occupancy === "assigned") {
    showStatus(el("dialog-status"),
      desk.assigned_to
      ? t("Fester Arbeitsplatz von {name} – nicht frei buchbar.", { name: desk.assigned_to })
      : t("Fester Arbeitsplatz – nicht frei buchbar."), "info");
  } else if (isPast()) {
    showStatus(el("dialog-status"), t("Dieser Tag ist vorbei: Buchen ist nicht mehr möglich."), "info");
  }
  if (!dialog.open) dialog.showModal();
}

/** Von/Bis-Felder im Dialog nur bei Buchungsart "Zeitspanne" zeigen;
 *  Uhrzeiten der Anwesenheitsanzeige auf die gewählte Zeit begrenzen. */
export function syncDialogHourFields() {
  const hourly = el("booking-mode").value === "hours";
  el("hour-from-field").hidden = !hourly;
  el("hour-to-field").hidden = !hourly;
  syncPresenceHours();
}

/** Uhrzeiten für "automatisch anwesend": nur vor dem Buchungsende (sonst lehnt
 *  der Server ab). Standard 8 Uhr; liegt das nicht davor, der Buchungsbeginn. */
function syncPresenceHours() {
  const select = el("auto-presence-time");
  const interval = dialogInterval();
  const end = interval.fullDay ? 24 : interval.to;
  let hour = Number(select.value || 8);
  if (hour >= end) hour = Math.min(interval.from, end - 1);
  select.innerHTML = "";
  for (let h = 0; h < end; h += 1) {
    select.insertAdjacentHTML("beforeend", `<option value="${h}">${String(h).padStart(2, "0")}:00</option>`);
  }
  select.value = String(hour);
}

let searchTimer = null;
const searchUsers = latestOnly((query) => api(`/api/users/search?q=${encodeURIComponent(query)}`));

export function setupDialog() {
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
  for (const id of ["hour-from", "hour-to"]) el(id).addEventListener("change", syncPresenceHours);
  syncDialogHourFields();

  // Auto-Anwesenheit: Uhrzeitwahl nur sichtbar, wenn aktiviert
  el("auto-presence").addEventListener("change", (event) => {
    el("auto-presence-time-box").hidden = !event.target.checked;
  });

  document.querySelectorAll('input[name="for-whom"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      clearFieldError(el("dialog-status"));  // der Fehler betraf die bisherige Auswahl
      el("user-search-box").hidden = radio.value !== "user" || !radio.checked;
      el("extern-box").hidden = radio.value !== "extern" || !radio.checked;
      // Anwesenheitsanzeige gilt nur für die eigene Person
      const forSelf = document.querySelector('input[name="for-whom"]:checked')?.value === "self";
      el("auto-presence-box").hidden = !forSelf || settings().presence_visibility === "off";
      if (!forSelf) {
        el("auto-presence").checked = false;
        el("auto-presence-time-box").hidden = true;
      }
    });
  });

  el("user-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    // Neue Suche hebt die Auswahl auf: sonst bucht Enter für die vorher gewählte Person
    if (state.selectedUser) {
      state.selectedUser = null;
      el("user-selected").textContent = "";
      formChanged();
    }
    const query = el("user-search").value.trim();
    if (query.length < 2) {
      searchUsers.invalidate();  // noch laufende Suche darf die Liste nicht füllen
      el("user-results").innerHTML = "";
      setText(el("user-count"), "");
      return;
    }
    searchTimer = setTimeout(async () => {
      try {
        // Nur die Antwort der zuletzt gestellten Suche anzeigen
        const response = await searchUsers(query);
        if (response.stale) return;
        const results = response.value;
        const box = el("user-results");
        box.innerHTML = "";
        results.forEach((entry) => {
          const option = document.createElement("button");
          option.type = "button";
          option.className = "secondary small";
          option.style.margin = "0.15rem 0.15rem 0 0";
          option.textContent = `${entry.display_name} (${entry.username}, ${entry.source === "ldap" ? "AD" : t("lokal")})`;
          option.addEventListener("click", () => {
            state.selectedUser = entry;
            el("user-selected").textContent = t("Ausgewählt: {name} ({username})", { name: entry.display_name, username: entry.username });
            clearStatus(el("dialog-status"));  // z. B. "Bitte zuerst einen Benutzer auswählen."
            formChanged();
          });
          box.appendChild(option);
        });
        setText(el("user-count"), results.length ? t("Treffer: {n}", { n: results.length }) : t("Keine Treffer."));
      } catch (err) {
        showStatus(el("dialog-status"), err.message, "error");
      }
    }, 300);
  });

  el("booking-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const desk = state.selectedDesk;
    const problem = targetProblem() || (seriesActive() ? seriesProblem() : "");
    if (problem) {
      const noDay = !document.querySelector("#series-days input:checked");
      const field = targetProblem() ? el(targetMode() === "user" ? "user-search" : "extern-name")
        : noDay ? document.querySelector("#series-days input") : el("series-until");
      fieldError(field, el("dialog-status"), problem);
      return;
    }
    try {
      let message = t("Buchung für Schreibtisch {desk} wurde angelegt.", { desk: desk.name });
      if (seriesActive()) {
        const { days, booked } = await api("/api/bookings/series", { method: "POST", body: { ...bookingPayload(), ...seriesFields() } });
        message = t("Serie für Schreibtisch {desk}: {n} von {total} Terminen gebucht.", { desk: desk.name, n: booked, total: days.length });
      } else {
        await api("/api/bookings", { method: "POST", body: bookingPayload() });
      }
      if (isShown(desk)) el("desk-dialog").close();
      // Erst neu laden (loadAvailability leert die Statuszeile), dann melden
      await reloadBookings();
      showStatus(status(), message, "success");
    } catch (err) {
      await showOutdated(desk, err);
    }
  });
  setupSeries(targetProblem, () => ({ ...bookingPayload(), ...seriesFields() }));
  el("series-days").addEventListener("change", () => clearFieldError(el("dialog-status")));
  el("booking-form").addEventListener("change", syncBookButton);
  el("extern-name").addEventListener("input", formChanged);
}

const targetMode = () => document.querySelector('input[name="for-whom"]:checked')?.value || "self";

/** Fehlt noch die Angabe, für wen gebucht wird? Meldung, sonst "". */
function targetProblem() {
  if (targetMode() === "user" && !state.selectedUser) return t("Bitte zuerst einen Benutzer auswählen.");
  if (targetMode() === "extern" && !el("extern-name").value.trim()) return t("Bitte den Namen der externen Person eingeben.");
  return "";
}

/** Eingaben des Dialogs als Buchungsanfrage. */
function bookingPayload() {
  const interval = dialogInterval();
  const mode = targetMode();
  return {
    desk_id: state.selectedDesk.id,
    date: el("booking-date").value,
    full_day: interval.fullDay,
    ...(interval.fullDay ? {} : { start_hour: interval.from, end_hour: interval.to }),
    auto_presence: mode === "self" && el("auto-presence").checked,  // Anwesenheit nur für sich selbst
    auto_presence_hour: Number(el("auto-presence-time").value),
    presence_shown: state.presenceShown,
    ...(mode === "user" ? { for_username: state.selectedUser.username } : {}),
    ...(mode === "extern" ? { external_name: el("extern-name").value.trim() } : {}),
  };
}

export function fillHourSelects() {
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
  // Üblich 8–17 Uhr, begrenzt auf das buchbare Zeitfenster (z. B. nur 18–22 Uhr)
  from.value = String(Math.min(Math.max(cfg.day_start, 8), cfg.day_end - 1));
  to.value = String(Math.max(Math.min(cfg.day_end, 17), Number(from.value) + 1));
}

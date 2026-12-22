/* Administration: alle Buchungen aller Personen einsehen und aufheben.
   Datumsspanne einstellbar; Rückblick höchstens 30 Tage (ältere Buchungen
   werden automatisch endgültig gelöscht). */
import { api } from "./api.js";
import { clearStatus, latestOnly, refocus, showStatus, escapeHtml, todayIso, addDaysIso, fmtBookingLabel, fmtDate, canCancel } from "./common.js";
import { initAdmin } from "./admin-common.js";

const status = document.getElementById("page-status");
const tbody = document.getElementById("bookings-body");
const moreButton = document.getElementById("bookings-more");

// Zeilen je Abschnitt: zehntausende auf einmal ließen den Browser stocken
const PAGE_SIZE = 500;
let bookings = [];
let shown = 0;

// Beim schnellen Ändern der Spanne zählt nur die zuletzt gestellte Anfrage
const fetchBookings = latestOnly((start, end) => api(`/api/admin/bookings?start=${start}&end=${end}`));

/** Laden auf Wunsch des Benutzers: eine frühere Meldung ist damit überholt. */
function reload() {
  clearStatus(status);
  return load();
}

async function load({ keepShown = false } = {}) {
  const start = document.getElementById("range-start").value;
  const end = document.getElementById("range-end").value;
  if (!start || !end) return;
  let data;
  try {
    const response = await fetchBookings(start, end);
    if (response.stale) return;
    data = response.value;
  } catch (err) {
    showStatus(status, err.message, "error");
    return;
  }
  document.getElementById("retention-hint").textContent =
    `Buchungen werden ${data.retention_days} Tage nach ihrem Ende automatisch endgültig gelöscht. `
    + `Frühester anzeigbarer Tag: ${fmtDate(data.earliest)}.`;

  document.getElementById("empty-hint").hidden = data.bookings.length > 0;
  // Nach einem Storno gleich viele Zeilen zeigen wie zuvor
  const visible = keepShown ? shown : 0;
  bookings = data.bookings;
  shown = 0;
  tbody.innerHTML = "";
  showMore(Math.max(PAGE_SIZE, visible));
}

/** Die nächsten Buchungen anhängen; der Knopf bleibt, solange weitere folgen. */
function showMore(count = PAGE_SIZE) {
  const next = bookings.slice(shown, shown + count);
  shown += next.length;
  moreButton.hidden = shown >= bookings.length;
  moreButton.textContent = `Weitere anzeigen (${shown} von ${bookings.length})`;
  for (const b of next) {
    const row = document.createElement("tr");
    const badge = b.status === "active" ? "green" : "gray";
    const statusLabel = b.status === "active" ? "aktiv" : "storniert";
    row.innerHTML = `
      <td>${fmtBookingLabel(b)}</td>
      <th scope="row">${escapeHtml(b.desk_name)}</th>
      <td>${escapeHtml(b.zimmer || "–")}</td>
      <td>${escapeHtml(b.area_name)} (${escapeHtml(b.area_number)})</td>
      <td>${escapeHtml(b.booked_for)}</td>
      <td>${escapeHtml(b.booked_by)}</td>
      <td><span class="badge ${badge}">${statusLabel}</span></td>
      <td></td>`;
    if (b.status === "active" && canCancel(b)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "small danger";
      button.textContent = "Aufheben";
      button.setAttribute("aria-label",
        `Buchung von ${b.booked_for} (${b.desk_name}, ${fmtBookingLabel(b)}) aufheben`);
      button.addEventListener("click", async () => {
        if (!confirm(`Buchung von ${b.booked_for} für ${b.desk_name} (${fmtBookingLabel(b)}) wirklich aufheben?`)) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          showStatus(status, "Die Buchung wurde aufgehoben.", "success");
          await load({ keepShown: true });
          refocus();
        } catch (err) {
          showStatus(status, err.message, "error");
        }
      });
      row.lastElementChild.appendChild(button);
    }
    tbody.appendChild(row);
  }
}

async function init() {
  await initAdmin("buchungen", "admin.rooms");
  const startInput = document.getElementById("range-start");
  const endInput = document.getElementById("range-end");
  startInput.value = addDaysIso(todayIso(), -30);
  endInput.value = addDaysIso(todayIso(), 30);
  startInput.min = addDaysIso(todayIso(), -30);
  document.getElementById("range-apply").addEventListener("click", reload);
  startInput.addEventListener("change", reload);
  endInput.addEventListener("change", reload);
  moreButton.addEventListener("click", () => showMore());
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

/* Administration: alle Buchungen aller Personen einsehen und aufheben.
   Datumsspanne einstellbar; Rückblick höchstens 30 Tage (ältere Buchungen
   werden automatisch endgültig gelöscht). */
import { api } from "./api.js";
import { clearStatus, latestOnly, refocus, showStatus, escapeHtml, todayIso, addDaysIso, fmtBookingLabel, fmtDate } from "./common.js";
import { initAdmin } from "./admin-common.js";
import { t } from "./i18n.js";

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
    t("Buchungen werden {days} Tage nach ihrem Ende automatisch endgültig gelöscht. Frühester anzeigbarer Tag: {date}.", { days: data.retention_days, date: fmtDate(data.earliest) });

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
  moreButton.textContent = t("Weitere anzeigen ({shown} von {total})", { shown, total: bookings.length });
  for (const b of next) {
    const row = document.createElement("tr");
    const badge = b.status === "active" ? "green" : "gray";
    const statusLabel = b.status === "active" ? t("aktiv") : t("storniert");
    row.innerHTML = `
      <td>${fmtBookingLabel(b)}</td>
      <th scope="row">${escapeHtml(b.desk_name)}</th>
      <td>${escapeHtml(b.zimmer || "–")}</td>
      <td>${escapeHtml(b.area_name)} (${escapeHtml(b.area_number)})</td>
      <td>${escapeHtml(b.booked_for)}</td>
      <td>${escapeHtml(b.booked_by)}</td>
      <td><span class="badge ${badge}">${statusLabel}</span></td>
      <td></td>`;
    if (b.can_cancel) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "small danger";
      button.textContent = t("Aufheben");
      button.setAttribute("aria-label",
        t("Buchung von {person} ({desk}, {time}) aufheben", { person: b.booked_for, desk: b.desk_name, time: fmtBookingLabel(b) }));
      button.addEventListener("click", async () => {
        if (!confirm(t("Buchung von {person} für {desk} ({time}) wirklich aufheben?", { person: b.booked_for, desk: b.desk_name, time: fmtBookingLabel(b) }))) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          showStatus(status, t("Die Buchung wurde aufgehoben."), "success");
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
  const me = await initAdmin("buchungen", "admin.rooms");
  const today = todayIso(me.settings.timezone);
  const startInput = document.getElementById("range-start");
  const endInput = document.getElementById("range-end");
  startInput.value = addDaysIso(today, -30);
  endInput.value = addDaysIso(today, 30);
  startInput.min = addDaysIso(today, -30);
  document.getElementById("range-apply").addEventListener("click", reload);
  startInput.addEventListener("change", reload);
  endInput.addEventListener("change", reload);
  moreButton.addEventListener("click", () => showMore());
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

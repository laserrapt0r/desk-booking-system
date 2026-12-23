/* "Meine Buchungen": Übersicht und Stornierung. */
import { api } from "./api.js";
import { initShell, showStatus, escapeHtml, fmtBookingLabel, canCancel, guard, latestOnly, refocus } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
const tbody = document.getElementById("bookings-body");

const fetchBookings = latestOnly((includePast) => api(`/api/bookings/mine?include_past=${includePast}`));

async function load() {
  const includePast = document.getElementById("include-past").checked;
  const response = await fetchBookings(includePast);
  if (response.stale) return;
  const data = response.value;
  document.getElementById("past-toggle-box").hidden = !data.history_enabled;

  tbody.innerHTML = "";
  document.getElementById("empty-hint").hidden = data.bookings.length > 0;
  for (const b of data.bookings) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${fmtBookingLabel(b)}</td>
      <th scope="row">${escapeHtml(b.desk_name)}</th>
      <td>${escapeHtml(b.zimmer || "–")}</td>
      <td>${escapeHtml(b.room_name)} (${escapeHtml(b.room_number)})</td>
      <td>${escapeHtml(b.booked_for)}</td>
      <td>${escapeHtml(b.booked_by)}</td>
      <td></td>`;
    if (canCancel(b)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "small danger";
      button.textContent = t("Stornieren");
      button.setAttribute("aria-label", t("Buchung {desk} am {date} stornieren", { desk: b.desk_name, date: fmtBookingLabel(b) }));
      button.addEventListener("click", async () => {
        if (!confirm(t("Buchung für {desk} ({date}) wirklich stornieren?", { desk: b.desk_name, date: fmtBookingLabel(b) }))) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          showStatus(status, t("Die Buchung wurde storniert."), "success");
          await load();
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
  await initShell("meine");
  document.getElementById("include-past").addEventListener("change", guard(load, status));
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

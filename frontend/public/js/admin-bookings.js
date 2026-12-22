/* Administration: alle Buchungen aller Personen einsehen und aufheben.
   Datumsspanne einstellbar; Rückblick höchstens 30 Tage (ältere Buchungen
   werden automatisch endgültig gelöscht). */
import { api } from "./api.js";
import { showStatus, escapeHtml, todayIso, addDaysIso, fmtBookingLabel, fmtDate, isFuture } from "./common.js";
import { initAdmin } from "./admin-common.js";

const status = document.getElementById("page-status");
const tbody = document.getElementById("bookings-body");

async function load() {
  const start = document.getElementById("range-start").value;
  const end = document.getElementById("range-end").value;
  if (!start || !end) return;
  let data;
  try {
    data = await api(`/api/admin/bookings?start=${start}&end=${end}`);
  } catch (err) {
    showStatus(status, err.message, "error");
    return;
  }
  document.getElementById("retention-hint").textContent =
    `Buchungen werden ${data.retention_days} Tage nach ihrem Ende automatisch endgültig gelöscht. `
    + `Frühester anzeigbarer Tag: ${fmtDate(data.earliest)}.`;

  tbody.innerHTML = "";
  document.getElementById("empty-hint").hidden = data.bookings.length > 0;
  for (const b of data.bookings) {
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
    if (b.status === "active" && isFuture(b.end)) {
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
          await load();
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
  document.getElementById("range-apply").addEventListener("click", load);
  startInput.addEventListener("change", load);
  endInput.addEventListener("change", load);
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

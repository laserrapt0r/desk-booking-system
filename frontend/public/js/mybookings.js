/* "Meine Buchungen": Übersicht und Stornierung. */
import { api } from "./api.js";
import { initShell, showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");
const tbody = document.getElementById("bookings-body");

function timeLabel(b) {
  const date = new Date(b.start).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  if (b.is_full_day) return `${date} (ganzer Tag)`;
  const from = new Date(b.start).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const to = new Date(b.end).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  return `${date}, ${from}–${to} Uhr`;
}

async function load() {
  const includePast = document.getElementById("include-past").checked;
  const data = await api(`/api/bookings/mine?include_past=${includePast}`);
  document.getElementById("past-toggle-box").hidden = !data.history_enabled;

  tbody.innerHTML = "";
  document.getElementById("empty-hint").hidden = data.bookings.length > 0;
  const now = new Date();
  for (const b of data.bookings) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${timeLabel(b)}</td>
      <th scope="row">${escapeHtml(b.desk_name)}</th>
      <td>${escapeHtml(b.zimmer || "–")}</td>
      <td>${escapeHtml(b.room_name)} (${escapeHtml(b.room_number)})</td>
      <td>${escapeHtml(b.booked_for)}</td>
      <td>${escapeHtml(b.booked_by)}</td>
      <td></td>`;
    if (new Date(b.end) > now) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "small danger";
      button.textContent = "Stornieren";
      button.setAttribute("aria-label", `Buchung ${b.desk_name} am ${timeLabel(b)} stornieren`);
      button.addEventListener("click", async () => {
        if (!confirm(`Buchung für ${b.desk_name} (${timeLabel(b)}) wirklich stornieren?`)) return;
        try {
          await api(`/api/bookings/${b.id}`, { method: "DELETE" });
          showStatus(status, "Die Buchung wurde storniert.", "success");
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
  await initShell("meine");
  document.getElementById("include-past").addEventListener("change", load);
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

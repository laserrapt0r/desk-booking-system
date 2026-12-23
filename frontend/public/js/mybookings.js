/* "Meine Buchungen": Übersicht und Stornierung. */
import { api } from "./api.js";
import { initShell, showStatus, escapeHtml, fmtBookingLabel, guard, latestOnly, refocus } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
const tbody = document.getElementById("bookings-body");

const fetchBookings = latestOnly((includePast) => api(`/api/bookings/mine?include_past=${includePast}`));

/** Bei einer Serie mit späteren Terminen: alle ab diesem gemeinsam stornieren. */
function seriesButton(b, bookings) {
  const count = b.series_id ? bookings.filter((o) => o.series_id === b.series_id && o.start >= b.start && o.can_cancel).length : 0;
  if (count < 2) return [];
  const button = document.createElement("button");
  button.type = "button";
  button.className = "small danger";
  button.textContent = t("Serie ab hier stornieren");
  button.setAttribute("aria-label", t("Serie {desk} ab {date} stornieren", { desk: b.desk_name, date: fmtBookingLabel(b) }));
  button.addEventListener("click", async () => {
    if (!confirm(t("Diesen und alle späteren Termine der Serie stornieren ({n} Buchungen)?", { n: count }))) return;
    try {
      const { cancelled } = await api(`/api/bookings/${b.id}?following=true`, { method: "DELETE" });
      showStatus(status, t("Stornierte Buchungen: {n}.", { n: cancelled }), "success");
      await load();
      refocus();
    } catch (err) {
      await cancelFailed(err);
    }
  });
  return [button];
}

/** Storno gescheitert; bei 404 wurde anderswo schon storniert: Liste erneuern. */
async function cancelFailed(err) {
  if (err.status === 404) await load().catch(() => {});
  showStatus(status, err.message, "error");
  refocus();
}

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
      <td>${fmtBookingLabel(b)}${b.series_id ? ` <span class="badge blue">${t("Serie")}</span>` : ""}</td>
      <th scope="row">${escapeHtml(b.desk_name)}</th>
      <td>${escapeHtml(b.zimmer || "–")}</td>
      <td>${escapeHtml(b.room_name)} (${escapeHtml(b.room_number)})</td>
      <td>${escapeHtml(b.booked_for)}</td>
      <td>${escapeHtml(b.booked_by)}</td>
      <td></td>`;
    if (b.can_cancel) {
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
          await cancelFailed(err);
        }
      });
      const calendar = document.createElement("a");
      calendar.className = "btn small secondary";
      calendar.href = `/api/bookings/${b.id}/calendar`;
      calendar.download = "";
      calendar.textContent = t("Kalender");
      calendar.setAttribute("aria-label", t("Buchung {desk} am {date} als Kalenderdatei laden", { desk: b.desk_name, date: fmtBookingLabel(b) }));
      row.lastElementChild.className = "row-actions";
      row.lastElementChild.append(button, ...seriesButton(b, data.bookings), calendar);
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

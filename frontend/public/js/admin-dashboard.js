/* Admin-Übersicht: Kennzahlen. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus } from "./common.js";
import { t } from "./i18n.js";

async function init() {
  await initAdmin("dashboard", null);
  const stats = await api("/api/admin/stats");
  const cards = [
    [t("Benutzer"), stats.users],
    [t("Aktive Bereiche"), stats.rooms],
    [t("Aktive Schreibtische"), stats.desks],
    [t("Buchungen heute"), stats.bookings_today],
  ];
  document.getElementById("stats-grid").innerHTML = cards
    .map(
      ([label, value]) =>
        `<div class="card text-center"><div class="stat-value">${value}</div><div>${label}</div></div>`
    )
    .join("");
}

init().catch((err) => showStatus(document.getElementById("page-status"), err.message, "error"));

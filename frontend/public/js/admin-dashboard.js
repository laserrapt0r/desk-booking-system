/* Admin-Übersicht: Kennzahlen. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus } from "./common.js";

async function init() {
  await initAdmin("dashboard", null);
  const stats = await api("/api/admin/stats");
  const cards = [
    ["Benutzer", stats.users],
    ["Aktive Bereiche", stats.rooms],
    ["Aktive Schreibtische", stats.desks],
    ["Buchungen heute", stats.bookings_today],
  ];
  document.getElementById("stats-grid").innerHTML = cards
    .map(
      ([label, value]) =>
        `<div class="card" style="text-align:center"><div style="font-size:2rem;font-weight:700">${value}</div><div>${label}</div></div>`
    )
    .join("");
}

init().catch((err) => showStatus(document.getElementById("page-status"), err.message, "error"));

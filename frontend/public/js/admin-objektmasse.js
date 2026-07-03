/* Admin: Voreingestellte Maße (Länge × Breite) aller einfügbaren Editor-Objekte. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus } from "./common.js";

const status = document.getElementById("page-status");

// Anzeigenamen der Objekttypen; Standardwerte für "Zurücksetzen"
const OBJECT_LABELS = {
  room: "Zimmer (Raum)", desk: "Schreibtisch", meeting: "Besprechungstisch",
  corridor: "Flur (Gang)", wall: "Wand", door: "Tür", window: "Fenster",
  cabinet: "Schrank", locker: "Spind-Schrank", supply_cabinet: "Büromittelschrank",
  copier: "Kopierer", server: "Server", stairs: "Treppenhaus",
  fire_extinguisher: "Feuerlöscher", defibrillator: "Defibrillator (Defi)",
  first_aid: "Erste-Hilfe-Koffer", label: "Beschriftung",
};

const FACTORY_DEFAULTS = {
  room: { w: 300, h: 400 }, desk: { w: 140, h: 80 }, meeting: { w: 220, h: 120 },
  corridor: { w: 300, h: 100 }, wall: { w: 200, h: 12 }, door: { w: 90, h: 12 },
  window: { w: 160, h: 12 }, cabinet: { w: 120, h: 45 }, locker: { w: 120, h: 50 },
  supply_cabinet: { w: 120, h: 50 }, copier: { w: 100, h: 60 }, server: { w: 80, h: 120 },
  stairs: { w: 250, h: 300 }, fire_extinguisher: { w: 26, h: 26 },
  defibrillator: { w: 30, h: 30 }, first_aid: { w: 30, h: 30 }, label: { w: 160, h: 30 },
};

function renderSizes(sizes) {
  const body = document.getElementById("object-sizes-body");
  body.innerHTML = "";
  for (const [type, label] of Object.entries(OBJECT_LABELS)) {
    const dims = sizes[type] || FACTORY_DEFAULTS[type] || { w: 100, h: 100 };
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row"><label for="obj-w-${type}">${label}</label></th>
      <td><input type="number" id="obj-w-${type}" min="1" max="2000" required
                 data-obj-w="${type}" value="${dims.w}" style="width:6rem"
                 aria-label="${label}: Länge in Zentimetern"></td>
      <td><input type="number" id="obj-h-${type}" min="1" max="2000" required
                 data-obj-h="${type}" value="${dims.h}" style="width:6rem"
                 aria-label="${label}: Breite/Tiefe in Zentimetern"></td>`;
    body.appendChild(row);
  }
}

function collectSizes() {
  const result = {};
  for (const type of Object.keys(OBJECT_LABELS)) {
    result[type] = {
      w: Number(document.querySelector(`[data-obj-w="${type}"]`).value) || 100,
      h: Number(document.querySelector(`[data-obj-h="${type}"]`).value) || 100,
    };
  }
  return result;
}

async function init() {
  await initAdmin("objekte", "admin.settings");
  const settings = await api("/api/admin/settings");
  renderSizes(settings["editor.object_sizes"] || {});

  document.getElementById("sizes-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/settings", {
        method: "PUT",
        body: { "editor.object_sizes": collectSizes() },
      });
      showStatus(status, "Objekt-Maße gespeichert.", "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("sizes-reset").addEventListener("click", () => {
    renderSizes(FACTORY_DEFAULTS);
    showStatus(status, "Standardwerte eingetragen – zum Übernehmen bitte speichern.", "info");
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

/* Admin: Buchungs- und Systemeinstellungen (generischer data-key-Mechanismus). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus } from "./common.js";
import { bindSettingsForm } from "./settings-form.js";

const status = document.getElementById("page-status");

// Anzeigenamen der Objekttypen für die Maß-Tabelle
const OBJECT_LABELS = {
  room: "Zimmer (Raum)", desk: "Schreibtisch", meeting: "Besprechungstisch",
  corridor: "Flur (Gang)", wall: "Wand", door: "Tür", window: "Fenster",
  cabinet: "Schrank", locker: "Spind-Schrank", supply_cabinet: "Büromittelschrank",
  copier: "Kopierer", server: "Server", stairs: "Treppenhaus",
  fire_extinguisher: "Feuerlöscher", defibrillator: "Defibrillator (Defi)",
  first_aid: "Erste-Hilfe-Koffer", label: "Beschriftung",
};

function renderObjectSizes(sizes) {
  const body = document.getElementById("object-sizes-body");
  body.innerHTML = "";
  for (const [type, label] of Object.entries(OBJECT_LABELS)) {
    const dims = sizes[type] || { w: 100, h: 100 };
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${label}</th>
      <td><input type="number" min="1" max="2000" data-obj-w="${type}" value="${dims.w}" style="width:6rem"></td>
      <td><input type="number" min="1" max="2000" data-obj-h="${type}" value="${dims.h}" style="width:6rem"></td>`;
    body.appendChild(row);
  }
}

function collectObjectSizes() {
  const result = {};
  for (const type of Object.keys(OBJECT_LABELS)) {
    const w = document.querySelector(`[data-obj-w="${type}"]`);
    const h = document.querySelector(`[data-obj-h="${type}"]`);
    result[type] = { w: Number(w.value) || 100, h: Number(h.value) || 100 };
  }
  return result;
}

async function init() {
  await initAdmin("einstellungen", "admin.settings");
  const settings = await api("/api/admin/settings");
  renderObjectSizes(settings["editor.object_sizes"] || {});
  bindSettingsForm(document.getElementById("settings-form"), settings, status, {
    extra: () => ({ "editor.object_sizes": collectObjectSizes() }),
  });

  document.getElementById("settings-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("settings-import-file");
    const result = document.getElementById("settings-import-result");
    if (!input.files.length) return;
    const formData = new FormData();
    formData.append("file", input.files[0]);
    try {
      const data = await api("/api/admin/settings/import", { method: "POST", formData });
      const skipped = data.skipped.length ? ` Übersprungen: ${data.skipped.join(", ")}` : "";
      showStatus(result, `${data.imported} Einstellungen importiert.${skipped}`, "success");
      input.value = "";
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

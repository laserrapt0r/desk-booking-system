/* Admin: Objekte – voreingestellte Maße (Länge × Breite) und Mouseover-Defaults. */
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
  water_dispenser: "Wasserspender", kitchen: "Küchenzeile",
  coffee_machine: "Kaffeemaschine", fridge: "Kühlschrank", dishwasher: "Spülmaschine",
  wc_women: "Damen-WC", wc_men: "Herren-WC", shower: "Dusche",
  shredder: "Aktenvernichter",
};

// Objekttypen ohne Mouseover-Option (Tische haben den Buchungs-Tooltip)
const NO_HOVER = new Set(["desk", "meeting"]);

const HOVER_DEFAULTS = {
  room: false, corridor: false, wall: false, door: false, window: false,
  cabinet: false, locker: true, supply_cabinet: false, copier: true, server: true,
  stairs: false, fire_extinguisher: true, defibrillator: true, first_aid: true,
  label: false, water_dispenser: true, kitchen: true, coffee_machine: true,
  fridge: true, dishwasher: true, wc_women: true, wc_men: true, shower: true,
  shredder: true,
};

const FACTORY_DEFAULTS = {
  room: { w: 300, h: 400 }, desk: { w: 140, h: 80 }, meeting: { w: 220, h: 120 },
  corridor: { w: 300, h: 100 }, wall: { w: 200, h: 8 }, door: { w: 90, h: 12 },
  window: { w: 160, h: 12 }, cabinet: { w: 120, h: 45 }, locker: { w: 120, h: 50 },
  supply_cabinet: { w: 120, h: 50 }, copier: { w: 100, h: 60 }, server: { w: 80, h: 120 },
  stairs: { w: 250, h: 300 }, fire_extinguisher: { w: 26, h: 26 },
  defibrillator: { w: 30, h: 30 }, first_aid: { w: 30, h: 30 }, label: { w: 160, h: 30 },
  water_dispenser: { w: 35, h: 35 }, kitchen: { w: 240, h: 60 },
  coffee_machine: { w: 35, h: 30 }, fridge: { w: 60, h: 65 }, dishwasher: { w: 60, h: 60 },
  wc_women: { w: 40, h: 40 }, wc_men: { w: 40, h: 40 }, shower: { w: 40, h: 40 },
  shredder: { w: 40, h: 35 },
};

const LABEL_STYLE_DEFAULTS = { font_size: 14, bold: false, italic: false, color: "#334155" };

function renderLabelStyle(style) {
  const s = { ...LABEL_STYLE_DEFAULTS, ...(style || {}) };
  document.getElementById("label-style-size").value = s.font_size;
  document.getElementById("label-style-bold").checked = !!s.bold;
  document.getElementById("label-style-italic").checked = !!s.italic;
  document.getElementById("label-style-color").value = s.color;
}

function collectLabelStyle() {
  return {
    font_size: Number(document.getElementById("label-style-size").value) || 14,
    bold: document.getElementById("label-style-bold").checked,
    italic: document.getElementById("label-style-italic").checked,
    color: document.getElementById("label-style-color").value,
  };
}

function renderSizes(sizes, hover) {
  const body = document.getElementById("object-sizes-body");
  body.innerHTML = "";
  // Alphabetisch nach Anzeigename – so findet man Objekte schnell
  const sorted = Object.entries(OBJECT_LABELS)
    .sort((a, b) => a[1].localeCompare(b[1], "de"));
  for (const [type, label] of sorted) {
    const dims = sizes[type] || FACTORY_DEFAULTS[type] || { w: 100, h: 100 };
    const hoverCell = NO_HOVER.has(type)
      ? '<span class="hint">– (zeigt Buchungen)</span>'
      : `<input type="checkbox" id="obj-hover-${type}" data-obj-hover="${type}"
                ${(hover[type] ?? HOVER_DEFAULTS[type]) ? "checked" : ""}
                aria-label="${label}: Mouseover im Buchungsplan anzeigen">`;
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row"><label for="obj-w-${type}">${label}</label></th>
      <td><input type="number" id="obj-w-${type}" min="1" max="2000" required
                 data-obj-w="${type}" value="${dims.w}" class="w-6"
                 aria-label="${label}: Länge in Zentimetern"></td>
      <td><input type="number" id="obj-h-${type}" min="1" max="2000" required
                 data-obj-h="${type}" value="${dims.h}" class="w-6"
                 aria-label="${label}: Breite/Tiefe in Zentimetern"></td>
      <td>${hoverCell}</td>`;
    body.appendChild(row);
  }
}

function collectHover() {
  const result = {};
  for (const input of document.querySelectorAll("[data-obj-hover]")) {
    result[input.dataset.objHover] = input.checked;
  }
  return result;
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
  renderSizes(settings["editor.object_sizes"] || {}, settings["editor.object_hover"] || {});
  renderLabelStyle(settings["editor.label_style"]);

  document.getElementById("sizes-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/settings", {
        method: "PUT",
        body: {
          "editor.object_sizes": collectSizes(),
          "editor.object_hover": collectHover(),
          "editor.label_style": collectLabelStyle(),
        },
      });
      showStatus(status, "Objekt-Einstellungen gespeichert.", "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("sizes-reset").addEventListener("click", () => {
    renderSizes(FACTORY_DEFAULTS, HOVER_DEFAULTS);
    renderLabelStyle(LABEL_STYLE_DEFAULTS);
    showStatus(status, "Standardwerte eingetragen – zum Übernehmen bitte speichern.", "info");
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

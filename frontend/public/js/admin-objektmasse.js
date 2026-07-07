/* Admin: Objekte – voreingestellte Maße (Länge × Breite), Mouseover-Defaults
   und Standard-Schriftbilder (Beschriftung, Zimmer-Textausgaben). */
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

const ROOM_TEXT_STYLE_DEFAULTS = {
  name: { font_size: 15, color: "#334155", bold: true, italic: false },
  number: { font_size: 13, color: "#1d4ed8", bold: true, italic: false },
  area: { font_size: 12, color: "#64748b", bold: false, italic: false },
};
const ROOM_TEXT_LABELS = { name: "Beschriftung", number: "Raumnummer", area: "Fläche" };

/** Eine Zeile Schriftbild-Bedienelemente (Größe, Farbe, Fett, Kursiv). */
function styleControls(idPrefix, style, ariaPrefix) {
  return `
    <span class="style-inline">
      <input type="number" id="${idPrefix}-size" min="6" max="80" step="1" required
             value="${style.font_size}" class="w-4" aria-label="${ariaPrefix}: Schriftgröße">
      <input type="color" id="${idPrefix}-color" value="${style.color}"
             aria-label="${ariaPrefix}: Schriftfarbe">
      <label class="style-flag"><input type="checkbox" id="${idPrefix}-bold"
             ${style.bold ? "checked" : ""} aria-label="${ariaPrefix}: Fett"><strong>F</strong></label>
      <label class="style-flag"><input type="checkbox" id="${idPrefix}-italic"
             ${style.italic ? "checked" : ""} aria-label="${ariaPrefix}: Kursiv"><em>K</em></label>
    </span>`;
}

/** Schriftbild-Zelle je Objekttyp: direkt in der Zeile des Objekts –
 *  Beschriftung einzeilig, Zimmer mit den drei Textausgaben, sonst leer. */
function styleCell(type, labelStyle, roomStyles) {
  if (type === "label") {
    const s = { ...LABEL_STYLE_DEFAULTS, ...(labelStyle || {}) };
    return styleControls("label-style", s, "Beschriftung");
  }
  if (type === "room") {
    return Object.entries(ROOM_TEXT_LABELS).map(([key, label]) => {
      const s = { ...ROOM_TEXT_STYLE_DEFAULTS[key], ...((roomStyles || {})[key] || {}) };
      return `<div class="style-row"><span class="style-row-label">${label}</span>
        ${styleControls(`rts-${key}`, s, `Zimmer – ${label}`)}</div>`;
    }).join("");
  }
  return '<span class="hint">–</span>';
}

function renderSizes(sizes, hover, labelStyle, roomStyles) {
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
      <td>${hoverCell}</td>
      <td>${styleCell(type, labelStyle, roomStyles)}</td>`;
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

function collectLabelStyle() {
  return {
    font_size: Number(document.getElementById("label-style-size").value) || 14,
    bold: document.getElementById("label-style-bold").checked,
    italic: document.getElementById("label-style-italic").checked,
    color: document.getElementById("label-style-color").value,
  };
}

function collectRoomTextStyles() {
  const result = {};
  for (const key of Object.keys(ROOM_TEXT_LABELS)) {
    result[key] = {
      font_size: Number(document.getElementById(`rts-${key}-size`).value)
        || ROOM_TEXT_STYLE_DEFAULTS[key].font_size,
      color: document.getElementById(`rts-${key}-color`).value,
      bold: document.getElementById(`rts-${key}-bold`).checked,
      italic: document.getElementById(`rts-${key}-italic`).checked,
    };
  }
  return result;
}

async function init() {
  await initAdmin("objekte", "admin.settings");
  const settings = await api("/api/admin/settings");
  renderSizes(settings["editor.object_sizes"] || {}, settings["editor.object_hover"] || {},
    settings["editor.label_style"], settings["editor.room_text_styles"]);

  // Bereichsliste für "Zimmer-Schriftbild auf Bereich anwenden"
  const rooms = await api("/api/admin/rooms");
  const select = document.getElementById("apply-room-select");
  for (const room of rooms) {
    const option = document.createElement("option");
    option.value = room.id;
    option.textContent = `${room.name} (${room.room_number})`;
    select.appendChild(option);
  }
  document.getElementById("apply-room-styles").addEventListener("click", async () => {
    const option = select.selectedOptions[0];
    if (!option) return;
    // Sicherheitsabfrage: überschreibt das Schriftbild aller Zimmer des Bereichs
    if (!window.confirm(`Standard-Schriftbild wirklich auf ALLE Zimmer des Bereichs `
        + `„${option.textContent}" anwenden? Vorhandene Schriftbild-Einstellungen `
        + `dieser Zimmer werden überschrieben.`)) return;
    try {
      const result = await api(`/api/admin/rooms/${option.value}/apply-room-text-styles`, { method: "POST" });
      showStatus(status, `Schriftbild auf ${result.updated} Zimmer angewendet. `
        + `Hinweis: Es gilt der zuletzt GESPEICHERTE Standard.`, "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("sizes-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/settings", {
        method: "PUT",
        body: {
          "editor.object_sizes": collectSizes(),
          "editor.object_hover": collectHover(),
          "editor.label_style": collectLabelStyle(),
          "editor.room_text_styles": collectRoomTextStyles(),
        },
      });
      showStatus(status, "Objekt-Einstellungen gespeichert.", "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("sizes-reset").addEventListener("click", () => {
    renderSizes(FACTORY_DEFAULTS, HOVER_DEFAULTS, LABEL_STYLE_DEFAULTS, ROOM_TEXT_STYLE_DEFAULTS);
    showStatus(status, "Standardwerte eingetragen – zum Übernehmen bitte speichern.", "info");
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

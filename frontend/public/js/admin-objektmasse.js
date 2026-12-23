/* Admin: Objekte – voreingestellte Maße (Länge × Breite), Mouseover-Defaults,
   Standard-Schriftbilder (Beschriftung, Zimmer-Textausgaben) und der
   Parameterkatalog (Ausstattung) direkt beim Objekt Schreibtisch. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { setupOwnTypes } from "./admin-eigene-objekte.js";
import { showStatus, escapeHtml, guard, compareNames, refocus, nameAction } from "./common.js";
import { t, tName } from "./i18n.js";
import {
  CONFIGURABLE_TYPES, TYPE_LABELS, NO_HOVER_TYPES, FACTORY_SIZES, HOVER_DEFAULTS,
  LABEL_STYLE_DEFAULTS, ROOM_TEXT_DEFAULTS,
} from "./object-types.js";

const status = document.getElementById("page-status");

// Anzeigenamen, Werkseinstellungen und Mouseover-Standards stammen aus dem
// zentralen Objektkatalog (object-types.js), damit Editor, Plan und
// Administration dieselben Bezeichnungen und Werte verwenden.
const OBJECT_LABELS = Object.fromEntries(CONFIGURABLE_TYPES.map((type) => [type, TYPE_LABELS[type]]));
const ROOM_TEXT_LABELS = { name: t("Beschriftung"), number: t("Raumnummer"), area: t("Fläche") };

/** Eine Zeile Schriftbild-Bedienelemente (Größe, Farbe, Fett, Kursiv). */
function styleControls(idPrefix, style, ariaPrefix) {
  return `
    <span class="style-inline">
      <input type="number" id="${idPrefix}-size" min="6" max="80" step="1" required
             value="${escapeHtml(style.font_size)}" class="w-4" aria-label="${t("{name}: Schriftgröße", { name: escapeHtml(ariaPrefix) })}">
      <input type="color" id="${idPrefix}-color" value="${escapeHtml(style.color)}"
             aria-label="${t("{name}: Schriftfarbe", { name: ariaPrefix })}">
      <label class="style-flag"><input type="checkbox" id="${idPrefix}-bold"
             ${style.bold ? "checked" : ""} aria-label="${t("{name}: Fett", { name: ariaPrefix })}"><strong>${t("F")}</strong></label>
      <label class="style-flag"><input type="checkbox" id="${idPrefix}-italic"
             ${style.italic ? "checked" : ""} aria-label="${t("{name}: Kursiv", { name: ariaPrefix })}"><em>${t("K")}</em></label>
    </span>`;
}

/** Schriftbild-Zelle je Objekttyp: direkt in der Zeile des Objekts –
 *  Beschriftung einzeilig, Zimmer mit den drei Textausgaben, sonst leer. */
function styleCell(type, labelStyle, roomStyles) {
  if (type === "label") {
    const s = { ...LABEL_STYLE_DEFAULTS, ...(labelStyle || {}) };
    return styleControls("label-style", s, t("Beschriftung"));
  }
  if (type === "room") {
    return Object.entries(ROOM_TEXT_LABELS).map(([key, label]) => {
      const s = { ...ROOM_TEXT_DEFAULTS[key], ...((roomStyles || {})[key] || {}) };
      return `<div class="style-row"><span class="style-row-label">${label}</span>
        ${styleControls(`rts-${key}`, s, t("Zimmer – {label}", { label }))}</div>`;
    }).join("");
  }
  return '<span class="hint">–</span>';
}

/* ---------- Parameterkatalog (beim Objekt Schreibtisch) ---------- */

const PARAM_APPLIES = { desk: t("Schreibtisch"), room: t("Raum"), both: t("Beides") };
const PARAM_TYPES = { int: t("Zahl"), bool: t("Ja/Nein"), text: t("Text") };

async function loadParams() {
  const params = await api("/api/admin/parameters");
  const tbody = document.getElementById("params-body");
  tbody.innerHTML = "";
  for (const param of params) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(tName(param.name))}</th>
      <td>${PARAM_APPLIES[param.applies_to]}</td>
      <td>${PARAM_TYPES[param.value_type]}</td>
      <td></td>`;
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "small danger";
    deleteButton.textContent = t("Löschen");
    nameAction(deleteButton, tName(param.name));
    deleteButton.dataset.paramDelete = param.id;
    deleteButton.dataset.paramName = tName(param.name);
    row.lastElementChild.appendChild(deleteButton);
    tbody.appendChild(row);
  }
}

/** Einmalig registrierte Listener des Parameterkatalogs. Die Tabelle (mit
 *  Auf-/Zuklapp-Schaltfläche) wird bei "Zurücksetzen" neu aufgebaut – deshalb
 *  delegiert am tbody; das (statische) Formular #param-form bekommt seinen
 *  Submit-Listener genau einmal (sonst doppelte POSTs). */
function setupParams() {
  document.getElementById("object-sizes-body").addEventListener("click", (event) => {
    const toggle = event.target.closest("#params-toggle");
    if (!toggle) return;
    const area = document.getElementById("params-row");
    const open = area.hidden;
    area.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? t("Parameter ausblenden") : t("Parameter…");
  });
  document.getElementById("object-sizes-body").addEventListener("click", guard(async (event) => {
    const button = event.target.closest("[data-param-delete]");
    if (!button) return;
    if (!confirm(t("Parameter '{name}' löschen? Alle zugehörigen Werte werden entfernt.", { name: button.dataset.paramName }))) return;
    await api(`/api/admin/parameters/${button.dataset.paramDelete}`, { method: "DELETE" });
    showStatus(status, t("Parameter gelöscht."), "success");
    await loadParams();
    refocus("#param-name");
  }, status));
  document.getElementById("param-form").addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    await api("/api/admin/parameters", {
      method: "POST",
      body: {
        name: document.getElementById("param-name").value.trim(),
        applies_to: document.getElementById("param-applies").value,
        value_type: document.getElementById("param-type").value,
      },
    });
    showStatus(status, t("Parameter angelegt."), "success");
    event.target.reset();
    await loadParams();
  }, status));
}

function renderSizes(sizes, hover, labelStyle, roomStyles) {
  const body = document.getElementById("object-sizes-body");
  body.innerHTML = "";
  // Alphabetisch nach Anzeigename – so findet man Objekte schnell
  const sorted = Object.entries(OBJECT_LABELS)
    .sort((a, b) => compareNames(a[1], b[1]));
  for (const [type, label] of sorted) {
    const dims = sizes[type] || FACTORY_SIZES[type] || { w: 100, h: 100 };
    const hoverCell = NO_HOVER_TYPES.has(type)
      ? `<span class="hint">${t("– (zeigt Buchungen)")}</span>`
      : `<input type="checkbox" id="obj-hover-${type}" data-obj-hover="${type}"
                ${(hover[type] ?? HOVER_DEFAULTS[type]) ? "checked" : ""}
                aria-label="${t("{name}: Mouseover im Buchungsplan anzeigen", { name: label })}">`;
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row"><label for="obj-w-${type}">${label}</label></th>
      <td><input type="number" id="obj-w-${type}" min="1" max="2000" required
                 data-obj-w="${type}" value="${dims.w}" class="w-6"
                 aria-label="${t("{name}: Länge in Zentimetern", { name: label })}"></td>
      <td><input type="number" id="obj-h-${type}" min="1" max="2000" required
                 data-obj-h="${type}" value="${dims.h}" class="w-6"
                 aria-label="${t("{name}: Breite/Tiefe in Zentimetern", { name: label })}"></td>
      <td>${hoverCell}</td>
      <td>${styleCell(type, labelStyle, roomStyles)}</td>`;
    body.appendChild(row);
    if (type === "desk") {
      // Parameterkatalog (Ausstattung) direkt beim Objekt Schreibtisch
      const cell = row.querySelector("td:last-child");
      cell.innerHTML = `<button type="button" class="secondary small" id="params-toggle"
        aria-expanded="false" aria-controls="params-row">${t("Parameter…")}</button>`;
      const paramsRow = document.createElement("tr");
      paramsRow.id = "params-row";
      paramsRow.hidden = true;
      paramsRow.innerHTML = `
        <td colspan="5">
          <div class="params-inline">
            <p class="hint">${t("Parameter beschreiben die Ausstattung von Schreibtischen und Räumen (z.&nbsp;B. Anzahl Bildschirme, Dockingstation). Die Werte werden je Schreibtisch/Raum im grafischen Editor gepflegt.")}</p>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">${t("Name")}</th>
                    <th scope="col">${t("Gilt für")}</th>
                    <th scope="col">${t("Datentyp")}</th>
                    <th scope="col">${t("Aktion")}</th>
                  </tr>
                </thead>
                <tbody id="params-body"></tbody>
              </table>
            </div>
            <div id="param-form-wrap">
              <h3>${t("Neuen Parameter anlegen")}</h3>
              <div class="field">
                <label for="param-name">${t("Name")}</label>
                <input type="text" id="param-name" required maxlength="255" form="param-form">
              </div>
              <div class="field">
                <label for="param-applies">${t("Gilt für")}</label>
                <select id="param-applies" form="param-form">
                  <option value="desk">${t("Schreibtisch")}</option>
                  <option value="room">${t("Raum")}</option>
                  <option value="both">${t("Beides")}</option>
                </select>
              </div>
              <div class="field">
                <label for="param-type">${t("Datentyp")}</label>
                <select id="param-type" form="param-form">
                  <option value="int">${t("Zahl")}</option>
                  <option value="bool">${t("Ja/Nein")}</option>
                  <option value="text">${t("Text")}</option>
                </select>
              </div>
              <button type="submit" form="param-form">${t("Parameter anlegen")}</button>
            </div>
          </div>
        </td>`;
      body.appendChild(paramsRow);
    }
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
        || ROOM_TEXT_DEFAULTS[key].font_size,
      color: document.getElementById(`rts-${key}-color`).value,
      bold: document.getElementById(`rts-${key}-bold`).checked,
      italic: document.getElementById(`rts-${key}-italic`).checked,
    };
  }
  return result;
}

async function setupApplyRoomStyles() {
  const rooms = await api("/api/admin/rooms");
  document.getElementById("apply-room-box").hidden = false;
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
    if (!window.confirm(t("Standard-Schriftbild wirklich auf ALLE Zimmer des Bereichs „{area}“ anwenden? Vorhandene Schriftbild-Einstellungen dieser Zimmer werden überschrieben.", { area: option.textContent }))) return;
    try {
      const result = await api(`/api/admin/rooms/${option.value}/apply-room-text-styles`, { method: "POST" });
      showStatus(status, result.updated === 1
        ? t("Schriftbild auf 1 Zimmer angewendet. Hinweis: Es gilt der zuletzt GESPEICHERTE Standard.")
        : t("Schriftbild auf {n} Zimmer angewendet. Hinweis: Es gilt der zuletzt GESPEICHERTE Standard.", { n: result.updated }), "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

}

async function init() {
  const me = await initAdmin("objekte", "admin.settings");
  const settings = await api("/api/admin/settings");
  renderSizes(settings["editor.object_sizes"] || {}, settings["editor.object_hover"] || {},
    settings["editor.label_style"], settings["editor.room_text_styles"]);
  // Nur geänderte Gruppen senden: sonst schriebe ein länger offenes Formular zurück,
  // was inzwischen jemand anderes geändert hat
  const collect = () => ({
    "editor.object_sizes": collectSizes(),
    "editor.object_hover": collectHover(),
    "editor.label_style": collectLabelStyle(),
    "editor.room_text_styles": collectRoomTextStyles(),
  });
  let saved = collect();
  document.getElementById("sizes-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const values = collect();
      await api("/api/admin/settings", {
        method: "PUT",
        body: Object.fromEntries(Object.entries(values)
          .filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(saved[key]))),
      });
      saved = values;
      showStatus(status, t("Objekt-Einstellungen gespeichert."), "success");
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("sizes-reset").addEventListener("click", guard(async () => {
    renderSizes(FACTORY_SIZES, HOVER_DEFAULTS, LABEL_STYLE_DEFAULTS, ROOM_TEXT_DEFAULTS);
    await loadParams();
    showStatus(status, t("Standardwerte eingetragen – zum Übernehmen bitte speichern."), "info");
  }, status));

  // Erst danach die übrigen Listen: Die Felder oben sind schon bedienbar, und ein Fehler hier
  // soll das Speichern nicht verhindern
  setupParams();
  await Promise.all([
    loadParams(),
    setupOwnTypes(status, settings["upload.virus_scan"]),
    // Bereiche lesen/ändern braucht admin.rooms; ohne dieses Recht wird der Block nicht angezeigt
    me.user.permissions.includes("admin.rooms") ? setupApplyRoomStyles() : null,
  ]);
}

init().catch((err) => showStatus(status, err.message, "error"));

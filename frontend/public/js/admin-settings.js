/* Admin: Buchungs- und Systemeinstellungen (generischer data-key-Mechanismus). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { escapeHtml, showStatus, appendUpload } from "./common.js";
import { bindSettingsForm, fillSettings, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

/** Feiertage als Kontrollkästchen; das Bundesland setzt sie nur vor. */
async function buildHolidays() {
  const { states, holidays } = await api("/api/admin/holidays");
  const names = Object.fromEntries(states.map((s) => [s.key, s.name]));
  const scope = (h) => [
    ...h.states.map((s) => names[s]),
    ...Object.entries(h.partial).map(([s, where]) => `${names[s]} (${where})`),
  ].join(", ");
  const box = (h) => {
    const [, month, day] = h.date.split("-").map(Number);
    return `<div class="checkbox-row">
      <input type="checkbox" id="holiday-${h.key}" data-key="holidays.active" data-option="${h.key}">
      <label for="holiday-${h.key}">${escapeHtml(h.name)}
        <span class="hint">${day}.${month}.${h.nationwide ? "" : ` · ${escapeHtml(scope(h))}`}</span></label>
    </div>`;
  };
  document.getElementById("holidays-nationwide").innerHTML = holidays.filter((h) => h.nationwide).map(box).join("");
  document.getElementById("holidays-regional").innerHTML = holidays.filter((h) => !h.nationwide).map(box).join("");

  const select = document.getElementById("holiday-state");
  select.insertAdjacentHTML("beforeend", states.map((s) => `<option value="${s.key}">${escapeHtml(s.name)}</option>`).join(""));
  select.addEventListener("change", () => {
    const state = select.value;
    if (!state) return;
    for (const h of holidays) {
      document.getElementById(`holiday-${h.key}`).checked = h.nationwide || h.states.includes(state);
    }
    const partial = holidays.filter((h) => h.partial[state]).map((h) => `${h.name} (${h.partial[state]})`);
    document.getElementById("holiday-state-hint").textContent = `Häkchen für ${names[state]} gesetzt, noch nicht gespeichert.${
      partial.length ? ` Bei Bedarf selbst anhaken: ${partial.join(", ")}.` : ""}`;
  });
}

/** Eigene Feiertage: Zeilen bearbeiten, das versteckte Feld trägt die Liste. */
function setupCustomHolidays() {
  const store = document.getElementById("holidays-custom");
  const rows = document.getElementById("holidays-custom-rows");
  const save = () => {
    store.value = JSON.stringify([...rows.children].map((row) => {
      const get = (name) => row.querySelector(`[name=${name}]`);
      return {
        name: get("name").value, start: get("start").value,
        end: get("end").value || get("start").value, yearly: get("yearly").checked,
      };
    }));
  };
  const checkOrder = (row) => {
    const end = row.querySelector("[name=end]");
    end.min = row.querySelector("[name=start]").value;
  };
  const add = (entry = {}) => {
    const row = document.createElement("div");
    row.className = "holiday-row";
    row.innerHTML = `
      <label>Bezeichnung <input type="text" name="name" maxlength="100" required value="${escapeHtml(entry.name)}"></label>
      <label>Von <input type="date" name="start" min="2000-01-01" max="2200-12-31" required value="${escapeHtml(entry.start)}"></label>
      <label>Bis <input type="date" name="end" value="${escapeHtml(entry.end === entry.start ? "" : entry.end)}"></label>
      <label class="inline"><input type="checkbox" name="yearly" ${entry.yearly ? "checked" : ""}> jährlich</label>
      <button type="button" class="secondary small">Entfernen</button>`;
    row.querySelector("button").setAttribute("aria-label", `${entry.name || "Neuen Feiertag"} entfernen`);
    row.querySelector("button").addEventListener("click", () => {
      row.remove();
      save();
      document.getElementById("holiday-add").focus();
    });
    checkOrder(row);
    rows.append(row);
    return row;
  };
  rows.addEventListener("input", (event) => {
    checkOrder(event.target.closest(".holiday-row"));
    save();
  });
  store.addEventListener("filled", () => {
    rows.replaceChildren();
    JSON.parse(store.value).forEach(add);
  });
  document.getElementById("holiday-add").addEventListener("click", () => {
    add().querySelector("input").focus();
    save();
  });
}

async function init() {
  const me = await initAdmin("einstellungen", "admin.settings");
  const [settings] = await Promise.all([api("/api/admin/settings"), buildHolidays()]);
  setupCustomHolidays();
  bindSettingsForm(document.getElementById("settings-form"), settings, status);
  if (lockSecurityFields(document.getElementById("settings-form"), me)) {
    showStatus(status, `Basis-URL und Cookie-Schutz sind schreibgeschützt. ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("settings-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("settings-import-file");
    const result = document.getElementById("settings-import-result");
    if (!input.files.length) return;
    const formData = new FormData();
    try {
      await appendUpload(formData, "file", input.files[0], "Einstellungs-Datei");
      const data = await api("/api/admin/settings/import", { method: "POST", formData });
      const skipped = data.skipped.length ? ` Übersprungen: ${data.skipped.join(", ")}` : "";
      const cleared = data.cleared?.length
        ? ` Anderer Server als bisher – bitte neu eingeben: ${data.cleared.join(", ")}.` : "";
      showStatus(result, `${data.imported} Einstellungen importiert.${skipped}${cleared}`, cleared ? "warning" : "success");
      input.value = "";
      // Sonst schriebe das nächste Speichern die alten Werte des Formulars zurück
      fillSettings(document.getElementById("settings-form"), await api("/api/admin/settings"));
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

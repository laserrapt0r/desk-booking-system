/* Admin: Standorte (optional mit Adresse) und Stockwerke inkl. Sortierung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { clearStatus, showStatus, escapeHtml, fmtTime, guard, refocus } from "./common.js";
import { t } from "./i18n.js";
import { countryName, fillCountries, fillRegions, loadPlaces } from "./places.js";

const status = document.getElementById("page-status");
let locations = [];
let editLocation = null;  // bearbeiteter Standort, wie er beim Öffnen des Dialogs war

/** Felder für Land, Region und Zeitzone in ein Formular einsetzen. Leer heißt: wie in den
 *  Einstellungen bzw. Zeitzone der Installation. */
async function buildPlaceFields(form, prefix, statusElement) {
  const { zones, timezones, default_timezone: standard } = await loadPlaces();
  form.querySelector("[data-place]").innerHTML = `
    <div class="field">
      <label for="${prefix}-country">${t("Land")}</label>
      <select id="${prefix}-country" name="country" aria-describedby="${prefix}-country-hint">
        <option value="">${t("– wie in den Einstellungen –")}</option></select>
      <p class="hint" id="${prefix}-country-hint">${t("Bestimmt, welche gesetzlichen Feiertage beim Buchen erscheinen.")}</p>
    </div>
    <div class="field" hidden>
      <label for="${prefix}-region">${t("Region")}</label>
      <select id="${prefix}-region" name="region"></select>
    </div>
    <div class="field">
      <label for="${prefix}-timezone">${t("Zeitzone")}</label>
      <select id="${prefix}-timezone" name="timezone" aria-describedby="${prefix}-timezone-hint">
        <option value="">${t("– wie die Installation ({zone}) –", { zone: escapeHtml(standard) })}</option></select>
      <p class="hint" id="${prefix}-timezone-hint">${t("Buchungen gelten immer in der Ortszeit des Standorts. Beim Ändern der Zeitzone behalten vorhandene Buchungen ihre Uhrzeit.")}</p>
    </div>`;
  const { country, region, timezone } = form.elements;
  await fillCountries(country);
  const showRegions = (value = "") =>
    fillRegions(region, region.closest(".field"), country.value, value, t("– nur landesweite Feiertage –"));
  /** Zeitzonen des Landes stehen oben. */
  const showZones = (value) => {
    const local = zones[country.value] || [];
    const group = (label, list) => {
      const element = document.createElement("optgroup");
      element.label = label;
      element.append(...list.map((zone) => new Option(zone.replaceAll("_", " "), zone)));
      return element;
    };
    timezone.querySelectorAll("optgroup").forEach((g) => g.remove());
    if (local.length) timezone.append(group(countryName(country.value), local));
    const others = timezones.filter((zone) => !local.includes(zone));
    if (value && !timezones.includes(value)) others.unshift(value);  // veralteter Name aus einem Import
    timezone.append(group(local.length ? t("Weitere Zeitzonen") : t("Alle Zeitzonen"), others));
    timezone.value = value;
  };
  country.addEventListener("change", guard(async () => {
    // Passende Zeitzone vorschlagen; eine bereits passende oder ein Zurücksetzen des Landes ändert nichts
    const local = zones[country.value] || [];
    const fits = !local.length || local.includes(timezone.value || standard);
    showZones(fits ? timezone.value : local.includes(standard) ? "" : local[0]);
    await showRegions();
  }, statusElement));
  form.setPlace = async (location) => {
    country.value = location.country;
    showZones(location.timezone);
    await showRegions(location.region);
  };
  await form.setPlace({ country: "", region: "", timezone: "" });
}

const placeValues = (form) => Object.fromEntries(
  ["country", "region", "timezone"].map((name) => [name, form.elements[name].value]));

/** "Frankreich, Moselle · Ortszeit 14:05 (Europe/Paris)" */
function placeText(location) {
  const parts = [];
  if (location.country) parts.push([countryName(location.country), location.region_name].filter(Boolean).join(", "));
  if (location.timezone) parts.push(t("Ortszeit {time} ({zone})", { time: fmtTime(location.local_time), zone: location.timezone }));
  return parts.join(" · ");
}

async function load() {
  locations = await api("/api/admin/locations");
  const box = document.getElementById("locations");
  // Angefangene Stockwerksnamen überstehen das Neuzeichnen
  const drafts = [...box.querySelectorAll("form input")].filter((field) => field.value !== field.defaultValue)
    .map((field) => [field.id, field.value]);
  box.innerHTML = locations.length ? "" : `<p class="hint">${t("Noch keine Standorte angelegt.")}</p>`;

  locations.forEach((location, locIndex) => {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <div class="flex-row">
        <h2 class="loc-title mt-0">${escapeHtml(location.name)}</h2>
        <span class="hint">${escapeHtml(location.address || t("ohne Adresse"))}</span>
        <span class="hint">${escapeHtml(placeText(location))}</span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-loc-up="${locIndex}" aria-label="${t("Standort nach oben")}: ${escapeHtml(location.name)}">▲</button>
        <button type="button" class="small secondary" data-loc-down="${locIndex}" aria-label="${t("Standort nach unten")}: ${escapeHtml(location.name)}">▼</button>
        <button type="button" class="small secondary" data-loc-edit="${location.id}" aria-label="${t("Bearbeiten")}: ${escapeHtml(location.name)}">${t("Bearbeiten")}</button>
        <button type="button" class="small danger" data-loc-del="${location.id}" aria-label="${t("Löschen")}: ${escapeHtml(location.name)}">${t("Löschen")}</button>
      </div>
      <h3>${t("Stockwerke")}</h3>
      <ul class="plain-list" data-floors="${location.id}"></ul>
      <form data-floor-form="${location.id}" class="plan-toolbar">
        <div class="field">
          <label for="floor-name-${location.id}">${t("Neues Stockwerk")}</label>
          <input type="text" id="floor-name-${location.id}" value="${t("Stockwerk")}" required maxlength="255" class="w-14">
        </div>
        <button type="submit" class="small" aria-label="${t("Hinzufügen")}: ${t("Neues Stockwerk")}, ${escapeHtml(location.name)}">${t("Hinzufügen")}</button>
      </form>`;
    const floorList = card.querySelector(`[data-floors="${location.id}"]`);
    location.floors.forEach((floor, floorIndex) => {
      const item = document.createElement("li");
      item.className = "flex-row floor-row";
      item.innerHTML = `
        <span>${escapeHtml(floor.name)} <span class="hint">${!floor.room_count ? t("(keine Bereiche)") : floor.room_count === 1 ? t("(1 Bereich)") : t("({n} Bereiche)", { n: floor.room_count })}</span></span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-floor-up="${location.id}:${floorIndex}" aria-label="${t("Stockwerk nach oben")}: ${escapeHtml(floor.name)}">▲</button>
        <button type="button" class="small secondary" data-floor-down="${location.id}:${floorIndex}" aria-label="${t("Stockwerk nach unten")}: ${escapeHtml(floor.name)}">▼</button>
        <button type="button" class="small secondary" data-floor-edit="${floor.id}:${location.id}" aria-label="${t("Umbenennen")}: ${escapeHtml(floor.name)}">${t("Umbenennen")}</button>
        <button type="button" class="small danger" data-floor-del="${floor.id}" aria-label="${t("Löschen")}: ${escapeHtml(floor.name)}">${t("Löschen")}</button>`;
      floorList.appendChild(item);
    });
    box.appendChild(card);
  });
  for (const [id, text] of drafts) {
    const field = document.getElementById(id);
    if (field) field.value = text;
  }
}


/** Reihenfolge über sort_order persistieren (ein PUT je Eintrag). */
async function saveOrder(list, path) {
  for (let i = 0; i < list.length; i += 1) {
    await api(`${path}/${list[i].id}`, { method: "PUT", body: { sort_order: i } });
  }
}

/** Zwei Einträge tauschen und die neue Reihenfolge speichern. Schlägt ein
 *  PUT fehl, wird trotzdem neu geladen – die Anzeige zeigt dann den
 *  tatsächlich gespeicherten Stand statt einer nur lokal vertauschten Liste. */
async function moveEntry(list, index, target, save) {
  if (target < 0 || target >= list.length) return;
  const reordered = [...list];
  [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
  try {
    await save(reordered);
  } finally {
    await load();
  }
}

/* Aktionen der (bei jedem Laden neu aufgebauten) Standort-Karten: EIN
   delegierter Listener je Ereignisart, einmalig in init() registriert. */
const actions = {
  async locUp(button) { await moveLocation(Number(button.dataset.locUp), -1); },
  async locDown(button) { await moveLocation(Number(button.dataset.locDown), 1); },
  async locEdit(button) {
    const location = locations.find((l) => l.id === Number(button.dataset.locEdit));
    const form = document.getElementById("location-edit-form");
    const dialog = document.getElementById("location-dialog");
    form.dataset.location = location.id;
    editLocation = location;
    document.getElementById("location-edit-name").value = location.name;
    document.getElementById("location-edit-address").value = location.address || "";
    clearStatus(document.getElementById("location-dialog-status"));
    await form.setPlace(location);
    // Inzwischen „Bearbeiten“ eines anderen Standorts gewählt: dessen Aufruf öffnet den Dialog
    if (form.dataset.location === String(location.id) && !dialog.open) dialog.showModal();
  },
  async locDel(button) {
    if (!confirm(t("Standort inklusive Stockwerke wirklich löschen?"))) return;
    await api(`/api/admin/locations/${button.dataset.locDel}`, { method: "DELETE" });
    await load();
  },
  async floorUp(button) { await moveFloor(button.dataset.floorUp, -1); },
  async floorDown(button) { await moveFloor(button.dataset.floorDown, 1); },
  async floorEdit(button) {
    const [floorId, locId] = button.dataset.floorEdit.split(":");
    const location = locations.find((l) => l.id === Number(locId));
    const floor = location.floors.find((f) => f.id === Number(floorId));
    const name = prompt(t("Name des Stockwerks:"), floor.name);
    if (name === null) return;
    await api(`/api/admin/floors/${floor.id}`, {
      method: "PUT",
      body: { name: name.trim() || t("Stockwerk") },
    });
    await load();
  },
  async floorDel(button) {
    if (!confirm(t("Stockwerk wirklich löschen?"))) return;
    await api(`/api/admin/floors/${button.dataset.floorDel}`, { method: "DELETE" });
    await load();
  },
};

async function moveLocation(index, step) {
  await moveEntry(locations, index, index + step, (list) => saveOrder(list, "/api/admin/locations"));
  refocus(`[data-loc-${step < 0 ? "up" : "down"}="${index + step}"]`);
}

async function moveFloor(ref, step) {
  const [locId, indexRaw] = ref.split(":");
  const location = locations.find((l) => l.id === Number(locId));
  const index = Number(indexRaw);
  await moveEntry(location.floors, index, index + step, (list) => saveOrder(list, "/api/admin/floors"));
  refocus(`[data-floor-${step < 0 ? "up" : "down"}="${locId}:${index + step}"]`);
}

function setupDelegation(box) {
  box.addEventListener("click", guard(async (event) => {
    const button = event.target.closest("button");
    if (!button || !box.contains(button)) return;
    const key = Object.keys(actions).find((k) => button.dataset[k] !== undefined);
    if (!key) return;
    clearStatus(status);  // eine frühere Fehlermeldung gilt nicht mehr
    await actions[key](button);
    refocus(key.endsWith("Edit") ? `[data-${key === "locEdit" ? "loc" : "floor"}-edit="${button.dataset[key]}"]` : null);
  }, status));
  box.addEventListener("submit", guard(async (event) => {
    const form = event.target.closest("[data-floor-form]");
    if (!form) return;
    event.preventDefault();
    const input = form.querySelector("input");
    await api("/api/admin/floors", {
      method: "POST",
      body: { location_id: Number(form.dataset.floorForm), name: input.value.trim() || t("Stockwerk") },
    });
    clearStatus(status);
    input.value = input.defaultValue;  // angelegt, kein Entwurf mehr
    await load();
    document.querySelector(`[data-floor-form="${form.dataset.floorForm}"] input`)?.focus();
  }, status));
}

function setupEditDialog() {
  const dialog = document.getElementById("location-dialog");
  const form = document.getElementById("location-edit-form");
  document.getElementById("location-dialog-close").addEventListener("click", () => dialog.close());
  form.addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    const id = form.dataset.location;
    const opened = editLocation;
    const values = {
      name: document.getElementById("location-edit-name").value.trim() || t("Standort"),
      address: document.getElementById("location-edit-address").value.trim(),
      ...placeValues(form),
    };
    // Nur Geändertes senden, sonst machte ein veraltetes Formular fremde Änderungen rückgängig.
    // Land und Region gehören zusammen
    const changed = (key) => values[key] !== (editLocation[key] || "");
    const body = Object.fromEntries(Object.entries(values).filter(([key]) => changed(key)
      || (["country", "region"].includes(key) && (changed("country") || changed("region")))));
    await api(`/api/admin/locations/${id}`, { method: "PUT", body });
    if (editLocation === opened) dialog.close();  // sonst ist inzwischen ein anderer Standort geöffnet
    await load();
    if (!dialog.open) refocus(`[data-loc-edit="${id}"]`);
  }, () => document.getElementById("location-dialog-status")));
}

async function init() {
  await initAdmin("standorte", "admin.rooms");
  const createForm = document.getElementById("location-form");
  await Promise.all([buildPlaceFields(createForm, "location", status),
    buildPlaceFields(document.getElementById("location-edit-form"), "location-edit",
      document.getElementById("location-dialog-status"))]);
  setupEditDialog();
  setupDelegation(document.getElementById("locations"));
  await load();
  document.getElementById("location-name").value = t("Standort");
  createForm.addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    await api("/api/admin/locations", {
      method: "POST",
      body: {
        name: document.getElementById("location-name").value.trim() || t("Standort"),
        address: document.getElementById("location-address").value.trim(),
        ...placeValues(createForm),
      },
    });
    createForm.reset();
    await createForm.setPlace({ country: "", region: "", timezone: "" });
    document.getElementById("location-name").value = t("Standort");
    showStatus(status, t("Standort angelegt."), "success");
    await load();
  }, status));
}

init().catch((err) => showStatus(status, err.message, "error"));

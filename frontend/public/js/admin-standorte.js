/* Admin: Standorte (optional mit Adresse) und Stockwerke inkl. Sortierung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml, guard, refocus } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
let locations = [];

async function load() {
  locations = await api("/api/admin/locations");
  const box = document.getElementById("locations");
  box.innerHTML = locations.length ? "" : `<p class="hint">${t("Noch keine Standorte angelegt.")}</p>`;

  locations.forEach((location, locIndex) => {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <div class="flex-row">
        <strong class="loc-title">${escapeHtml(location.name)}</strong>
        <span class="hint">${escapeHtml(location.address || t("ohne Adresse"))}</span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-loc-up="${locIndex}" aria-label="${t("Standort nach oben")}">▲</button>
        <button type="button" class="small secondary" data-loc-down="${locIndex}" aria-label="${t("Standort nach unten")}">▼</button>
        <button type="button" class="small secondary" data-loc-edit="${location.id}">${t("Bearbeiten")}</button>
        <button type="button" class="small danger" data-loc-del="${location.id}">${t("Löschen")}</button>
      </div>
      <h3>${t("Stockwerke")}</h3>
      <ul class="plain-list" data-floors="${location.id}"></ul>
      <form data-floor-form="${location.id}" class="plan-toolbar">
        <div class="field">
          <label for="floor-name-${location.id}">${t("Neues Stockwerk")}</label>
          <input type="text" id="floor-name-${location.id}" value="${t("Stockwerk")}" required maxlength="255" class="w-14">
        </div>
        <button type="submit" class="small">${t("Hinzufügen")}</button>
      </form>`;
    const floorList = card.querySelector(`[data-floors="${location.id}"]`);
    location.floors.forEach((floor, floorIndex) => {
      const item = document.createElement("li");
      item.className = "flex-row floor-row";
      item.innerHTML = `
        <span>${escapeHtml(floor.name)} <span class="hint">${floor.room_count === 1 ? t("(1 Bereich)") : t("({n} Bereiche)", { n: floor.room_count })}</span></span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-floor-up="${location.id}:${floorIndex}" aria-label="${t("Stockwerk nach oben")}">▲</button>
        <button type="button" class="small secondary" data-floor-down="${location.id}:${floorIndex}" aria-label="${t("Stockwerk nach unten")}">▼</button>
        <button type="button" class="small secondary" data-floor-edit="${floor.id}:${location.id}">${t("Umbenennen")}</button>
        <button type="button" class="small danger" data-floor-del="${floor.id}">${t("Löschen")}</button>`;
      floorList.appendChild(item);
    });
    box.appendChild(card);
  });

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
    const name = prompt(t("Name des Standorts:"), location.name);
    if (name === null) return;
    const address = prompt(t("Adresse (optional):"), location.address || "");
    if (address === null) return;
    await api(`/api/admin/locations/${location.id}`, {
      method: "PUT",
      body: { name: name.trim() || t("Standort"), address: address.trim() },
    });
    await load();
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
    await load();
  }, status));
}

async function init() {
  await initAdmin("standorte", "admin.rooms");
  setupDelegation(document.getElementById("locations"));
  await load();
  document.getElementById("location-name").value = t("Standort");
  document.getElementById("location-form").addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    await api("/api/admin/locations", {
      method: "POST",
      body: {
        name: document.getElementById("location-name").value.trim() || t("Standort"),
        address: document.getElementById("location-address").value.trim(),
      },
    });
    event.target.reset();
    document.getElementById("location-name").value = t("Standort");
    showStatus(status, t("Standort angelegt."), "success");
    await load();
  }, status));
}

init().catch((err) => showStatus(status, err.message, "error"));

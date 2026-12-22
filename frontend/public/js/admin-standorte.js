/* Admin: Standorte (optional mit Adresse) und Stockwerke inkl. Sortierung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml, guard } from "./common.js";

const status = document.getElementById("page-status");
let locations = [];

async function load() {
  locations = await api("/api/admin/locations");
  const box = document.getElementById("locations");
  box.innerHTML = locations.length ? "" : '<p class="hint">Noch keine Standorte angelegt.</p>';

  locations.forEach((location, locIndex) => {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <div class="flex-row">
        <strong class="loc-title">${escapeHtml(location.name)}</strong>
        <span class="hint">${escapeHtml(location.address || "ohne Adresse")}</span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-loc-up="${locIndex}" aria-label="Standort nach oben">▲</button>
        <button type="button" class="small secondary" data-loc-down="${locIndex}" aria-label="Standort nach unten">▼</button>
        <button type="button" class="small secondary" data-loc-edit="${location.id}">Bearbeiten</button>
        <button type="button" class="small danger" data-loc-del="${location.id}">Löschen</button>
      </div>
      <h3>Stockwerke</h3>
      <ul class="plain-list" data-floors="${location.id}"></ul>
      <form data-floor-form="${location.id}" class="plan-toolbar">
        <div class="field">
          <label for="floor-name-${location.id}">Neues Stockwerk</label>
          <input type="text" id="floor-name-${location.id}" value="Stockwerk" required maxlength="255" class="w-14">
        </div>
        <button type="submit" class="small">Hinzufügen</button>
      </form>`;
    const floorList = card.querySelector(`[data-floors="${location.id}"]`);
    location.floors.forEach((floor, floorIndex) => {
      const item = document.createElement("li");
      item.style.cssText = "display:flex;gap:0.5rem;align-items:center;padding:0.3rem 0;border-bottom:1px solid var(--border)";
      item.innerHTML = `
        <span>${escapeHtml(floor.name)} <span class="hint">(${floor.room_count} Bereiche)</span></span>
        <span class="flex-spacer"></span>
        <button type="button" class="small secondary" data-floor-up="${location.id}:${floorIndex}" aria-label="Stockwerk nach oben">▲</button>
        <button type="button" class="small secondary" data-floor-down="${location.id}:${floorIndex}" aria-label="Stockwerk nach unten">▼</button>
        <button type="button" class="small secondary" data-floor-edit="${floor.id}:${location.id}">Umbenennen</button>
        <button type="button" class="small danger" data-floor-del="${floor.id}">Löschen</button>`;
      floorList.appendChild(item);
    });
    box.appendChild(card);
  });

}


/** Reihenfolge über sort_order persistieren (ein PUT je Eintrag). */
async function saveOrder(list, path, extra = {}) {
  for (let i = 0; i < list.length; i += 1) {
    await api(`${path}/${list[i].id}`, { method: "PUT", body: { ...list[i], ...extra, sort_order: i } });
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
    const name = prompt("Name des Standorts:", location.name);
    if (name === null) return;
    const address = prompt("Adresse (optional):", location.address || "");
    if (address === null) return;
    await api(`/api/admin/locations/${location.id}`, {
      method: "PUT",
      body: { name: name.trim() || "Standort", address: address.trim(), sort_order: location.sort_order },
    });
    await load();
  },
  async locDel(button) {
    if (!confirm("Standort inklusive Stockwerke wirklich löschen?")) return;
    await api(`/api/admin/locations/${button.dataset.locDel}`, { method: "DELETE" });
    await load();
  },
  async floorUp(button) { await moveFloor(button.dataset.floorUp, -1); },
  async floorDown(button) { await moveFloor(button.dataset.floorDown, 1); },
  async floorEdit(button) {
    const [floorId, locId] = button.dataset.floorEdit.split(":");
    const location = locations.find((l) => l.id === Number(locId));
    const floor = location.floors.find((f) => f.id === Number(floorId));
    const name = prompt("Name des Stockwerks:", floor.name);
    if (name === null) return;
    await api(`/api/admin/floors/${floor.id}`, {
      method: "PUT",
      body: { location_id: location.id, name: name.trim() || "Stockwerk", sort_order: floor.sort_order },
    });
    await load();
  },
  async floorDel(button) {
    if (!confirm("Stockwerk wirklich löschen?")) return;
    await api(`/api/admin/floors/${button.dataset.floorDel}`, { method: "DELETE" });
    await load();
  },
};

async function moveLocation(index, step) {
  await moveEntry(locations, index, index + step, (list) => saveOrder(
    list.map((l) => ({ id: l.id, name: l.name, address: l.address })), "/api/admin/locations"));
}

async function moveFloor(ref, step) {
  const [locId, indexRaw] = ref.split(":");
  const location = locations.find((l) => l.id === Number(locId));
  const index = Number(indexRaw);
  await moveEntry(location.floors, index, index + step, (list) => saveOrder(
    list.map((f) => ({ id: f.id, name: f.name })), "/api/admin/floors", { location_id: location.id }));
}

function setupDelegation(box) {
  box.addEventListener("click", guard(async (event) => {
    const button = event.target.closest("button");
    if (!button || !box.contains(button)) return;
    const key = Object.keys(actions).find((k) => button.dataset[k] !== undefined);
    if (key) await actions[key](button);
  }, status));
  box.addEventListener("submit", guard(async (event) => {
    const form = event.target.closest("[data-floor-form]");
    if (!form) return;
    event.preventDefault();
    const input = form.querySelector("input");
    await api("/api/admin/floors", {
      method: "POST",
      body: { location_id: Number(form.dataset.floorForm), name: input.value.trim() || "Stockwerk" },
    });
    await load();
  }, status));
}

async function init() {
  await initAdmin("standorte", "admin.rooms");
  setupDelegation(document.getElementById("locations"));
  await load();
  document.getElementById("location-form").addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    await api("/api/admin/locations", {
      method: "POST",
      body: {
        name: document.getElementById("location-name").value.trim() || "Standort",
        address: document.getElementById("location-address").value.trim(),
      },
    });
    event.target.reset();
    document.getElementById("location-name").value = "Standort";
    showStatus(status, "Standort angelegt.", "success");
    await load();
  }, status));
}

init().catch((err) => showStatus(status, err.message, "error"));

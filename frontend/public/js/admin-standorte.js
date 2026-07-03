/* Admin: Standorte (optional mit Adresse) und Stockwerke inkl. Sortierung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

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
      <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap">
        <strong style="font-size:1.05rem">${escapeHtml(location.name)}</strong>
        <span class="hint">${escapeHtml(location.address || "ohne Adresse")}</span>
        <span style="flex:1"></span>
        <button type="button" class="small secondary" data-loc-up="${locIndex}" aria-label="Standort nach oben">▲</button>
        <button type="button" class="small secondary" data-loc-down="${locIndex}" aria-label="Standort nach unten">▼</button>
        <button type="button" class="small secondary" data-loc-edit="${location.id}">Bearbeiten</button>
        <button type="button" class="small danger" data-loc-del="${location.id}">Löschen</button>
      </div>
      <h3>Stockwerke</h3>
      <ul style="list-style:none;padding:0" data-floors="${location.id}"></ul>
      <form data-floor-form="${location.id}" class="plan-toolbar">
        <div class="field">
          <label for="floor-name-${location.id}">Neues Stockwerk</label>
          <input type="text" id="floor-name-${location.id}" value="Stockwerk" required maxlength="255" style="width:14rem">
        </div>
        <button type="submit" class="small">Hinzufügen</button>
      </form>`;
    const floorList = card.querySelector(`[data-floors="${location.id}"]`);
    location.floors.forEach((floor, floorIndex) => {
      const item = document.createElement("li");
      item.style.cssText = "display:flex;gap:0.5rem;align-items:center;padding:0.3rem 0;border-bottom:1px solid var(--border)";
      item.innerHTML = `
        <span>${escapeHtml(floor.name)} <span class="hint">(${floor.room_count} Gänge)</span></span>
        <span style="flex:1"></span>
        <button type="button" class="small secondary" data-floor-up="${location.id}:${floorIndex}" aria-label="Stockwerk nach oben">▲</button>
        <button type="button" class="small secondary" data-floor-down="${location.id}:${floorIndex}" aria-label="Stockwerk nach unten">▼</button>
        <button type="button" class="small secondary" data-floor-edit="${floor.id}:${location.id}">Umbenennen</button>
        <button type="button" class="small danger" data-floor-del="${floor.id}">Löschen</button>`;
      floorList.appendChild(item);
    });
    box.appendChild(card);
  });

  wireActions(box);
}

async function saveOrder(list, path, extra = {}) {
  // Reihenfolge über sort_order persistieren
  for (let i = 0; i < list.length; i += 1) {
    await api(`${path}/${list[i].id}`, { method: "PUT", body: { ...list[i], ...extra, sort_order: i } });
  }
}

function wireActions(box) {
  box.querySelectorAll("[data-loc-up],[data-loc-down]").forEach((button) => {
    button.addEventListener("click", async () => {
      const up = button.dataset.locUp !== undefined;
      const index = Number(up ? button.dataset.locUp : button.dataset.locDown);
      const target = up ? index - 1 : index + 1;
      if (target < 0 || target >= locations.length) return;
      [locations[index], locations[target]] = [locations[target], locations[index]];
      await saveOrder(locations.map((l) => ({ id: l.id, name: l.name, address: l.address })), "/api/admin/locations");
      await load();
    });
  });
  box.querySelectorAll("[data-loc-edit]").forEach((button) => {
    button.addEventListener("click", async () => {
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
    });
  });
  box.querySelectorAll("[data-loc-del]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!confirm("Standort inklusive Stockwerke wirklich löschen?")) return;
      try {
        await api(`/api/admin/locations/${button.dataset.locDel}`, { method: "DELETE" });
        await load();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  });

  box.querySelectorAll("[data-floor-up],[data-floor-down]").forEach((button) => {
    button.addEventListener("click", async () => {
      const up = button.dataset.floorUp !== undefined;
      const [locId, indexRaw] = (up ? button.dataset.floorUp : button.dataset.floorDown).split(":");
      const location = locations.find((l) => l.id === Number(locId));
      const index = Number(indexRaw);
      const target = up ? index - 1 : index + 1;
      if (target < 0 || target >= location.floors.length) return;
      [location.floors[index], location.floors[target]] = [location.floors[target], location.floors[index]];
      await saveOrder(
        location.floors.map((f) => ({ id: f.id, name: f.name })),
        "/api/admin/floors", { location_id: location.id },
      );
      await load();
    });
  });
  box.querySelectorAll("[data-floor-edit]").forEach((button) => {
    button.addEventListener("click", async () => {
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
    });
  });
  box.querySelectorAll("[data-floor-del]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!confirm("Stockwerk wirklich löschen?")) return;
      try {
        await api(`/api/admin/floors/${button.dataset.floorDel}`, { method: "DELETE" });
        await load();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  });

  box.querySelectorAll("[data-floor-form]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const locationId = Number(form.dataset.floorForm);
      const input = form.querySelector("input");
      await api("/api/admin/floors", {
        method: "POST",
        body: { location_id: locationId, name: input.value.trim() || "Stockwerk" },
      });
      await load();
    });
  });
}

async function init() {
  await initAdmin("standorte", "admin.rooms");
  await load();
  document.getElementById("location-form").addEventListener("submit", async (event) => {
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
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

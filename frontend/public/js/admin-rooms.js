/* Admin: Bereichsverwaltung (Gänge/Bereiche, CRUD) und JSON-Export/-Import. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml, appendUpload, refocus, nameAction } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
let floorOptions = [];
let editRoom = null;  // geladener Stand des Bereichs im Formular

async function loadFloorOptions() {
  const locations = await api("/api/admin/locations");
  floorOptions = [];
  for (const location of locations) {
    for (const floor of location.floors) {
      floorOptions.push({ id: floor.id, label: `${location.name} – ${floor.name}` });
    }
  }
  const select = document.getElementById("room-floor");
  const chosen = select.value;  // offenes Formular behält seine Auswahl
  select.innerHTML = `<option value="">${t("(kein Stockwerk zugeordnet)")}</option>`
    + floorOptions.map((f) => `<option value="${f.id}">${escapeHtml(f.label)}</option>`).join("");
  select.value = floorOptions.some((f) => String(f.id) === chosen) ? chosen : "";
}

function resetForm() {
  editRoom = null;
  document.getElementById("room-id").value = "";
  document.getElementById("room-form").reset();
  document.getElementById("room-active").checked = true;
  document.getElementById("room-sort").value = "0";
  document.getElementById("room-form-title").textContent = t("Neuen Bereich anlegen");
  document.getElementById("room-submit").textContent = t("Bereich anlegen");
  document.getElementById("room-reset").hidden = true;
}

async function loadRooms() {
  const rooms = await api("/api/admin/rooms");
  const tbody = document.getElementById("rooms-body");
  tbody.innerHTML = "";
  for (const room of rooms) {
    const place = [room.location, room.floor].filter(Boolean).join(" – ");
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(room.room_number)}</th>
      <td>${escapeHtml(room.name)}<div class="hint">${escapeHtml(place || t("kein Stockwerk"))}${room.description ? " · " + escapeHtml(room.description) : ""}</div></td>
      <td>${room.desk_count}</td>
      <td><span class="badge ${room.is_active ? "green" : "red"}">${room.is_active ? t("Bereich::aktiv") : t("Bereich::inaktiv")}</span></td>
      <td></td>`;
    const actions = row.lastElementChild;

    const editorLink = document.createElement("a");
    editorLink.className = "btn small";
    editorLink.href = `/admin/editor.html?id=${room.id}`;
    editorLink.textContent = t("Grafischer Editor");
    nameAction(editorLink, room.name);
    actions.appendChild(editorLink);

    const editButton = document.createElement("button");
    editButton.className = "small secondary";
    editButton.style.marginLeft = "0.4rem";
    editButton.textContent = t("Bearbeiten");
    nameAction(editButton, room.name);
    editButton.addEventListener("click", () => {
      editRoom = room;
      document.getElementById("room-id").value = room.id;
      document.getElementById("room-number").value = room.room_number;
      document.getElementById("room-name").value = room.name;
      document.getElementById("room-desc").value = room.description;
      const floorSelect = document.getElementById("room-floor");
      if (room.floor_id && ![...floorSelect.options].some((o) => o.value === String(room.floor_id))) {
        // Inzwischen in einem anderen Tab angelegt: sonst ginge die Zuordnung beim Speichern verloren
        floorSelect.add(new Option(place, room.floor_id));
      }
      floorSelect.value = room.floor_id || "";
      document.getElementById("room-sort").value = room.sort_order || 0;
      document.getElementById("room-active").checked = room.is_active;
      document.getElementById("room-form-title").textContent = t("Bereich '{name}' bearbeiten", { name: room.name });
      document.getElementById("room-submit").textContent = t("Speichern");
      document.getElementById("room-reset").hidden = false;
      document.getElementById("room-number").focus();
    });
    actions.appendChild(editButton);

    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.style.marginLeft = "0.4rem";
    deleteButton.textContent = t("Löschen");
    nameAction(deleteButton, room.name);
    deleteButton.addEventListener("click", async () => {
      if (!confirm(t("Bereich '{name}' inklusive aller Schreibtische wirklich löschen?", { name: room.name }))) return;
      try {
        await api(`/api/admin/rooms/${room.id}`, { method: "DELETE" });
        showStatus(status, t("Bereich gelöscht."), "success");
        if (editRoom?.id === room.id) resetForm();
        await loadRooms();
        refocus();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    actions.appendChild(deleteButton);
    tbody.appendChild(row);
  }
}

/** Bereich speichern. Beim Deaktivieren mit künftigen Buchungen verlangt der
 *  Server eine Bestätigung (409); sie werden dann storniert. null = abgebrochen. */
async function saveRoom(roomId, body) {
  const path = `/api/admin/rooms/${roomId}`;
  try {
    return await api(path, { method: "PUT", body });
  } catch (err) {
    const marker = "BESTAETIGUNG_ERFORDERLICH: ";
    if (err.status !== 409 || !err.message.startsWith(marker)) throw err;
    if (!confirm(`${err.message.slice(marker.length)}\n\n${t("Bereich trotzdem deaktivieren?")}`)) return null;
    return api(path, { method: "PUT", body: { ...body, cancel_bookings: true } });
  }
}

/** Vor dem ersten Laden anmelden: Schlägt es fehl, ginge der eingegebene Text beim Absenden sonst verloren. */
function setupForms() {
  document.getElementById("room-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const roomId = document.getElementById("room-id").value;
    const room = editRoom;  // während des Speicherns kann schon ein anderer Bereich geöffnet werden
    const floorValue = document.getElementById("room-floor").value;
    const body = {
      room_number: document.getElementById("room-number").value.trim(),
      name: document.getElementById("room-name").value.trim(),
      description: document.getElementById("room-desc").value.trim(),
      is_active: document.getElementById("room-active").checked,
      floor_id: floorValue ? Number(floorValue) : null,
      sort_order: Number(document.getElementById("room-sort").value) || 0,
    };
    try {
      if (roomId) {
        // Nur Geändertes senden: ein inzwischen anderswo deaktivierter Bereich bliebe sonst nicht so
        const changes = Object.fromEntries(Object.entries(body)
          .filter(([key, value]) => value !== (room[key] ?? null)));
        const saved = await saveRoom(roomId, changes);
        if (!saved) return;  // Rückfrage verneint: Formular bleibt stehen
        const cancelled = saved.cancelled_bookings
          ? ` ${t("{n} künftige Buchung(en) wurden storniert.", { n: saved.cancelled_bookings })}` : "";
        showStatus(status, `${t("Bereich gespeichert.")}${cancelled}`, "success");
      } else {
        const created = await api("/api/admin/rooms", { method: "POST", body });
        showStatus(status, t("Bereich angelegt. Gestalten Sie ihn jetzt im grafischen Editor."), "success");
        location.href = `/admin/editor.html?id=${created.id}`;
        return;
      }
      if (editRoom === room) resetForm();
      await loadRooms();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("room-reset").addEventListener("click", () => {
    resetForm();
    document.getElementById("room-name").focus();  // der Knopf ist jetzt ausgeblendet
  });

  document.getElementById("import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("import-file");
    if (!input.files.length) return;
    const formData = new FormData();
    const result = document.getElementById("import-result");
    try {
      await appendUpload(formData, "file", input.files[0], t("Import-Datei"));
      const data = await api("/api/admin/import", { method: "POST", formData });
      const s = data.stats;
      showStatus(
        result,
        t("Import erfolgreich: {rooms_created} Bereiche neu, {rooms_updated} aktualisiert, {desks_created} Schreibtische neu, {desks_updated} aktualisiert, {desks_deactivated} deaktiviert, {parameters_created} Parameter neu.", s)
          + (s.object_types_created ? ` ${t("Neue eigene Objektarten: {n}.", { n: s.object_types_created })}` : ""),
        "success"
      );
      // Hinweise des Servers (z. B. stornierte Buchungen), je Zeile einer
      const warnings = Array.isArray(data.warnings) ? data.warnings : [];
      if (warnings.length) {
        const list = document.createElement("ul");
        for (const warning of warnings) {
          list.appendChild(document.createElement("li")).textContent = String(warning);
        }
        result.classList.replace("success", "warning");
        result.append(` ${t("Bitte beachten:")}`, list);
      }
      input.value = "";
      await loadFloorOptions();  // der Import kann Stockwerke anlegen
      await loadRooms();
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

async function init() {
  setupForms();
  await initAdmin("raeume", "admin.rooms");
  await loadFloorOptions();
  await loadRooms();
}

init().catch((err) => showStatus(status, err.message, "error"));

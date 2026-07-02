/* Admin: Raumverwaltung (CRUD) und JSON-Export/-Import. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");

function resetForm() {
  document.getElementById("room-id").value = "";
  document.getElementById("room-form").reset();
  document.getElementById("room-active").checked = true;
  document.getElementById("room-form-title").textContent = "Neuen Raum anlegen";
  document.getElementById("room-submit").textContent = "Raum anlegen";
  document.getElementById("room-reset").hidden = true;
}

async function loadRooms() {
  const rooms = await api("/api/admin/rooms");
  const tbody = document.getElementById("rooms-body");
  tbody.innerHTML = "";
  for (const room of rooms) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(room.room_number)}</th>
      <td>${escapeHtml(room.name)}<div class="hint">${escapeHtml(room.description)}</div></td>
      <td>${room.desk_count}</td>
      <td><span class="badge ${room.is_active ? "green" : "red"}">${room.is_active ? "aktiv" : "inaktiv"}</span></td>
      <td></td>`;
    const actions = row.lastElementChild;

    const editorLink = document.createElement("a");
    editorLink.className = "btn small";
    editorLink.href = `/admin/editor.html?id=${room.id}`;
    editorLink.textContent = "Grafischer Editor";
    actions.appendChild(editorLink);

    const editButton = document.createElement("button");
    editButton.className = "small secondary";
    editButton.style.marginLeft = "0.4rem";
    editButton.textContent = "Bearbeiten";
    editButton.addEventListener("click", () => {
      document.getElementById("room-id").value = room.id;
      document.getElementById("room-number").value = room.room_number;
      document.getElementById("room-name").value = room.name;
      document.getElementById("room-desc").value = room.description;
      document.getElementById("room-active").checked = room.is_active;
      document.getElementById("room-form-title").textContent = `Raum '${room.name}' bearbeiten`;
      document.getElementById("room-submit").textContent = "Speichern";
      document.getElementById("room-reset").hidden = false;
      document.getElementById("room-number").focus();
    });
    actions.appendChild(editButton);

    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.style.marginLeft = "0.4rem";
    deleteButton.textContent = "Löschen";
    deleteButton.addEventListener("click", async () => {
      if (!confirm(`Raum '${room.name}' inklusive aller Schreibtische wirklich löschen?`)) return;
      try {
        await api(`/api/admin/rooms/${room.id}`, { method: "DELETE" });
        showStatus(status, "Raum gelöscht.", "success");
        await loadRooms();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    actions.appendChild(deleteButton);
    tbody.appendChild(row);
  }
}

async function init() {
  await initAdmin("raeume", "admin.rooms");
  await loadRooms();

  document.getElementById("room-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const roomId = document.getElementById("room-id").value;
    const body = {
      room_number: document.getElementById("room-number").value.trim(),
      name: document.getElementById("room-name").value.trim(),
      description: document.getElementById("room-desc").value.trim(),
      is_active: document.getElementById("room-active").checked,
    };
    try {
      if (roomId) {
        await api(`/api/admin/rooms/${roomId}`, { method: "PUT", body });
        showStatus(status, "Raum gespeichert.", "success");
      } else {
        const room = await api("/api/admin/rooms", { method: "POST", body });
        showStatus(status, `Raum angelegt. Gestalten Sie ihn jetzt im grafischen Editor.`, "success");
        location.href = `/admin/editor.html?id=${room.id}`;
        return;
      }
      resetForm();
      await loadRooms();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("room-reset").addEventListener("click", resetForm);

  document.getElementById("import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("import-file");
    if (!input.files.length) return;
    const formData = new FormData();
    formData.append("file", input.files[0]);
    const result = document.getElementById("import-result");
    try {
      const data = await api("/api/admin/import", { method: "POST", formData });
      const s = data.stats;
      showStatus(
        result,
        `Import erfolgreich: ${s.rooms_created} Räume neu, ${s.rooms_updated} aktualisiert, ` +
        `${s.desks_created} Schreibtische neu, ${s.desks_updated} aktualisiert, ` +
        `${s.desks_deactivated} deaktiviert, ${s.parameters_created} Parameter neu.`,
        "success"
      );
      input.value = "";
      await loadRooms();
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

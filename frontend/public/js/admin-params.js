/* Admin: Parameterkatalog (Ausstattungsmerkmale) verwalten. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");
const APPLIES = { desk: "Schreibtisch", room: "Raum", both: "Beides" };
const TYPES = { int: "Zahl", bool: "Ja/Nein", text: "Text" };

async function load() {
  const params = await api("/api/admin/parameters");
  const tbody = document.getElementById("params-body");
  tbody.innerHTML = "";
  for (const param of params) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(param.name)}</th>
      <td>${APPLIES[param.applies_to]}</td>
      <td>${TYPES[param.value_type]}</td>
      <td></td>`;
    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.textContent = "Löschen";
    deleteButton.addEventListener("click", async () => {
      if (!confirm(`Parameter '${param.name}' löschen? Alle zugehörigen Werte werden entfernt.`)) return;
      try {
        await api(`/api/admin/parameters/${param.id}`, { method: "DELETE" });
        showStatus(status, "Parameter gelöscht.", "success");
        await load();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    row.lastElementChild.appendChild(deleteButton);
    tbody.appendChild(row);
  }
}

async function init() {
  await initAdmin("parameter", "admin.settings");
  await load();
  document.getElementById("param-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/parameters", {
        method: "POST",
        body: {
          name: document.getElementById("param-name").value.trim(),
          applies_to: document.getElementById("param-applies").value,
          value_type: document.getElementById("param-type").value,
        },
      });
      showStatus(status, "Parameter angelegt.", "success");
      event.target.reset();
      await load();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

/* Admin: Fehlermeldungen einsehen, Status pflegen (neu / in Bearbeitung / behoben). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");
const STATUSES = [["new", "neu"], ["in_progress", "in Bearbeitung"], ["resolved", "behoben"]];

async function load() {
  const reports = await api("/api/admin/bugreports");
  const box = document.getElementById("reports");
  box.innerHTML = reports.length ? "" : '<p class="card hint">Keine Fehlermeldungen vorhanden.</p>';
  for (const report of reports) {
    const card = document.createElement("div");
    card.className = "card";
    const images = report.images
      .map((img) => `<a href="/api/admin/bugreports/${report.id}/images/${img.id}" target="_blank" rel="noopener">
        <img src="/api/admin/bugreports/${report.id}/images/${img.id}" alt="Screenshot: ${escapeHtml(img.filename)}"
             style="max-width:180px;max-height:120px;border:1px solid var(--border);border-radius:6px;margin:0.2rem"></a>`)
      .join("");
    card.innerHTML = `
      <div style="display:flex;gap:0.6rem;align-items:center;flex-wrap:wrap">
        <strong>#${report.id} ${escapeHtml(report.title)}</strong>
        <span class="hint">von ${escapeHtml(report.created_by)} am ${report.created_at}</span>
        <span style="flex:1"></span>
        <label for="status-${report.id}" class="hint">Status</label>
        <select id="status-${report.id}" data-status="${report.id}" style="width:auto">
          ${STATUSES.map(([value, label]) =>
            `<option value="${value}" ${report.status === value ? "selected" : ""}>${label}</option>`).join("")}
        </select>
        <button type="button" class="small danger" data-delete="${report.id}">Löschen</button>
      </div>
      ${report.description ? `<p><strong>Beschreibung:</strong><br>${escapeHtml(report.description).replaceAll("\n", "<br>")}</p>` : ""}
      ${report.steps ? `<p><strong>Schritte zum Nachvollziehen:</strong><br>${escapeHtml(report.steps).replaceAll("\n", "<br>")}</p>` : ""}
      ${images ? `<div>${images}</div>` : ""}`;
    box.appendChild(card);
  }

  box.querySelectorAll("[data-status]").forEach((select) => {
    select.addEventListener("change", async () => {
      try {
        await api(`/api/admin/bugreports/${select.dataset.status}`, {
          method: "PUT", body: { status: select.value },
        });
        showStatus(status, "Status aktualisiert.", "success");
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  });
  box.querySelectorAll("[data-delete]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!confirm("Fehlermeldung inklusive Anhängen löschen?")) return;
      await api(`/api/admin/bugreports/${button.dataset.delete}`, { method: "DELETE" });
      await load();
    });
  });
}

async function init() {
  await initAdmin("fehler", "admin.settings");
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

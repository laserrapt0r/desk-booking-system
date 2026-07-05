/* Admin: Fehlermeldungen einsehen, Status pflegen und Kommentare hinzufügen. */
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
             class="bug-shot"></a>`)
      .join("");
    card.innerHTML = `
      <div class="flex-row">
        <strong>#${report.id} ${escapeHtml(report.title)}</strong>
        <span class="hint">von ${escapeHtml(report.created_by)} am ${report.created_at}</span>
        <span class="flex-spacer"></span>
        <label for="status-${report.id}" class="hint">Status</label>
        <select id="status-${report.id}" data-status="${report.id}" class="w-auto">
          ${STATUSES.map(([value, label]) =>
            `<option value="${value}" ${report.status === value ? "selected" : ""}>${label}</option>`).join("")}
        </select>
        <button type="button" class="small danger" data-delete="${report.id}">Löschen</button>
      </div>
      ${report.description ? `<p><strong>Beschreibung:</strong><br>${escapeHtml(report.description).replaceAll("\n", "<br>")}</p>` : ""}
      ${report.steps ? `<p><strong>Schritte zum Nachvollziehen:</strong><br>${escapeHtml(report.steps).replaceAll("\n", "<br>")}</p>` : ""}
      ${images ? `<div>${images}</div>` : ""}
      <h3>Kommentare</h3>
      ${report.comments.length ? `<ul class="plain-list">${report.comments.map((c) =>
        `<li class="hint">${c.created_at} – ${escapeHtml(c.author)}:<br>${escapeHtml(c.text).replaceAll("\n", "<br>")}</li>`).join("")}</ul>`
        : '<p class="hint">Noch keine Kommentare.</p>'}
      <div class="field">
        <label for="comment-${report.id}">Kommentar hinzufügen <span class="hint">(auch für die meldende Person sichtbar)</span></label>
        <textarea id="comment-${report.id}" rows="2" maxlength="8000"></textarea>
      </div>
      <button type="button" class="small secondary" data-comment="${report.id}">Kommentar speichern</button>`;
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
  box.querySelectorAll("[data-comment]").forEach((button) => {
    button.addEventListener("click", async () => {
      const textarea = document.getElementById(`comment-${button.dataset.comment}`);
      const text = textarea.value.trim();
      if (!text) {
        showStatus(status, "Bitte zuerst einen Kommentartext eingeben.", "error");
        return;
      }
      try {
        await api(`/api/admin/bugreports/${button.dataset.comment}/comments`, {
          method: "POST", body: { text },
        });
        showStatus(status, "Kommentar gespeichert.", "success");
        await load();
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

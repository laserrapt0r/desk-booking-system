/* Admin: Fehlermeldungen einsehen, Status pflegen und Kommentare hinzufügen. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml, fieldError, guard, refocus } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
const STATUSES = [["new", t("neu")], ["in_progress", t("in Bearbeitung")], ["resolved", t("behoben")]];

async function load() {
  const reports = await api("/api/admin/bugreports");
  const box = document.getElementById("reports");
  // Angefangene Kommentare zu anderen Meldungen überstehen das Neuzeichnen
  const drafts = [...box.querySelectorAll("textarea")].filter((field) => field.value).map((field) => [field.id, field.value]);
  box.innerHTML = reports.length ? "" : `<p class="card hint">${t("Keine Fehlermeldungen vorhanden.")}</p>`;
  for (const report of reports) {
    const card = document.createElement("div");
    card.className = "card";
    const images = report.images
      .map((img) => `<a href="/api/admin/bugreports/${report.id}/images/${img.id}" target="_blank" rel="noopener">
        <img src="/api/admin/bugreports/${report.id}/images/${img.id}" alt="${t("Screenshot: {file}", { file: escapeHtml(img.filename) })}"
             class="bug-shot"></a>`)
      .join("");
    card.innerHTML = `
      <div class="flex-row">
        <h2 class="loc-title mt-0">#${report.id} ${escapeHtml(report.title)}</h2>
        <span class="hint">${t("von {name} am {date}", { name: escapeHtml(report.created_by), date: escapeHtml(report.created_at) })}</span>
        <span class="flex-spacer"></span>
        <label for="status-${report.id}" class="hint">${t("Status")}</label>
        <select id="status-${report.id}" data-status="${report.id}" data-saved="${report.status}" class="w-auto">
          ${STATUSES.map(([value, label]) =>
            `<option value="${value}" ${report.status === value ? "selected" : ""}>${label}</option>`).join("")}
        </select>
        <button type="button" class="small danger" data-delete="${report.id}" aria-label="${t("Löschen")}: #${report.id} ${escapeHtml(report.title)}">${t("Löschen")}</button>
      </div>
      ${report.description ? `<p><strong>${t("Beschreibung:")}</strong><br>${escapeHtml(report.description).replaceAll("\n", "<br>")}</p>` : ""}
      ${report.steps ? `<p><strong>${t("Schritte zum Nachvollziehen:")}</strong><br>${escapeHtml(report.steps).replaceAll("\n", "<br>")}</p>` : ""}
      ${images ? `<div>${images}</div>` : ""}
      <h3>${t("Kommentare")}</h3>
      ${report.comments.length ? `<ul class="plain-list">${report.comments.map((c) =>
        `<li class="hint">${escapeHtml(c.created_at)} – ${escapeHtml(c.author)}:<br>${escapeHtml(c.text).replaceAll("\n", "<br>")}</li>`).join("")}</ul>`
        : `<p class="hint">${t("Noch keine Kommentare.")}</p>`}
      <div class="field">
        <label for="comment-${report.id}">${t("Kommentar hinzufügen")} <span class="hint">${t("(auch für die meldende Person sichtbar)")}</span></label>
        <textarea id="comment-${report.id}" rows="2" maxlength="8000"></textarea>
      </div>
      <button type="button" class="small secondary" data-comment="${report.id}" aria-label="${t("Kommentar speichern")}: #${report.id}">${t("Kommentar speichern")}</button>`;
    box.appendChild(card);
  }
  for (const [id, text] of drafts) {
    const field = document.getElementById(id);
    if (field) field.value = text;
  }
}

/* Delegierte Listener (einmalig registriert) für die bei jedem Laden neu
   aufgebauten Meldungskarten. */
function setupDelegation(box) {
  box.addEventListener("change", guard(async (event) => {
    const select = event.target.closest("[data-status]");
    if (!select) return;
    try {
      await api(`/api/admin/bugreports/${select.dataset.status}`, {
        method: "PUT", body: { status: select.value },
      });
    } catch (err) {
      // Zuletzt gespeicherten Status zeigen, nicht den gescheiterten
      select.value = select.dataset.saved;
      throw err;
    }
    select.dataset.saved = select.value;
    showStatus(status, t("Status aktualisiert."), "success");
  }, status));
  box.addEventListener("click", guard(async (event) => {
    const commentButton = event.target.closest("[data-comment]");
    if (commentButton) {
      const textarea = document.getElementById(`comment-${commentButton.dataset.comment}`);
      const text = textarea.value.trim();
      if (!text) {
        fieldError(textarea, status, t("Bitte zuerst einen Kommentartext eingeben."));
        return;
      }
      await api(`/api/admin/bugreports/${commentButton.dataset.comment}/comments`, {
        method: "POST", body: { text },
      });
      showStatus(status, t("Kommentar gespeichert."), "success");
      textarea.value = "";
      await load();
      refocus(`[data-comment="${commentButton.dataset.comment}"]`);
      return;
    }
    const deleteButton = event.target.closest("[data-delete]");
    if (deleteButton) {
      if (!confirm(t("Fehlermeldung inklusive Anhängen löschen?"))) return;
      await api(`/api/admin/bugreports/${deleteButton.dataset.delete}`, { method: "DELETE" });
      showStatus(status, t("Fehlermeldung gelöscht."), "success");
      await load();
      refocus();
    }
  }, status));
}

async function init() {
  await initAdmin("fehler", "admin.settings");
  setupDelegation(document.getElementById("reports"));
  await load();
}

init().catch((err) => showStatus(status, err.message, "error"));

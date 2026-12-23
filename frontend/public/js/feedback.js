/* Feedback-Seite: Featurewünsche mit Voting (👍) und Fehlermeldungen mit Screenshots. */
import { api } from "./api.js";
import { initShell, showStatus, escapeHtml, guard, appendUpload, clearStatus, nameAction, refocus } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
const BUG_STATUS = { new: [t("neu"), "blue"], in_progress: [t("in Bearbeitung"), "gray"], resolved: [t("behoben"), "green"] };
let me;

async function loadFeatures() {
  const features = await api("/api/features");
  const list = document.getElementById("feature-list");
  list.innerHTML = "";
  if (!features.length) {
    list.innerHTML = `<li class="hint">${t("Noch keine Featurewünsche vorhanden.")}</li>`;
    return;
  }
  for (const feature of features) {
    const item = document.createElement("li");
    item.className = "card";
    item.style.cssText = feature.done ? "background:var(--success-bg);border-color:#86efac" : "";
    item.innerHTML = `
      <div class="flex-start-row">
        <div>
          <button type="button" class="secondary${feature.my_vote ? " vote-active" : ""}" aria-pressed="${feature.my_vote}"
                  data-vote="${feature.id}" data-voted="${feature.my_vote}"><span aria-hidden="true">👍 ${feature.votes}</span><span
                  class="visually-hidden">${t("Für '{title}' stimmen (aktuell {n} Stimmen)", { title: escapeHtml(feature.title), n: feature.votes })}</span></button>
        </div>
        <div class="flex-spacer">
          <strong>${escapeHtml(feature.title)}</strong>
          ${feature.done ? ` <span class="badge green">${t("umgesetzt")}</span>` : ""}
          <div class="keep-lines">${escapeHtml(feature.description)}</div>
          <div class="hint">${t("von {name} am {date}", { name: escapeHtml(feature.created_by), date: escapeHtml(feature.created_at) })}</div>
        </div>
        <div data-admin-actions="${feature.id}" data-done="${feature.done}" data-title="${escapeHtml(feature.title)}"></div>
      </div>`;
    list.appendChild(item);
  }

  // Erledigt/Löschen verlangt im Backend admin.settings (nicht jedes Admin-Recht)
  if (me.user.permissions.includes("admin.settings")) {
    // Admin-Aktionen je Wunsch; Klicks verarbeitet der delegierte Listener
    list.querySelectorAll("[data-admin-actions]").forEach((box) => {
      const id = box.dataset.adminActions;
      const done = box.dataset.done === "true";
      const doneButton = document.createElement("button");
      doneButton.type = "button";
      doneButton.className = "small secondary";
      doneButton.dataset.toggleDone = id;
      doneButton.dataset.done = String(done);
      doneButton.textContent = done ? t("Als offen markieren") : t("Als umgesetzt markieren");
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "small danger";
      deleteButton.style.marginLeft = "0.3rem";
      deleteButton.dataset.deleteFeature = id;
      deleteButton.textContent = t("Löschen");
      nameAction(doneButton, box.dataset.title);
      nameAction(deleteButton, box.dataset.title);
      box.append(doneButton, deleteButton);
    });
  }
}

/** Delegierter Klick-Listener der Wunschliste (einmalig registriert). */
function setupFeatureActions(list) {
  list.addEventListener("click", guard(async (event) => {
    const button = event.target.closest("button");
    if (!button || !list.contains(button)) return;
    clearStatus(status);
    try {
      await featureAction(list, button);
    } catch (err) {
      if (err.status === 404) await loadFeatures();  // anderswo schon gelöscht
      throw err;
    }
  }, status));
}

async function featureAction(list, button) {
  if (button.dataset.vote) {
    const voted = button.dataset.voted === "true";
    await api(`/api/features/${button.dataset.vote}/vote`, { method: voted ? "DELETE" : "POST" });
    await loadFeatures();
    list.querySelector(`[data-vote="${button.dataset.vote}"]`)?.focus({ preventScroll: true });
  } else if (button.dataset.toggleDone) {
    const done = button.dataset.done === "true";
    await api(`/api/admin/features/${button.dataset.toggleDone}`, { method: "PUT", body: { done: !done } });
    await loadFeatures();
    refocus(`[data-toggle-done="${button.dataset.toggleDone}"]`);
  } else if (button.dataset.deleteFeature) {
    if (!confirm(t("Diesen Featurewunsch wirklich löschen?"))) return;
    await api(`/api/admin/features/${button.dataset.deleteFeature}`, { method: "DELETE" });
    await loadFeatures();
    refocus();
  }
}

async function loadMyBugs() {
  const bugs = await api("/api/bugreports/mine");
  const tbody = document.getElementById("my-bugs");
  tbody.innerHTML = "";
  if (!bugs.length) {
    tbody.innerHTML = `<tr><td colspan="3" class="hint">${t("Keine Meldungen.")}</td></tr>`;
    return;
  }
  for (const b of bugs) {
    const [label, color] = BUG_STATUS[b.status] || [b.status, "gray"];
    const row = document.createElement("tr");
    row.className = "report-row";
    row.innerHTML = `<td>${escapeHtml(b.created_at)}</td>
      <td><button type="button" class="report-toggle" aria-expanded="false">${escapeHtml(b.title)}</button></td>
      <td><span class="badge ${escapeHtml(color)}">${escapeHtml(label)}</span></td>`;
    // Aufklappbare Detailzeile mit dem eingereichten Anliegen
    const detail = document.createElement("tr");
    detail.className = "report-detail";
    detail.hidden = true;
    detail.innerHTML = `<td colspan="3"><div class="report-detail-body">
        <h4>${t("Fehlerbeschreibung")}</h4>
        <p>${b.description ? escapeHtml(b.description) : "–"}</p>
        ${b.steps ? `<h4>${t("Schritte zum Nachvollziehen")}</h4><p>${escapeHtml(b.steps)}</p>` : ""}
        ${(b.comments || []).length ? `<h4>${t("Rückmeldungen der Administration")}</h4>${b.comments.map((c) =>
          `<p><span class="hint">${escapeHtml(c.created_at)}:</span> ${escapeHtml(c.text)}</p>`).join("")}` : ""}
      </div></td>`;
    const body = detail.querySelector(".report-detail-body");
    row.addEventListener("click", () => {
      const isOpen = !detail.hidden;
      row.querySelector(".report-toggle").setAttribute("aria-expanded", String(!isOpen));
      if (isOpen) {
        body.classList.remove("open");
        setTimeout(() => { detail.hidden = true; }, 200);  // Slide-Zu abwarten
      } else {
        detail.hidden = false;
        requestAnimationFrame(() => body.classList.add("open"));
      }
    });
    tbody.append(row, detail);
  }
}

/** Vor dem ersten Laden anmelden: Schlägt es fehl, ginge der eingegebene Text beim Absenden sonst verloren. */
function setupForms() {
  document.getElementById("feature-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/features", {
        method: "POST",
        body: {
          title: document.getElementById("feature-title").value.trim(),
          description: document.getElementById("feature-desc").value.trim(),
        },
      });
      event.target.reset();
      showStatus(status, t("Vielen Dank – Ihr Wunsch wurde eingereicht."), "success");
      await loadFeatures();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("bug-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData();
    formData.append("title", document.getElementById("bug-title").value.trim());
    formData.append("description", document.getElementById("bug-desc").value.trim());
    formData.append("steps", document.getElementById("bug-steps").value.trim());
    try {
      // Dateien vorab einlesen: verständliche Meldung statt "Failed to fetch"
      for (const file of document.getElementById("bug-files").files) {
        await appendUpload(formData, "files", file, t("Screenshot"));
      }
      await api("/api/bugreports", { method: "POST", formData });
      event.target.reset();
      showStatus(status, t("Vielen Dank – die Fehlermeldung wurde übermittelt."), "success");
      await loadMyBugs();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

async function init() {
  setupForms();
  me = await initShell("feedback");
  setupFeatureActions(document.getElementById("feature-list"));
  const features = me.user.permissions.includes("feedback.features");
  document.getElementById("feature-card").hidden = !features;
  await Promise.all([features && loadFeatures(), loadMyBugs()]);
}

init().catch((err) => showStatus(status, err.message, "error"));

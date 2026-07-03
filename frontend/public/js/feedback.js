/* Feedback-Seite: Featurewünsche mit Voting (👍) und Fehlermeldungen mit Screenshots. */
import { api } from "./api.js";
import { initShell, showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");
const BUG_STATUS = { new: ["neu", "blue"], in_progress: ["in Bearbeitung", "gray"], resolved: ["behoben", "green"] };
let me;

async function loadFeatures() {
  const features = await api("/api/features");
  const list = document.getElementById("feature-list");
  list.innerHTML = "";
  if (!features.length) {
    list.innerHTML = '<li class="hint">Noch keine Featurewünsche vorhanden.</li>';
    return;
  }
  for (const feature of features) {
    const item = document.createElement("li");
    item.className = "card";
    item.style.cssText = feature.done ? "background:var(--success-bg);border-color:#86efac" : "";
    item.innerHTML = `
      <div style="display:flex;gap:0.8rem;align-items:flex-start">
        <div>
          <button type="button" class="secondary" aria-pressed="${feature.my_vote}"
                  aria-label="Für '${escapeHtml(feature.title)}' stimmen (aktuell ${feature.votes} Stimmen)"
                  style="${feature.my_vote ? "background:var(--primary-light);border-color:var(--primary)" : ""}"
                  data-vote="${feature.id}" data-voted="${feature.my_vote}">👍 ${feature.votes}</button>
        </div>
        <div style="flex:1">
          <strong>${escapeHtml(feature.title)}</strong>
          ${feature.done ? ' <span class="badge green">umgesetzt</span>' : ""}
          <div>${escapeHtml(feature.description)}</div>
          <div class="hint">von ${escapeHtml(feature.created_by)} am ${feature.created_at}</div>
        </div>
        <div data-admin-actions="${feature.id}" data-done="${feature.done}"></div>
      </div>`;
    list.appendChild(item);
  }

  list.querySelectorAll("[data-vote]").forEach((button) => {
    button.addEventListener("click", async () => {
      const id = button.dataset.vote;
      const voted = button.dataset.voted === "true";
      try {
        await api(`/api/features/${id}/vote`, { method: voted ? "DELETE" : "POST" });
        await loadFeatures();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  });

  if (me.user.is_admin) {
    list.querySelectorAll("[data-admin-actions]").forEach((box) => {
      const id = box.dataset.adminActions;
      const done = box.dataset.done === "true";
      const doneButton = document.createElement("button");
      doneButton.className = "small secondary";
      doneButton.textContent = done ? "Als offen markieren" : "Als umgesetzt markieren";
      doneButton.addEventListener("click", async () => {
        await api(`/api/admin/features/${id}`, { method: "PUT", body: { done: !done } });
        await loadFeatures();
      });
      const deleteButton = document.createElement("button");
      deleteButton.className = "small danger";
      deleteButton.style.marginLeft = "0.3rem";
      deleteButton.textContent = "Löschen";
      deleteButton.addEventListener("click", async () => {
        if (!confirm("Diesen Featurewunsch wirklich löschen?")) return;
        await api(`/api/admin/features/${id}`, { method: "DELETE" });
        await loadFeatures();
      });
      box.append(doneButton, deleteButton);
    });
  }
}

async function loadMyBugs() {
  const bugs = await api("/api/bugreports/mine");
  document.getElementById("my-bugs").innerHTML = bugs
    .map((b) => {
      const [label, color] = BUG_STATUS[b.status] || [b.status, "gray"];
      return `<tr><td>${b.created_at}</td><td>${escapeHtml(b.title)}</td>
        <td><span class="badge ${color}">${label}</span></td></tr>`;
    })
    .join("") || '<tr><td colspan="3" class="hint">Keine Meldungen.</td></tr>';
}

async function init() {
  me = await initShell("feedback");
  await Promise.all([loadFeatures(), loadMyBugs()]);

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
      showStatus(status, "Vielen Dank – Ihr Wunsch wurde eingereicht.", "success");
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
    for (const file of document.getElementById("bug-files").files) {
      formData.append("files", file);
    }
    try {
      await api("/api/bugreports", { method: "POST", formData });
      event.target.reset();
      showStatus(status, "Vielen Dank – die Fehlermeldung wurde übermittelt.", "success");
      await loadMyBugs();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

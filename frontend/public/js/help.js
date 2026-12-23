/* Integrierter Markdown-Viewer: zeigt die vom Backend gerenderte Dokumentation an. */
import { api } from "./api.js";
import { clearStatus, initShell, showStatus, guard, latestOnly, setupTabs } from "./common.js";
import { t } from "./i18n.js";

const status = document.getElementById("page-status");
let docs = [];

function renderTabs() {
  const tabs = document.getElementById("doc-tabs");
  tabs.innerHTML = "";
  docs.forEach((doc) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.dataset.key = doc.key;
    button.textContent = doc.title;
    button.addEventListener("click", guard(() => loadDoc(doc.key), status));
    tabs.appendChild(button);
  });
}

const fetchDoc = latestOnly((key) => api(`/api/help/docs/${key}`));

async function loadDoc(key) {
  clearStatus(status);
  for (const tab of document.querySelectorAll("#doc-tabs button")) {
    tab.setAttribute("aria-selected", String(tab.dataset.key === key));
  }
  setupTabs(document.getElementById("doc-tabs"), document.getElementById("doc-content"));
  const response = await fetchDoc(key);
  if (response.stale) return;
  const doc = response.value;
  // HTML stammt vom eigenen Backend (Markdown aus dem Projekt-Repository)
  const content = document.getElementById("doc-content");
  content.innerHTML = doc.html;
  content.lang = doc.lang;  // ohne Übersetzung erscheint die englische Fassung
}

async function init() {
  await initShell("hilfe");
  docs = await api("/api/help/docs");
  if (!docs.length) {
    showStatus(status, t("Keine Dokumente verfügbar."), "info");
    return;
  }
  renderTabs();
  await loadDoc(docs[0].key);
}

init().catch((err) => showStatus(status, err.message, "error"));

/* Integrierter Markdown-Viewer: zeigt die vom Backend gerenderte Dokumentation an. */
import { api } from "./api.js";
import { initShell, showStatus, guard } from "./common.js";

const status = document.getElementById("page-status");
let docs = [];
let activeKey = null;

function renderTabs() {
  const tabs = document.getElementById("doc-tabs");
  tabs.innerHTML = "";
  docs.forEach((doc) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(doc.key === activeKey));
    button.textContent = doc.title;
    button.addEventListener("click", guard(() => loadDoc(doc.key), status));
    tabs.appendChild(button);
  });
}

async function loadDoc(key) {
  activeKey = key;
  renderTabs();
  const doc = await api(`/api/help/docs/${key}`);
  // HTML stammt vom eigenen Backend (Markdown aus dem Projekt-Repository)
  document.getElementById("doc-content").innerHTML = doc.html;
}

async function init() {
  await initShell("hilfe");
  docs = await api("/api/help/docs");
  if (!docs.length) {
    showStatus(status, "Keine Dokumente verfügbar.", "info");
    return;
  }
  await loadDoc(docs[0].key);
}

init().catch((err) => showStatus(status, err.message, "error"));

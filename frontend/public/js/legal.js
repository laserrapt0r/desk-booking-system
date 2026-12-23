/* Impressum und Datenschutzerklärung (?seite=impressum|datenschutz), ohne Anmeldung lesbar. */
import { api } from "./api.js";
import { applyBranding } from "./branding.js";
import { el, showStatus } from "./common.js";
import { lang, t } from "./i18n.js";

async function init() {
  const info = await api("/auth/methods");
  applyBranding(info);
  const wanted = new URLSearchParams(location.search).get("seite");
  const page = info.legal.find((entry) => entry.key === wanted);
  if (page && !page.url.startsWith("/")) {  // steht inzwischen auf einer anderen Seite
    location.replace(page.url);
    return;
  }
  document.title = `${page?.title ?? el("legal-title").textContent} – ${info.app_name}`;
  if (!page) {
    showStatus(el("page-status"), info.legal.length
      ? t("Bitte wählen Sie unten in der Fußzeile, was Sie lesen möchten.")
      : t("Es sind keine rechtlichen Angaben hinterlegt."), "info");
    return;
  }
  const text = await api(`/api/legal/${page.key}`);
  el("legal-title").textContent = page.title;
  el("legal-content").innerHTML = text.html;  // vom Server erzeugt, ohne rohes HTML aus dem Text
  if (text.lang !== lang) el("legal-content").lang = text.lang;
  el("legal-card").hidden = false;
}

init().catch((err) => showStatus(el("page-status"), err.message, "error"));

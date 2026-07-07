/* Gemeinsames Seitengerüst: Kopfzeile, Navigation, Statusmeldungen, Hilfsfunktionen. */
import { api, requireSession, clearMe } from "./api.js";

const NAV_ITEMS = [
  { href: "/", label: "Buchen", key: "buchen" },
  { href: "/meine-buchungen.html", label: "Meine Buchungen", key: "meine" },
  { href: "/feedback.html", label: "Feedback", key: "feedback" },
  { href: "/hilfe.html", label: "Hilfe", key: "hilfe" },
];

const LOGO_SVG = `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true">
  <rect x="2" y="6" width="20" height="3" rx="1" fill="currentColor"/>
  <rect x="4" y="9" width="2.6" height="9" rx="1" fill="currentColor"/>
  <rect x="17.4" y="9" width="2.6" height="9" rx="1" fill="currentColor"/>
  <rect x="8" y="12" width="8" height="2.2" rx="1" fill="currentColor" opacity="0.55"/>
</svg>`;

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

/** Baut Kopfzeile + Navigation auf und liefert die Sitzung zurück. */
export async function initShell(activeKey, { adminNav = false } = {}) {
  const me = await requireSession();
  const header = document.getElementById("site-header");
  if (header) {
    const items = NAV_ITEMS.map(
      (item) =>
        `<li><a href="${item.href}" ${item.key === activeKey ? 'aria-current="page"' : ""}>${item.label}</a></li>`
    );
    if (me.user.is_admin) {
      items.push(
        `<li><a href="/admin/" ${activeKey === "admin" ? 'aria-current="page"' : ""}>Administration</a></li>`
      );
    }
    header.innerHTML = `
      <div class="site-inner">
        <a class="brand" href="/">${LOGO_SVG}<span>${escapeHtml(me.app_name)}</span></a>
        <nav class="main" aria-label="Hauptnavigation"><ul>${items.join("")}</ul></nav>
        <div class="user-box">
          <span class="user-name">Angemeldet als <strong><a href="/profil.html">${escapeHtml(me.user.display_name)}</a></strong></span>
          <button type="button" id="logout-btn" class="secondary small">Abmelden</button>
        </div>
      </div>`;
    document.getElementById("logout-btn").addEventListener("click", async () => {
      try { await api("/auth/logout", { method: "POST" }); } catch { /* Sitzung ohnehin beendet */ }
      clearMe();
      location.href = "/login.html";
    });
  }
  document.title = `${document.querySelector("h1")?.textContent || "Seite"} – ${me.app_name}`;
  const footer = document.querySelector("footer.site");
  if (footer) footer.textContent = `${me.app_name} · Version ${me.app_version || ""}`;
  return me;
}

/** Statusmeldung in einer aria-live-Region anzeigen. */
export function showStatus(element, message, type = "info") {
  if (!element) return;
  element.className = `alert ${type}`;
  element.textContent = message;
}

export function clearStatus(element) {
  if (!element) return;
  element.textContent = "";
  element.className = "alert";
}

export function fmtDate(isoDate) {
  const [y, m, d] = isoDate.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

export function fmtDateTime(iso) {
  const dt = new Date(iso);
  return dt.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) + " Uhr";
}

export function todayIso() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export function addDaysIso(isoDate, days) {
  const dt = new Date(isoDate + "T12:00:00");
  dt.setDate(dt.getDate() + days);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

/** Liest eine ausgewählte Datei VOR dem Upload vollständig ein. Snap-/Flatpak-
 *  Browser (z. B. Firefox unter Ubuntu) dürfen Dateien aus manchen Ordnern
 *  nicht lesen – fetch() bricht dann ohne Request mit einem generischen
 *  Fehler ab ("Failed to fetch" / "Access denied"). Durch das Vorablesen
 *  entsteht stattdessen eine verständliche deutsche Fehlermeldung. */
export async function readUploadFile(file, label) {
  try {
    const buffer = await file.arrayBuffer();
    return new Blob([buffer]);
  } catch {
    throw new Error(`Die Datei „${file.name}" (${label}) konnte nicht gelesen werden `
      + `(Zugriff verweigert). Läuft der Browser in einer Sandbox (Snap/Flatpak), `
      + `kopieren Sie die Datei bitte in Ihren persönlichen Ordner und wählen Sie `
      + `sie erneut aus.`);
  }
}

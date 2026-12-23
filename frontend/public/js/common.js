/* Gemeinsames Seitengerüst: Kopfzeile, Navigation, Statusmeldungen, Hilfsfunktionen. */
import { api, requireSession, clearMe } from "./api.js";
import { lang, locale, t } from "./i18n.js";

const NAV_ITEMS = [
  { href: "/", label: t("Buchen"), key: "buchen" },
  { href: "/meine-buchungen.html", label: t("Meine Buchungen"), key: "meine" },
  { href: "/feedback.html", label: t("Feedback"), key: "feedback" },
  { href: "/hilfe.html", label: t("Hilfe"), key: "hilfe" },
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
        `<li><a href="/admin/" ${activeKey === "admin" ? 'aria-current="page"' : ""}>${t("Administration")}</a></li>`
      );
    }
    header.innerHTML = `
      <div class="site-inner">
        <a class="brand" href="/">${LOGO_SVG}<span>${escapeHtml(me.app_name)}</span></a>
        <nav class="main" aria-label="${t("Hauptnavigation")}"><ul>${items.join("")}</ul></nav>
        <div class="user-box">
          <span class="user-name">${t("Angemeldet als")} <strong><a href="/profil.html">${escapeHtml(me.user.display_name)}</a></strong></span>
          <button type="button" id="logout-btn" class="secondary small">${t("Abmelden")}</button>
        </div>
      </div>`;
    document.getElementById("logout-btn").addEventListener("click", async () => {
      try { await api("/auth/logout", { method: "POST" }); } catch { /* Sitzung ohnehin beendet */ }
      clearMe();
      location.href = "/login.html";
    });
  }
  document.title = `${document.querySelector("h1")?.textContent || t("Seite")} – ${me.app_name}`;
  const footer = document.querySelector("footer.site");
  if (footer) footer.textContent = `${me.app_name} · ${t("Version")} ${me.app_version || ""}`;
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

/** Kurzform für document.getElementById. */
export const el = (id) => document.getElementById(id);

/** Nach dem Neuzeichnen einer Liste: Fokus auf das gleiche (bzw. neue) Element, sonst auf
 *  die Überschrift – der bisher fokussierte Knopf existiert nicht mehr. */
export function refocus(selector = null) {
  const active = document.activeElement;
  if (active && active !== document.body && !active.closest("dialog:not([open])")) return;
  let target = selector && document.querySelector(selector);
  if (!target || target.disabled) {
    target = document.querySelector("h1");
    target.tabIndex = -1;
  }
  target.focus({ preventScroll: true });
}

/** Umhüllt einen (asynchronen) Ereignis-Handler: Fehler werden nicht
 *  verschluckt (unbehandelte Promise-Ablehnung), sondern als Statusmeldung
 *  angezeigt. statusEl darf auch eine Funktion sein, die das Element liefert. */
export function guard(fn, statusEl) {
  return async (...args) => {
    try {
      return await fn(...args);
    } catch (err) {
      const target = typeof statusEl === "function" ? statusEl() : statusEl;
      showStatus(target, err?.message || String(err), "error");
      return undefined;
    }
  };
}

/** Nur das Ergebnis der ZULETZT gestarteten Anfrage zählt: Ältere Antworten,
 *  die nach einer neueren eintreffen, werden als veraltet ({stale: true})
 *  gemeldet statt den Zustand zu überschreiben (Race bei schnellem Umschalten).
 *  Fehler veralteter Anfragen werden ebenfalls verworfen. */
export function latestOnly(fn) {
  let seq = 0;
  const wrapper = async (...args) => {
    seq += 1;
    const mine = seq;
    try {
      const value = await fn(...args);
      return mine === seq ? { stale: false, value } : { stale: true };
    } catch (err) {
      if (mine !== seq) return { stale: true };
      throw err;
    }
  };
  /** Laufende Anfragen für veraltet erklären (z. B. Suchfeld geleert). */
  wrapper.invalidate = () => { seq += 1; };
  return wrapper;
}

/* ---------- Datum & Zeit (immer Berliner Zeit) ----------
   Das Backend liefert "naive" Zeitstempel ohne Zeitzone, gemeint ist stets
   Europe/Berlin. Damit Browser in anderen Zeitzonen dieselben Uhrzeiten
   zeigen, werden solche Werte ausdrücklich als Berliner Wandzeit gelesen und
   mit timeZone "Europe/Berlin" formatiert. */

export const TIME_ZONE = "Europe/Berlin";

const berlinParts = new Intl.DateTimeFormat("en-US", {
  timeZone: TIME_ZONE, hourCycle: "h23", year: "numeric", month: "2-digit",
  day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit",
});

/** Wandzeit-Bestandteile eines Zeitpunkts in Berlin. */
function berlinFields(date) {
  const out = {};
  for (const part of berlinParts.formatToParts(date)) out[part.type] = Number(part.value);
  return out;
}

/** Abstand Berliner Wandzeit − UTC (ms) zu einem Zeitpunkt. */
function berlinOffsetMs(utcMs) {
  const f = berlinFields(new Date(utcMs));
  return Date.UTC(f.year, f.month - 1, f.day, f.hour, f.minute, f.second) - Math.floor(utcMs / 1000) * 1000;
}

/** Server-Zeitstempel einlesen: mit Zonenangabe unverändert, ohne Zone als
 *  Berliner Wandzeit (auch "YYYY-MM-DD" = Mitternacht in Berlin). */
export function parseServerDate(iso) {
  const text = String(iso ?? "");
  const timePart = text.split(/[T ]/)[1] || "";
  if (/(?:[zZ]|[+-]\d\d:?\d\d)$/.test(timePart)) return new Date(text);
  const m = text.match(/^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?)?$/);
  if (!m) return new Date(text);
  const wall = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]),
    Number(m[4] || 0), Number(m[5] || 0), Number(m[6] || 0));
  // Zweimal ansetzen: der Versatz hängt (Sommerzeit) vom Zielzeitpunkt ab
  let utc = wall - berlinOffsetMs(wall);
  utc = wall - berlinOffsetMs(utc);
  return new Date(utc);
}

const dateFmt = new Intl.DateTimeFormat(locale, {
  timeZone: TIME_ZONE, day: lang === "de" ? "2-digit" : "numeric", month: lang === "de" ? "2-digit" : "short", year: "numeric",
});
const timeFmt = new Intl.DateTimeFormat(locale, {
  timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit",
});

/** "22.12.2026" bzw. "22 Dec 2026"; reine Datumsangaben gelten als Berliner Tag. */
export function fmtDate(iso) {
  return dateFmt.format(parseServerDate(iso));
}

/** "HH:MM" in Berliner Zeit. */
export function fmtTime(iso) {
  return timeFmt.format(parseServerDate(iso));
}

/** Datum und Uhrzeit in Berliner Zeit. */
export function fmtDateTime(iso) {
  return t("{date}, {time} Uhr", { date: fmtDate(iso), time: fmtTime(iso) });
}

/** Zeitspanne einer Buchung: "Ganzer Tag" bzw. "08:00–12:00 Uhr". */
export function fmtBookingTime(booking, fullDayLabel = t("Ganzer Tag")) {
  if (booking.is_full_day) return fullDayLabel;
  return t("{from}–{to} Uhr", { from: fmtTime(booking.start), to: fmtTime(booking.end) });
}

/** Datum + Zeitspanne einer Buchung für Listen: "22.12.2026 (ganzer Tag)"
 *  bzw. "22.12.2026, 08:00–12:00 Uhr". */
export function fmtBookingLabel(booking) {
  const date = fmtDate(booking.start);
  if (booking.is_full_day) return t("{date} (ganzer Tag)", { date });
  return `${date}, ${fmtBookingTime(booking)}`;
}

/** Liegt der (Server-)Zeitpunkt in der Zukunft? */
export function isFuture(iso) {
  return parseServerDate(iso).getTime() > Date.now();
}

/** Darf die Buchung storniert werden? Maßgeblich ist can_cancel des Servers;
 *  liefert er das Feld nicht, gelten eigene, noch nicht beendete Buchungen. */
export function canCancel(booking) {
  return booking.can_cancel ?? isFuture(booking.end);
}

/** Zahl in der Schreibweise der Sprache ("12,5" bzw. "12.5"). */
export const fmtNumber = (value, digits = 2) => new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value);

/** Namen vergleichen wie im Wörterbuch, Zahlen darin nach ihrem Wert. */
export const compareNames = (a, b) => a.localeCompare(b, lang, { numeric: true });

/** Heutiges Datum (YYYY-MM-DD) in Berliner Zeit. */
export function todayIso() {
  const f = berlinFields(new Date());
  return `${f.year}-${String(f.month).padStart(2, "0")}-${String(f.day).padStart(2, "0")}`;
}

/** Kalendertage addieren (reine Datumsrechnung, zeitzonenunabhängig). */
export function addDaysIso(isoDate, days) {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}

/** Wochentag (0 = Sonntag) einer Datumsangabe YYYY-MM-DD. */
export function weekdayIso(isoDate) {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

/** Liest eine ausgewählte Datei VOR dem Upload vollständig ein. Snap-/Flatpak-
 *  Browser (z. B. Firefox unter Ubuntu) dürfen Dateien aus manchen Ordnern
 *  nicht lesen – fetch() bricht dann ohne Request mit einem generischen
 *  Fehler ab ("Failed to fetch" / "Access denied"). Durch das Vorablesen
 *  entsteht stattdessen eine verständliche Fehlermeldung. */
export async function readUploadFile(file, label) {
  try {
    const buffer = await file.arrayBuffer();
    // MIME-Typ übernehmen: das Backend prüft ihn (z. B. image/png bei Screenshots)
    return new Blob([buffer], { type: file.type || "application/octet-stream" });
  } catch {
    throw new Error(t("Die Datei „{file}“ ({label}) konnte nicht gelesen werden (Zugriff verweigert). Läuft der Browser in einer Sandbox (Snap/Flatpak), kopieren Sie die Datei bitte in Ihren persönlichen Ordner und wählen Sie sie erneut aus.", { file: file.name, label }));
  }
}

/** Datei vorab einlesen (readUploadFile) und an FormData anhängen –
 *  einheitlicher Weg für alle Uploads. */
export async function appendUpload(formData, field, file, label) {
  formData.append(field, await readUploadFile(file, label), file.name);
}

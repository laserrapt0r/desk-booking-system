/* Gemeinsames Seitengerüst: Kopfzeile, Navigation, Statusmeldungen, Hilfsfunktionen. */
import { api, requireSession, clearMe } from "./api.js";
import { applyBranding } from "./branding.js";
import { lang, locale, syncLanguage, t } from "./i18n.js";
import { watchSession } from "./session.js";

const NAV_ITEMS = [
  { href: "/", label: t("Buchen"), key: "buchen" },
  { href: "/meine-buchungen.html", label: t("Meine Buchungen"), key: "meine" },
  { href: "/feedback.html", label: t("Feedback"), key: "feedback" },
  { href: "/hilfe.html", label: t("Hilfe"), key: "hilfe" },
];

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

let shownUser = null;  // Konto, dessen Daten die Seite zeigt

/** Baut Kopfzeile + Navigation auf und liefert die Sitzung zurück. */
export async function initShell(activeKey, { adminNav = false } = {}) {
  const me = await requireSession();
  shownUser = me.user.id;
  syncLanguage(me.user.forced_language, me.user.language);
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
        <a class="brand" href="/"></a>
        <nav class="main" aria-label="${t("Hauptnavigation")}"><ul>${items.join("")}</ul></nav>
        <div class="user-box">
          <span class="user-name">${t("Angemeldet als")} <strong><a href="/profil.html">${escapeHtml(me.user.display_name)}</a></strong></span>
          <button type="button" id="logout-btn" class="secondary small">${t("Abmelden")}</button>
        </div>
      </div>`;
    document.getElementById("logout-btn").addEventListener("click", async () => {
      try {
        await api("/auth/logout", { method: "POST" });
      } catch (err) {
        // Die Sitzung besteht noch: nicht so tun, als wäre die Person abgemeldet
        alert(`${t("Abmelden")}: ${err.message}`);
        return;
      }
      clearMe();
      location.href = "/login.html";
    });
  }
  markRequired();
  document.querySelectorAll(".table-wrap").forEach(makeScrollable);
  document.title = `${document.querySelector("h1")?.textContent || t("Seite")} – ${me.app_name}`;
  applyBranding(me, me.app_version);
  watchSession(me);
  return me;
}

// „Zurück“ holt eine Seite fertig aus dem Speicher des Browsers. Hat sich inzwischen jemand
// abgemeldet, darf die nächste Person am selben Rechner sie nicht lesen
window.addEventListener("pageshow", async (event) => {
  if (!event.persisted || !shownUser) return;
  document.documentElement.style.visibility = "hidden";
  let response;
  while (!response) {
    response = await fetch("/api/me").catch(() => null);
    if (response?.status >= 500) response = null;
    // Nicht neu laden: Ohne Server gingen Eingaben derselben Person verloren. OK versucht es erneut
    if (!response) {
      alert(t("Keine Verbindung zum Server. Bitte Netzwerkverbindung prüfen und erneut versuchen."));
      await new Promise((resume) => { setTimeout(resume, 1500); });  // falls der Browser weitere Meldungen unterdrückt
    }
  }
  if (response.ok && (await response.json()).user.id === shownUser) {
    document.documentElement.style.visibility = "";
    window.dispatchEvent(new Event("restored"));  // Listen neu laden: Auf der anderen Seite kann storniert worden sein
  } else location.reload();
});

// Alle Formulare sendet JavaScript. Ist eine Seite noch nicht fertig geladen, würde der Browser
// sie sonst beim Absenden selbst neu laden – und die Eingaben wären weg
document.addEventListener("submit", (event) => event.preventDefault());

/** Statusmeldung in einer aria-live-Region anzeigen. */
export function showStatus(element, message, type = "info") {
  if (!element) return;
  releaseField(element);
  element.className = `alert ${type}`;
  element.textContent = message;
}

export function clearStatus(element) {
  if (!element) return;
  releaseField(element);
  element.textContent = "";
  element.className = "alert";
}

/** Kurzform für document.getElementById. */
export const el = (id) => document.getElementById(id);

/** Text einer Live-Region setzen: nur bei Änderung, sonst läse der Screenreader ihn erneut vor. */
export function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

const invalidFields = new Map();  // Statuselement -> Aufheben der Kennzeichnung am Feld

/** Kennzeichnung des fehlerhaften Felds aufheben: Mit der nächsten Meldung oder Eingabe ist sie überholt. */
function releaseField(statusElement) {
  const release = invalidFields.get(statusElement);
  invalidFields.delete(statusElement);
  release?.();
}

/** Eingabefehler: Meldung zeigen, mit dem Feld verknüpfen und das Feld ansteuern. */
export function fieldError(input, statusElement, message) {
  showStatus(statusElement, message, "error");
  const before = input.getAttribute("aria-describedby");
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", [before, statusElement.id].filter(Boolean).join(" "));
  const edited = () => releaseField(statusElement);
  input.addEventListener("input", edited);
  invalidFields.set(statusElement, () => {
    input.removeEventListener("input", edited);
    input.removeAttribute("aria-invalid");
    if (before) input.setAttribute("aria-describedby", before);
    else input.removeAttribute("aria-describedby");
  });
  input.focus();
}

/** Eingabefehler samt Meldung zurücknehmen, sofern noch einer besteht; andere Meldungen bleiben. */
export function clearFieldError(statusElement) {
  if (invalidFields.has(statusElement)) clearStatus(statusElement);
}

/** Gleichlautende Knöpfe einer Liste unterscheidbar benennen. Der sichtbare Text steht vorn,
 *  damit die Sprachsteuerung den Knopf findet. */
export function nameAction(button, subject) {
  button.setAttribute("aria-label", `${button.textContent}: ${subject}`);
}

/** Breite Tabellen auf schmalen Bildschirmen: mit der Tastatur ansteuern und mit den Pfeiltasten scrollen. */
function makeScrollable(wrap) {
  const table = wrap.querySelector("table");
  const name = table?.caption || wrap.closest(".card")?.querySelector("h2") || document.querySelector("h1");
  const observer = new ResizeObserver(() => {
    if (wrap.scrollWidth > wrap.clientWidth) {
      wrap.tabIndex = 0;
      wrap.setAttribute("role", "group");
      wrap.setAttribute("aria-label", name.textContent.trim());
    } else {
      for (const attribute of ["tabindex", "role", "aria-label"]) wrap.removeAttribute(attribute);
    }
  });
  observer.observe(wrap);
  if (table) observer.observe(table);
}

/** Pflichtfelder tragen einen Stern (app.css); hier steht, was er bedeutet. */
function markRequired() {
  for (const form of document.querySelectorAll("form")) {
    if (!form.querySelector(":required")) continue;
    const hint = document.createElement("p");
    hint.className = "hint";
    hint.textContent = t("* Pflichtfeld");
    form.before(hint);
  }
}

/** Reiter mit der Tastatur bedienen: Pfeiltasten, Pos1 und Ende wechseln zwischen ihnen,
 *  Eingabe- oder Leertaste wählt aus. Nur der gewählte Reiter ist mit Tab erreichbar. */
export function setupTabs(list, panel) {
  const tabs = [...list.querySelectorAll('[role="tab"]')];
  const sync = () => tabs.forEach((tab, index) => {
    const selected = tab.getAttribute("aria-selected") === "true";
    tab.id ||= `${list.id}-${index}`;
    tab.tabIndex = selected ? 0 : -1;
    tab.setAttribute("aria-controls", panel.id);
    if (selected) panel.setAttribute("aria-labelledby", tab.id);
  });
  sync();
  list.onclick = sync;  // läuft nach dem Klick-Handler des Reiters
  list.onkeydown = (event) => {
    const index = tabs.indexOf(event.target);
    const next = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (index < 0 || next === undefined) return;
    event.preventDefault();
    tabs[(next + tabs.length) % tabs.length].focus();
  };
}

/** Nach dem Neuzeichnen einer Liste: Fokus auf das gleiche (bzw. neue) Element, sonst auf
 *  die Überschrift – der bisher fokussierte Knopf existiert nicht mehr. */
export function refocus(selector = null) {
  const active = document.activeElement;
  // Firefox meldet ein gerade ausgeblendetes Element noch als fokussiert
  if (active && active !== document.body && active.checkVisibility()) return;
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

/* ---------- Datum & Zeit (Ortszeit des Standorts) ----------
   Das Backend liefert Uhrzeiten ohne Zeitzone, gemeint ist die Ortszeit am Standort des
   Tisches. Sie werden überall unverändert angezeigt, egal wo der Browser steht: intern
   gelten sie als UTC, damit keine Umrechnung und keine Zeitumstellung dazwischenkommt.
   Nur „heute“ und „jetzt“ hängen von der Zeitzone ab (todayIso, zoneNote). */

/** Uhrzeit des Servers ("2026-12-22T08:00:00") oder Datum ("2026-12-22") einlesen. */
export function parseServerDate(iso) {
  const text = String(iso ?? "").replace(" ", "T");
  return new Date(text.includes("T") ? `${text}Z` : text);
}

const numeric = lang !== "en";
const dateFmt = new Intl.DateTimeFormat(locale, {
  timeZone: "UTC", day: numeric ? "2-digit" : "numeric", month: numeric ? "2-digit" : "short", year: "numeric",
});
const timeFmt = new Intl.DateTimeFormat(locale, { timeZone: "UTC", hour: "2-digit", minute: "2-digit" });

/** "22.12.2026", "22 Dec 2026" bzw. "22/12/2026". */
export function fmtDate(iso) {
  return dateFmt.format(parseServerDate(iso));
}

/** "HH:MM". */
export function fmtTime(iso) {
  return timeFmt.format(parseServerDate(iso));
}

/** Jetzige Ortszeit einer Zeitzone als "YYYY-MM-DDTHH:MM". */
function localNow(zone, moment = new Date()) {
  const options = { hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" };
  let format;
  try {
    format = new Intl.DateTimeFormat("en-US", { ...options, timeZone: zone });
  } catch {
    format = new Intl.DateTimeFormat("en-US", options);  // Zeitzone, die der Browser nicht kennt
  }
  const f = Object.fromEntries(format.formatToParts(moment).map((part) => [part.type, part.value]));
  return `${f.year}-${f.month}-${f.day}T${f.hour}:${f.minute}`;
}

/** Hinweis auf die Ortszeit, wenn die Uhr des Browsers an diesem Tag anders geht als die am
 *  Standort (Sommerzeit beginnt nicht überall gleichzeitig); sonst "". */
export function zoneNote(zone, day) {
  const noon = new Date(`${day}T12:00Z`);
  if (!zone || !day || localNow(zone, noon) === localNow(undefined, noon)) return "";
  return t("Uhrzeiten in Ortszeit {place}", { place: placeOfZone(zone) });
}

const placeOfZone = (zone) => zone.split("/").pop().replaceAll("_", " ");

/** Datum und Uhrzeit. */
export function fmtDateTime(iso) {
  return t("{date}, {time} Uhr", { date: fmtDate(iso), time: fmtTime(iso) });
}

/** Zeitspanne einer Buchung: "Ganzer Tag" bzw. "08:00–12:00 Uhr". */
export function fmtBookingTime(booking, fullDayLabel = t("Ganzer Tag")) {
  if (booking.is_full_day) return fullDayLabel;
  const time = t("{from}–{to} Uhr", { from: fmtTime(booking.start), to: fmtTime(booking.end) });
  return booking.timezone && zoneNote(booking.timezone, booking.start.slice(0, 10))
    ? t("{time}, Ortszeit {place}", { time, place: placeOfZone(booking.timezone) }) : time;
}

/** Datum + Zeitspanne einer Buchung für Listen: "22.12.2026 (ganzer Tag)"
 *  bzw. "22.12.2026, 08:00–12:00 Uhr". */
export function fmtBookingLabel(booking) {
  const date = fmtDate(booking.start);
  if (booking.is_full_day) return t("{date} (ganzer Tag)", { date });
  return `${date}, ${fmtBookingTime(booking)}`;
}

/** Zahl in der Schreibweise der Sprache ("12,5" bzw. "12.5"). */
export const fmtNumber = (value, digits = 2) => new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value);

/** Namen vergleichen wie im Wörterbuch, Zahlen darin nach ihrem Wert. */
export const compareNames = (a, b) => a.localeCompare(b, lang, { numeric: true });

/** Heutiges Datum (YYYY-MM-DD) in einer Zeitzone. */
export const todayIso = (zone) => localNow(zone).slice(0, 10);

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

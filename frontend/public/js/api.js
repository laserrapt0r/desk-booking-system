/* Zentraler API-Client: fetch-Wrapper mit CSRF-Header und Fehlerbehandlung. */
import { t } from "./i18n.js";

let meCache = null;

export class ApiError extends Error {
  constructor(status, message, code = "") {
    super(message);
    this.status = status;
    this.code = code;  // Kennung des Servers, unabhängig von der Sprache
  }
}

async function parseError(response) {
  let message = t("Fehler {status}", { status: response.status });
  let code = "";
  try {
    const data = await response.json();
    code = data.code || "";
    if (typeof data.detail === "string") message = data.detail;
    else if (Array.isArray(data.detail) && data.detail[0]?.msg) message = data.detail[0].msg;
  } catch { /* Antwort war kein JSON */ }
  // nginx antwortet bei zu großen Uploads mit einer HTML-Seite
  if (response.status === 413) {
    message = t("Die hochgeladenen Daten sind zu groß (höchstens 27 MB je Vorgang, 5 MB je Bild).");
  }
  if ([502, 504].includes(response.status)) {
    message = t("Der Server ist gerade nicht erreichbar. Bitte in einer Minute erneut versuchen.");
  }
  return new ApiError(response.status, message, code);
}

// Seiten mit ungespeicherter Arbeit (Editor) melden sich hier an: bei abgelaufener
// Sitzung wird dann NICHT umgeleitet (das würde die Arbeit verwerfen).
let hasUnsavedWork = () => false;
export function setUnsavedWorkCheck(fn) {
  hasUnsavedWork = fn;
}

export const SESSION_EXPIRED_MESSAGE = t("Ihre Sitzung ist abgelaufen. Bitte melden Sie sich in einem neuen Browser-Tab an und speichern Sie hier dann erneut – Ihre Änderungen bleiben erhalten.");

/** Zur Anmeldeseite leiten; nach dem Login geht es zur aktuellen Seite zurück. */
function redirectToLogin() {
  clearMe();
  const target = encodeURIComponent(location.pathname + location.search);
  location.href = `/login.html?next=${target}`;
}

// Laufende Schreibzugriffe: ein Doppelklick legt nichts doppelt an, sondern
// erhält die Antwort der ersten, noch laufenden Anfrage
const pendingWrites = new Map();

export function api(path, options = {}) {
  const { method = "GET", body, formData } = options;
  if (method === "GET") return request(path, options);
  const content = formData
    ? [...formData].map(([k, v]) => [k, v instanceof File ? [v.name, v.size] : v])
    : body;
  const key = JSON.stringify([method, path, content]);
  if (!pendingWrites.has(key)) {
    pendingWrites.set(key, request(path, options).finally(() => pendingWrites.delete(key)));
  }
  return pendingWrites.get(key);
}

async function request(path, options = {}, retried = false) {
  const { method = "GET", body, formData, raw = false, signal } = options;
  const headers = {};
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    // CSRF-Token ist an die Sitzung gebunden: nach clearMe() (Passwortwechsel,
    // neue Anmeldung in anderem Tab) vor dem Schreibzugriff frisch laden
    if (!meCache && !path.startsWith("/auth/")) {
      try { await fetchMe(); } catch { /* ohne Sitzung: Anfrage liefert 401 */ }
    }
    if (meCache?.csrf) headers["X-CSRF-Token"] = meCache.csrf;
  }
  let payload;
  if (formData) {
    payload = formData;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, { method, headers, body: payload, credentials: "same-origin", signal });
  } catch (err) {
    if (err?.name === "AbortError") throw err;  // bewusst abgebrochen
    // fetch() wirft nur bei Netzwerkproblemen (Server/Verbindung weg)
    throw new ApiError(0, t("Keine Verbindung zum Server. Bitte Netzwerkverbindung prüfen und erneut versuchen."));
  }
  if (!response.ok) {
    const error = await parseError(response);
    // Sitzung abgelaufen: wie requireSession zur Anmeldung leiten (nicht für
    // die Anmelde-Endpunkte selbst – dort ist 401 eine normale Fehlermeldung)
    if (error.status === 401 && !path.startsWith("/auth/")
        && !location.pathname.startsWith("/login")) {
      // Beim Speichern nie umleiten: Die Eingaben gingen verloren. Das alte CSRF-Token
      // bleibt gemerkt – nach der Neuanmeldung greift damit der Kontovergleich unten
      if (method !== "GET" || hasUnsavedWork()) {
        throw new ApiError(401, SESSION_EXPIRED_MESSAGE);
      }
      redirectToLogin();
      return new Promise(() => {});
    }
    // Erzwungener Passwortwechsel: Nutzer zur Profilseite leiten
    if (error.status === 403 && error.message === "PASSWORT_AENDERN"
        && !location.pathname.startsWith("/profil")) {
      location.href = "/profil.html?pflicht=1";
      return new Promise(() => {});
    }
    // In einem anderen Tab neu angemeldet: Das hier gemerkte Token gehört zur alten Sitzung.
    // Mit dem neuen wiederholen – aber nie unbemerkt unter einem anderen Konto speichern
    if (error.status === 403 && error.code === "csrf" && !retried && meCache) {
      const loaded = meCache;
      const fresh = await fetchMe(true);
      if (fresh.user.id === loaded.user.id) return request(path, options, true);
      meCache = loaded;  // die Seite gehört weiter zum alten Konto, auch beim nächsten Versuch
      throw new ApiError(403, t("In einem anderen Tab hat sich inzwischen ein anderes Konto angemeldet. Bitte die Seite neu laden."));
    }
    throw error;
  }
  if (raw) return response;
  if (response.status === 204) return null;
  return response.json();
}

/** Lädt die Sitzung (/api/me); wirft ApiError(401) wenn nicht angemeldet. */
export async function fetchMe(force = false) {
  if (meCache && !force) return meCache;
  let response;
  try {
    response = await fetch("/api/me", { credentials: "same-origin" });
  } catch {
    throw new ApiError(0, t("Keine Verbindung zum Server. Bitte Netzwerkverbindung prüfen und erneut versuchen."));
  }
  if (!response.ok) throw await parseError(response);
  const me = await response.json();
  meCache = me;
  return me;
}

/** Leitet zur Login-Seite um, wenn keine Sitzung besteht. */
export async function requireSession() {
  try {
    const me = await fetchMe();
    // Erzwungener Passwortwechsel: alle Seiten außer dem Profil sind gesperrt
    if (me.user?.must_change_password && !location.pathname.startsWith("/profil")) {
      location.href = "/profil.html?pflicht=1";
      return new Promise(() => {});
    }
    return me;
  } catch (err) {
    if (err.status === 401) {
      redirectToLogin();
      return new Promise(() => {});
    }
    throw err;
  }
}

export function clearMe() {
  meCache = null;
}

/* Zentraler API-Client: fetch-Wrapper mit CSRF-Header und Fehlerbehandlung. */

let meCache = null;

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function parseError(response) {
  let message = `Fehler ${response.status}`;
  try {
    const data = await response.json();
    if (typeof data.detail === "string") message = data.detail;
    else if (Array.isArray(data.detail) && data.detail[0]?.msg) message = data.detail[0].msg;
  } catch { /* Antwort war kein JSON */ }
  return new ApiError(response.status, message);
}

export async function api(path, { method = "GET", body, formData, raw = false } = {}) {
  const headers = {};
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const me = meCache;
    if (me?.csrf) headers["X-CSRF-Token"] = me.csrf;
  }
  let payload;
  if (formData) {
    payload = formData;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const response = await fetch(path, { method, headers, body: payload, credentials: "same-origin" });
  if (!response.ok) {
    const error = await parseError(response);
    // Erzwungener Passwortwechsel: Nutzer zur Profilseite leiten
    if (error.status === 403 && error.message === "PASSWORT_AENDERN"
        && !location.pathname.startsWith("/profil")) {
      location.href = "/profil.html?pflicht=1";
      return new Promise(() => {});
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
  const response = await fetch("/api/me", { credentials: "same-origin" });
  if (!response.ok) throw await parseError(response);
  meCache = await response.json();
  return meCache;
}

/** Leitet zur Login-Seite um, wenn keine Sitzung besteht. */
export async function requireSession() {
  try {
    return await fetchMe();
  } catch (err) {
    if (err.status === 401) {
      const target = encodeURIComponent(location.pathname + location.search);
      location.href = `/login.html?next=${target}`;
      return new Promise(() => {});
    }
    throw err;
  }
}

export function clearMe() {
  meCache = null;
}

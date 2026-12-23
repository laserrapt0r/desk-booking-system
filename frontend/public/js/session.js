/* Hinweis, bevor die Anmeldung endet (feste Dauer, config.SESSION_LIFETIME_HOURS): Wer sich rechtzeitig in
 * einem zweiten Tab neu anmeldet, arbeitet hier ohne Unterbrechung weiter. */
import { SESSION_EXPIRED_MESSAGE } from "./api.js";
import { locale, t } from "./i18n.js";

const WARN_MS = 10 * 60_000;
const CHECK_MS = 15_000;

/** Beobachtet das Sitzungsende. me: Antwort von /api/me. */
export function watchSession(me) {
  let end = Date.now() + me.session_seconds * 1000;
  let shown = "";    // "", "warning" oder "expired"
  let hidden = "";   // zuletzt ausgeblendeter Zustand

  // Das Meldungsfeld muss vor dem Text da sein, sonst lesen manche Screenreader es nicht vor
  const note = document.createElement("div");
  note.className = "session-note";
  note.setAttribute("role", "alert");
  document.body.appendChild(note);

  function render(state) {
    if (state === shown) return;
    const hadFocus = note.contains(document.activeElement);
    shown = state;
    note.replaceChildren();
    if (hadFocus) {
      const main = document.querySelector("main");
      main.tabIndex = -1;
      main.focus({ preventScroll: true });
    }
    if (!state) return;
    const text = document.createElement("p");
    const time = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" }).format(end);
    text.textContent = state === "expired" ? SESSION_EXPIRED_MESSAGE
      : t("Ihre Anmeldung endet um {time} Uhr. Melden Sie sich vorher in einem neuen Tab an, dann arbeiten Sie hier ohne Unterbrechung weiter.", { time });
    const link = document.createElement("a");
    link.href = "/login.html";
    link.target = "_blank";
    link.rel = "noopener";
    link.className = "btn small";
    link.textContent = t("In neuem Tab anmelden");
    const close = document.createElement("button");
    close.type = "button";
    close.className = "secondary small";
    close.textContent = t("Ausblenden");
    close.addEventListener("click", () => { hidden = state; render(""); });
    note.append(text, link, close);
  }

  /** In einem anderen Tab neu angemeldet? Dann gilt deren Ende – nur für dasselbe Konto. */
  async function refresh() {
    try {
      const response = await fetch("/api/me", { credentials: "same-origin" });
      if (response.status === 401) end = Math.min(end, Date.now());
      if (!response.ok) return;
      const fresh = await response.json();
      if (fresh.user.id === me.user.id) end = Date.now() + fresh.session_seconds * 1000;
    } catch { /* ohne Verbindung gilt das bekannte Ende */ }
  }

  let checking = false;
  async function check() {
    if (checking || end - Date.now() > WARN_MS) return;
    checking = true;
    await refresh();
    checking = false;
    const left = end - Date.now();
    const state = left <= 0 ? "expired" : left <= WARN_MS ? "warning" : "";
    if (!state) hidden = "";
    render(state === hidden ? "" : state);
  }

  setInterval(check, CHECK_MS);
  // Im Hintergrund und im Ruhezustand laufen Zeitgeber verspätet
  window.addEventListener("focus", check);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
  check();
}

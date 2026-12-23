/* Login-Seite: lokale/LDAP-Anmeldung und optional Kerberos-SSO. */
import { api, clearMe } from "./api.js";
import { applyBranding, applyLoginLogo } from "./branding.js";
import { showStatus, clearStatus, fieldError } from "./common.js";
import { LANGUAGES, chooseLanguage, lang, t } from "./i18n.js";

const form = document.getElementById("login-form");
const status = document.getElementById("login-status");

function nextTarget() {
  const next = new URLSearchParams(location.search).get("next") || "/";
  // Nur Ziele auf DIESER Origin erlauben (Open-Redirect vermeiden). Eine reine
  // Präfixprüfung reicht nicht: "/\evil.com" wird vom Browser wie
  // "//evil.com" (fremder Host) behandelt.
  try {
    const url = new URL(next, location.origin);
    // Fremde Origin oder Pfad, der mit "//" beginnt (sähe nach fremdem Host aus): Startseite
    if (url.origin !== location.origin || url.pathname.startsWith("//")) return "/";
    // Vollständige URL zurückgeben: pathname allein könnte zu "//evil.com"
    // normalisiert sein (z. B. next=/.//evil.com), was der Browser als fremden
    // Host deutet. url.href ist absolut und gehört geprüft zur eigenen Origin.
    return url.href;
  } catch {
    return "/";
  }
}

async function init() {
  try {
    const methods = await api("/auth/methods");
    document.getElementById("app-title").textContent = methods.app_name;
    document.title = `${t("Anmelden")} – ${methods.app_name}`;
    applyBranding(methods);
    applyLoginLogo(methods);
    if (methods.kerberos) document.getElementById("sso-box").hidden = false;
    const target = new URL(nextTarget(), location.origin);
    document.getElementById("sso-link").href = `/auth/sso?next=${encodeURIComponent(target.pathname + target.search)}`;
  } catch { /* Standardtitel behalten */ }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearStatus(status);
  const username = document.getElementById("username");
  const password = document.getElementById("password");
  if (!username.value.trim()) return fieldError(username, status, t("Bitte den Benutzernamen eingeben."));
  if (!password.value) return fieldError(password, status, t("Bitte das Passwort eingeben."));
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    clearMe();
    const data = await api("/auth/login", {
      method: "POST",
      body: {
        username: document.getElementById("username").value.trim(),
        password: document.getElementById("password").value,
      },
    });
    document.getElementById("password").value = "";
    location.href = data.user.must_change_password ? "/profil.html?pflicht=1" : nextTarget();
  } catch (err) {
    showStatus(status, err.message, "error");
    button.disabled = false;
    password.focus();  // der gesperrte Knopf hat den Fokus verloren
  }
  return undefined;
});

// Mit „Zurück“ holt der Browser die Seite samt gesperrtem Knopf aus dem Speicher
window.addEventListener("pageshow", (event) => {
  if (event.persisted) form.querySelector("button").disabled = false;
});

/** Sprachwahl: jede Sprache in ihrer eigenen Schreibweise. */
for (const [code, name] of Object.entries(LANGUAGES)) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "link-button";
  button.lang = code;
  button.textContent = name;
  if (code === lang) button.setAttribute("aria-current", "true");
  button.addEventListener("click", () => chooseLanguage(code));
  document.getElementById("language-choice").appendChild(button);
}

init();

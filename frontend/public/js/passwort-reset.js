/* Passwort-vergessen: Link anfordern bzw. (mit Token aus der URL) neues Passwort setzen. */
import { api } from "./api.js";
import { applyBranding } from "./branding.js";
import { fieldError, showStatus } from "./common.js";
import { t } from "./i18n.js";

document.title = t("Passwort zurücksetzen");
const status = document.getElementById("reset-status");
// Token kommt als URL-Fragment (#token=…), damit es nicht in Server-/Proxy-Logs
// landet; ?token= wird übergangsweise noch akzeptiert (ältere Mails).
const token = new URLSearchParams(location.hash.slice(1)).get("token")
  || new URLSearchParams(location.search).get("token");
if (token) {
  // Token aus Adresszeile und Verlauf entfernen (Referrer, Lesezeichen, Bildschirmfotos)
  history.replaceState(null, "", location.pathname);
}

if (token) {
  document.getElementById("confirm-form").hidden = false;
} else {
  document.getElementById("request-form").hidden = false;
}

// Link aus der Mail in den schon offenen Tab eingefügt: Dabei ändert sich nur das Fragment,
// der Browser lädt die Seite nicht neu
window.addEventListener("hashchange", () => {
  if (new URLSearchParams(location.hash.slice(1)).get("token")) location.reload();
});

api("/auth/methods").then(applyBranding).catch(() => { /* ohne Fußzeile */ });

document.getElementById("request-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const data = await api("/auth/password-reset/request", {
      method: "POST",
      body: { username_or_email: document.getElementById("username-or-email").value.trim() },
    });
    showStatus(status, data.message, "success");
  } catch (err) {
    showStatus(status, err.message, "error");
  }
});

document.getElementById("confirm-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const password = document.getElementById("new-password").value;
  if (password !== document.getElementById("new-password2").value) {
    fieldError(document.getElementById("new-password2"), status, t("Die Passwörter stimmen nicht überein."));
    return;
  }
  try {
    await api("/auth/password-reset/confirm", {
      method: "POST",
      body: { token, new_password: password },
    });
    showStatus(status, t("Das Passwort wurde gesetzt. Sie können sich jetzt anmelden."), "success");
    event.target.hidden = true;
    document.querySelector('a[href="/login.html"]').focus();
  } catch (err) {
    showStatus(status, err.message, "error");
  }
});

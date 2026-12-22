/* Profilseite: Kontodaten anzeigen, Passwort ändern (nur lokale Konten). */
import { api, clearMe } from "./api.js";
import { initShell, showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");

async function init() {
  const me = await initShell(null);
  const user = me.user;
  const forced = user.must_change_password;
  if (forced) {
    showStatus(status,
      "Bitte ändern Sie Ihr Passwort, bevor Sie das System weiter nutzen können.", "warning");
  }
  document.getElementById("profile-data").innerHTML = `
    <dt>Name</dt><dd>${escapeHtml(user.display_name)}</dd>
    <dt>Benutzername</dt><dd>${escapeHtml(user.username)}</dd>
    <dt>E-Mail</dt><dd>${escapeHtml(user.email || "–")}</dd>
    <dt>Kontotyp</dt><dd>${user.auth_source === "ldap" ? "Active Directory (AD)" : "Lokales Konto"}</dd>
    <dt>Berechtigungen</dt><dd>${user.permissions.map(escapeHtml).join(", ") || "–"}</dd>`;

  if (user.auth_source === "local") {
    document.getElementById("password-card").hidden = false;
    document.getElementById("password-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const newPassword = document.getElementById("new-password").value;
      if (newPassword !== document.getElementById("new-password2").value) {
        showStatus(status, "Die neuen Passwörter stimmen nicht überein.", "error");
        return;
      }
      try {
        await api("/api/me/password", {
          method: "POST",
          body: {
            current_password: document.getElementById("current-password").value,
            new_password: newPassword,
          },
        });
        event.target.reset();
        clearMe();
        if (forced) {
          // Pflichtwechsel erledigt: Sitzung neu laden und zur Startseite
          showStatus(status, "Das Passwort wurde geändert. Sie werden weitergeleitet…", "success");
          location.href = "/";
          return;
        }
        showStatus(status, "Das Passwort wurde geändert.", "success");
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  }
}

init().catch((err) => showStatus(status, err.message, "error"));

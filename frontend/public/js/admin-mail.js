/* Admin: Mailserver, Client-Zertifikat und Erinnerungs-Einstellungen. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, appendUpload } from "./common.js";
import { bindSettingsForm, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

function updateCertState(settings) {
  document.getElementById("cert-state").textContent = settings["mail.cert_present"]
    ? "(Zertifikat ist hinterlegt)"
    : "(kein Zertifikat hinterlegt)";
}

function updatePasswordHint(settings) {
  document.getElementById("mail-pw-hint").textContent = settings["mail.password.is_set"]
    ? "(gesetzt – leer lassen für unverändert)"
    : "(noch nicht gesetzt)";
}

async function init() {
  const me = await initAdmin("mail", "admin.settings");
  const settings = await api("/api/admin/settings");
  bindSettingsForm(document.getElementById("settings-form"), settings, status, {
    // Nach dem Speichern den Passwort-Status auffrischen und das Feld leeren
    // (leer = unverändert), damit sichtbar ist, dass das Passwort gesetzt ist
    onSaved: async () => {
      updatePasswordHint(await api("/api/admin/settings"));
      document.getElementById("mail-pw").value = "";
    },
  });
  updateCertState(settings);
  updatePasswordHint(settings);
  const buttons = ["cert-file", "key-file", "cert-upload", "cert-delete", "test-to", "mail-test"]
    .map((id) => document.getElementById(id));
  if (lockSecurityFields(document.getElementById("settings-form"), me, buttons)) {
    showStatus(status, "Mailserver, Zugangsdaten, Zertifikat und Testmail sind schreibgeschützt – "
      + `Absender und Erinnerungen können Sie ändern. ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("cert-upload").addEventListener("click", async () => {
    const cert = document.getElementById("cert-file");
    const key = document.getElementById("key-file");
    if (!cert.files.length || !key.files.length) {
      showStatus(status, "Bitte Zertifikat und privaten Schlüssel auswählen.", "error");
      return;
    }
    try {
      // Dateien vorab einlesen: liefert bei Sandbox-Browsern eine klare
      // Fehlermeldung statt eines abgebrochenen Uploads
      const formData = new FormData();
      await appendUpload(formData, "cert", cert.files[0], "Zertifikat");
      await appendUpload(formData, "key", key.files[0], "privater Schlüssel");
      await api("/api/admin/mail/cert", { method: "POST", formData });
      showStatus(status, "Zertifikat wurde hochgeladen.", "success");
      updateCertState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("cert-delete").addEventListener("click", async () => {
    if (!confirm("Hinterlegtes Client-Zertifikat wirklich entfernen?")) return;
    try {
      await api("/api/admin/mail/cert", { method: "DELETE" });
      showStatus(status, "Zertifikat entfernt.", "success");
      updateCertState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("mail-test").addEventListener("click", async () => {
    const result = document.getElementById("mail-test-result");
    const to = document.getElementById("test-to").value.trim();
    if (!to) {
      showStatus(result, "Bitte eine Empfängeradresse eingeben.", "error");
      return;
    }
    showStatus(result, "Sende Testmail…", "info");
    try {
      const data = await api("/api/admin/mail/test", { method: "POST", body: { to } });
      showStatus(result, data.message, data.ok ? "success" : "error");
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

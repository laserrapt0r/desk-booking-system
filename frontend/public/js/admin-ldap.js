/* Admin: LDAP-Konfiguration inkl. Verbindungstest und Kerberos-Keytab-Verwaltung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml, readUploadFile } from "./common.js";
import { bindSettingsForm, collectSettings } from "./settings-form.js";

const status = document.getElementById("page-status");

function updateKeytabState(settings) {
  document.getElementById("keytab-state").textContent = settings["kerberos.keytab_present"]
    ? "(Keytab ist hinterlegt)"
    : "(keine Keytab hinterlegt)";
}

function updatePasswordHint(settings) {
  document.getElementById("bind-pw-hint").textContent = settings["ldap.bind_password.is_set"]
    ? "(gesetzt – leer lassen für unverändert)"
    : "(noch nicht gesetzt)";
}

async function init() {
  await initAdmin("ldap", "admin.settings");
  const settings = await api("/api/admin/settings");
  const form = document.getElementById("settings-form");
  bindSettingsForm(form, settings, status, {
    // Nach dem Speichern den Passwort-Status auffrischen und das Feld leeren
    onSaved: async () => {
      updatePasswordHint(await api("/api/admin/settings"));
      document.getElementById("ldap-bind-pw").value = "";
    },
  });
  updateKeytabState(settings);
  updatePasswordHint(settings);

  document.getElementById("ldap-test").addEventListener("click", async () => {
    const result = document.getElementById("ldap-test-result");
    showStatus(result, "Teste Verbindung…", "info");
    try {
      // Aktuelle (ggf. ungespeicherte) Formularwerte für den Test mitschicken
      const data = await api("/api/admin/ldap/test", { method: "POST", body: collectSettings(form) });
      showStatus(result, data.message, data.ok ? "success" : "error");
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });

  document.getElementById("keytab-upload").addEventListener("click", async () => {
    const input = document.getElementById("keytab-file");
    if (!input.files.length) {
      showStatus(status, "Bitte zuerst eine Keytab-Datei auswählen.", "error");
      return;
    }
    try {
      const formData = new FormData();
      formData.append("file", await readUploadFile(input.files[0], "Keytab"), input.files[0].name);
      await api("/api/admin/kerberos/keytab", { method: "POST", formData });
      showStatus(status, "Keytab wurde hochgeladen.", "success");
      updateKeytabState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("keytab-delete").addEventListener("click", async () => {
    if (!confirm("Hinterlegte Keytab wirklich entfernen? SSO wird dadurch deaktiviert.")) return;
    try {
      await api("/api/admin/kerberos/keytab", { method: "DELETE" });
      showStatus(status, "Keytab entfernt.", "success");
      updateKeytabState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

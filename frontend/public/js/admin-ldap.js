/* Admin: LDAP-Konfiguration inkl. Verbindungstest und Kerberos-Keytab-Verwaltung. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, appendUpload, fieldError } from "./common.js";
import { t } from "./i18n.js";
import { bindSettingsForm, collectSettings, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

function updateKeytabState(settings) {
  document.getElementById("keytab-state").textContent = settings["kerberos.keytab_present"]
    ? t("(Keytab ist hinterlegt)")
    : t("(keine Keytab hinterlegt)");
}

function updatePasswordHint(settings) {
  document.getElementById("bind-pw-hint").textContent = settings["ldap.bind_password.is_set"]
    ? t("(gesetzt – leer lassen für unverändert)")
    : t("(noch nicht gesetzt)");
}

async function init() {
  const me = await initAdmin("ldap", "admin.settings");
  const settings = await api("/api/admin/settings");
  const form = document.getElementById("settings-form");
  bindSettingsForm(form, settings, status, {
    onSaved: updatePasswordHint,
  });
  updateKeytabState(settings);
  updatePasswordHint(settings);
  const buttons = ["ldap-test", "keytab-file", "keytab-upload", "keytab-delete"].map((id) => document.getElementById(id));
  if (lockSecurityFields(form, me, buttons)) {
    showStatus(status, `${t("LDAP- und Kerberos-Einstellungen sind schreibgeschützt.")} ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("ldap-test").addEventListener("click", async () => {
    const result = document.getElementById("ldap-test-result");
    showStatus(result, t("Teste Verbindung…"), "info");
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
      fieldError(input, status, t("Bitte zuerst eine Keytab-Datei auswählen."));
      return;
    }
    try {
      const formData = new FormData();
      await appendUpload(formData, "file", input.files[0], t("Keytab"));
      const { warning } = await api("/api/admin/kerberos/keytab", { method: "POST", formData });
      showStatus(status, warning ? t("Keytab wurde hochgeladen. Achtung: {warning}", { warning }) : t("Keytab wurde hochgeladen."), warning ? "info" : "success");
      updateKeytabState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("keytab-delete").addEventListener("click", async () => {
    if (!confirm(t("Hinterlegte Keytab wirklich entfernen? SSO wird dadurch deaktiviert."))) return;
    try {
      await api("/api/admin/kerberos/keytab", { method: "DELETE" });
      showStatus(status, t("Keytab entfernt."), "success");
      updateKeytabState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

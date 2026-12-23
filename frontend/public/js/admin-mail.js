/* Admin: Mailserver, Client-Zertifikat und Erinnerungs-Einstellungen. */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, appendUpload, fieldError } from "./common.js";
import { t } from "./i18n.js";
import { bindSettingsForm, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

function updateCertState(settings) {
  document.getElementById("cert-state").textContent = settings["mail.cert_present"]
    ? t("(Zertifikat ist hinterlegt)")
    : t("(kein Zertifikat hinterlegt)");
}

function updatePasswordHint(settings) {
  document.getElementById("mail-pw-hint").textContent = settings["mail.password.is_set"]
    ? t("(gesetzt – leer lassen für unverändert)")
    : t("(noch nicht gesetzt)");
}

async function init() {
  const me = await initAdmin("mail", "admin.settings");
  const settings = await api("/api/admin/settings");
  bindSettingsForm(document.getElementById("settings-form"), settings, status, {
    onSaved: updatePasswordHint,
  });
  updateCertState(settings);
  updatePasswordHint(settings);
  const buttons = ["cert-file", "key-file", "cert-upload", "cert-delete", "test-to", "mail-test"]
    .map((id) => document.getElementById(id));
  if (lockSecurityFields(document.getElementById("settings-form"), me, buttons)) {
    showStatus(status, `${t("Mailserver, Zugangsdaten, Zertifikat und Testmail sind schreibgeschützt – Absender und Erinnerungen können Sie ändern.")} ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("cert-upload").addEventListener("click", async () => {
    const cert = document.getElementById("cert-file");
    const key = document.getElementById("key-file");
    if (!cert.files.length || !key.files.length) {
      fieldError(cert.files.length ? key : cert, status, t("Bitte Zertifikat und privaten Schlüssel auswählen."));
      return;
    }
    try {
      // Dateien vorab einlesen: liefert bei Sandbox-Browsern eine klare
      // Fehlermeldung statt eines abgebrochenen Uploads
      const formData = new FormData();
      await appendUpload(formData, "cert", cert.files[0], t("Zertifikat"));
      await appendUpload(formData, "key", key.files[0], t("privater Schlüssel"));
      await api("/api/admin/mail/cert", { method: "POST", formData });
      showStatus(status, t("Zertifikat wurde hochgeladen."), "success");
      updateCertState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("cert-delete").addEventListener("click", async () => {
    if (!confirm(t("Hinterlegtes Client-Zertifikat wirklich entfernen?"))) return;
    try {
      await api("/api/admin/mail/cert", { method: "DELETE" });
      showStatus(status, t("Zertifikat entfernt."), "success");
      updateCertState(await api("/api/admin/settings"));
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("mail-test").addEventListener("click", async () => {
    const result = document.getElementById("mail-test-result");
    const to = document.getElementById("test-to").value.trim();
    if (!to) {
      fieldError(document.getElementById("test-to"), result, t("Bitte eine Empfängeradresse eingeben."));
      return;
    }
    showStatus(result, t("Sende Testmail…"), "info");
    try {
      const data = await api("/api/admin/mail/test", { method: "POST", body: { to } });
      showStatus(result, data.message, data.ok ? "success" : "error");
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

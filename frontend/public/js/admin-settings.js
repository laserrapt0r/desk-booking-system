/* Admin: Buchungs- und Systemeinstellungen (generischer data-key-Mechanismus). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, appendUpload } from "./common.js";
import { bindSettingsForm, fillSettings, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

async function init() {
  const me = await initAdmin("einstellungen", "admin.settings");
  const settings = await api("/api/admin/settings");
  bindSettingsForm(document.getElementById("settings-form"), settings, status);
  if (lockSecurityFields(document.getElementById("settings-form"), me)) {
    showStatus(status, `Basis-URL und Cookie-Schutz sind schreibgeschützt. ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("settings-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("settings-import-file");
    const result = document.getElementById("settings-import-result");
    if (!input.files.length) return;
    const formData = new FormData();
    try {
      await appendUpload(formData, "file", input.files[0], "Einstellungs-Datei");
      const data = await api("/api/admin/settings/import", { method: "POST", formData });
      const skipped = data.skipped.length ? ` Übersprungen: ${data.skipped.join(", ")}` : "";
      const cleared = data.cleared?.length
        ? ` Anderer Server als bisher – bitte neu eingeben: ${data.cleared.join(", ")}.` : "";
      showStatus(result, `${data.imported} Einstellungen importiert.${skipped}${cleared}`, cleared ? "warning" : "success");
      input.value = "";
      // Sonst schriebe das nächste Speichern die alten Werte des Formulars zurück
      fillSettings(document.getElementById("settings-form"), await api("/api/admin/settings"));
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

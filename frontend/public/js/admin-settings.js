/* Admin: Buchungs- und Systemeinstellungen (generischer data-key-Mechanismus). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus } from "./common.js";
import { bindSettingsForm } from "./settings-form.js";

const status = document.getElementById("page-status");

async function init() {
  await initAdmin("einstellungen", "admin.settings");
  const settings = await api("/api/admin/settings");
  bindSettingsForm(document.getElementById("settings-form"), settings, status);

  document.getElementById("settings-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("settings-import-file");
    const result = document.getElementById("settings-import-result");
    if (!input.files.length) return;
    const formData = new FormData();
    formData.append("file", input.files[0]);
    try {
      const data = await api("/api/admin/settings/import", { method: "POST", formData });
      const skipped = data.skipped.length ? ` Übersprungen: ${data.skipped.join(", ")}` : "";
      showStatus(result, `${data.imported} Einstellungen importiert.${skipped}`, "success");
      input.value = "";
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

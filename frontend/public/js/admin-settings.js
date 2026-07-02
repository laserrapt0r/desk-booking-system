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
}

init().catch((err) => showStatus(status, err.message, "error"));

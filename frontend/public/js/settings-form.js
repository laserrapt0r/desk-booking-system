/* Generische Bindung von Einstellungs-Formularen:
   Eingabefelder tragen data-key="<einstellungs-schlüssel>"; Werte werden geladen
   und beim Absenden gesammelt als PUT /api/admin/settings gespeichert. */
import { api } from "./api.js";
import { showStatus } from "./common.js";

// Sicherheitskritische Einstellungen (Spiegel von settings_service.SECURITY_CRITICAL_*):
// ändern dürfen sie nur Volladministratoren; das Backend antwortet sonst mit 403.
const CRITICAL_PREFIXES = ["ldap.", "kerberos."];
const CRITICAL_KEYS = new Set([
  "mail.host", "mail.port", "mail.security", "mail.username", "mail.password",
  "mail.use_client_cert", "app.base_url", "security.cookie_secure",
]);
export const FULL_ADMIN_HINT = "Nur Volladministratoren (alle Administrationsrechte) dürfen dies ändern.";

export function isSecurityCritical(key) {
  return CRITICAL_KEYS.has(key) || CRITICAL_PREFIXES.some((prefix) => key.startsWith(prefix));
}

/** Volladministrator = alle Administrationsrechte (wie User.has_all_admin_perms). */
export function isFullAdmin(me) {
  return ["admin.rooms", "admin.users", "admin.settings"].every((p) => me.user.permissions.includes(p));
}

/** Für Teil-Admins sicherheitskritische Felder und die übergebenen Schaltflächen
    sperren. Gesperrte Felder werden beim Speichern unverändert mitgeschickt –
    das lässt das Backend zu, die Seite bleibt also speicherbar.
    Gibt true zurück, wenn etwas gesperrt wurde. */
export function lockSecurityFields(form, me, extraElements = []) {
  if (isFullAdmin(me)) return false;
  const inputs = [...form.querySelectorAll("[data-key]")].filter((i) => isSecurityCritical(i.dataset.key));
  for (const element of [...inputs, ...extraElements]) {
    element.disabled = true;
    element.title = FULL_ADMIN_HINT;
  }
  return inputs.length + extraElements.length > 0;
}

export function fillSettings(form, settings) {
  for (const input of form.querySelectorAll("[data-key]")) {
    const value = settings[input.dataset.key];
    if (input.type === "checkbox") input.checked = Boolean(value);
    else if (value !== undefined) input.value = value;
  }
}

export function collectSettings(form) {
  const payload = {};
  for (const input of form.querySelectorAll("[data-key]")) {
    if (input.type === "checkbox") payload[input.dataset.key] = input.checked;
    else if (input.type === "number") payload[input.dataset.key] = Number(input.value);
    else payload[input.dataset.key] = input.value;
  }
  return payload;
}

export function bindSettingsForm(form, settings, statusElement, { onSaved, extra } = {}) {
  fillSettings(form, settings);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      // Neben den data-key-Feldern optionale Zusatz-Einstellungen (z. B. dict-Werte)
      const body = { ...collectSettings(form), ...(extra ? extra() : {}) };
      await api("/api/admin/settings", { method: "PUT", body });
      showStatus(statusElement, "Einstellungen gespeichert.", "success");
      if (onSaved) await onSaved();
    } catch (err) {
      showStatus(statusElement, err.message, "error");
    }
  });
}

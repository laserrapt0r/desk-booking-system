/* Generische Bindung von Einstellungs-Formularen:
   Eingabefelder tragen data-key="<einstellungs-schlüssel>"; Werte werden geladen
   und beim Absenden als PUT /api/admin/settings gespeichert – nur die geänderten, damit
   ein länger offenes Formular nichts zurückschreibt, was jemand anderes geändert hat.
   Kontrollkästchen mit zusätzlichem data-option bilden zusammen ein Objekt {option: bool}.
   Versteckte Felder mit data-json enthalten Listen oder Objekte. Nach dem Füllen meldet jedes Feld "filled". */
import { api } from "./api.js";
import { showStatus } from "./common.js";
import { t } from "./i18n.js";

// Sicherheitskritische Einstellungen (Spiegel von settings_service.SECURITY_CRITICAL_*):
// ändern dürfen sie nur Volladministratoren; das Backend antwortet sonst mit 403.
const CRITICAL_PREFIXES = ["ldap.", "kerberos."];
const CRITICAL_KEYS = new Set([
  "mail.host", "mail.port", "mail.security", "mail.username", "mail.password",
  "mail.use_client_cert", "app.base_url", "security.cookie_secure",
]);
export const FULL_ADMIN_HINT = t("Nur Volladministratoren (alle Administrationsrechte) dürfen dies ändern.");

export function isSecurityCritical(key) {
  return CRITICAL_KEYS.has(key) || CRITICAL_PREFIXES.some((prefix) => key.startsWith(prefix));
}

/** Volladministrator = alle Administrationsrechte (wie User.has_all_admin_perms). */
export function isFullAdmin(me) {
  return ["admin.rooms", "admin.users", "admin.settings"].every((p) => me.user.permissions.includes(p));
}

/** Für Teil-Admins sicherheitskritische Felder und die übergebenen Schaltflächen
    sperren. Die übrigen Felder bleiben speicherbar.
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

const loaded = new WeakMap();  // Formular -> zuletzt geladene bzw. gespeicherte Werte

/** Gleicher Wert; bei Objekten unabhängig von der Reihenfolge der Schlüssel. */
function same(a, b) {
  const plain = (v) => JSON.stringify(v && typeof v === "object" ? Object.entries(v).sort() : v);
  return plain(a) === plain(b);
}

/** Formular füllen. `only`: nur Felder, die noch diesen Wert haben (inzwischen
 *  weiter bearbeitete bleiben stehen). */
export function fillSettings(form, settings, only = null) {
  const before = collectSettings(form);
  for (const input of form.querySelectorAll("[data-key]")) {
    if (only && !same(before[input.dataset.key], only[input.dataset.key])) continue;
    const { key, option } = input.dataset;
    const value = option ? settings[key]?.[option] : settings[key];
    if (input.type === "checkbox") input.checked = Boolean(value);
    else if ("json" in input.dataset) input.value = JSON.stringify(value ?? []);
    else if (value !== undefined) input.value = value;
    input.dispatchEvent(new Event("filled"));
  }
  const after = collectSettings(form);
  if (only) {
    for (const key of Object.keys(after)) if (!same(before[key], only[key])) after[key] = settings[key];
  }
  loaded.set(form, after);
}

export function collectSettings(form) {
  const payload = {};
  for (const input of form.querySelectorAll("[data-key]")) {
    const { key, option } = input.dataset;
    if (input.type === "url" && input.disabled) continue;  // verborgene Adresse: unfertig hielte sie das Speichern auf
    if (option) (payload[key] ??= {})[option] = input.checked;
    else if ("json" in input.dataset) payload[key] = JSON.parse(input.value || "[]");
    else if (input.type === "checkbox") payload[key] = input.checked;
    else if (input.type === "number") payload[input.dataset.key] = Number(input.value);
    else payload[input.dataset.key] = input.value;
  }
  return payload;
}

export function bindSettingsForm(form, settings, statusElement, { onSaved } = {}) {
  fillSettings(form, settings);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const values = collectSettings(form);
      const body = Object.fromEntries(Object.entries(values)
        .filter(([key, value]) => !same(value, loaded.get(form)[key])));
      // Gehören zusammen: Die Region eines anderen Landes würde abgelehnt
      if ("holidays.country" in body) body["holidays.region"] = values["holidays.region"];
      await api("/api/admin/settings", { method: "PUT", body });
      showStatus(statusElement, t("Einstellungen gespeichert."), "success");
      // Aktuellen Stand zeigen, auch inzwischen von anderen Geändertes; Passwortfelder
      // werden dabei geleert (leer = unverändert)
      const fresh = await api("/api/admin/settings");
      fillSettings(form, fresh, values);
      if (onSaved) onSaved(fresh);
    } catch (err) {
      showStatus(statusElement, err.message, "error");
    }
  });
}

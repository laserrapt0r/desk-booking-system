/* Generische Bindung von Einstellungs-Formularen:
   Eingabefelder tragen data-key="<einstellungs-schlüssel>"; Werte werden geladen
   und beim Absenden gesammelt als PUT /api/admin/settings gespeichert. */
import { api } from "./api.js";
import { showStatus } from "./common.js";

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

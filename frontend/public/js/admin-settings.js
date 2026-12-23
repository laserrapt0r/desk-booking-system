/* Admin: Buchungs- und Systemeinstellungen (generischer data-key-Mechanismus). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { applyBranding } from "./branding.js";
import { escapeHtml, guard, refocus, showStatus, appendUpload } from "./common.js";
import { IMAGE_ACCEPT, imageForm, scanNotice } from "./image-upload.js";
import { LANGUAGES, lang, locale, resetLanguage, t } from "./i18n.js";
import { fillCountries, fillRegions } from "./places.js";
import { bindSettingsForm, fillSettings, lockSecurityFields, FULL_ADMIN_HINT } from "./settings-form.js";

const status = document.getElementById("page-status");

/** Tag und Monat: "1.5." bzw. "1 May". */
const dayMonth = new Intl.DateTimeFormat(locale, { timeZone: "UTC", day: "numeric", month: lang === "en" ? "short" : "numeric" });

/** Feiertage als Kontrollkästchen; das Bundesland setzt sie nur vor. */
async function buildHolidays() {
  const { states, holidays } = await api("/api/admin/holidays");
  const names = Object.fromEntries(states.map((s) => [s.key, s.name]));
  const scope = (h) => [
    ...h.states.map((s) => names[s]),
    ...Object.entries(h.partial).map(([s, where]) => `${names[s]} (${where})`),
  ].join(", ");
  const box = (h) => `<div class="checkbox-row">
      <input type="checkbox" id="holiday-${h.key}" data-key="holidays.active" data-option="${h.key}">
      <label for="holiday-${h.key}">${escapeHtml(h.name)}
        <span class="hint">${dayMonth.format(new Date(h.date))}${h.nationwide ? "" : ` · ${escapeHtml(scope(h))}`}</span></label>
    </div>`;
  document.getElementById("holidays-nationwide").innerHTML = holidays.filter((h) => h.nationwide).map(box).join("");
  document.getElementById("holidays-regional").innerHTML = holidays.filter((h) => !h.nationwide).map(box).join("");

  const select = document.getElementById("holiday-state");
  const hint = document.getElementById("holiday-state-hint");
  hint.dataset.initial = hint.textContent;
  select.insertAdjacentHTML("beforeend", states.map((s) => `<option value="${s.key}">${escapeHtml(s.name)}</option>`).join(""));
  select.addEventListener("change", () => {
    const state = select.value;
    if (!state) return;
    for (const h of holidays) {
      document.getElementById(`holiday-${h.key}`).checked = h.nationwide || h.states.includes(state);
    }
    const partial = holidays.filter((h) => h.partial[state]).map((h) => `${h.name} (${h.partial[state]})`);
    hint.textContent = partial.length
      ? t("Häkchen für {state} gesetzt, noch nicht gespeichert. Bei Bedarf selbst anhaken: {holidays}.", { state: names[state], holidays: partial.join(", ") })
      : t("Häkchen für {state} gesetzt, noch nicht gespeichert.", { state: names[state] });
  });
}

/** Land der Installation: Deutschland mit einzeln wählbaren Feiertagen, sonst nach Region. */
async function setupHolidayCountry() {
  const country = document.getElementById("holiday-country");
  const region = document.getElementById("holiday-region");
  const store = document.getElementById("holiday-region-value");
  const update = guard(async () => {
    const germany = country.value === "DE";
    document.getElementById("holidays-germany").hidden = !germany;
    if (germany) document.getElementById("holiday-region-field").hidden = true;
    await fillRegions(region, document.getElementById("holiday-region-field"), germany ? "" : country.value,
      store.value, t("– nur landesweite Feiertage –"));
  }, status);
  await fillCountries(country);
  country.addEventListener("change", () => {
    store.value = "";
    update();
  });
  region.addEventListener("change", () => { store.value = region.value; });
  store.addEventListener("filled", update);
}

/** Eigene Feiertage: Zeilen bearbeiten, das versteckte Feld trägt die Liste. */
function setupCustomHolidays() {
  const store = document.getElementById("holidays-custom");
  const rows = document.getElementById("holidays-custom-rows");
  const save = () => {
    store.value = JSON.stringify([...rows.children].map((row) => {
      const get = (name) => row.querySelector(`[name=${name}]`);
      return {
        name: get("name").value, start: get("start").value,
        end: get("end").value || get("start").value, yearly: get("yearly").checked,
      };
    }));
  };
  const checkOrder = (row) => {
    const end = row.querySelector("[name=end]");
    end.min = row.querySelector("[name=start]").value;
  };
  const add = (entry = {}) => {
    const row = document.createElement("div");
    row.className = "holiday-row";
    row.innerHTML = `
      <label>${t("Bezeichnung")} <input type="text" name="name" maxlength="100" required value="${escapeHtml(entry.name)}"></label>
      <label>${t("Von")} <input type="date" name="start" min="2000-01-01" max="2200-12-31" required value="${escapeHtml(entry.start)}"></label>
      <label>${t("Bis")} <input type="date" name="end" value="${escapeHtml(entry.end === entry.start ? "" : entry.end)}"></label>
      <label class="inline"><input type="checkbox" name="yearly" ${entry.yearly ? "checked" : ""}> ${t("jährlich")}</label>
      <button type="button" class="secondary small">${t("Entfernen")}</button>`;
    row.querySelector("button").setAttribute("aria-label", entry.name ? t("{name} entfernen", { name: entry.name }) : t("Neuen Feiertag entfernen"));
    row.querySelector("button").addEventListener("click", () => {
      row.remove();
      save();
      document.getElementById("holiday-add").focus();
    });
    checkOrder(row);
    rows.append(row);
    return row;
  };
  rows.addEventListener("input", (event) => {
    checkOrder(event.target.closest(".holiday-row"));
    save();
  });
  store.addEventListener("filled", () => {
    rows.replaceChildren();
    JSON.parse(store.value).forEach(add);
  });
  document.getElementById("holiday-add").addEventListener("click", () => {
    add().querySelector("input").focus();
    save();
  });
}

/** Name, Logo und Fußzeile dieser Seite auffrischen; liefert die öffentlichen Angaben. */
async function refreshBranding(version) {
  const info = await api("/auth/methods");
  applyBranding(info, version);
  return info;
}

/** Logo: Hochladen und Entfernen wirken sofort, Position und Textalternative mit dem Formular.
 *  Liefert eine Funktion, die eine gewählte, noch nicht hochgeladene Datei hochlädt. */
function setupLogo(me, scanned) {
  const input = document.getElementById("logo-file");
  const preview = document.getElementById("logo-preview");
  const remove = document.getElementById("logo-remove");
  input.accept = IMAGE_ACCEPT;
  document.getElementById("logo-scan").textContent = scanNotice(scanned);
  const show = (logo) => {
    preview.hidden = remove.hidden = !logo;
    if (logo) preview.src = logo.url;
  };
  show(me.logo);
  const upload = async () => {
    if (!input.files.length) return;
    await api("/api/admin/logo", { method: "POST", formData: await imageForm(input.files[0], t("Logo")) });
    input.value = "";
    show((await refreshBranding(me.app_version)).logo);
  };
  document.getElementById("logo-upload").addEventListener("click", guard(async () => {
    if (!input.files.length) {
      input.focus();
      showStatus(status, t("Bitte zuerst eine Bilddatei auswählen."), "error");
      return;
    }
    await upload();
    showStatus(status, t("Logo gespeichert."), "success");
  }, status));
  remove.addEventListener("click", guard(async () => {
    if (!confirm(t("Logo wirklich entfernen?"))) return;
    await api("/api/admin/logo", { method: "DELETE" });
    show((await refreshBranding(me.app_version)).logo);
    showStatus(status, t("Logo entfernt."), "success");
    refocus("#logo-file");
  }, status));
  return upload;
}

/** Impressum bzw. Datenschutzerklärung: je nach Auswahl die Adresse oder der Text je Sprache. */
function setupLegalPage(page) {
  const mode = document.getElementById(`${page}-mode`);
  const url = document.getElementById(`${page}-url`);
  const store = document.getElementById(`${page}-store`);
  const language = document.getElementById(`${page}-language`);
  const text = document.getElementById(`${page}-text`);
  const texts = () => JSON.parse(store.value || "{}");
  const label = () => {
    const filled = texts();
    for (const option of language.options) option.textContent = `${LANGUAGES[option.value]}${filled[option.value]?.trim() ? " ✓" : ""}`;
  };
  const showMode = () => {
    document.getElementById(`${page}-url-field`).hidden = mode.value !== "link";
    url.disabled = mode.value !== "link";  // ein verborgenes ungültiges Feld hielte das Speichern auf
    url.required = mode.value === "link";
    document.getElementById(`${page}-text-field`).hidden = mode.value !== "text";
  };
  const showText = () => { text.value = texts()[language.value] || ""; };
  for (const code of Object.keys(LANGUAGES)) language.add(new Option(LANGUAGES[code], code));
  language.value = lang;
  mode.addEventListener("change", showMode);
  mode.addEventListener("filled", showMode);
  store.addEventListener("filled", () => { label(); showText(); });
  language.addEventListener("change", showText);
  text.addEventListener("input", () => {
    store.value = JSON.stringify({ ...texts(), [language.value]: text.value });
    label();
  });
}

async function init() {
  const me = await initAdmin("einstellungen", "admin.settings");
  const [settings] = await Promise.all([api("/api/admin/settings"), buildHolidays(), setupHolidayCountry()]);
  setupCustomHolidays();
  const uploadLogo = setupLogo(me, settings["upload.virus_scan"]);
  setupLegalPage("imprint");
  setupLegalPage("privacy");
  bindSettingsForm(document.getElementById("settings-form"), settings, status, {
    onSaved: async (fresh) => {
      refreshBranding(me.app_version).catch(() => { /* erscheint mit der nächsten Seite */ });
      document.getElementById("holiday-state").value = "";
      const hint = document.getElementById("holiday-state-hint");
      hint.textContent = hint.dataset.initial;
      await uploadLogo();  // vor dem Neuladen; ein Fehler erscheint statt der Erfolgsmeldung
      if (fresh["app.language"] !== settings["app.language"]) resetLanguage();
    },
  });
  if (lockSecurityFields(document.getElementById("settings-form"), me)) {
    showStatus(status, `${t("Basis-URL und Cookie-Schutz sind schreibgeschützt.")} ${FULL_ADMIN_HINT}`, "info");
  }

  document.getElementById("settings-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.getElementById("settings-import-file");
    const result = document.getElementById("settings-import-result");
    if (!input.files.length) return;
    const formData = new FormData();
    try {
      await appendUpload(formData, "file", input.files[0], t("Einstellungs-Datei"));
      const data = await api("/api/admin/settings/import", { method: "POST", formData });
      const skipped = data.skipped.length ? ` ${t("Übersprungen: {list}", { list: data.skipped.join(", ") })}` : "";
      const cleared = data.cleared?.length
        ? ` ${t("Anderer Server als bisher – bitte neu eingeben: {list}.", { list: data.cleared.join(", ") })}` : "";
      const imported = data.imported === 1 ? t("1 Einstellung importiert.") : t("{n} Einstellungen importiert.", { n: data.imported });
      showStatus(result, `${imported}${skipped}${cleared}`, cleared ? "warning" : "success");
      input.value = "";
      // Sonst schriebe das nächste Speichern die alten Werte des Formulars zurück
      fillSettings(document.getElementById("settings-form"), await api("/api/admin/settings"));
      refreshBranding(me.app_version).catch(() => { /* erscheint mit der nächsten Seite */ });
    } catch (err) {
      showStatus(result, err.message, "error");
    }
  });
}

init().catch((err) => showStatus(status, err.message, "error"));

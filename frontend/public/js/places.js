/* Auswahlfelder für Land, Region und Zeitzone (Standorte, Feiertage). */
import { api } from "./api.js";
import { compareNames } from "./common.js";
import { locale } from "./i18n.js";

const names = new Intl.DisplayNames(locale, { type: "region", fallback: "code" });

export const countryName = (code) => names.of(code);

let places = null;

/** {countries, zones: Land -> Zeitzonen, timezones, default_timezone} */
export const loadPlaces = () => (places ??= api("/api/admin/places"));

const regionLists = new Map();

/** Regionen eines Landes mit eigenen Feiertagen: [{code, name}]. */
export function loadRegions(country) {
  if (!country) return Promise.resolve([]);
  if (!regionLists.has(country)) {
    regionLists.set(country, api(`/api/admin/places/${country}`).catch((err) => {
      regionLists.delete(country);
      throw err;
    }));
  }
  return regionLists.get(country);
}

export async function fillCountries(select) {
  const { countries } = await loadPlaces();
  const sorted = countries.map((code) => [countryName(code), code]).sort((a, b) => compareNames(a[0], b[0]));
  for (const [name, code] of sorted) select.add(new Option(name, code));
}

/** Regionen des Landes anbieten; `emptyLabel` steht für „keine Angabe“. Die Hülle
 *  verschwindet bei Ländern ohne Regionen. */
export async function fillRegions(select, field, country, value, emptyLabel) {
  select.dataset.country = country;
  // Bis die Antwort da ist, gilt keine Region – nie die des vorigen Landes
  select.replaceChildren(new Option(emptyLabel, ""));
  field.hidden = true;
  const regions = await loadRegions(country);
  if (select.dataset.country !== country) return;  // inzwischen anderes Land gewählt
  // ersetzen statt anhängen: Ein zweiter Aufruf für dasselbe Land kann schon fertig sein
  select.replaceChildren(new Option(emptyLabel, ""), ...regions.map((r) => new Option(r.name, r.code)));
  select.value = regions.some((r) => r.code === value) ? value : "";
  field.hidden = !regions.length;
}

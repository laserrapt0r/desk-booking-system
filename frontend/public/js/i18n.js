/* Mehrsprachigkeit der Oberfläche: Der deutsche Text ist zugleich der Schlüssel,
   /lang/<sprache>.json enthält die Übersetzungen. Fehlt eine, erscheint der deutsche Text.

     t("Einstellungen gespeichert.")
     t("Noch {n} Plätze frei", { n: 3 })      // Werte für innerHTML vorher maskieren
     t("Buchung::aktiv")                      // Zusatz vor "::" trennt gleiche Wörter (Beugung), nie sichtbar

   Das Modul lädt sein Wörterbuch vor allen Modulen, die es importieren – t() darf also auch
   auf Modulebene stehen. Texte der HTML-Seiten übersetzt translateTree() beim Laden. */

export const LANGUAGES = { de: "Deutsch", en: "English", fr: "Français", es: "Español", it: "Italiano", pt: "Português (Brasil)" };
const COOKIE = "sdb_lang";

function cookieLanguage() {
  const code = document.cookie.match(new RegExp(`(?:^|; )${COOKIE}=(\\w+)`))?.[1];
  return code in LANGUAGES ? code : null;
}

/** Sprache des Kontos, der Installation oder des Browsers (der Server merkt sie im Cookie).
 *  Zeitgrenze: Bis zur Antwort steht die ganze Seite still. */
async function resolveLanguage() {
  try {
    const { language } = await (await fetch("/auth/language", { signal: AbortSignal.timeout(2000) })).json();
    return language in LANGUAGES ? language : "de";
  } catch {
    return "de";
  }
}

async function loadDictionary(code) {
  if (code === "de") return {};
  try {
    return await (await fetch(`/lang/${code}.json`, { signal: AbortSignal.timeout(4000) })).json();
  } catch {
    return {};
  }
}

export const lang = cookieLanguage() ?? await resolveLanguage();
export const locale = { de: "de-DE", en: "en-GB", fr: "fr-FR", es: "es-ES", it: "it-IT", pt: "pt-BR" }[lang];
const dictionary = await loadDictionary(lang);

/** Texte ohne Übersetzung (für die Browser-Tests: globalThis.i18nMissing). */
const missing = globalThis.i18nMissing = new Set();

const fill = (text, params) => (params
  ? text.replace(/\{(\w+)\}/g, (all, name) => (name in params ? String(params[name]) : all)) : text);

export function t(text, params = null) {
  if (lang !== "de" && !(text in dictionary)) missing.add(text);
  return fill(dictionary[text] ?? text.replace(/^\p{L}+::/u, ""), params);
}

/** Vorgegebene Namen aus der Datenbank (Systemrollen, mitgelieferte Merkmale): übersetzen,
 *  falls bekannt (Schlüssel "name:…"); von Hand vergebene Namen bleiben unverändert. */
export const tName = (name) => dictionary[`name:${name}`] ?? name;

/** Sprache bis zum Ende der Browser-Sitzung merken (Anmeldeseite). */
export function chooseLanguage(code) {
  forcedMark(false);
  document.cookie = `${COOKIE}=${code}; path=/; samesite=lax`;
  location.reload();
}

/** Merker: Die gemerkte Sprache stammt aus einer Rollenvorgabe. Endet die Vorgabe, gilt sie nicht weiter. */
const FORCED = "sdb_lang_forced";
function forcedMark(value) {
  try {
    const before = localStorage.getItem(FORCED);
    if (value) localStorage.setItem(FORCED, "1");
    else localStorage.removeItem(FORCED);
    return Boolean(before);
  } catch {
    return false;  // Speicher gesperrt
  }
}

/** Seite an das Konto anpassen, falls sie in einer anderen Sprache geladen wurde (Rolle eben
 *  geändert, Cookie von Hand gesetzt): vorgegebene Sprache, sonst die eigene Wahl. Neu geladen
 *  wird nur, wenn der Browser das Cookie annimmt – sonst liefe die Seite im Kreis. */
export function syncLanguage(forced, own) {
  const wasForced = forcedMark(forced);
  const code = forced || own;
  if (code in LANGUAGES) {
    if (code === lang) return;
    document.cookie = `${COOKIE}=${code}; path=/; samesite=lax`;
    if (cookieLanguage() === code) location.reload();
  } else if (wasForced) {
    resetLanguage();
  }
}

/** Gemerkte Sprache vergessen und neu ermitteln (Voreinstellung wurde geändert). */
export function resetLanguage() {
  document.cookie = `${COOKIE}=; path=/; max-age=0; samesite=lax`;
  location.reload();
}

const collapse = (text) => text.replace(/\s+/g, " ").trim();
const TEXT = /\p{L}{2}|\p{L}\. \p{L}\./u;  // Wörter oder "z. B."
const ATTRIBUTES = ["placeholder", "title", "aria-label", "alt"];

/** Statische Texte einer Seite übersetzen. Steht der ganze Inhalt eines Elements samt
 *  Auszeichnung (<strong>, <a> …) im Wörterbuch, gilt das – so bleibt der Satzbau frei –,
 *  sonst werden die Textstücke einzeln übersetzt. */
export function translateTree(root) {
  if (lang === "de" || root.matches?.("script, style, footer.site, [data-no-i18n]")) return;
  for (const name of ATTRIBUTES) {
    const value = root.getAttribute?.(name);
    if (value && TEXT.test(value)) root.setAttribute(name, t(collapse(value)));
  }
  if (root.localName === "svg") return;  // Zeichnungen: nur ihr Name
  if (root.children?.length) {
    const whole = dictionary[collapse(root.innerHTML)];
    if (whole !== undefined) {
      root.innerHTML = whole;
      return;
    }
  }
  for (const node of [...root.childNodes]) {
    if (node.nodeType === Node.ELEMENT_NODE) translateTree(node);
    else if (node.nodeType === Node.TEXT_NODE && TEXT.test(node.data)) {
      const [, before, after] = node.data.match(/^(\s*)[^]*?(\s*)$/);
      node.data = `${before && " "}${t(collapse(node.data))}${after && " "}`;
    }
  }
}

document.documentElement.lang = lang;
translateTree(document.body);
document.documentElement.classList.remove("i18n-wait");

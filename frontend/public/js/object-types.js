/* Zentraler Katalog der Objekttypen von Raumplan und Editor.

   Eine Stelle für Bezeichnung, Standardfarbe, Standardmaße (cm),
   Mouseover-Standard und Verhaltensmerkmale – genutzt von plan-render.js,
   dem Raumeditor und Administration → Objekte.

   WICHTIG: Standardmaße, Mouseover-Standards und Schriftbilder müssen zu
   backend/app/settings_service.py (DEFAULTS: editor.object_sizes,
   editor.object_hover, editor.label_style, editor.room_text_styles) passen –
   das Backend liefert diese Werte, solange nichts gespeichert wurde; hier
   dienen sie für "Auf Standardwerte zurücksetzen" und als Rückfallwert.

   Merkmale:
     rotatable  – Rotationsgriff im Editor
     furniture  – Einrichtung: darf andere Einrichtung/Tische nicht überlappen
     freeLabel  – frei verschieb-/drehbare Beschriftung (label_x/label_y/label_rotation)
     fixedColor – genormte Schilder/Symbole: keine Farbwahl
     pictogram  – Schild ohne Beschriftung: Name in der Legende und für Screenreader
     hover      – Mouseover im Buchungsplan standardmäßig an (null = Tisch,
                  zeigt stattdessen die Buchungen) */

import { t } from "./i18n.js";

const T = (label, color, w, h, hover, flags = {}) => ({ label, color, size: { w, h }, hover, ...flags });

export const OBJECT_TYPES = {
  room: T(t("Zimmer"), "#f8fafc", 300, 400, false),
  desk: T(t("Schreibtisch"), null, 140, 80, null, { rotatable: true }),
  meeting: T(t("Besprechungstisch"), null, 220, 120, null, { rotatable: true }),
  corridor: T(t("Gangabschnitt"), "#e5e7eb", 300, 100, false),
  wall: T(t("Wand"), "#334155", 200, 8, false, { rotatable: true }),
  door: T(t("Tür"), "#b45309", 90, 12, false, { rotatable: true }),
  window: T(t("Fenster"), "#7dd3fc", 160, 12, false, { rotatable: true }),
  cabinet: T(t("Schrank"), "#a16207", 120, 45, false, { rotatable: true, furniture: true }),
  locker: T(t("Spind-Schrank"), "#94a3b8", 120, 50, true, { rotatable: true, furniture: true, freeLabel: true }),
  supply_cabinet: T(t("Büromittelschrank"), "#7c6f5a", 120, 50, false, { rotatable: true, furniture: true, freeLabel: true }),
  copier: T(t("Kopierer"), "#6b7280", 100, 60, true, { rotatable: true, furniture: true }),
  server: T(t("Server"), "#1e293b", 80, 120, true, { rotatable: true, furniture: true }),
  stairs: T(t("Treppenhaus"), "#cbd5e1", 250, 300, false, { rotatable: true }),
  elevator: T(t("Aufzug"), "#cbd5e1", 160, 180, true, { rotatable: true }),
  label: T(t("Beschriftung"), "#374151", 160, 30, false, { rotatable: true }),
  zone: T(t("Zone"), "#f1f5f9", 100, 100, false, { rotatable: true, legacy: true }),
  fire_extinguisher: T(t("Feuerlöscher"), "#dc2626", 26, 26, true, { rotatable: true, fixedColor: true, pictogram: true }),
  defibrillator: T(t("Defibrillator (Defi)"), "#16a34a", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  first_aid: T(t("Erste-Hilfe-Koffer"), "#16a34a", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  water_dispenser: T(t("Wasserspender"), "#bfdbfe", 35, 35, true, { rotatable: true }),
  kitchen: T(t("Küchenzeile"), "#e7e5e4", 240, 60, true, { rotatable: true }),
  coffee_machine: T(t("Kaffeemaschine"), "#44403c", 35, 30, true, { rotatable: true }),
  fridge: T(t("Kühlschrank"), "#f1f5f9", 60, 65, true, { rotatable: true }),
  dishwasher: T(t("Spülmaschine"), "#e2e8f0", 60, 60, true, { rotatable: true }),
  wc_women: T(t("WC Damen"), "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  wc_men: T(t("WC Herren"), "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  wc_accessible: T(t("WC barrierefrei"), "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  shower: T(t("Dusche"), "#1d4ed8", 40, 40, true, { rotatable: true }),
  shredder: T(t("Aktenvernichter"), "#52525b", 40, 35, true, { rotatable: true, furniture: true }),
  escape_route_left: T(t("Fluchtweg links"), "#15803d", 40, 20, true, { rotatable: true, fixedColor: true, pictogram: true }),
  escape_route_right: T(t("Fluchtweg rechts"), "#15803d", 40, 20, true, { rotatable: true, fixedColor: true, pictogram: true }),
  viko_system: T(t("Viko-System"), "#0f172a", 120, 15, true, { rotatable: true, furniture: true }),
  kicker: T(t("Tischkicker"), "#15803d", 140, 75, true, { rotatable: true, furniture: true }),
  // Zeichnungen: pictograms.js
  fire_alarm: T(t("Brandmelder"), "#b91c1c", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  fire_hose: T(t("Löschschlauch"), "#b91c1c", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  assembly_point: T(t("Sammelstelle"), "#15803d", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  emergency_phone: T(t("Notruftelefon"), "#15803d", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  eye_wash: T(t("Augenspülung"), "#15803d", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  emergency_shower: T(t("Notdusche"), "#15803d", 30, 30, true, { rotatable: true, fixedColor: true, pictogram: true }),
  reception: T(t("Empfang"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  coat_rack: T(t("Garderobe"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  phone_booth: T(t("Telefonkabine"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  quiet_room: T(t("Ruheraum"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  canteen: T(t("Kantine"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  library: T(t("Bibliothek"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  mail_room: T(t("Poststelle"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  bulletin_board: T(t("Pinnwand"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  snack_machine: T(t("Snackautomat"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  drinks_machine: T(t("Getränkeautomat"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  plant: T(t("Pflanze"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  waste_bin: T(t("Abfalleimer"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  recycling: T(t("Wertstoffe"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  wc_all: T(t("WC für alle"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  bicycle_parking: T(t("Fahrradstellplatz"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  car_parking: T(t("Parkplatz"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
  ev_charging: T(t("E-Ladestation"), "#ffffff", 40, 40, true, { rotatable: true, fixedColor: true, pictogram: true }),
};

const entries = Object.entries(OBJECT_TYPES);
const typesWith = (flag) => new Set(entries.filter(([, type]) => type[flag]).map(([k]) => k));

/** Anzeigenamen je Typ. */
export const TYPE_LABELS = Object.fromEntries(entries.map(([k, type]) => [k, type.label]));

/** Standardfarben der Layout-Elemente (Tische haben eigene Farben). */
export const ELEMENT_COLORS = Object.fromEntries(
  entries.filter(([, type]) => type.color).map(([k, type]) => [k, type.color]));

export const ROTATABLE_TYPES = typesWith("rotatable");
export const FURNITURE_TYPES = typesWith("furniture");
export const FREE_LABEL_TYPES = typesWith("freeLabel");
export const FIXED_COLOR_TYPES = typesWith("fixedColor");
export const PICTOGRAM_TYPES = typesWith("pictogram");

/** Typen, die in Administration → Objekte konfigurierbar sind (ohne Altlasten). */
export const CONFIGURABLE_TYPES = entries.filter(([, type]) => !type.legacy).map(([k]) => k);

/** Typen ohne Mouseover-Option (Tische zeigen stattdessen ihre Buchungen). */
export const NO_HOVER_TYPES = new Set(entries.filter(([, type]) => type.hover === null).map(([k]) => k));

/** Werkseinstellungen (= Backend-DEFAULTS) für "Zurücksetzen". */
export const FACTORY_SIZES = Object.fromEntries(
  CONFIGURABLE_TYPES.map((k) => [k, { ...OBJECT_TYPES[k].size }]));
export const HOVER_DEFAULTS = Object.fromEntries(
  CONFIGURABLE_TYPES.filter((k) => !NO_HOVER_TYPES.has(k)).map((k) => [k, OBJECT_TYPES[k].hover]));

export const LABEL_STYLE_DEFAULTS = { font_size: 14, bold: false, italic: false, color: "#334155" };

/** Standard-Schriftbild der drei Zimmer-Textausgaben (Beschriftung,
 *  Raumnummer, Fläche); je Zimmer über element.text_styles übersteuerbar. */
export const ROOM_TEXT_DEFAULTS = {
  name: { font_size: 15, color: "#334155", bold: true, italic: false },
  number: { font_size: 13, color: "#1d4ed8", bold: true, italic: false },
  area: { font_size: 12, color: "#64748b", bold: false, italic: false },
};

/** Eigene Objektarten der Administration (Typ "custom:…" → Angaben vom Server). */
export const CUSTOM_TYPES = new Map();

export const isCustomType = (type) => Boolean(type?.startsWith("custom:"));

/** Anzeigename; eine eigene Objektart kann inzwischen gelöscht sein. */
export const typeName = (type) => TYPE_LABELS[type] || (isCustomType(type) ? t("Unbekannte Objektart") : type);

/** Eigene Objektarten in alle Kataloge oben eintragen; inzwischen gelöschte entfallen. Ihre Namen sind frei eingegebener
 *  Text: TYPE_LABELS vor innerHTML immer maskieren. */
export function registerCustomTypes(types) {
  for (const key of CUSTOM_TYPES.keys()) {
    for (const table of [TYPE_LABELS, ELEMENT_COLORS, FACTORY_SIZES, HOVER_DEFAULTS]) delete table[key];
    for (const set of [ROTATABLE_TYPES, FURNITURE_TYPES, FREE_LABEL_TYPES, FIXED_COLOR_TYPES, PICTOGRAM_TYPES]) set.delete(key);
  }
  CUSTOM_TYPES.clear();
  for (const type of types) {
    CUSTOM_TYPES.set(type.key, type);
    TYPE_LABELS[type.key] = type.name;
    ELEMENT_COLORS[type.key] = type.color;
    FACTORY_SIZES[type.key] = { w: type.w, h: type.h };
    HOVER_DEFAULTS[type.key] = type.hover;
    ROTATABLE_TYPES.add(type.key);
    if (type.furniture) FURNITURE_TYPES.add(type.key);
    if (type.image) for (const set of [FREE_LABEL_TYPES, FIXED_COLOR_TYPES, PICTOGRAM_TYPES]) set.add(type.key);
  }
}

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
     hover      – Mouseover im Buchungsplan standardmäßig an (null = Tisch,
                  zeigt stattdessen die Buchungen) */

const T = (label, color, w, h, hover, flags = {}) => ({ label, color, size: { w, h }, hover, ...flags });

export const OBJECT_TYPES = {
  room: T("Zimmer", "#f8fafc", 300, 400, false),
  desk: T("Schreibtisch", null, 140, 80, null, { rotatable: true }),
  meeting: T("Besprechungstisch", null, 220, 120, null, { rotatable: true }),
  corridor: T("Gangabschnitt", "#e5e7eb", 300, 100, false),
  wall: T("Wand", "#334155", 200, 8, false, { rotatable: true }),
  door: T("Tür", "#b45309", 90, 12, false, { rotatable: true }),
  window: T("Fenster", "#7dd3fc", 160, 12, false, { rotatable: true }),
  cabinet: T("Schrank", "#a16207", 120, 45, false, { rotatable: true, furniture: true }),
  locker: T("Spind-Schrank", "#94a3b8", 120, 50, true, { rotatable: true, furniture: true, freeLabel: true }),
  supply_cabinet: T("Büromittelschrank", "#7c6f5a", 120, 50, false, { rotatable: true, furniture: true, freeLabel: true }),
  copier: T("Kopierer", "#6b7280", 100, 60, true, { rotatable: true, furniture: true }),
  server: T("Server", "#1e293b", 80, 120, true, { rotatable: true, furniture: true }),
  stairs: T("Treppenhaus", "#cbd5e1", 250, 300, false, { rotatable: true }),
  elevator: T("Aufzug", "#cbd5e1", 160, 180, true, { rotatable: true }),
  label: T("Beschriftung", "#374151", 160, 30, false, { rotatable: true }),
  zone: T("Zone", "#f1f5f9", 100, 100, false, { rotatable: true, legacy: true }),
  fire_extinguisher: T("Feuerlöscher", "#dc2626", 26, 26, true, { rotatable: true, fixedColor: true }),
  defibrillator: T("Defibrillator (Defi)", "#16a34a", 30, 30, true, { rotatable: true, fixedColor: true }),
  first_aid: T("Erste-Hilfe-Koffer", "#16a34a", 30, 30, true, { rotatable: true, fixedColor: true }),
  water_dispenser: T("Wasserspender", "#bfdbfe", 35, 35, true, { rotatable: true }),
  kitchen: T("Küchenzeile", "#e7e5e4", 240, 60, true, { rotatable: true }),
  coffee_machine: T("Kaffeemaschine", "#44403c", 35, 30, true, { rotatable: true }),
  fridge: T("Kühlschrank", "#f1f5f9", 60, 65, true, { rotatable: true }),
  dishwasher: T("Spülmaschine", "#e2e8f0", 60, 60, true, { rotatable: true }),
  wc_women: T("WC Damen", "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true }),
  wc_men: T("WC Herren", "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true }),
  wc_accessible: T("WC barrierefrei", "#1d4ed8", 40, 40, true, { rotatable: true, fixedColor: true }),
  shower: T("Dusche", "#1d4ed8", 40, 40, true, { rotatable: true }),
  shredder: T("Aktenvernichter", "#52525b", 40, 35, true, { rotatable: true, furniture: true }),
  escape_route_left: T("Fluchtweg links", "#15803d", 40, 20, true, { rotatable: true, fixedColor: true }),
  escape_route_right: T("Fluchtweg rechts", "#15803d", 40, 20, true, { rotatable: true, fixedColor: true }),
  viko_system: T("Viko-System", "#0f172a", 120, 15, true, { rotatable: true, furniture: true }),
  kicker: T("Tischkicker", "#15803d", 140, 75, true, { rotatable: true, furniture: true }),
};

const entries = Object.entries(OBJECT_TYPES);
const typesWith = (flag) => new Set(entries.filter(([, t]) => t[flag]).map(([k]) => k));

/** Anzeigenamen je Typ. */
export const TYPE_LABELS = Object.fromEntries(entries.map(([k, t]) => [k, t.label]));

/** Standardfarben der Layout-Elemente (Tische haben eigene Farben). */
export const ELEMENT_COLORS = Object.fromEntries(
  entries.filter(([, t]) => t.color).map(([k, t]) => [k, t.color]));

export const ROTATABLE_TYPES = typesWith("rotatable");
export const FURNITURE_TYPES = typesWith("furniture");
export const FREE_LABEL_TYPES = typesWith("freeLabel");
export const FIXED_COLOR_TYPES = typesWith("fixedColor");

/** Typen, die in Administration → Objekte konfigurierbar sind (ohne Altlasten). */
export const CONFIGURABLE_TYPES = entries.filter(([, t]) => !t.legacy).map(([k]) => k);

/** Typen ohne Mouseover-Option (Tische zeigen stattdessen ihre Buchungen). */
export const NO_HOVER_TYPES = new Set(entries.filter(([, t]) => t.hover === null).map(([k]) => k));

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

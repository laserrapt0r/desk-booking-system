/* Gemeinsamer Zustand und Grundkonstanten des Raumeditors.

   Alle veränderlichen Editor-Daten liegen in EINEM exportierten Objekt
   `state` (statt verstreuter modulweiter Variablen), damit die Editor-Module
   denselben Stand lesen und schreiben. Maßstab: 1 m = 100 px. */
import { el } from "../common.js";

export const SCALE = 100;        // px pro Meter
export const GRID = 10;          // Tastatur-Schritt 10 cm (Shift: 1 cm)
export const EDGE_SNAP = 12;     // Snap-in-Toleranz an fremde Zimmerkanten (px)
export const SURFACE_PAD = 100;  // automatischer Rand der Grundfläche (1 m)
export const UNDO_LIMIT = 60;

export const state = {
  roomId: null,          // ID des bearbeiteten Bereichs
  room: null,            // Bereichsdaten vom Server
  layout: { width: 1000, height: 600, elements: [] },
  desks: [],
  paramDefs: [],
  roomParams: {},
  adminSettings: {},
  selected: null,                // {kind: "element"|"desk", ref}
  multiSelection: [],            // Mehrfachauswahl (Strg+Klick): [{kind, ref}, …]
  selectedCorridorVertex: null,  // Index des gewählten Gang-Eckpunkts (für Abzweig)
  selectedWallIndex: null,       // angeklickte Zimmerwand (Inline-Längenfeld)
  keyCounter: 0,
  dirty: false,
  changeSeq: 0,     // zählt Änderungen; erkennt Bearbeitungen während des Speicherns
  saving: false,    // Speichern/Veröffentlichen läuft: Editor gesperrt
  worldTransform: new DOMMatrix(),       // Drehung der Ansicht (Welt→Anzeige)
  view: { x: 0, y: 0, w: 1000, h: 600 }, // Kamera (viewBox)
  undoStack: [],
  origin: { x: 0, y: 0 },  // so weit hat das Speichern den Plan seit dem Laden verschoben
  publishedOrigin: null,   // Ursprung des veröffentlichten Stands, null = unbekannt (Entwurf geladen)
  drags: 0,         // laufende Züge mit Maus oder Finger; Tastenbefehle ruhen so lange
  guides: [],       // Hilfslinien des laufenden Zugs: [[a, b], …] (align.js)
};

export const status = () => el("page-status");

let liveTimer = null;
/** Screenreadern melden, was sonst nur im Plan zu sehen ist. Bei gehaltener Taste zählt der letzte Stand. */
export function announce(text) {
  clearTimeout(liveTimer);
  liveTimer = setTimeout(() => { el("editor-live").textContent = text; }, 300);
}
export const toM = (px) => Math.round((px / SCALE) * 100) / 100;
export const toPx = (m) => Math.round(m * SCALE);
// Globales 1-cm-Raster: grob genug gegen Koordinaten-Drift, fein genug,
// damit auch gedrehte Elemente (deren Endpunkte nie auf einem 10-cm-Raster
// liegen koennen) buendig zusammenpassen.
export const snap = (value) => Math.round(value);
export const markDirty = () => { state.dirty = true; state.changeSeq += 1; };

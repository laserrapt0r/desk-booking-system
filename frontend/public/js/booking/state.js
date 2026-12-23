/* Gemeinsamer Zustand der Buchungsseite und tagesbezogener Tisch-Zustand. */
import { el, parseServerDate } from "../common.js";
import { t } from "../i18n.js";
import { pointInRoom } from "../geometry.js";

export const STATE_COLORS = { free: "#bbf7d0", partial: "#fde68a", booked: "#fecaca", assigned: "#ddd6fe", inactive: "#e2e8f0", unknown: "#e2e8f0" };
export const STATE_LABELS = {
  free: t("frei"), partial: t("teilweise belegt"), booked: t("ganztägig belegt"),
  assigned: t("fester Arbeitsplatz"), inactive: t("nicht buchbar"), unknown: t("Belegung unbekannt"),
};

/** Veränderlicher Seitenzustand (ein Objekt statt verstreuter Modulvariablen). */
export const state = {
  me: null,             // Sitzung (/api/me) inkl. Buchungseinstellungen
  rooms: [],            // buchbare Bereiche
  currentRoom: null,    // angezeigter Bereich
  wantedDate: "",       // gewählter Tag, ehe der Standort ihn begrenzt
  availability: {},     // Buchungen des gewählten Tags je Tisch (ohne "bookings": unbekannt)
  focusKey: null,       // Tisch, der nach dem Neuzeichnen wieder den Fokus erhält
  dialogKey: null,      // Tisch oder Knopf, über den der Dialog geöffnet wurde
  selectedDesk: null,   // Tisch im Buchungsdialog
  selectedUser: null,   // Buchung für Dritte: gewählte Person
  planView: null,       // Kamera des Buchungsplans (viewBox {x,y,w,h})
  presenceShown: null,  // angezeigter Personenkreis der Anwesenheitsliste
  roomNumbers: [],      // Autocomplete-Quelle (Anwesenheit)
  holidayMap: {},       // Feiertage: Standort und Datum -> Name
};

export const status = () => el("page-status");

export function settings() { return state.me.settings; }

/** Zeitzone des angezeigten Bereichs. */
export const roomZone = () => state.currentRoom?.timezone ?? settings().timezone;

export function zimmerElements() {
  return (state.currentRoom?.layout?.elements || []).filter((e) => e.type === "room");
}

/** Zimmer, in dem ein Punkt liegt (Polygon- oder Rechteck-Zimmer). */
export function zimmerContaining(cx, cy) {
  return zimmerElements().find((z) => pointInRoom(z, cx, cy));
}

/** Tagesbasierter Zustand eines Schreibtischs für den gewählten Tag:
 *  grün = frei, gelb = teilweise belegt, rot = ganztägig belegt,
 *  lila = fester Arbeitsplatz. Zeiten gelten in Ortszeit. */
export function deskState(desk) {
  // Deaktivierte Tische werden angezeigt, sind aber nicht buchbar
  if (desk.is_active === false) return "inactive";
  if (desk.is_assigned) return "assigned";
  if (!state.availability.bookings) return "unknown";  // Laden gescheitert: nie als frei zeigen
  const bookings = state.availability.bookings[desk.id] || [];
  if (!bookings.length) return "free";
  if (bookings.some((b) => b.is_full_day)) return "booked";
  // rot nur, wenn Stundenbuchungen das gesamte Buchungsfenster lückenlos abdecken
  const cfg = settings();
  const date = el("booking-date").value;
  const hour = (h) => parseServerDate(`${date}T${String(h).padStart(2, "0")}:00:00`);
  const windowStart = hour(cfg.day_start);
  const windowEnd = hour(cfg.day_end);
  const sorted = [...bookings].sort((a, b) => parseServerDate(a.start) - parseServerDate(b.start));
  let cursor = windowStart;
  for (const b of sorted) {
    if (parseServerDate(b.start) > cursor) break;  // Lücke im Tagesverlauf
    const end = parseServerDate(b.end);
    if (end > cursor) cursor = end;
  }
  return cursor >= windowEnd ? "booked" : "partial";
}

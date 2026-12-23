/* Objekte hinzufügen: Standardmaße, freie Plätze, Tischnamen. */
import { showStatus } from "../common.js";
import { rotatePointAround } from "../geometry.js";
import { t } from "../i18n.js";
import { ELEMENT_COLORS, FACTORY_SIZES, FURNITURE_TYPES } from "../object-types.js";
import { centerViewOn, currentViewAngle, worldViewCenter } from "./camera.js";
import { syncCorridorBBox } from "./corridors.js";
import { centerInAnyRoom, findFreeSpotInRooms, findFreeSpotNearViewCenter, overlapsOther, roomsOf, syncRoomBBox } from "./placement.js";
import { select } from "./selection.js";
import { snapOpeningToWall } from "./snapping.js";
import { markDirty, snap, state, status } from "./state.js";
import { pushUndo } from "./undo.js";

export function typeDefaults(type) {
  // Voreingestellte Maße (cm) aus der Administration; beim Einfügen angewendet.
  const sizes = state.adminSettings["editor.object_sizes"] || {};
  const dims = sizes[type] || FACTORY_SIZES[type] || { w: 100, h: 100 };
  return { w: dims.w || 100, h: dims.h || 100, color: ELEMENT_COLORS[type] || "#e5e7eb" };
}

/** Eindeutige Kennung für ein neues Element. */
export const newElementId = () => `el-${state.keyCounter++}-${state.desks.length}-${state.layout.elements.length}`;

/** Fortlaufende Beschriftung für ein neues Zimmer ("Zimmer 4"). */
export function nextRoomText() {
  const texts = new Set(roomsOf().map((r) => r.text));
  let n = roomsOf().length + 1;
  while (texts.has(t("Zimmer {n}", { n }))) n += 1;
  return t("Zimmer {n}", { n });
}

export function nextDeskName() {
  const base = state.room.room_number || "T";
  let n = state.desks.length + 1;
  const names = new Set(state.desks.map((d) => d.name));
  while (names.has(`${base}-${String(n).padStart(2, "0")}`)) n += 1;
  return `${base}-${String(n).padStart(2, "0")}`;
}

/** Fügt ein Objekt hinzu. Mit `at` (Plan-Koordinate, z. B. vom Rechtsklick)
 *  wird es an dieser Stelle platziert, sonst nahe der Bildmitte.
 *  Ist die Ansicht gedreht, werden neue Objekte passend zum Drehwinkel
 *  eingefügt (sie erscheinen auf dem Bildschirm achsenparallel). */
export function addObject(type, at = null) {
  const defaults = typeDefaults(type);
  const origin = at || worldViewCenter();
  let x = snap(origin.x - defaults.w / 2);
  let y = snap(origin.y - defaults.h / 2);
  // Gegendrehung zum Ansichtswinkel: Objekt erscheint bildschirm-gerade
  const insertRotation = ((Math.round(-currentViewAngle()) % 360) + 360) % 360;

  const isDeskType = type === "desk" || type === "meeting";
  if (isDeskType) {
    if (!roomsOf().length) {
      showStatus(status(), t("Bitte zuerst ein Zimmer anlegen – Tische können nur in Zimmern platziert werden."), "error");
      return;
    }
    if (at) {
      // Rechtsklick-Position: Platzierungsregeln direkt prüfen (in der Drehung,
      // mit der das Objekt eingefügt wird)
      const candidate = { x, y, w: defaults.w, h: defaults.h, rotation: insertRotation };
      if (!centerInAnyRoom(x, y, defaults.w, defaults.h) || overlapsOther(candidate)) {
        showStatus(status(), t("An dieser Stelle nicht möglich: Tische müssen in einem Zimmer liegen und dürfen nichts überlappen."), "error");
        return;
      }
    } else {
      const spot = findFreeSpotInRooms(defaults.w, defaults.h, insertRotation);
      if (!spot) {
        showStatus(status(), t("Kein freier Platz in den Zimmern gefunden. Bitte Zimmer vergrößern oder Objekte verschieben."), "error");
        return;
      }
      x = spot.x;
      y = spot.y;
    }
  } else if (FURNITURE_TYPES.has(type)) {
    if (at) {
      const candidate = { x, y, w: defaults.w, h: defaults.h, rotation: insertRotation, type };
      if (overlapsOther(candidate)) {
        showStatus(status(), t("An dieser Stelle nicht möglich: Das Objekt würde andere Einrichtung überlappen."), "error");
        return;
      }
    } else {
      const spot = findFreeSpotNearViewCenter(defaults.w, defaults.h, insertRotation);
      x = spot.x;
      y = spot.y;
    }
  }

  if (!at && !isDeskType && !FURNITURE_TYPES.has(type)) {
    // Ohne Platzierungsregel: nicht deckungsgleich auf ein zuvor eingefügtes
    // Objekt gleicher Art und Größe legen (es wäre darunter nicht zu sehen)
    const taken = () => state.layout.elements.some((e) => e.type === type
      && e.w === defaults.w && e.h === defaults.h && Math.abs(e.x - x) < 20 && Math.abs(e.y - y) < 20);
    while (taken()) {
      x += 40;
      y += 40;
    }
  }

  pushUndo();
  if (isDeskType) {
    const desk = {
      id: null, name: nextDeskName(), desk_type: type === "meeting" ? "meeting" : "desk",
      x, y, w: defaults.w, h: defaults.h,
      rotation: insertRotation, color: type === "meeting" ? "#c7d2fe" : "#d9c8a9",
      is_active: true, assigned_username: "", params: {}, _key: `new-${state.keyCounter++}`,
    };
    state.desks.push(desk);
    select({ kind: "desk", ref: desk });
    if (!at) centerViewOn(desk);
  } else if (type === "corridor") {
    // Eigenständiger Viereck-Abschnitt (Anfang links, Ende links, Ende rechts, Anfang rechts)
    const width = defaults.h || 150;
    const length = defaults.w || 300;
    const center = { x: x + length / 2, y: y + width / 2 };
    const element = {
      id: newElementId(), type,
      x: 0, y: 0, w: 0, h: 0, rotation: 0, text: "", color: defaults.color,
      corners: [
        { x, y }, { x: x + length, y },
        { x: x + length, y: y + width }, { x, y: y + width },
      ].map((c) => (insertRotation ? rotatePointAround(c, center, insertRotation) : c)),
    };
    syncCorridorBBox(element);
    state.layout.elements.push(element);
    select({ kind: "element", ref: element });
    if (!at) centerViewOn(element);
  } else {
    const element = {
      id: newElementId(), type, x, y,
      w: defaults.w, h: defaults.h,
      rotation: type === "room" ? 0 : insertRotation,
      text: type === "label" ? t("Beschriftung")
        : type === "room" ? nextRoomText()
        : type === "locker" ? t("Spinde") : "",
      color: defaults.color,
    };
    if (type === "label") {
      // Standard-Schriftbild laut Administration ("Objekte")
      const style = state.adminSettings["editor.label_style"] || {};
      element.font_size = Number(style.font_size) || 14;
      element.bold = !!style.bold;
      element.italic = !!style.italic;
      element.color = style.color || element.color || "#334155";
    }
    if (type === "room" && state.adminSettings["editor.room_text_styles"]) {
      // Standard-Schriftbild der Zimmer-Textausgaben laut Administration
      element.text_styles = JSON.parse(JSON.stringify(state.adminSettings["editor.room_text_styles"]));
    }
    if (type === "door" || type === "window") snapOpeningToWall(element);
    if (type === "room" && insertRotation) {
      // Zimmer haben keine Rotation – gedreht als geschlossenes Polygon einfügen
      const center = { x: x + defaults.w / 2, y: y + defaults.h / 2 };
      element.points = [
        { x, y }, { x: x + defaults.w, y },
        { x: x + defaults.w, y: y + defaults.h }, { x, y: y + defaults.h },
      ].map((c) => rotatePointAround(c, center, insertRotation));
      element.label_rotation = insertRotation;
      syncRoomBBox(element);
    }
    state.layout.elements.push(element);
    select({ kind: "element", ref: element });
    if (!at) centerViewOn(element);
  }
  markDirty();
}

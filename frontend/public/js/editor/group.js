/* Aktionen auf der ganzen Auswahl: Duplizieren, Kopieren/Einfügen, Drehen.
   Ein Zimmer bringt dabei seinen Inhalt mit (Tische, Einrichtung, Türen,
   Fenster). Alle Aktionen arbeiten auf Kopien und werden nur übernommen, wenn
   die Platzierungsregeln eingehalten sind. */
import { el, showStatus } from "../common.js";
import { itemCenter, pointInRoom, polygonInnerPoint, polygonsOverlap, roomCorners, roomPolygon, rotatePointAround, rotatedAabb, rotatedCorners, rotatedRectsOverlap } from "../geometry.js";
import { t } from "../i18n.js";
import { FURNITURE_TYPES } from "../object-types.js";
import { centerViewOn, contentBBox, currentViewAngle } from "./camera.js";
import { syncCorridorBBox } from "./corridors.js";
import { applySnapshotDelta, positionSnapshot } from "./drag.js";
import { newElementId, nextDeskName, nextRoomText } from "./objects.js";
import { furnitureItems, roomContents, roomsOf, syncRoomBBox } from "./placement.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { flushPendingPropEdit, selectMany } from "./selection.js";
import { roomSnapDelta } from "./snapping.js";
import { markDirty, state, status } from "./state.js";
import { pushUndo } from "./undo.js";

let clipboard = [];  // kopierte Einträge {kind, ref} in ihrer ursprünglichen Lage
let clipboardOrigin = { x: 0, y: 0 };  // Ursprung des Plans beim Kopieren

export const hasClipboard = () => clipboard.length > 0;

const selectedEntries = () => (state.multiSelection.length ? state.multiSelection
  : state.selected ? [state.selected] : []);

/** Auswahl samt Inhalt der gewählten Zimmer, jedes Objekt einmal. */
function entriesWithContents() {
  const found = new Map(selectedEntries().map((e) => [e.ref, e.kind]));
  for (const ref of [...found.keys()].filter((r) => r.type === "room")) {
    for (const item of roomContents(ref)) found.set(item, item.type ? "element" : "desk");
  }
  return [...found].map(([ref, kind]) => ({ kind, ref }));
}

const cloneEntries = (entries) => entries.map(({ kind, ref }) => {
  const { _invalid, ...copy } = structuredClone(ref);
  return { kind, ref: copy };
});

function cornersOf(item) {
  if (item.type === "room") return roomCorners(item);
  return item.corners?.length ? item.corners
    : item.type === "corridor" && item.points?.length ? item.points
      : rotatedCorners(item).map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) }));
}

const isFurniture = ({ kind, ref }) => (kind === "desk" ? ref.is_active !== false : FURNITURE_TYPES.has(ref.type));

const shifted = (points, dx, dy) => points.map((p) => ({ x: p.x + dx, y: p.y + dy }));

/** Prüfer für die Lage von Kopien, verschoben um (dx, dy). `ignore`: Originale,
 *  die durch die Kopien ersetzt werden. `separateRooms`: Zimmer und Gänge
 *  dürfen sich nicht überlagern (gemeinsame Wände sind erlaubt). */
function placementChecker(entries, { ignore = new Set(), separateRooms = false } = {}) {
  const others = furnitureItems().filter((o) => !ignore.has(o))
    .map((o) => ({ box: rotatedAabb(o), corners: rotatedCorners(o) }));
  const furniture = entries.filter(isFurniture)
    .map(({ kind, ref }) => ({ kind, box: rotatedAabb(ref), corners: rotatedCorners(ref), center: itemCenter(ref) }));
  const ownRooms = entries.filter((e) => e.ref.type === "room").map((e) => e.ref);
  const rooms = roomsOf().filter((r) => !ignore.has(r));
  // Etwas nach innen gezogen, damit gerundete gemeinsame Wände nicht als Überlagerung zählen
  const areas = !separateRooms ? [] : entries.filter(({ ref }) => ref.type === "room" || ref.corners?.length)
    .map(({ ref }) => {
      const corners = cornersOf(ref);
      const inner = polygonInnerPoint(corners) || corners[0];
      return corners.map((p) => {
        const len = Math.hypot(inner.x - p.x, inner.y - p.y) || 1;
        return { x: p.x + ((inner.x - p.x) / len) * 3, y: p.y + ((inner.y - p.y) / len) * 3 };
      });
    });
  const occupied = !areas.length ? [] : state.layout.elements
    .filter((e) => (e.type === "room" || e.corners?.length) && !ignore.has(e)).map(cornersOf);
  return (dx, dy) => furniture.every(({ kind, box, corners, center }) => {
    if (kind === "desk" && !rooms.some((r) => pointInRoom(r, center.x + dx, center.y + dy))
        && !ownRooms.some((r) => pointInRoom(r, center.x, center.y))) return false;
    const moved = shifted(corners, dx, dy);
    return !others.some((o) => box[0] + dx < o.box[2] && box[2] + dx > o.box[0]
      && box[1] + dy < o.box[3] && box[3] + dy > o.box[1] && rotatedRectsOverlap(moved, o.corners));
  }) && areas.every((area) => {
    const moved = shifted(area, dx, dy);
    return !occupied.some((o) => polygonsOverlap(moved, o));
  });
}

/** Richtung der Auswahl (Zimmerwand, Gangseite, Objektdrehung), auf ±45° um die
 *  Bildschirm-Waagerechte gelegt: Kopien schließen so auch schräg bündig an. */
function groupAxis(entries) {
  const lead = (entries.find((e) => e.ref.type === "room") || entries[0]).ref;
  let degrees = lead.rotation || 0;
  if (lead.type === "room" || lead.corners?.length) {
    const [a, b] = cornersOf(lead);
    degrees = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
  }
  const view = currentViewAngle();
  const onScreen = degrees + view;
  const rad = ((onScreen - Math.round(onScreen / 90) * 90 - view) * Math.PI) / 180;
  return { x: Math.cos(rad), y: Math.sin(rad) };
}

/** Nächster freier Platz als Verschiebung {dx, dy}: zuerst bündig neben dem
 *  Original (rechts, dann rundum), für Tische danach überall in den Zimmern. */
function findFreeOffset(entries) {
  const free = placementChecker(entries, { separateRooms: true });
  const u = groupAxis(entries);
  const v = { x: -u.y, y: u.x };
  // Zimmer und Gänge bestimmen den Abstand: Türen ragen über die Wand hinaus
  const areas = entries.filter((e) => e.ref.type === "room" || e.ref.corners?.length);
  const points = (areas.length ? areas : entries).flatMap((e) => cornersOf(e.ref));
  const extent = (axis) => {
    const values = points.map((p) => p.x * axis.x + p.y * axis.y);
    return Math.max(10, Math.max(...values) - Math.min(...values));
  };
  const nearest = (stepU, stepV, count, valid) => {
    const steps = [];
    for (let i = -count; i <= count; i += 1) {
      for (let j = -count; j <= count; j += 1) {
        // Bei gleich vielen Schritten zuerst rechts, dann unterhalb, dann links
        if (i || j) steps.push({ i, j, order: Math.hypot(i, j) - (i > 0 && !j ? 0.03 : j > 0 ? 0.02 : i < 0 ? 0.01 : 0) });
      }
    }
    steps.sort((a, b) => a.order - b.order);
    for (const { i, j } of steps) {
      const dx = Math.round(u.x * i * stepU + v.x * j * stepV);
      const dy = Math.round(u.y * i * stepU + v.y * j * stepV);
      if (valid(dx, dy)) return { dx, dy };
    }
    return null;
  };
  const beside = nearest(extent(u), extent(v), 30, free);
  if (beside) return beside;
  if (entries.some((e) => e.kind === "desk") && !entries.some((e) => e.ref.type === "room")) {
    return nearest(20, 20, 100, free);
  }
  const box = contentBBox();
  return { dx: Math.round(box.x + box.w + 100 - Math.min(...points.map((p) => p.x))), dy: 0 };
}

/** Kopien einfügen: neue Kennungen und Namen, keine doppelten Raumnummern oder
 *  festen Zuweisungen; die Kopien sind danach gemeinsam ausgewählt. */
function insertCopies(copies, { dx, dy }) {
  pushUndo();
  let cleared = false;
  for (const { kind, ref } of copies) {
    applySnapshotDelta(ref, positionSnapshot(ref), dx, dy);
    if (kind === "desk") {
      cleared ||= Boolean(ref.assigned_username);
      Object.assign(ref, { id: null, name: nextDeskName(), assigned_username: "", _key: `new-${state.keyCounter++}` });
      delete ref.assigned_display_name;
      state.desks.push(ref);
    } else {
      ref.id = newElementId();
      if (ref.type === "room") {
        cleared ||= Boolean(ref.room_number);
        ref.room_number = "";
        // Vorgabenamen beider Sprachen: der Plan kann in der anderen angelegt sein
        if (/^(Zimmer|Room|Salle|Sala|Stanza) \d+$/.test(ref.text || "")) ref.text = nextRoomText();
      }
      state.layout.elements.push(ref);
    }
  }
  markDirty();
  selectMany(copies);
  const shown = state.worldTransform.transformPoint(new DOMPoint(...Object.values(itemCenter(copies[0].ref))));
  const { x, y, w, h } = state.view;
  if (shown.x < x || shown.x > x + w || shown.y < y || shown.y > y + h) centerViewOn(copies[0].ref);
  const inserted = copies.length === 1 ? t("Kopie eingefügt.") : t("Kopie mit {n} Objekten eingefügt – sie ist als Ganzes ausgewählt.", { n: copies.length });
  showStatus(status(), cleared
    ? `${inserted} ${t("Raumnummern und feste Zuweisungen wurden nicht übernommen, bitte neu vergeben.")}` : inserted, "success");
}

function insertNearby(entries) {
  const copies = cloneEntries(entries);
  const offset = findFreeOffset(copies);
  if (!offset) {
    showStatus(status(), t("Kein freier Platz für die Kopie gefunden. Bitte Zimmer vergrößern oder Objekte verschieben."), "error");
    return;
  }
  insertCopies(copies, offset);
}

export function duplicateSelection() {
  flushPendingPropEdit();
  const entries = entriesWithContents();
  if (entries.length) insertNearby(entries);
}

export function copySelection() {
  flushPendingPropEdit();
  const entries = entriesWithContents();
  if (!entries.length) return;
  clipboard = cloneEntries(entries);
  clipboardOrigin = state.origin;
  updateGroupActions();
  showStatus(status(), entries.length === 1
    ? t("Objekt kopiert – einfügen mit Strg+V oder per Rechtsklick an einer Stelle.")
    : t("{n} Objekte kopiert – einfügen mit Strg+V oder per Rechtsklick an einer Stelle.", { n: entries.length }), "success");
}

/** Zwischenablage einfügen: an der Stelle `at` (Rechtsklick) oder am nächsten freien Platz. */
export function pasteClipboard(at = null) {
  if (!clipboard.length) return;
  flushPendingPropEdit();
  const copies = cloneEntries(clipboard);
  // Speichern kann den Plan seit dem Kopieren verschoben haben
  for (const { ref } of copies) {
    applySnapshotDelta(ref, positionSnapshot(ref), state.origin.x - clipboardOrigin.x, state.origin.y - clipboardOrigin.y);
  }
  if (!at) {
    insertNearby(copies);
    return;
  }
  const points = copies.flatMap((e) => cornersOf(e.ref));
  const middle = (key) => (Math.min(...points.map((p) => p[key])) + Math.max(...points.map((p) => p[key]))) / 2;
  let dx = Math.round(at.x - middle("x"));
  let dy = Math.round(at.y - middle("y"));
  const rooms = copies.filter((e) => e.ref.type === "room");
  if (rooms.length === 1) {
    // Zimmer rastet wie beim Verschieben an Nachbarzimmern, Wänden und Gängen ein
    const flush = roomSnapDelta(rooms[0].ref, shifted(roomCorners(rooms[0].ref), dx, dy));
    if (flush) {
      dx = Math.round(dx + flush.dx);
      dy = Math.round(dy + flush.dy);
    }
  }
  if (!placementChecker(copies)(dx, dy)) {
    showStatus(status(), t("An dieser Stelle nicht möglich: Tische müssen in einem Zimmer liegen, Einrichtung darf sich nicht überlappen."), "error");
    return;
  }
  insertCopies(copies, { dx, dy });
}

const normalized = (degrees) => ((degrees % 360) + 360) % 360;

/** Schräg gedrehte Möbel behalten ihre Lage auf 0,1 mm: Auf ganze cm gerundet schöben
 *  sich bündige Tische ineinander. Gerade gedrehte liegen auf dem 1-cm-Raster. */
function placed(value, rotation) {
  const whole = Math.round(value);
  const fine = Math.round(value * 100) / 100;
  return rotation % 90 === 0 || Math.abs(fine - whole) <= 0.05 ? whole : fine;
}

/** Objekt um einen gemeinsamen Mittelpunkt drehen. */
function rotateItem(item, center, degrees) {
  const turn = (p) => rotatePointAround(p, center, degrees);
  if (item.label_x != null && item.label_y != null) {
    const label = turn({ x: item.label_x, y: item.label_y });
    item.label_x = label.x;
    item.label_y = label.y;
  }
  if (item.type === "room") {
    const corners = roomCorners(item).map(turn);
    if (roomPolygon(item) || degrees % 90) {
      item.points = corners;
      // Beschriftung parallel zu den Wänden, aber nie hochkant oder kopfüber
      const label = (item.label_rotation || 0) + degrees;
      item.label_rotation = normalized(label - Math.round(label / 90) * 90);
      syncRoomBBox(item);
    } else {
      item.x = Math.min(...corners.map((p) => p.x));
      item.y = Math.min(...corners.map((p) => p.y));
      if (degrees % 180) [item.w, item.h] = [item.h, item.w];
    }
  } else if (item.corners?.length) {
    item.corners = item.corners.map(turn);
    syncCorridorBBox(item);
  } else if (item.points?.length) {
    item.points = item.points.map(turn);
  } else {
    // Mittelpunkt ungerundet drehen, sonst wanderten Objekte mit ungeraden Maßen
    const c = itemCenter(item);
    const rad = (degrees * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    item.rotation = normalized((item.rotation || 0) + degrees);
    item.x = placed(center.x + (c.x - center.x) * cos - (c.y - center.y) * sin - item.w / 2, item.rotation);
    item.y = placed(center.y + (c.x - center.x) * sin + (c.y - center.y) * cos - item.h / 2, item.rotation);
  }
}

/** Auswahl (Zimmer mit Inhalt) als Ganzes um ihre Mitte drehen. */
export function rotateSelection(degrees) {
  flushPendingPropEdit();
  const entries = entriesWithContents();
  if (!entries.length || !Number.isFinite(degrees) || !normalized(degrees)) return;
  const points = entries.flatMap((e) => cornersOf(e.ref));
  const middle = (key) => (Math.min(...points.map((p) => p[key])) + Math.max(...points.map((p) => p[key]))) / 2;
  const center = { x: middle("x"), y: middle("y") };
  if (center.x % 1 !== center.y % 1) {
    // Sonst landeten bei 90° alle Koordinaten zwischen zwei Rasterpunkten
    center.x = Math.floor(center.x);
    center.y = Math.floor(center.y);
  }
  const turned = cloneEntries(entries);
  for (const { ref } of turned) rotateItem(ref, center, normalized(degrees));
  if (!placementChecker(turned, { ignore: new Set(entries.map((e) => e.ref)) })(0, 0)) {
    showStatus(status(), t("Drehen hier nicht möglich: Tische lägen außerhalb eines Zimmers oder Einrichtung würde sich überlappen."), "error");
    return;
  }
  pushUndo();
  entries.forEach(({ ref }, i) => Object.assign(ref, turned[i].ref));
  markDirty(); render(); renderProps();
}

/** Schaltflächen passend zu Auswahl und Zwischenablage freigeben. */
export function updateGroupActions() {
  const none = !selectedEntries().length;
  for (const id of ["duplicate-btn", "copy-btn", "turn-left", "turn-right"]) el(id).disabled = none;
  el("paste-btn").disabled = !clipboard.length;
}

export function setupGroupActions() {
  el("duplicate-btn").addEventListener("click", duplicateSelection);
  el("copy-btn").addEventListener("click", copySelection);
  el("paste-btn").addEventListener("click", () => pasteClipboard());
  const angle = () => Number(el("turn-angle").value);
  el("turn-left").addEventListener("click", () => rotateSelection(-angle()));
  el("turn-right").addEventListener("click", () => rotateSelection(angle()));
}

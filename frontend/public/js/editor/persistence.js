/* Laden, Entwurf speichern, Veröffentlichen und Wiederherstellen. */
import { api } from "../api.js";
import { el, fmtNumber, refocus, showStatus } from "../common.js";
import { loadCustomTypes } from "../custom-types.js";
import { t } from "../i18n.js";
import { isCustomType } from "../object-types.js";
import { contentBBox, fitView, moveOrigin, updateRotationLabel } from "./camera.js";
import { upgradeCorridors } from "./corridors.js";
import { fillOwnPalette } from "./palette.js";
import { markPlacement } from "./placement.js";
import { hideWallEditor } from "./popups.js";
import { renderProps, renderRoomParams } from "./props-panel.js";
import { render } from "./render.js";
import { shiftRoomLabel } from "./rooms.js";
import { resetTransientUi } from "./selection.js";
import { state, status } from "./state.js";
import { updateUndoButton } from "./undo.js";

// Größte speicherbare Grundfläche in px (= cm); muss zu ExportLayout in
// backend/app/roomio.py passen
const MAX_LAYOUT_SIZE = 20000;

export function normalizeForSave() {
  // Inhalt in den positiven Koordinatenbereich verschieben und die
  // gespeicherte Grundfläche auf den Inhalt zuschneiden (Auto-Größe).
  const M = 40;
  const box = contentBBox();
  if (Math.max(box.w, box.h) + 2 * M > MAX_LAYOUT_SIZE) {
    const meters = (px) => fmtNumber(Math.ceil(px / 10) / 10, 1);
    throw new Error(t("Der Plan ist mit {width} m × {height} m zu groß – speichern lassen sich höchstens {max} m je Richtung. Bitte weit entfernte oder übergroße Objekte näher heranrücken, verkleinern oder löschen.",
      { width: meters(box.w), height: meters(box.h), max: meters(MAX_LAYOUT_SIZE - 2 * M) }));
  }
  // Nur um ganze cm verschieben: Das Hüllrechteck gedrehter Objekte ist krumm,
  // und der Plan soll auf dem 1-cm-Raster bleiben
  const dx = Math.round(M - box.x);
  const dy = Math.round(M - box.y);
  if (dx !== 0 || dy !== 0) {
    for (const element of state.layout.elements) {
      element.x = (element.x || 0) + dx;
      element.y = (element.y || 0) + dy;
      if (element.points?.length) {
        element.points = element.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
      }
      if (element.corners?.length) {
        element.corners = element.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
      }
      shiftRoomLabel(element, dx, dy);
    }
    for (const desk of state.desks) {
      desk.x += dx;
      desk.y += dy;
    }
    moveOrigin(dx, dy);
  }
  state.layout.width = Math.max(200, Math.round(box.w + 2 * M));
  state.layout.height = Math.max(200, Math.round(box.h + 2 * M));
}

export function layoutPayload({ confirmDeletion = false, overwrite = false } = {}) {
  return {
    layout: {
      width: state.layout.width,
      height: state.layout.height,
      elements: state.layout.elements.map(({ _invalid, ...e }) => e),
    },
    desks: state.desks.map((d) => ({
      id: d.id, name: d.name, desk_type: d.desk_type || "desk",
      x: d.x, y: d.y, w: d.w, h: d.h,
      rotation: d.rotation, color: d.color, is_active: d.is_active !== false,
      assigned_username: d.assigned_username || "",
      params: d.params || {},
    })),
    room_params: state.roomParams,
    confirm_desk_deletion: confirmDeletion,
    base_revision: overwrite ? null : state.room.revision,
  };
}

const isOutdated = (err) => err.status === 409 && err.message.startsWith("BEREICH_GEAENDERT");

/** Hat inzwischen jemand anderes den Bereich gespeichert: nachfragen, ob dessen
 *  Stand überschrieben werden soll. */
function confirmOverwrite(err) {
  return isOutdated(err) && confirm([
    t("Dieser Bereich wurde inzwischen an anderer Stelle geändert (andere Person oder anderer Tab)."),
    "",
    t("OK: mit Ihrem Stand überschreiben – die anderen Änderungen gehen verloren, dort neu angelegte Tische werden gelöscht."),
    t("Abbrechen: nichts speichern. Laden Sie die Seite neu, um den anderen Stand zu sehen."),
  ].join("\n"));
}

const message = (err) => err.message.replace(/^[A-Z_]+: /, "");

/** Womöglich hat jemand eigene Objektarten angelegt, geändert oder gelöscht: Stand des Servers holen. */
async function refreshOwnTypes() {
  try {
    await loadCustomTypes();
    fillOwnPalette();
  } catch { /* der bisherige Stand genügt */ }
  markOwnFurniture();
}

async function showSaveError(err) {
  await refreshOwnTypes();
  showStatus(status(), message(err), "error");
}

/** Markieren, wo eigene Einrichtung etwas überlappt, sonst Markierung lösen: Ob sie das darf, lässt sich nachträglich ändern. */
function markOwnFurniture() {
  for (const element of state.layout.elements) {
    if (isCustomType(element.type)) markPlacement(element);
  }
}

/** Entwurf speichern: Stand bleibt unveröffentlicht, "Buchen" zeigt weiterhin
 *  den zuletzt veröffentlichten Stand. */
export async function saveDraft(overwrite = false) {
  const button = el("draft-btn");
  button.disabled = true;
  const seq = state.changeSeq;
  setSaving(true);
  try {
    normalizeForSave();
    const saved = await api(`/api/admin/rooms/${state.roomId}/draft`, {
      method: "PUT", body: layoutPayload({ overwrite }),
    });
    state.room.revision = saved.revision;
    // Nur als gespeichert markieren, wenn seit dem Absenden nichts geändert wurde
    state.dirty = state.changeSeq !== seq;
    await refreshOwnTypes();
    render();
    renderProps(false);  // normalizeForSave kann den Plan verschoben haben
    showStatus(status(), state.dirty
      ? t("Entwurf gespeichert – spätere Änderungen sind noch nicht gespeichert.")
      : t("Entwurf gespeichert – unter „Buchen“ ist er noch nicht sichtbar."), "success");
  } catch (err) {
    if (confirmOverwrite(err)) return await saveDraft(true);
    await showSaveError(err);
    render();
    renderProps(false);  // auch hier kann der Plan verschoben sein
  } finally {
    setSaving(false);
    button.disabled = false;
    refocus("#draft-btn");  // das Sperren hat den Fokus verworfen
  }
}

/** Während Speichern/Veröffentlichen den Editor sperren (inert + Tastatur), damit
 *  keine Bearbeitung zwischen Absenden und Antwort verloren geht: Veröffentlichen
 *  lädt danach den Serverstand (mit neuen Tisch-IDs) und ersetzt den lokalen. */
function setSaving(on) {
  state.saving = on;
  if (on) hideWallEditor();  // liegt außerhalb der gesperrten Karte
  const card = document.getElementById("editor-card");
  if (card) card.inert = on;
}

/** Entwurf veröffentlichen: Stand wird live geschaltet (ersetzt den bisherigen
 *  Speichern-Knopf); der gespeicherte Entwurf ist damit abgelöst. */
export async function publish(options = {}) {
  const button = el("publish-btn");
  button.disabled = true;
  setSaving(true);
  try {
    normalizeForSave();
    const data = await api(`/api/admin/rooms/${state.roomId}/layout`, {
      method: "PUT", body: layoutPayload(options),
    });
    await refreshOwnTypes();
    applyRoom(data, { keepCamera: true });
    state.dirty = false;
    const notices = data.notices?.length ? " " + data.notices.join(" ") : "";
    showStatus(status(), t("Entwurf veröffentlicht – die Änderungen sind jetzt unter „Buchen“ sichtbar.") + notices, "success");
  } catch (err) {
    // Warnung: entfernte Tische haben aktuelle/zukünftige Buchungen
    if (err.status === 409 && err.message.startsWith("BESTAETIGUNG_ERFORDERLICH")) {
      const detail = err.message.replace("BESTAETIGUNG_ERFORDERLICH: ", "");
      if (confirm(`${detail}\n\n${t("Wirklich löschen? Alle betroffenen Buchungen werden dabei entfernt.")}`)) {
        setSaving(false);
        button.disabled = false;
        await publish({ ...options, confirmDeletion: true });
        return;
      }
    } else if (confirmOverwrite(err)) {
      return await publish({ ...options, overwrite: true });
    } else {
      await showSaveError(err);
    }
    render();
    renderProps(false);  // auch hier kann der Plan verschoben sein
  } finally {
    setSaving(false);
    button.disabled = false;
    refocus("#publish-btn");
  }
}

/** Letzten veröffentlichten Stand wiederherstellen: verwirft Entwurf und
 *  aktuelle Bearbeitung. `overwrite`: auch einen inzwischen neueren Entwurf. */
export async function restorePublished(overwrite = false) {
  if (!overwrite && !confirm(t("Aktuelle Bearbeitung verwerfen und den zuletzt veröffentlichten Stand wiederherstellen?"))) return;
  setSaving(true);
  try {
    const base = overwrite ? "" : `?base_revision=${state.room.revision}`;
    const discarded = await api(`/api/admin/rooms/${state.roomId}/draft${base}`, { method: "DELETE" });
    state.room.revision = discarded.revision;
    state.origin = state.publishedOrigin ?? state.origin;
    applyRoom(await api(`/api/admin/rooms/${state.roomId}`));
    state.dirty = false;
    showStatus(status(), t("Der zuletzt veröffentlichte Stand wurde wiederhergestellt."), "success");
  } catch (err) {
    if (isOutdated(err) && confirm([
      t("Dieser Bereich wurde inzwischen an anderer Stelle geändert (andere Person oder anderer Tab)."),
      "",
      t("OK: trotzdem den veröffentlichten Stand laden – ein dort gespeicherter Entwurf geht verloren."),
      t("Abbrechen: nichts verwerfen."),
    ].join("\n"))) return await restorePublished(true);
    showStatus(status(), message(err), "error");
  } finally {
    setSaving(false);
    refocus("#restore-btn");
  }
}

/** Serverstand übernehmen. keepCamera: Drehung, Zoom und Ausschnitt der Ansicht
 *  behalten (Veröffentlichen zeigt denselben Plan – das Bild soll nicht springen). */
export function applyRoom(data, { keepCamera = false } = {}) {
  state.room = data;
  // Liegt ein gespeicherter Entwurf vor, wird dieser bearbeitet; "Buchen" zeigt
  // weiterhin den zuletzt veröffentlichten Stand (data.layout/desks)
  const draft = data.draft;
  const sourceLayout = (draft?.layout?.width ? draft.layout : null)
    || (data.layout && data.layout.width ? data.layout : null)
    || { width: 1000, height: 600, elements: [] };
  state.layout = sourceLayout;
  if (!draft) state.publishedOrigin = state.origin;
  // Altformat-Gänge (Polylinie) in einzelne, eigenständige Viereck-Abschnitte zerlegen
  state.layout.elements = upgradeCorridors(state.layout.elements || []);
  const sourceDesks = draft ? (draft.desks || []) : (data.desks || []);
  state.desks = sourceDesks.map((d, index) => ({ ...d, _key: d.id ? `d-${d.id}` : `draft-${index}` }));
  state.roomParams = (draft ? draft.room_params : data.params) || {};
  el("editor-title").textContent = t("Raumeditor: {name} ({number})", { name: data.name, number: data.room_number });
  if (draft) {
    showStatus(status(), t("Gespeicherter Entwurf geladen – unter „Buchen“ ist weiterhin der zuletzt veröffentlichte Stand sichtbar."), "info");
  }
  state.undoStack = [];
  updateUndoButton();
  markOwnFurniture();
  resetTransientUi();  // Auswahl & Popups verweisen sonst auf die alten Objekte
  if (!keepCamera) {
    state.worldTransform = new DOMMatrix();
    updateRotationLabel();
    fitView();
  }
  render();
  renderProps();
  renderRoomParams();
}

/* Undo: Momentaufnahmen des Bearbeitungsstands (Layout, Tische, Bereichs-
   Parameter) als JSON; höchstens UNDO_LIMIT Schritte. */
import { el, refocus } from "../common.js";
import { t } from "../i18n.js";
import { moveOrigin } from "./camera.js";
import { renderProps, renderRoomParams } from "./props-panel.js";
import { render } from "./render.js";
import { resetTransientUi } from "./selection.js";
import { UNDO_LIMIT, announce, markDirty, state } from "./state.js";

export function snapshotState() {
  return JSON.stringify({ layout: state.layout, desks: state.desks, roomParams: state.roomParams, origin: state.origin });
}

/** Aktuellen Stand (oder eine vorab erstellte Momentaufnahme) ablegen;
 *  identische Folgezustände werden nicht doppelt gespeichert. */
export function pushUndo(snapshot = snapshotState()) {
  if (state.undoStack[state.undoStack.length - 1] === snapshot) return;
  state.undoStack.push(snapshot);
  if (state.undoStack.length > UNDO_LIMIT) state.undoStack.shift();
  updateUndoButton();
}

/** Letzten Schritt verwerfen, wenn seitdem nichts geändert wurde (Klick auf
 *  einen Griff ohne Ziehen) – sonst bliebe "Rückgängig" einmal wirkungslos. */
export function dropUnchangedUndo() {
  if (state.undoStack[state.undoStack.length - 1] !== snapshotState()) return;
  state.undoStack.pop();
  updateUndoButton();
}

export function undo() {
  if (!state.undoStack.length) return;
  const restored = JSON.parse(state.undoStack.pop());
  state.layout = restored.layout;
  state.desks = restored.desks;
  state.roomParams = restored.roomParams;
  // Seitdem beim Speichern verschoben: Bild trotzdem stehen lassen
  moveOrigin(restored.origin.x - state.origin.x, restored.origin.y - state.origin.y);
  // Auswahl, Wand-/Eckfelder und Kontextmenü verweisen auf die alten Objekte
  resetTransientUi();
  markDirty();
  render();
  renderProps();
  renderRoomParams();
  updateUndoButton();
  announce(t("Rückgängig gemacht."));
  refocus("#editor-svg");  // der Knopf ist nach dem letzten Schritt gesperrt
}

export function updateUndoButton() {
  const button = el("undo-btn");
  if (button) button.disabled = state.undoStack.length === 0;
}

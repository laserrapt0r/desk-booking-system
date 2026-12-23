/* Auswahl, Mehrfachauswahl und Löschen. */
import { showStatus } from "../common.js";
import { t } from "../i18n.js";
import { desksInRoom } from "./placement.js";
import { hideContextMenu, hideRotateIndicator, hideWallEditor } from "./popups.js";
import { renderProps } from "./props-panel.js";
import { focusItem, focusedItem, render } from "./render.js";
import { announce, markDirty, state, status } from "./state.js";
import { pushUndo } from "./undo.js";

// Feld im Eigenschaften-Panel mit begonnener, noch nicht übernommener Eingabe
let pendingInput = null;

/** Eingaben im Panel verfolgen (einmalig beim Start aufrufen). */
export function trackPropEdits(panel) {
  panel.addEventListener("input", (event) => { pendingInput = event.target; });
  panel.addEventListener("change", () => { pendingInput = null; }, true);
}

/** Steht im Panel eine Eingabe, die noch nicht übernommen ist? */
export const hasPendingPropEdit = () => Boolean(pendingInput?.isConnected);

/** Noch nicht übernommene Eingabe im Eigenschaften-Panel anwenden, bevor das
 *  Panel neu aufgebaut wird: Beim Klick auf ein anderes Objekt feuert dessen
 *  pointerdown VOR dem blur/change des Eingabefelds – ohne diesen Flush ginge
 *  der eingegebene Wert (z. B. ein Tischname) verloren. Bloß fokussierte Felder
 *  bleiben unberührt: sonst entstünden Änderungen durch Runden der Anzeige. */
export function flushPendingPropEdit() {
  const input = pendingInput;
  pendingInput = null;
  if (input && input === document.activeElement) {
    input.dispatchEvent(new Event("change", { bubbles: false }));
  }
}

/** Mehrfachauswahl per Strg+Klick: Objekt hinzufügen bzw. wieder abwählen. */
export function toggleMultiSelect(entry) {
  flushPendingPropEdit();
  if (!state.multiSelection.length && state.selected?.ref === entry.ref) {
    select(null);
    return;
  }
  const index = state.multiSelection.findIndex((s) => s.ref === entry.ref);
  if (index >= 0) {
    state.multiSelection.splice(index, 1);
  } else {
    if (!state.multiSelection.length && state.selected?.ref && state.selected.ref !== entry.ref) {
      state.multiSelection.push(state.selected);  // bisherige Einzelauswahl übernehmen
    }
    state.multiSelection.push(entry);
  }
  if (state.multiSelection.length <= 1) {
    const only = state.multiSelection[0] || entry;
    state.multiSelection = [];
    select(only);
    return;
  }
  // Bezugsobjekt ist das zuletzt gewählte; wird es abgewählt, das zuletzt gewählte der übrigen
  announce(t("{n} Objekte ausgewählt", { n: state.multiSelection.length }));
  if (index < 0) state.selected = entry;
  else if (state.selected?.ref === entry.ref) state.selected = state.multiSelection.at(-1);
  state.selectedCorridorVertex = null;
  state.selectedWallIndex = null;
  hideWallEditor();
  render();
  renderProps();
}

export function select(sel) {
  flushPendingPropEdit();
  state.multiSelection = [];
  // Eckpunkt-/Wand-Merker zurücksetzen, wenn ein anderes Element gewählt wird
  if (!sel || sel.ref !== state.selected?.ref) {
    state.selectedCorridorVertex = null;
    state.selectedWallIndex = null;
    hideWallEditor();
  }
  state.selected = sel;
  // Nach Strg+D o. Ä. ist ein anderes Objekt gewählt als das angesteuerte: Tasten wirken auf beide gleich
  const follow = sel && focusedItem();
  render();
  renderProps();
  if (follow) focusItem(sel.ref);
}

/** Mehrere Objekte gemeinsam auswählen (z. B. eine eingefügte Kopie). */
export function selectMany(entries) {
  select(entries[0]);
  if (entries.length < 2) return;
  state.multiSelection = [...entries];
  render();
  renderProps();
}

/** Flüchtige Bedienelemente und Auswahl zurücksetzen. Nötig, sobald die
 *  Objekte ausgetauscht werden (Undo, Laden, Löschen): Auswahl, Wandlängen-
 *  und Eckwinkel-Feld sowie Kontextmenü verwiesen sonst auf alte Objekte. */
export function resetTransientUi() {
  state.selected = null;
  state.multiSelection = [];
  state.selectedCorridorVertex = null;
  state.selectedWallIndex = null;
  hideWallEditor();  // inkl. Eckwinkel-Feld
  hideRotateIndicator();
  hideContextMenu();
}

/** Belegt ein zu löschendes Zimmer noch aktive Tische, die NICHT mitgelöscht
 *  werden? (gleiche Polygon-Prüfung wie bei der Platzierung) */
function roomHasRemainingDesks(roomEl, deletedRefs) {
  return desksInRoom(roomEl).some((d) => d.is_active !== false && !deletedRefs.has(d));
}

export function deleteSelected() {
  if (state.multiSelection.length > 1) {
    if (!confirm(t("{n} ausgewählte Objekte löschen?", { n: state.multiSelection.length }))) return;
    const refs = new Set(state.multiSelection.map((s) => s.ref));
    for (const s of state.multiSelection) {
      if (s.ref.type === "room" && roomHasRemainingDesks(s.ref, refs)) {
        showStatus(status(), t("In einem der Zimmer stehen noch Schreibtische. Bitte zuerst verschieben oder löschen."), "error");
        return;
      }
    }
    pushUndo();
    state.desks = state.desks.filter((d) => !refs.has(d));
    state.layout.elements = state.layout.elements.filter((e) => !refs.has(e));
    markDirty();
    resetTransientUi();
    select(null);
    announce(t("Objekt gelöscht."));
    return;
  }
  if (!state.selected) return;
  const item = state.selected.ref;
  if (state.selected.kind === "desk") {
    if (!confirm(t("Schreibtisch '{name}' entfernen?", { name: item.name }))) return;
    pushUndo();
    state.desks = state.desks.filter((d) => d !== item);
  } else {
    if (item.type === "room" && roomHasRemainingDesks(item, new Set([item]))) {
      showStatus(status(), t("In diesem Zimmer stehen noch Schreibtische. Bitte zuerst verschieben oder löschen."), "error");
      return;
    }
    pushUndo();
    state.layout.elements = state.layout.elements.filter((e) => e !== item);
  }
  markDirty();
  resetTransientUi();
  select(null);
  announce(t("Objekt gelöscht."));
}

/* Grafischer Raumeditor – Einstiegspunkt.

   Funktionen:
   - Freie Grundfläche: Objekte lassen sich in alle Richtungen platzieren; die
     dargestellte Fläche wächst und schrumpft automatisch mit dem Inhalt
   - Navigation: Zoom mit dem Mausrad (um den Mauszeiger), Verschieben der Ansicht
     mit der mittleren Maustaste, Zoom-Schaltflächen (+/−/Einpassen)
   - Zimmer (Räume) mit Wänden; Wandlängen numerisch UND durch Ziehen der Wandlinien
     einstellbar (Snap-in: 1-cm-Raster + Kanten anderer Zimmer)
   - Drag & Drop; Rotationsgriff (15°-Raster) und Größen-Ziehgriff an jedem drehbaren
     Objekt; Flure (Gänge) als Viereck-Abschnitte mit Eck- und Kantengriffen
   - Platzierungsregeln: Schreibtische nur in Zimmern; Einrichtung (Tische, Schränke,
     Spinde) ohne Überlappung – ungültige Lagen werden rot markiert und zurückgesetzt
   - Entf-Taste löscht das ausgewählte Objekt; Undo mit Strg+Z oder Schaltfläche

   Module: state (Zustand), undo, placement (Platzierungsregeln), camera,
   snapping (Magnet), corridors, rooms, popups, render, handles, drag,
   selection, group (Duplizieren, Kopieren, Drehen),
   align (Hilfslinien, Ausrichten, Verteilen, Auswahlrahmen), props-panel, objects (Hinzufügen), persistence (Laden/Speichern).
   Maßstab: 1 m = 100 px. Eigenschaften-Panel arbeitet in Metern. */
import { initAdmin } from "../admin-common.js";
import { api, setUnsavedWorkCheck } from "../api.js";
import { clearStatus, el, showStatus } from "../common.js";
import { loadCustomTypes } from "../custom-types.js";
import { t } from "../i18n.js";
import { setupAlignActions } from "./align.js";
import { currentViewAngle, setupNavigation } from "./camera.js";
import { applyMultiDelta, carriedContents, carryFrom, moveItem, positionSnapshot } from "./drag.js";
import { copySelection, duplicateSelection, pasteClipboard, setupGroupActions } from "./group.js";
import { setupPalette } from "./palette.js";
import { isMisplaced, markPlacement } from "./placement.js";
import { hideWallEditor } from "./popups.js";
import { applyRoom, publish, restorePublished, saveDraft } from "./persistence.js";
import { renderProps } from "./props-panel.js";
import { focusItem, focusedItem, itemPosition, render } from "./render.js";
import { deleteSelected, hasPendingPropEdit, select, trackPropEdits } from "./selection.js";
import { GRID, announce, markDirty, state, status } from "./state.js";
import { pushUndo, snapshotState, undo } from "./undo.js";

/** Gehören Tasten gerade einem Eingabefeld? Kontrollkästchen und Farbfelder kennen weder Entf noch Strg+Z. */
export const isEditingText = () => Boolean(document.activeElement?.matches(
  "input:not([type=checkbox], [type=color]), textarea, select"));

// Pfeiltasten: Schritte kurz hintereinander (gehaltene Taste) bilden EINEN
// Undo-Schritt; Tastendrücke ohne Wirkung (ungültige Lage) keinen.
const NUDGE_UNDO_WINDOW_MS = 500;
let lastNudgeAt = 0;
let nudgeBlocked = false;  // Hinweis auf einen abgelehnten Schritt steht noch da
let lastNudgeUndo = null;  // Undo-Eintrag der laufenden Pfeiltasten-Serie
let nudgeSeries = null;    // { refs, contents }: mitgenommener Zimmerinhalt, einmal je Serie bestimmt

// Rest zwischen exakter und auf 1 cm gerundeter Lage: Bei schräger Ansicht addierten sich
// sonst die Rundungen aller Schritte, und das Objekt liefe in eine falsche Richtung.
// Gilt, solange Auswahl, Ansichtswinkel und Bearbeitungsstand unverändert sind.
let nudgeRest = null;      // { refs, angle, after, x, y }

/** Auswahl per Tastatur um den exakten Schritt (stepX, stepY) verschieben
 *  (einzeln oder als Mehrfachauswahl); gerundet wird erst die Ziellage. */
function nudgeSelection(stepX, stepY) {
  const before = snapshotState();
  const now = Date.now();
  const multi = state.multiSelection.length > 1;
  const refs = multi ? state.multiSelection.map((s) => s.ref) : [state.selected.ref];
  // Serie läuft weiter: kurze Pause, dazwischen nichts anderes bearbeitet, gleiche Auswahl
  const continuing = now - lastNudgeAt <= NUDGE_UNDO_WINDOW_MS
    && state.undoStack.at(-1) === lastNudgeUndo
    && nudgeSeries && nudgeSeries.refs.length === refs.length
    && nudgeSeries.refs.every((r, i) => r === refs[i]);
  const angle = currentViewAngle();
  const carryOver = nudgeRest && Math.abs(nudgeRest.angle - angle) < 1e-6 && nudgeRest.after === before
    && nudgeRest.refs.length === refs.length && nudgeRest.refs.every((r, i) => r === refs[i]);
  const exactX = stepX + (carryOver ? nudgeRest.x : 0);
  const exactY = stepY + (carryOver ? nudgeRest.y : 0);
  const dx = Math.round(exactX);
  const dy = Math.round(exactY);
  if (!continuing) {
    // Mitzunehmenden Inhalt EINMAL zu Serienbeginn bestimmen – sonst sammelt ein
    // Zimmer unterwegs fremde Objekte ein, über die es geschoben wird
    nudgeSeries = { refs, contents: carriedContents(refs, new Set(refs)).map((c) => c.ref) };
  }
  if (multi) {
    // Mehrfachauswahl gemeinsam verschieben; ungültig => Schritt verwerfen
    const starts = state.multiSelection.map((s) => positionSnapshot(s.ref));
    const carry = carryFrom(nudgeSeries.contents);
    const entries = state.multiSelection;
    if (!applyMultiDelta(entries, starts, dx, dy, carry)) applyMultiDelta(entries, starts, 0, 0, carry);
    for (const s of state.multiSelection) markPlacement(s.ref);
  } else {
    moveItem(state.selected.ref, state.selected.kind, dx, dy, nudgeSeries.contents);
  }
  const after = snapshotState();
  // Abgelehnter Schritt (ungültige Lage): bisherigen Rest behalten
  if (after !== before || (!dx && !dy)) nudgeRest = { refs, angle, after, x: exactX - dx, y: exactY - dy };
  if (after === before) {  // nichts bewegt: kein Undo-Eintrag
    if (dx || dy) {
      showStatus(status(), t("Hier geht es nicht weiter: Tische müssen in einem Zimmer liegen und dürfen andere Einrichtung nicht überlappen."), "error");
      nudgeBlocked = true;
    }
    return;
  }
  if (nudgeBlocked) clearStatus(status());
  nudgeBlocked = false;
  if (!continuing) {
    pushUndo(before);
    lastNudgeUndo = state.undoStack.at(-1);
  }
  lastNudgeAt = now;
  markDirty(); render(); renderProps(false);
  announce(itemPosition(state.selected.ref) + (refs.some(isMisplaced) ? `, ${t("ungültige Lage")}` : ""));
}

export async function init() {
  // Abgelaufene Sitzung bei ungespeicherten Änderungen: Meldung statt Umleitung
  setUnsavedWorkCheck(() => state.dirty);
  await initAdmin("raeume", "admin.rooms");
  state.roomId = Number(new URLSearchParams(location.search).get("id"));
  if (!state.roomId) {
    showStatus(status(), t("Kein Bereich angegeben. Bitte über die Raumliste öffnen."), "error");
    return;
  }
  // Eigener Endpunkt mit Recht admin.rooms (Parameter + Editor-Einstellungen),
  // damit auch reine Raum-Admins ohne admin.settings den Editor nutzen können
  const [config] = await Promise.all([api("/api/admin/editor-config"), loadCustomTypes()]);
  state.paramDefs = config.parameters;
  state.adminSettings = config.settings;

  setupPalette();  // vor dem Kontextmenü, das seine Einträge daraus ableitet
  setupNavigation();
  setupGroupActions();
  setupAlignActions();
  trackPropEdits(el("props-panel"));
  trackPropEdits(el("room-params"));
  applyRoom(await api(`/api/admin/rooms/${state.roomId}`));

  el("draft-btn").addEventListener("click", () => saveDraft());
  el("publish-btn").addEventListener("click", () => publish());
  el("restore-btn").addEventListener("click", () => restorePublished());
  el("undo-btn").addEventListener("click", undo);
  el("discard-btn").addEventListener("click", () => {
    if (state.dirty && !confirm(t("Alle nicht gespeicherten Änderungen verwerfen?"))) return;
    state.dirty = false;  // beforeunload-Nachfrage unterdrücken – Verwerfen ist gewollt
    location.href = "/admin/raeume.html";
  });

  // Esc in den Eigenschaften führt zurück zum gewählten Objekt
  el("props-panel").addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !state.selected) return;
    event.stopPropagation();
    document.activeElement.blur();  // übernimmt die Eingabe im Feld und zeichnet den Plan ggf. neu
    focusItem(state.selected.ref);
  });

  // Ein Klick in den Plan beendet die Eingabe in einem Feld (und übernimmt sie) – sonst
  // gingen Entf und Pfeiltasten weiter an das Feld statt an das gewählte Objekt
  const svg = el("editor-svg");
  svg.addEventListener("pointerdown", (event) => {
    const before = state.changeSeq;
    const handle = [...svg.querySelectorAll(".handle")].indexOf(event.target);
    if (document.activeElement?.matches("input, textarea, select")) document.activeElement.blur();
    state.selectedWallIndex = null;
    hideWallEditor();  // ein Klick auf eine Wand öffnet das Längenfeld neu
    if (handle < 0 || state.changeSeq === before) return;
    // Die Eingabe hat das Objekt geändert und neu gezeichnet: Der angefasste Griff kennt noch
    // die alte Form – der gleiche Griff der neuen übernimmt
    event.stopPropagation();
    event.preventDefault();
    svg.querySelectorAll(".handle")[handle]?.dispatchEvent(new PointerEvent("pointerdown", event));
  }, true);

  window.addEventListener("keydown", (event) => {
    if (state.drags) {  // mitten im Zug würde ein Befehl die Auswahl unter dem Zeiger austauschen
      event.preventDefault();
      return;
    }
    if (state.saving || isEditingText()) return;
    if (event.key === "Escape" && state.selected) {
      select(null);
      return;
    }
    // Ein anderes als das gewählte Objekt ist angesteuert: Tasten träfen sonst eines, das man nicht meint
    const focused = focusedItem();
    const foreign = focused && focused !== state.selected?.ref && !state.multiSelection.some((s) => s.ref === focused);
    // Pfeiltasten verschieben das ausgewählte Objekt (0,1 m; Shift: 0,01 m) –
    // unabhängig vom Fokus, damit die Seite nicht scrollt
    const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (arrows[event.key] && state.selected && !foreign) {
      event.preventDefault();
      const step = event.shiftKey ? 1 : GRID;
      // Bildschirm-Richtung in Welt-Koordinaten drehen: bei gedrehter Ansicht
      // soll "Pfeil rechts" das Objekt nach rechts IM BILD verschieben
      const [sx, sy] = arrows[event.key];
      const rad = (-currentViewAngle() * Math.PI) / 180;
      const cos = Math.cos(rad);
      const sin = Math.sin(rad);
      nudgeSelection((sx * cos - sy * sin) * step, (sx * sin + sy * cos) * step);
      return;
    }
    if (event.key === "Delete") {
      event.preventDefault();
      if (!foreign) deleteSelected();
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
      event.preventDefault();
      undo();
    } else if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey) {
      // Markierten Text der Seite weiterhin normal kopieren lassen
      const action = { d: duplicateSelection, v: pasteClipboard,
        c: String(window.getSelection()) ? null : copySelection }[event.key.toLowerCase()];
      if (!action || (event.key.toLowerCase() !== "v" && (!state.selected || foreign))) return;
      event.preventDefault();
      if (!event.repeat) action();
    }
  });

  window.addEventListener("beforeunload", (event) => {
    if (state.dirty || hasPendingPropEdit()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
}

init().catch((err) => showStatus(status(), err.message, "error"));

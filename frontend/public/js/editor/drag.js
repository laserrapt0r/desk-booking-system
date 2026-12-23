/* Ziehen & Verschieben: Drag-Infrastruktur (Pointer-Events), Verschieben
   einzelner Objekte und der Mehrfachauswahl, Größenänderung mit Anker. */
import { roomCorners } from "../geometry.js";
import { FREE_LABEL_TYPES } from "../object-types.js";
import { alignSnap, isAlignable } from "./align.js";
import { snapToleranceWorld, svgPoint } from "./camera.js";
import { syncCorridorBBox } from "./corridors.js";
import { markPlacement, placementValid, roomContents, syncRoomBBox } from "./placement.js";
import { renderProps } from "./props-panel.js";
import { render } from "./render.js";
import { shiftRoomLabel } from "./rooms.js";
import { flushPendingPropEdit, select, toggleMultiSelect } from "./selection.js";
import { flushSnapDelta, flushSnapTargets, roomSnapDelta, snapOpeningToWall, wallSnapDelta } from "./snapping.js";
import { markDirty, snap, state } from "./state.js";
import { dropUnchangedUndo, pushUndo } from "./undo.js";

const CLICK_TOLERANCE = 3;  // Bildschirm-px: weniger Bewegung ist ein Klick, kein Ziehen

/** Zieh-Vorgang: onMove(pos, evt) höchstens einmal je Bildschirmbild
 *  (requestAnimationFrame) – Zeiger-Ereignisse kommen oft schneller, als der
 *  Plan neu gezeichnet werden kann. Beim Loslassen wird die letzte Position
 *  noch angewendet. Ein abgebrochener Zeiger (pointercancel, z. B. durch
 *  Touch-Gesten oder Fokuswechsel) beendet den Vorgang wie ein Loslassen,
 *  damit keine Listener hängen bleiben und ungültige Lagen zurückgesetzt
 *  werden. */
export function startDrag(event, onMove, onEnd) {
  event.preventDefault();
  event.stopPropagation();
  const pointerId = event.pointerId;
  let moved = false;
  let pending = null;
  let frame = 0;
  const flush = () => {
    frame = 0;
    if (!pending) return;
    const evt = pending;
    pending = null;
    onMove(svgPoint(evt), evt);
  };
  const move = (evt) => {
    if (pointerId != null && evt.pointerId !== pointerId) return;
    // Zittern beim Klicken verschiebt nichts (sonst zöge der Magnet das Objekt weg)
    moved ||= Math.hypot(evt.clientX - event.clientX, evt.clientY - event.clientY) >= CLICK_TOLERANCE;
    if (!moved) return;
    pending = evt;
    if (!frame) frame = requestAnimationFrame(flush);
  };
  const finish = (evt) => {
    if (pointerId != null && evt.pointerId !== pointerId) return;
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", finish);
    window.removeEventListener("pointercancel", finish);
    state.drags -= 1;
    if (frame) cancelAnimationFrame(frame);
    flush();
    if (state.guides.length) {
      state.guides = [];
      render();
    }
    if (onEnd) onEnd();
    dropUnchangedUndo();  // bloßer Klick: kein wirkungsloser Schritt für "Rückgängig"
  };
  state.drags += 1;
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", finish);
  window.addEventListener("pointercancel", finish);
}

/** Inhalt der Zimmer merken, damit er beim Verschieben mitwandert. */
export function carriedContents(roomItems, exclude = new Set()) {
  const seen = new Set();
  const carry = [];
  for (const roomEl of roomItems) {
    if (roomEl.type !== "room") continue;
    for (const ref of roomContents(roomEl)) {
      if (exclude.has(ref) || seen.has(ref)) continue;
      seen.add(ref);
      carry.push({ ref, start: positionSnapshot(ref) });
    }
  }
  return carry;
}

/** Mitnahme-Liste aus Objekten mit ihrer aktuellen Lage. */
export function carryFrom(refs) {
  return refs.map((ref) => ({ ref, start: positionSnapshot(ref) }));
}

/** Mitgenommene Objekte verschieben und ihre Lage prüfen: ungültige (z. B. auf
 *  einem fremden Tisch oder außerhalb jedes Zimmers) werden markiert. */
export function applyCarry(carry, dx, dy) {
  for (const c of carry) applySnapshotDelta(c.ref, c.start, dx, dy);
  for (const { ref } of carry) markPlacement(ref);
}

export function enableMoveDrag(shape, item, kind) {
  shape.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return; // mittlere Taste = Ansicht verschieben
    if (event.ctrlKey || event.metaKey) {
      // Strg+Klick (macOS: Cmd): Objekt zur Mehrfachauswahl hinzufügen
      // bzw. wieder abwählen
      event.preventDefault();
      toggleMultiSelect({ kind, ref: item });
      return;
    }
    // Shift: Klick OHNE Bewegung = Mehrfachauswahl an/abwählen;
    // Shift+ZIEHEN = verschieben mit ausgeschaltetem Magneten
    const shiftClick = event.shiftKey;
    if (state.multiSelection.length > 1 && state.multiSelection.some((s) => s.ref === item)) {
      // Klick auf ein Objekt der Mehrfachauswahl: ALLE gemeinsam verschieben
      pushUndo();
      const origin = svgPoint(event);
      const entries = [...state.multiSelection];
      const starts = entries.map((s) => positionSnapshot(s.ref));
      // Der Inhalt mitgezogener Zimmer wandert mit (sofern nicht selbst gewählt)
      const carry = carriedContents(entries.map((s) => s.ref), new Set(entries.map((s) => s.ref)));
      let lastValid = { dx: 0, dy: 0 };
      let dragMoved = false;
      // Die Gruppe richtet sich mit dem angefassten Objekt aus – nur reine Möbelgruppen:
      // Bauteile haben eigene Magnete und bleiben auf dem 1-cm-Raster
      const magnetic = entries.every((s) => isAlignable(s.ref));
      const itemStart = { x: item.x, y: item.y };
      const together = new Set(entries.map((s) => s.ref));
      startDrag(event, (pos, evt) => {
        let dx = snap(pos.x - origin.x);
        let dy = snap(pos.y - origin.y);
        if (dx || dy) dragMoved = true;
        const aligned = magnetic && dragMoved && !evt?.shiftKey
          ? alignSnap(item, itemStart.x + dx, itemStart.y + dy, together) : null;
        state.guides = aligned?.guides ?? [];
        if (aligned) {
          dx = aligned.x - itemStart.x;
          dy = aligned.y - itemStart.y;
        }
        if (applyMultiDelta(entries, starts, dx, dy, carry)) lastValid = { dx, dy };
        markDirty(); render(); renderProps(false);
      }, () => {
        if (shiftClick && !dragMoved) {
          // Umschalt+Klick ohne Bewegung: Objekt aus der Auswahl nehmen
          toggleMultiSelect({ kind, ref: item });
          return;
        }
        if (!dragMoved) state.selected = { kind, ref: item };  // Klick: neues Bezugsobjekt zum Ausrichten
        if (entries.some((s) => s.ref._invalid)) {
          applyMultiDelta(entries, starts, lastValid.dx, lastValid.dy, carry);
        }
        for (const s of entries) markPlacement(s.ref);
        render(); renderProps(!dragMoved);
      });
      return;
    }
    if (shiftClick) {
      // Umschalt: Auswahl unverändert lassen – ein Klick ohne Bewegung wählt
      // beim Loslassen an/ab, Ziehen verschiebt ohne Magnet
      flushPendingPropEdit();
    } else {
      select({ kind, ref: item });
    }
    pushUndo();
    let dragMoved = false;
    const shiftClickEnd = () => {
      if (shiftClick && !dragMoved) toggleMultiSelect({ kind, ref: item });
    };
    const origin = svgPoint(event);
    if (item.type === "corridor" && item.corners?.length) {
      // Viereck-Gangabschnitte: alle Ecken gemeinsam verschieben,
      // bündig-magnetisch an anderen Gangabschnitten und Wänden
      const startCorners = item.corners.map((p) => ({ ...p }));
      startDrag(event, (pos, evt) => {
        const dx = snap(pos.x - origin.x);
        const dy = snap(pos.y - origin.y);
        let cand = startCorners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
        const candSegs = cand.map((p, k) => [p, cand[(k + 1) % cand.length]]);
        // Shift gedrückt = Magnet aus (bewusst versatzt platzieren)
        const flush = evt?.shiftKey ? null : flushSnapDelta(cand, flushSnapTargets(item, "outline"),
          snapToleranceWorld(14), snapToleranceWorld(9), candSegs);
        if (flush) {
          cand = cand.map((p) => ({
            x: Math.round(p.x + flush.dx),
            y: Math.round(p.y + flush.dy),
          }));
        }
        if (dx || dy) dragMoved = true;
        item.corners = cand;
        syncCorridorBBox(item);
        markDirty(); render(); renderProps(false);
      }, shiftClickEnd);
      return;
    }
    if ((item.type === "corridor" || item.type === "room") && item.points?.length) {
      // Polylinien-Flure und Polygon-Zimmer: alle Punkte gemeinsam verschieben
      const startPoints = item.points.map((p) => ({ ...p }));
      const startLabel = { x: item.label_x, y: item.label_y };
      const carry = carriedContents([item]);
      startDrag(event, (pos, evt) => {
        let dx = snap(pos.x - origin.x);
        let dy = snap(pos.y - origin.y);
        if (item.type === "room" && !evt?.shiftKey) {
          const cand = startPoints.map((p) => ({ x: p.x + dx, y: p.y + dy }));
          const flush = roomSnapDelta(item, cand, carry.map((c) => c.ref));
          if (flush) {
            dx = Math.round(dx + flush.dx);
            dy = Math.round(dy + flush.dy);
          }
        }
        if (dx || dy) dragMoved = true;
        item.points = startPoints.map((p) => ({ x: p.x + dx, y: p.y + dy }));
        if (item.type === "room" && startLabel.x != null && startLabel.y != null) {
          item.label_x = startLabel.x + dx;
          item.label_y = startLabel.y + dy;
        }
        if (item.type === "room") syncRoomBBox(item);
        applyCarry(carry, dx, dy);
        markDirty(); render(); renderProps(false);
      }, shiftClickEnd);
      return;
    }
    const start = { x: item.x, y: item.y };
    const startLabel = { x: item.label_x, y: item.label_y };
    const applyLabel = () => {
      if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
          && startLabel.x != null && startLabel.y != null) {
        item.label_x = startLabel.x + (item.x - start.x);
        item.label_y = startLabel.y + (item.y - start.y);
      }
    };
    const carry = carriedContents([item]);  // nur bei Zimmern nicht leer
    let lastValid = { x: item.x, y: item.y };
    let magnetOff = false;  // Shift beim letzten Move gedrückt (auch fürs Tür-Docking)
    startDrag(event, (pos, evt) => {
      magnetOff = Boolean(evt?.shiftKey);
      const candidate = { ...item };
      candidate.x = snap(start.x + pos.x - origin.x);
      candidate.y = snap(start.y + pos.y - origin.y);
      // Wände rasten bündig an anderen Wänden/Zimmerwänden ein (Endpunkt-Magnet)
      // – mit gedrückter Shift-Taste ist der Magnet aus
      if (item.type === "wall" && !magnetOff) {
        const flush = wallSnapDelta(item, candidate.x, candidate.y);
        if (flush) {
          candidate.x = Math.round(candidate.x + flush.dx);
          candidate.y = Math.round(candidate.y + flush.dy);
        }
      }
      // Zimmer: an andere Zimmer (Wände überlagern sich), Wände und Gangkanten
      if (item.type === "room" && !magnetOff) {
        const shifted = roomCorners(item).map((p) => ({
          x: p.x + candidate.x - item.x,
          y: p.y + candidate.y - item.y,
        }));
        const flush = roomSnapDelta(item, shifted, carry.map((c) => c.ref));
        if (flush) {
          candidate.x = Math.round(candidate.x + flush.dx);
          candidate.y = Math.round(candidate.y + flush.dy);
        }
      }
      // Möbel: auf gleicher Höhe mit Nachbarn, an der Wand oder mittig im Zimmer
      const dragged = candidate.x !== start.x || candidate.y !== start.y;
      const aligned = isAlignable(item) && dragged && !magnetOff
        ? alignSnap(item, candidate.x, candidate.y, new Set([item])) : null;
      state.guides = aligned?.guides ?? [];
      if (aligned) Object.assign(candidate, { x: aligned.x, y: aligned.y });
      if (dragged) dragMoved = true;
      const valid = placementValid(candidate, kind, item);
      if (valid) lastValid = { x: candidate.x, y: candidate.y };
      // Auch ungültige Positionen anzeigen (rot markiert), beim Loslassen zurücksetzen
      item.x = candidate.x;
      item.y = candidate.y;
      applyLabel();
      applyCarry(carry, item.x - start.x, item.y - start.y);
      item._invalid = !valid;
      markDirty(); render(); renderProps(false);
    }, () => {
      if (shiftClick && !dragMoved) {
        markPlacement(item);
        shiftClickEnd();
        return;
      }
      if (item._invalid) {
        item.x = lastValid.x;
        item.y = lastValid.y;
        applyLabel();
        applyCarry(carry, item.x - start.x, item.y - start.y);
      }
      markPlacement(item);
      // Türen und Fenster docken an der nächstgelegenen Wand an
      // (Dicke, Ausrichtung, deckend) – nicht bei gedrückter Shift-Taste
      if (dragMoved && !magnetOff && (item.type === "door" || item.type === "window")
          && snapOpeningToWall(item)) {
        markDirty();
      }
      render(); renderProps(false);
    });
  });
}

/** Objekt um (dx, dy) verschieben (Pfeiltasten). Zimmer nehmen ihren Inhalt
 *  mit – carryRefs: feste Liste je Pfeiltasten-Serie, damit ein Zimmer
 *  unterwegs keine fremden Objekte „einsammelt“. Liefert false, wenn die
 *  Zielposition ungültig ist. */
export function moveItem(item, kind, dx, dy, carryRefs = null) {
  if (item.type === "corridor" && item.corners?.length) {
    item.corners = item.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    syncCorridorBBox(item);
    markDirty(); render(); renderProps(false);
    return true;
  }
  const carry = carryRefs ? carryFrom(carryRefs) : carriedContents([item]);
  if ((item.type === "corridor" || item.type === "room") && item.points?.length) {
    item.points = item.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    shiftRoomLabel(item, dx, dy);
    if (item.type === "room") syncRoomBBox(item);
    applyCarry(carry, dx, dy);
    markDirty(); render(); renderProps(false);
    return true;
  }
  const candidate = { ...item, x: item.x + dx, y: item.y + dy };
  if (!placementValid(candidate, kind, item)) return false;
  item.x = candidate.x;
  item.y = candidate.y;
  shiftRoomLabel(item, dx, dy);
  applyCarry(carry, dx, dy);
  markDirty(); render(); renderProps(false);
  return true;
}

/** Größe ändern, ohne dass sich das Objekt verschiebt: Da Objekte um ihren
 *  Mittelpunkt rotieren, würde eine bloße w/h-Änderung rotierte Elemente
 *  (z. B. gedrehte Wände) seitlich versetzen. Hier bleibt stattdessen die
 *  (in Objektrichtung) obere linke Ecke an Ort und Stelle. */
export function resizeKeepingAnchor(c, newW, newH) {
  const rad = (((c.rotation || 0) % 360) * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const cx = c.x + c.w / 2;
  const cy = c.y + c.h / 2;
  // Weltposition der lokalen oberen linken Ecke (Anker)
  const ax = cx + (-c.w / 2) * cos - (-c.h / 2) * sin;
  const ay = cy + (-c.w / 2) * sin + (-c.h / 2) * cos;
  const ncx = ax + (newW / 2) * cos - (newH / 2) * sin;
  const ncy = ay + (newW / 2) * sin + (newH / 2) * cos;
  c.w = newW;
  c.h = newH;
  c.x = Math.round(ncx - newW / 2);
  c.y = Math.round(ncy - newH / 2);
}

/** Positions-Momentaufnahme eines Objekts (für gemeinsames Verschieben). */
export function positionSnapshot(item) {
  // Wichtig: .length prüfen – geladene Layouts enthalten für JEDES Element
  // leere points-/corners-Listen (Schema-Default des Backends); ein leeres
  // Array ist truthy und führte sonst in den falschen Verschiebe-Zweig
  // (syncCorridorBBox über null Ecken ergab Infinity/NaN – Objekt verschwand)
  return {
    x: item.x, y: item.y,
    points: item.points?.length ? item.points.map((p) => ({ ...p })) : null,
    corners: item.corners?.length ? item.corners.map((p) => ({ ...p })) : null,
    label: { x: item.label_x, y: item.label_y },
  };
}

/** Verschiebt ein Objekt um (dx, dy) relativ zu seiner Momentaufnahme. */
export function applySnapshotDelta(item, start, dx, dy) {
  if (start.corners?.length) {
    item.corners = start.corners.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    syncCorridorBBox(item);
  } else if (start.points?.length) {
    item.points = start.points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
    if (item.type === "room") syncRoomBBox(item);
  } else {
    item.x = start.x + dx;
    item.y = start.y + dy;
  }
  if ((item.type === "room" || FREE_LABEL_TYPES.has(item.type))
      && start.label.x != null && start.label.y != null) {
    item.label_x = start.label.x + dx;
    item.label_y = start.label.y + dy;
  }
}

/** Verschiebt mehrere Objekte gemeinsam; ungültige Positionen (z. B. Tisch
 *  außerhalb eines Zimmers) werden rot markiert und nur als Ganzes übernommen. */
export function applyMultiDelta(entries, starts, dx, dy, carry = []) {
  entries.forEach((s, i) => applySnapshotDelta(s.ref, starts[i], dx, dy));
  applyCarry(carry, dx, dy);
  let valid = true;
  for (const s of entries) {
    const ok = placementValid(s.ref, s.kind, s.ref);
    s.ref._invalid = !ok;
    if (!ok) valid = false;
  }
  return valid;
}

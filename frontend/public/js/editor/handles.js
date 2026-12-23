/* Auswahl-Griffe (Rotation, Größe, Wände, Ecken, Gang-Kanten) und ihre
   Zieh-Logik. */
import { showStatus } from "../common.js";
import { midPt, movePt, pointInPolygon, polygonSelfIntersects, quadCentroid, roomCorners, roomPolygon, rotatePointAround, rotatedCorners, unitVec } from "../geometry.js";
import { t } from "../i18n.js";
import { FREE_LABEL_TYPES, ROTATABLE_TYPES } from "../object-types.js";
import { ROOM_WALL_STROKE, SVG_NS, elementLabelAnchor, roomLabelAnchor, roomLabelHeight, roomLabelShift } from "../plan-render.js";
import { alignReference } from "./align.js";
import { currentViewAngle, handleRadius, snapToleranceWorld, svgPoint } from "./camera.js";
import { corridorQuad, dragCorridorCorner, syncCorridorBBox } from "./corridors.js";
import { resizeKeepingAnchor, startDrag } from "./drag.js";
import { clearSolvedPlacement, deskCrossesWall, deskOutsideRooms, placementValid, syncRoomBBox } from "./placement.js";
import { cornerEditorInUse, hideCornerEditor, hideRotateIndicator, scheduleCornerEditorHide, showCornerEditor, showRotateIndicator, showWallEditor } from "./popups.js";
import { renderProps } from "./props-panel.js";
import { drawMarker, drawSelOutline, handleCircle, render } from "./render.js";
import { applyFixedCornerAngles, dragRoomCorner, fixedCornerAngle, removeCorner } from "./rooms.js";
import { edgeSnap, flushSnapTargets, roomEdgeTargets } from "./snapping.js";
import { GRID, markDirty, snap, state, status } from "./state.js";
import { dropUnchangedUndo, pushUndo } from "./undo.js";

/** Zimmerform während eines Ecken- oder Wandzugs überwachen: Überschneiden
 *  sich Wände (Ecke über die gegenüberliegende Wand gezogen) oder fallen zwei
 *  Nachbarecken zusammen (Wand mit 0 m), ist die Form ungültig – rot markiert
 *  und beim Loslassen auf die letzte gültige zurück. Ein Rechteck wird für den
 *  Zug zum Polygon; ändert sich nichts (bloßer Klick), bleibt es ein Rechteck. */
function watchRoomShape(item) {
  const original = item.points;
  const wasRectangle = !roomPolygon(item);
  if (wasRectangle) item.points = roomCorners(item);
  const copy = () => item.points.map((p) => ({ ...p }));
  const start = copy();
  // Vorgaben, die schon vor dem Zug nicht stimmten (ältere Pläne), entfallen mit der Änderung
  const angles = item.corner_angles;
  const held = angles && Object.fromEntries(Object.entries(angles).filter(([k]) => fixedCornerAngle(item, Number(k)) !== undefined));
  let lastValid = copy();
  const same = (a, b) => a.x === b.x && a.y === b.y;
  const invalid = (points) => polygonSelfIntersects(points)
    || points.some((p, i) => same(p, points[(i + 1) % points.length]));
  return {
    check() {
      item._invalid = invalid(item.points);
      if (!item._invalid) lastValid = copy();
    },
    /** Liefert, ob zurückgesetzt wurde und ob die Form sich geändert hat. Fest
     *  vorgegebene Eckwinkel gelten auch nach dem Zug; ergäben sie überschnittene
     *  Wände, wird der Zug verworfen. */
    finish() {
      const reverted = Boolean(item._invalid);
      if (reverted) {
        item.points = lastValid;
        syncRoomBBox(item);
      }
      delete item._invalid;
      if (angles && item.points.some((p, i) => !same(p, start[i]))) {
        item.corner_angles = held;
        if (!applyFixedCornerAngles(item) || invalid(item.points)) {
          item.points = start;
          item.corner_angles = angles;
          syncRoomBBox(item);
          showStatus(status(), t("Mit den fest vorgegebenen Winkeln geht diese Zimmerform nicht auf – die Änderung wurde zurückgenommen."), "error");
        }
      }
      const changed = item.points.some((p, i) => !same(p, start[i]));
      if (!changed) {
        // Vieleck: `original` wurde beim Ziehen direkt verändert, `start` nicht
        if (original === undefined) delete item.points;
        else item.points = wasRectangle ? original : start;
        dropUnchangedUndo();
      }
      return { reverted, changed };
    },
  };
}

/** Mauszeiger eines Größengriffs passend zur Richtung auf dem Bildschirm. */
function resizeCursor(degrees) {
  const onScreen = (((degrees + currentViewAngle()) % 180) + 180) % 180;
  return ["ew-resize", "nwse-resize", "ns-resize", "nesw-resize"][Math.round(onScreen / 45) % 4];
}

/** Zimmerecke auf genaue Koordinaten setzen, mit denselben Prüfungen wie beim Ziehen. */
export function moveRoomCorner(item, index, pos) {
  pushUndo();
  const shape = watchRoomShape(item);
  dragRoomCorner(item, index, pos, true);
  shape.check();
  const { reverted } = shape.finish();
  if (reverted) showStatus(status(), t("So würden sich die Wände des Zimmers überschneiden."), "error");
  markDirty(); render();
  renderProps(false);  // nicht neu aufbauen: Das Feld wird gerade verlassen, Fokus oder Klick gingen verloren
}

export function renderHandles(svg) {
  // Tische in ungültiger Lage markieren: mitgenommene (Überlappung) und alle,
  // die in keinem Zimmer mehr liegen – etwa nach dem Umformen eines Zimmers
  for (const ref of [...state.desks, ...state.layout.elements]) clearSolvedPlacement(ref);
  const deskInvalid = (desk) => desk._invalid || deskOutsideRooms(desk);
  const selectedRefs = new Set([state.selected?.ref, ...state.multiSelection.map((e) => e.ref)]);
  for (const desk of state.desks) {
    if (deskInvalid(desk)) {
      if (!selectedRefs.has(desk)) drawSelOutline(svg, desk, true);
    } else if (deskCrossesWall(desk)) {
      drawMarker(svg, rotatedCorners(desk), "overhang-marker");
    }
  }
  for (const element of state.layout.elements) {
    // Mitgenommene Einrichtung in ungültiger Lage; Zimmer mit überschnittenen Wänden
    // (Winkeleingabe, Import) – beides lehnt der Server beim Speichern ab
    const crossed = element.type === "room" && roomPolygon(element) && polygonSelfIntersects(element.points);
    if ((element._invalid || crossed) && !(selectedRefs.has(element) && element._invalid)) {
      drawMarker(svg, element.type === "room" ? roomCorners(element) : rotatedCorners(element), "invalid-marker");
    }
  }
  // Mehrfachauswahl: nur die Umrisse aller gewählten Objekte, keine Griffe
  // (Eigenschaften sind ausgegraut – nur gemeinsames Verschieben ist möglich)
  if (state.multiSelection.length > 1) {
    const reference = alignReference();
    for (const entry of state.multiSelection) {
      drawSelOutline(svg, entry.ref, entry.kind === "desk" ? deskInvalid(entry.ref) : entry.ref._invalid,
        entry.ref === reference);
    }
    return;
  }
  if (!state.selected) return;
  const item = state.selected.ref;
  const kind = state.selected.kind;
  const invalid = kind === "desk" ? deskInvalid(item) : item._invalid;

  // Auswahl-Rahmen als SVG in der Weltgruppe (dreht mit der Ansicht mit –
  // eine CSS-outline wäre bildschirm-achsenparallel und bei Drehung falsch)
  if (kind === "desk" || kind === "element") {
    drawSelOutline(svg, item);
  }

  if (item.type === "corridor" && kind === "element") {
    const quad = corridorQuad(item);
    if (!quad) return;  // Altformat wird beim Laden konvertiert
    // Eck-Griffe: frei ziehbar (auch trapezförmig); rasten magnetisch exakt auf
    // Ecken anderer Gangabschnitte (nahtloses Ankoppeln) sowie an Wänden ein
    quad.forEach((corner, index) => {
      const cls = index === state.selectedCorridorVertex ? "handle vertex selected" : "handle vertex";
      const handle = handleCircle(svg, corner.x, corner.y,
        t("Ecke {n} ziehen (rastet an anderen Gangabschnitten ein) / als Abzweig-Ecke wählen", { n: index + 1 }), cls);
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        state.selectedCorridorVertex = index;  // Ecke merken (für Abzweig)
        startDrag(event, (pos, evt) => {
          dragCorridorCorner(item, index, pos, Boolean(evt?.shiftKey));
          markDirty(); render(); renderProps(false);
        }, () => { render(); renderProps(); });
      });
    });
    // Rotationsgriff ZUERST zeichnen (liegt unter den Kanten-/Eckgriffen):
    // bei schmalen Abschnitten überlappen die Griffe auf dem Bildschirm –
    // die zuletzt gezeichneten Kantengriffe bleiben so greifbar
    // Rotationsgriff: dreht den ganzen Abschnitt um seinen Mittelpunkt (15°-Raster).
    // Bewusst nah am Zentrum platziert (fester Abstand), damit der Griff bei
    // langen Abschnitten nicht weit wegwandert.
    {
      const centroid = quadCentroid(quad);
      // Abstand so wählen, dass der Griff nicht auf dem Kanten- oder Eckgriff
      // liegt, der senkrecht über dem Mittelpunkt sitzt (und von ihm verdeckt
      // wird): mit Abstand unter dem Rand, bei schmalen Abschnitten darüber
      let toRim = Infinity;
      quad.forEach((a, k) => {
        const b = quad[(k + 1) % 4];
        if (a.x === b.x || (a.x - centroid.x) * (b.x - centroid.x) > 0) return;
        const y = a.y + ((centroid.x - a.x) / (b.x - a.x)) * (b.y - a.y);
        if (y < centroid.y) toRim = Math.min(toRim, centroid.y - y);
      });
      const gap = 2 * handleRadius() + 2;
      const radius = !Number.isFinite(toRim) ? 45
        : toRim - gap >= 16 ? Math.min(45, toRim - gap) : toRim + gap;
      const hx = centroid.x;
      const hy = centroid.y - radius;
      const line = document.createElementNS(SVG_NS, "line");
      line.setAttribute("x1", centroid.x); line.setAttribute("y1", centroid.y);
      line.setAttribute("x2", hx); line.setAttribute("y2", hy);
      line.setAttribute("class", "handle-line");
      svg.appendChild(line);
      const rotateHandle = handleCircle(svg, hx, hy, t("Drehen (15°-Schritte; mit Shift/Strg gradgenau)"), "handle rotate");
      rotateHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const startCorners = quad.map((p) => ({ ...p }));
        const startPos = svgPoint(event);
        const startAngle = Math.atan2(startPos.y - centroid.y, startPos.x - centroid.x);
        startDrag(event, (pos, evt) => {
          const degrees = (Math.atan2(pos.y - centroid.y, pos.x - centroid.x) - startAngle) * 180 / Math.PI;
          // Standard: 15°-Schritte; Shift/Strg = gradgenau
          const fine = evt?.shiftKey || evt?.ctrlKey;
          const snappedDeg = fine ? Math.round(degrees) : Math.round(degrees / 15) * 15;
          const snapped = (snappedDeg * Math.PI) / 180;
          const cos = Math.cos(snapped);
          const sin = Math.sin(snapped);
          item.corners = startCorners.map((p) => ({
            x: Math.round(centroid.x + (p.x - centroid.x) * cos - (p.y - centroid.y) * sin),
            y: Math.round(centroid.y + (p.x - centroid.x) * sin + (p.y - centroid.y) * cos),
          }));
          syncCorridorBBox(item);
          showRotateIndicator(pos, snappedDeg);
          markDirty(); render(); renderProps(false);
        }, () => { hideRotateIndicator(); renderProps(); });
      });
    }

    // Kanten-Griffe: jede Seite einzeln senkrecht verschieben (wie Zimmerwände);
    // damit ist die Breite je Abschnitt individuell und einseitig änderbar
    for (let i = 0; i < 4; i += 1) {
      const a = quad[i];
      const b = quad[(i + 1) % 4];
      const mid = midPt(a, b);
      const along = unitVec(b.x - a.x, b.y - a.y);
      let n = { x: -along.y, y: along.x };
      const centroid = quadCentroid(quad);
      if ((mid.x - centroid.x) * n.x + (mid.y - centroid.y) * n.y < 0) n = { x: -n.x, y: -n.y };
      const edgeHandle = handleCircle(svg, mid.x, mid.y,
        t("Diese Seite verschieben (nur diese Kante)"), "handle edge");
      edgeHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const startA = { ...a };
        const startB = { ...b };
        const startMid = { ...mid };
        // Ziele und Fangradius einmal je Drag ermitteln (kein Reflow pro Move)
        const dragTargets = flushSnapTargets(item, "outline");
        const dragTol = snapToleranceWorld(8);
        startDrag(event, (pos, evt) => {
          let dist = snap((pos.x - startMid.x) * n.x + (pos.y - startMid.y) * n.y);
          if (evt?.shiftKey) {
            // Shift gedrückt: Magnet aus, Kante folgt exakt der Maus
            item.corners[i] = movePt(startA, n, dist);
            item.corners[(i + 1) % 4] = movePt(startB, n, dist);
            syncCorridorBBox(item);
            markDirty(); render(); renderProps(false);
            return;
          }
          // Bündig-Magnet: Ecken und Kanten von Zimmern, Wänden (Außenkante)
          // und anderen Gangabschnitten
          const best = edgeSnap(startA, startB, n, dist, dragTargets, dragTol);
          if (best) dist = Math.round(best.t);
          item.corners[i] = movePt(startA, n, dist);
          item.corners[(i + 1) % 4] = movePt(startB, n, dist);
          syncCorridorBBox(item);
          markDirty(); render(); renderProps(false);
        }, () => renderProps());
      });
    }
    return;
  }

  if (item.type === "room" && kind === "element") {
    // Wand-Griffe für ALLE Zimmerformen: Ziehen verschiebt die ganze Wand
    // senkrecht (Größe ändern an der Kante); ein Klick ohne Ziehen wählt die
    // Wand aus und öffnet das Inline-Längenfeld
    const wallCorners = roomCorners(item);
    const centroid = quadCentroid(wallCorners);
    wallCorners.forEach((a, i) => {
      const b = wallCorners[(i + 1) % wallCorners.length];
      const mid = midPt(a, b);
      const along = unitVec(b.x - a.x, b.y - a.y);
      let n = { x: -along.y, y: along.x };
      if ((mid.x - centroid.x) * n.x + (mid.y - centroid.y) * n.y < 0) n = { x: -n.x, y: -n.y };
      // Gewählte Wand hervorheben
      if (i === state.selectedWallIndex) {
        const mark = document.createElementNS(SVG_NS, "line");
        mark.setAttribute("x1", a.x); mark.setAttribute("y1", a.y);
        mark.setAttribute("x2", b.x); mark.setAttribute("y2", b.y);
        mark.setAttribute("class", "wall-selected");
        svg.appendChild(mark);
      }
      const handle = handleCircle(svg, mid.x, mid.y,
        t("Wand senkrecht verschieben / anklicken für Längeneingabe"), "handle edge");
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const shape = watchRoomShape(item);
        const targets = roomEdgeTargets(item);
        const tolerance = snapToleranceWorld(8);
        const startA = { ...item.points[i] };
        const startB = { ...item.points[(i + 1) % item.points.length] };
        const startMid = midPt(startA, startB);
        // Gangkanten schließen am Außenrand des Wandstrichs an
        const outward = pointInPolygon(startMid.x + n.x, startMid.y + n.y, item.points) ? -1 : 1;
        const rim = (outward * ROOM_WALL_STROKE) / 2;
        const shift = (p) => ({ x: p.x + n.x * rim, y: p.y + n.y * rim });
        let moved = false;
        startDrag(event, (pos, evt) => {
          let dist = snap((pos.x - startMid.x) * n.x + (pos.y - startMid.y) * n.y);
          if (dist !== 0) moved = true;
          if (!moved) return;
          if (!evt?.shiftKey) {
            const hits = [edgeSnap(startA, startB, n, dist, targets.center, tolerance),
              edgeSnap(shift(startA), shift(startB), n, dist, targets.corridors, tolerance)].filter(Boolean);
            if (hits.length) dist = Math.round(hits.reduce((a, b) => (b.score < a.score ? b : a)).t);
          }
          item.points[i] = movePt(startA, n, dist);
          item.points[(i + 1) % item.points.length] = movePt(startB, n, dist);
          syncRoomBBox(item);
          shape.check();
          markDirty(); render(); renderProps(false);
        }, () => {
          const { reverted, changed } = shape.finish();
          if (!moved) {
            // Klick: Wand auswählen und Längenfeld anzeigen
            state.selectedWallIndex = i;
            render();
            showWallEditor(item, i);
          } else {
            if (changed || reverted) markDirty();
            render();
            renderProps();
          }
        });
      });
    });

    // Beschriftungsblock (Name/Raumnummer/m²): frei verschiebbar. Der Griff
    // sitzt über dem Block; läge er dort auf einem Wand- oder Eckgriff und
    // verdeckte ihn (Rechteck-Zimmer: Beschriftung direkt unter der oberen
    // Wand), sitzt er unter dem Block
    const labelAnchor = roomLabelAnchor(item);
    labelAnchor.y += roomLabelShift(item);
    const grip = handleRadius();
    const wallGrips = [...wallCorners, ...wallCorners.map((a, i) => midPt(a, wallCorners[(i + 1) % wallCorners.length]))];
    const clear = (y) => wallGrips.every((g) => Math.hypot(g.x - labelAnchor.x, g.y - y) > 2 * grip + 2);
    const above = labelAnchor.y - 2 * grip;
    const below = labelAnchor.y + Math.max(0, roomLabelHeight(item) - 14) + grip + 4;
    const labelHandleY = clear(above) || !clear(below) ? above : below;
    const labelHandle = handleCircle(svg, labelAnchor.x, labelHandleY,
      t("Beschriftung verschieben"), "handle label-handle");
    labelHandle.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      pushUndo();
      startDrag(event, (pos) => {
        item.label_x = snap(pos.x);
        item.label_y = snap(pos.y + labelAnchor.y - labelHandleY);
        markDirty(); render();
      }, () => renderProps(false));
    });

    // Eck-Griffe: Ecken ziehen formt das Zimmer (auch trapezförmig).
    // Snap: 90°-Winkel zu den Nachbarecken sowie Wände anderer Zimmer und Gänge.
    const corners = roomCorners(item);
    corners.forEach((corner, index) => {
      const fixedAngle = fixedCornerAngle(item, index);
      const handle = handleCircle(
        svg, corner.x, corner.y,
        fixedAngle != null
          ? t("Ecke mit festem Winkel {angle}° – Mauszeiger hierher für die Winkel-Eingabe", { angle: fixedAngle })
          : t("Ecke ziehen (rastet auf 90° sowie an Wänden und Gängen ein) – Mauszeiger hierher für die Winkel-Eingabe"),
        fixedAngle != null ? "handle corner fixed-angle" : "handle corner",
      );
      // In der Nähe der Ecke öffnet sich das Winkel-Fensterchen
      handle.addEventListener("pointerenter", () => { if (!cornerEditorInUse()) showCornerEditor(item, index); });
      handle.addEventListener("pointerleave", scheduleCornerEditorHide);
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        hideCornerEditor();
        pushUndo();
        // wandelt ein Rechteck beim ersten Eckzug in ein Polygon um
        const shape = watchRoomShape(item);
        startDrag(event, (pos, evt) => {
          dragRoomCorner(item, index, pos, Boolean(evt?.shiftKey));
          shape.check();
          markDirty(); render(); renderProps(false);
        }, () => {
          const { reverted, changed } = shape.finish();
          if (changed || reverted) markDirty();
          render();
          renderProps();  // aus dem Rechteck wurde eine freie Form ("In Rechteckform umwandeln")
        });
      });
      // Rechtsklick auf den Eckgriff: Ecke entfernen (Zimmer bleibt geschlossen)
      handle.addEventListener("contextmenu", (event) => {
        event.preventDefault();
        event.stopPropagation();
        removeCorner(item, index);
      });
    });
  }

  const rotatable = kind === "desk" || ROTATABLE_TYPES.has(item.type);

  if (rotatable) {
    // Rotationsgriff oberhalb des Objekts
    const cx = item.x + item.w / 2;
    const cy = item.y + item.h / 2;
    const distance = Math.max(item.w, item.h) / 2 + 28;
    const rad = (((item.rotation || 0) - 90) * Math.PI) / 180;
    const hx = cx + distance * Math.cos(rad);
    const hy = cy + distance * Math.sin(rad);
    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("x1", cx); line.setAttribute("y1", cy);
    line.setAttribute("x2", hx); line.setAttribute("y2", hy);
    line.setAttribute("class", "handle-line");
    svg.appendChild(line);
    const handle = handleCircle(svg, hx, hy, t("Drehen (15°-Schritte; mit Shift/Strg gradgenau)"), "handle rotate");
    handle.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      pushUndo();
      startDrag(event, (pos, evt) => {
        const angle = (Math.atan2(pos.y - cy, pos.x - cx) * 180) / Math.PI + 90;
        // Standard: 15°-Schritte; Shift/Strg = gradgenau
        const fine = evt?.shiftKey || evt?.ctrlKey;
        const snapped = fine ? Math.round(angle) : Math.round(angle / 15) * 15;
        const candidate = { ...item, rotation: ((snapped % 360) + 360) % 360 };
        if (!placementValid(candidate, kind, item)) return;
        item.rotation = candidate.rotation;
        showRotateIndicator(pos, item.rotation);
        markDirty(); render(); renderProps(false);
      }, () => { hideRotateIndicator(); renderProps(false); });
    });

    if (item.type === "wall") {
      // Wände: getrennte Griffe für LÄNGE (am Wandende, zieht entlang der
      // Wand) und BREITE/Dicke (an der Langseite, zieht senkrecht dazu) –
      // der kombinierte Eck-Griff verstellte immer beides gleichzeitig
      const wallSizeHandle = (localPoint, direction, title, applySize) => {
        const pos = rotatePointAround(localPoint, { x: cx, y: cy }, item.rotation || 0);
        const handle = handleCircle(svg, pos.x, pos.y, title, "handle resize");
        handle.style.cursor = resizeCursor(direction + (item.rotation || 0));
        handle.addEventListener("pointerdown", (event) => {
          if (event.button !== 0) return;
          pushUndo();
          const start = svgPoint(event);
          const { x: startX, y: startY, w: startW, h: startH } = item;
          const rot = ((item.rotation || 0) * Math.PI) / 180;
          startDrag(event, (pos2) => {
            const dx = pos2.x - start.x;
            const dy = pos2.y - start.y;
            const localDx = dx * Math.cos(rot) + dy * Math.sin(rot);
            const localDy = -dx * Math.sin(rot) + dy * Math.cos(rot);
            // Immer ab der Startlage rechnen: Schritt für Schritt gerundet wanderten gedrehte Wände
            const candidate = { ...item, x: startX, y: startY, w: startW, h: startH };
            applySize(candidate, startW, startH, localDx, localDy);
            if (!placementValid(candidate, kind, item)) return;
            item.w = candidate.w;
            item.h = candidate.h;
            item.x = candidate.x;
            item.y = candidate.y;
            markDirty(); render(); renderProps(true);
          });
        });
      };
      wallSizeHandle({ x: item.x + item.w, y: item.y + item.h / 2 }, 0, t("Länge ändern"),
        (candidate, startW, startH, localDx) => {
          resizeKeepingAnchor(candidate, Math.max(GRID, snap(startW + localDx)), startH);
        });
      wallSizeHandle({ x: item.x + item.w / 2, y: item.y + item.h }, 90, t("Breite (Dicke) ändern"),
        (candidate, startW, startH, localDx, localDy) => {
          // Wände dürfen dünner als das Tastatur-Raster sein (Standard 8 cm)
          resizeKeepingAnchor(candidate, startW, Math.max(2, snap(startH + localDy)));
        });
    } else {
      // Größen-Ziehgriff an der ECHTEN Objektecke (unten rechts, um die
      // Objekt-Rotation gedreht) – nicht am Welt-Hüllrechteck, das bei
      // gedrehten Objekten/Ansichten daneben läge
      const resizeCorner = rotatePointAround(
        { x: item.x + item.w, y: item.y + item.h },
        { x: cx, y: cy }, item.rotation || 0);
      const resize = handleCircle(svg, resizeCorner.x, resizeCorner.y, t("Größe ändern (mit Shift: Seitenverhältnis beibehalten)"), "handle resize");
      resize.style.cursor = resizeCursor(45 + (item.rotation || 0));
      resize.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        const start = svgPoint(event);
        const { x: startX, y: startY, w: startW, h: startH } = item;
        const rot = ((item.rotation || 0) * Math.PI) / 180;
        startDrag(event, (pos, evt) => {
          const dx = pos.x - start.x;
          const dy = pos.y - start.y;
          const localDx = dx * Math.cos(rot) + dy * Math.sin(rot);
          const localDy = -dx * Math.sin(rot) + dy * Math.cos(rot);
          let newW = Math.max(GRID * 2, snap(startW + localDx));
          let newH = Math.max(GRID, snap(startH + localDy));
          if (evt?.shiftKey && startW > 0 && startH > 0) {
            // Shift: Seitenverhältnis beibehalten – die stärker gezogene
            // Achse führt, die andere folgt im Ausgangsverhältnis
            if (Math.abs(newW / startW - 1) >= Math.abs(newH / startH - 1)) {
              newH = Math.max(GRID, Math.round(newW * (startH / startW)));
            } else {
              newW = Math.max(GRID * 2, Math.round(newH * (startW / startH)));
            }
          }
          // Anker (obere linke Ecke) festhalten, damit rotierte Objekte beim Größenändern
          // nicht wandern – immer ab der Startlage, sonst summieren sich Rundungen
          const candidate = { ...item, x: startX, y: startY, w: startW, h: startH };
          resizeKeepingAnchor(candidate, newW, newH);
          if (!placementValid(candidate, kind, item)) return;
          item.w = candidate.w;
          item.h = candidate.h;
          item.x = candidate.x;
          item.y = candidate.y;
          markDirty(); render(); renderProps(true);
        });
      });
    }

    // Frei verschieb- und drehbare Beschriftung (Büromittelschrank, Spind):
    // gelber Griff verschiebt den Anker, kleiner Drehgriff rotiert um ihn
    if (FREE_LABEL_TYPES.has(item.type) && item.text) {
      const anchor = elementLabelAnchor(item);
      const labelHandle = handleCircle(svg, anchor.x, anchor.y - 14,
        t("Beschriftung verschieben"), "handle label-handle");
      labelHandle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        startDrag(event, (pos) => {
          item.label_x = snap(pos.x);
          item.label_y = snap(pos.y) + 14;
          markDirty(); render();
        }, () => renderProps(false));
      });
      const rotPos = rotatePointAround(
        { x: anchor.x + 28, y: anchor.y }, anchor, item.label_rotation || 0);
      const labelRotate = handleCircle(svg, rotPos.x, rotPos.y,
        t("Beschriftung drehen (15°-Schritte; mit Shift/Strg gradgenau)"), "handle rotate");
      labelRotate.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        pushUndo();
        startDrag(event, (pos, evt) => {
          const angle = (Math.atan2(pos.y - anchor.y, pos.x - anchor.x) * 180) / Math.PI;
          // Standard: 15°-Schritte; Shift/Strg = gradgenau
          const fine = evt?.shiftKey || evt?.ctrlKey;
          const snapped = fine ? Math.round(angle) : Math.round(angle / 15) * 15;
          item.label_rotation = ((snapped % 360) + 360) % 360;
          showRotateIndicator(pos, item.label_rotation);
          markDirty(); render();
        }, () => { hideRotateIndicator(); renderProps(false); });
      });
    }
  }

  if (invalid) {
    // Roter Rahmen folgt der ECHTEN (gedrehten) Objektform, nicht dem
    // achsenparallelen Hüllrechteck
    const warn = document.createElementNS(SVG_NS, "polygon");
    warn.setAttribute("points",
      (item.type === "room" ? roomCorners(item) : rotatedCorners(item)).map((p) => `${p.x},${p.y}`).join(" "));
    warn.setAttribute("class", "invalid-marker");
    svg.appendChild(warn);
  }
}

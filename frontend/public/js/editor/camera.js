/* Kamera des Raumeditors: Grundfläche, Zoom, Pan, Ansicht-Drehung und
   Koordinatenumrechnung Bildschirm ↔ Anzeige ↔ Welt. */
import { startMarquee } from "./align.js";
import { el, setText } from "../common.js";
import { quadCentroid, rotatedAabb } from "../geometry.js";
import { t } from "../i18n.js";
import { corridorPoints } from "../plan-render.js";
import { hideWallEditor, setupContextMenu } from "./popups.js";
import { render } from "./render.js";
import { select } from "./selection.js";
import { SURFACE_PAD, state } from "./state.js";

export function contentBBox() {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  const add = (x0, y0, x1, y1) => {
    minX = Math.min(minX, x0); minY = Math.min(minY, y0);
    maxX = Math.max(maxX, x1); maxY = Math.max(maxY, y1);
  };
  for (const element of state.layout.elements) {
    if (element.type === "corridor") {
      if (element.corners?.length) {
        for (const p of element.corners) add(p.x, p.y, p.x, p.y);
        continue;
      }
      const half = (element.h || 100) / 2;
      for (const p of corridorPoints(element)) add(p.x - half, p.y - half, p.x + half, p.y + half);
    } else {
      const box = rotatedAabb(element);
      add(box[0], box[1], box[2], box[3]);
    }
  }
  for (const desk of state.desks) {
    const box = rotatedAabb(desk);
    add(box[0] - 25, box[1] - 25, box[2] + 25, box[3] + 25); // Platz für Stuhl-Symbol
  }
  if (!Number.isFinite(minX)) return { x: 0, y: 0, w: 1000, h: 600 };
  return { x: minX, y: minY, w: Math.max(200, maxX - minX), h: Math.max(200, maxY - minY) };
}

export function baseSurface() {
  const box = contentBBox();
  return {
    x: box.x - SURFACE_PAD, y: box.y - SURFACE_PAD,
    w: box.w + 2 * SURFACE_PAD, h: box.h + 2 * SURFACE_PAD,
  };
}

/** Grundfläche im ANZEIGE-Raum (nach Ansicht-Drehung): Hüllrechteck der vier
 *  durch state.worldTransform abgebildeten Ecken. Der viewBox (`view`) lebt im
 *  Anzeige-Raum – Fit/Zoom müssen hierauf basieren, nicht auf den
 *  Welt-Koordinaten der Objekte. */
export function displaySurface() {
  const s = baseSurface();
  const pts = [
    { x: s.x, y: s.y }, { x: s.x + s.w, y: s.y },
    { x: s.x + s.w, y: s.y + s.h }, { x: s.x, y: s.y + s.h },
  ].map((p) => state.worldTransform.transformPoint(new DOMPoint(p.x, p.y)));
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  return { x: minX, y: minY, w: Math.max(...xs) - minX, h: Math.max(...ys) - minY };
}

/** Bildschirm-px je Anzeige-Einheit für einen Ausschnitt: Das SVG zeigt den
 *  viewBox vollständig und mittig, maßgeblich ist also die knappere Richtung –
 *  nicht immer die Breite (hoher Inhalt, z. B. nach Drehen der Ansicht um 90°). */
export function viewScale(box = state.view) {
  const svg = el("editor-svg");
  return Math.min((svg?.clientWidth || 1000) / box.w, (svg?.clientHeight || 600) / box.h);
}

export function fitView() {
  hideWallEditor();
  state.view = { ...displaySurface() };
  updateView();
}

/** Der Ursprung des Plans ist um (dx, dy) gewandert: Ausschnitt mitnehmen, damit das
 *  Bild stehen bleibt (er lebt im Anzeige-Raum – die Ansicht-Drehung abbilden). */
export function moveOrigin(dx, dy) {
  state.origin = { x: state.origin.x + dx, y: state.origin.y + dy };
  const m = state.worldTransform;
  state.view.x += m.a * dx + m.c * dy;
  state.view.y += m.b * dx + m.d * dy;
}

let gripRadius = 9;

export function updateView() {
  const svg = el("editor-svg");
  svg.setAttribute("viewBox", `${state.view.x} ${state.view.y} ${state.view.w} ${state.view.h}`);
  // 100 % = eingepasst (bei jedem Ansichtswinkel und Seitenverhältnis)
  const scale = viewScale();
  gripRadius = Math.max(9, 7 / scale);
  const percent = Math.round((scale / viewScale(displaySurface())) * 100);
  svg.style.setProperty("--px", `${1 / scale}px`);
  setText(el("zoom-level"), t("{percent} %", { percent }));
}

/** Radius der Griffe in Welt-px: 9 cm, in weit herausgezoomten Ansichten
 *  (große Pläne) aber mindestens 7 Bildschirm-px – sonst wären die Griffe dort
 *  nur noch Punkte und nicht zu greifen. Bestimmt in updateView: Eine Messung
 *  mitten im Zeichnen ließe den Browser den ganzen Plan zusätzlich berechnen. */
export function handleRadius() {
  return gripRadius;
}

/** Nach einer Zoom-Änderung: Griffe der Auswahl in passender Größe neu zeichnen. */
function refreshView() {
  if (state.selected) render();
  else updateView();
}

export function zoomAt(point, factor) {
  hideWallEditor();
  // point ist im ANZEIGE-Raum (viewBox). factor < 1 = hineinzoomen.
  // Grenzen relativ zur eingepassten Ansicht: 12,5 % bis 1600 %
  const fit = viewScale(displaySurface());
  const current = viewScale();
  const scale = current / Math.min(fit * 16, Math.max(fit / 8, current / factor));
  state.view.x = point.x - (point.x - state.view.x) * scale;
  state.view.y = point.y - (point.y - state.view.y) * scale;
  state.view.w *= scale;
  state.view.h *= scale;
  refreshView();
}

export function viewCenter() {
  return { x: state.view.x + state.view.w / 2, y: state.view.y + state.view.h / 2 };
}

/** Bildmitte in WELT-Koordinaten (berücksichtigt die Ansicht-Drehung). */
export function worldViewCenter() {
  const c = viewCenter();
  const w = state.worldTransform.inverse().transformPoint(new DOMPoint(c.x, c.y));
  return { x: w.x, y: w.y };
}

/** Snap-Toleranz in Welt-px: konstantes Bildschirm-Gefühl unabhängig vom Zoom.
 *  Bei herausgezoomter Ansicht (Übersicht) wächst der Fangradius in Weltkoordinaten,
 *  bei starkem Hineinzoomen schrumpft er – so "fühlt" sich der Magnet immer
 *  gleich an und greift auch in der eingepassten Gesamtansicht zuverlässig. */
export function snapToleranceWorld(screenPx = 14) {
  return Math.min(80, Math.max(8, screenPx / viewScale()));
}

/** Zentriert die Ansicht auf ein Objekt (z. B. ein frisch eingefügtes),
 *  zoomt moderat heran und scrollt die Seite zur Zeichenfläche –
 *  damit man nach dem Einfügen weder scrollen noch suchen muss. */
export function centerViewOn(item) {
  let cx;
  let cy;
  if (item.corners?.length) {
    const centroid = quadCentroid(item.corners);
    cx = centroid.x;
    cy = centroid.y;
  } else if (item.points?.length) {
    cx = item.points.reduce((s, p) => s + p.x, 0) / item.points.length;
    cy = item.points.reduce((s, p) => s + p.y, 0) / item.points.length;
  } else {
    cx = item.x + (item.w || 0) / 2;
    cy = item.y + (item.h || 0) / 2;
  }
  // Aktuelle Zoomstufe beibehalten – nur den Ausschnitt zentrieren
  // (bei gedrehter Ansicht auf die Anzeigeposition des Objekts)
  const shown = state.worldTransform.transformPoint(new DOMPoint(cx, cy));
  state.view.x = shown.x - state.view.w / 2;
  state.view.y = shown.y - state.view.h / 2;
  updateView();
  // Die Objektpalette steht oberhalb der Zeichenfläche: automatisch hinscrollen
  el("editor-svg").scrollIntoView({ behavior: "smooth", block: "center" });
}

let panPointer = null;  // Zeiger, der die Ansicht gerade verschiebt

/** Verschiebt die Ansicht (Pan). Bei `deselectOnClick` wird ein reiner Klick
 *  (ohne nennenswerte Bewegung) als Abwählen interpretiert. */
export function startPan(event, { deselectOnClick = false } = {}) {
  event.preventDefault();
  const { pointerId } = event;
  if (panPointer !== null && panPointer !== pointerId) return;  // zweiter Finger: der erste führt
  panPointer = pointerId;
  hideWallEditor();
  const svg = el("editor-svg");
  const startView = { ...state.view };
  const startClient = { x: event.clientX, y: event.clientY };
  const pxPerUnit = viewScale();
  let moved = false;
  svg.classList.add("panning");
  const move = (evt) => {
    if (evt.pointerId !== pointerId) return;
    const dx = evt.clientX - startClient.x;
    const dy = evt.clientY - startClient.y;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
    state.view.x = startView.x - dx / pxPerUnit;
    state.view.y = startView.y - dy / pxPerUnit;
    updateView();
  };
  // Loslassen ODER abgebrochener Zeiger (pointercancel) beenden das Verschieben;
  // nur ein echtes Loslassen ohne Bewegung gilt als Klick (Abwählen)
  const up = (evt) => {
    if (evt.pointerId !== pointerId) return;
    panPointer = null;
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    window.removeEventListener("pointercancel", up);
    svg.classList.remove("panning");
    if (deselectOnClick && !moved && evt.type === "pointerup") select(null);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
  window.addEventListener("pointercancel", up);
}

/** Zeiger → ANZEIGE-Raum (viewBox-Koordinaten, ohne Ansicht-Drehung).
 *  Für Kamera-Operationen (Zoom/Pan), die auf `view` arbeiten. */
export function displayPoint(event) {
  const svg = el("editor-svg");
  const point = svg.createSVGPoint();
  point.x = event.clientX;
  point.y = event.clientY;
  return point.matrixTransform(svg.getScreenCTM().inverse());
}

/** Zeiger → WELT-Koordinaten (inkl. Rück-Drehung der Ansicht).
 *  Für Objekt-Interaktion (Ziehen, Griffe, Treffer). */
export function svgPoint(event) {
  const p = displayPoint(event);
  const world = state.worldTransform.inverse().transformPoint(new DOMPoint(p.x, p.y));
  return { x: world.x, y: world.y };
}

/** Aktueller Drehwinkel der Ansicht in Grad. */
export function currentViewAngle() {
  return (Math.atan2(state.worldTransform.b, state.worldTransform.a) * 180) / Math.PI;
}

export function updateRotationLabel() {
  const input = el("rotate-level");
  if (input) input.value = Math.round(((currentViewAngle() % 360) + 360) % 360);
}

/** Dreht die Ansicht um delta Grad um die aktuelle Bildmitte. */
export function rotateView(delta) {
  hideWallEditor();
  const center = viewCenter();
  state.worldTransform = new DOMMatrix()
    .translateSelf(center.x, center.y)
    .rotateSelf(delta)
    .translateSelf(-center.x, -center.y)
    .multiplySelf(state.worldTransform);
  render();
  updateRotationLabel();
}

/** Drehung der Ansicht aufheben. Wie beim Drehen bleibt die Bildmitte stehen,
 *  damit die Stelle, an der gearbeitet wird, im Bild bleibt. */
export function resetViewRotation() {
  hideWallEditor();
  const center = worldViewCenter();
  state.worldTransform = new DOMMatrix();
  state.view.x = center.x - state.view.w / 2;
  state.view.y = center.y - state.view.h / 2;
  render();
  updateRotationLabel();
}

/** Weltpunkt → Bildschirmkoordinaten (inkl. Ansicht-Drehung und Zoom). */
export function worldToScreen(point) {
  const svg = el("editor-svg");
  const rotated = state.worldTransform.transformPoint(new DOMPoint(point.x, point.y));
  const screen = new DOMPoint(rotated.x, rotated.y).matrixTransform(svg.getScreenCTM());
  return { x: screen.x, y: screen.y };
}

/** Ausschnitt um ein Viertel verschieben (Knöpfe). */
function panView(stepX, stepY) {
  hideWallEditor();
  state.view.x += stepX * state.view.w * 0.25;
  state.view.y += stepY * state.view.h * 0.25;
  updateView();
}

/** Mit der Tastatur angesteuertes Objekt in den Ausschnitt holen, wenn seine Mitte außerhalb liegt. */
export function bringIntoView(item) {
  const { view } = state;
  const p = state.worldTransform.transformPoint(new DOMPoint(item.x + item.w / 2, item.y + item.h / 2));
  if (p.x >= view.x && p.y >= view.y && p.x <= view.x + view.w && p.y <= view.y + view.h) return;
  view.x = p.x - view.w / 2;
  view.y = p.y - view.h / 2;
  updateView();
}

export function setupNavigation() {
  const svg = el("editor-svg");
  const wrap = svg.parentElement;

  // Zoom mit dem Mausrad (um die Zeigerposition; Anzeige-Raum, damit die
  // Vergrößerung auch bei gedrehter Ansicht am Cursor bleibt)
  wrap.addEventListener("wheel", (event) => {
    event.preventDefault();
    if (!event.deltaY) return;  // waagerechtes Wischen auf dem Touchpad
    zoomAt(displayPoint(event), event.deltaY < 0 ? 1 / 1.15 : 1.15);
  }, { passive: false });

  // Ansicht verschieben mit der mittleren Maustaste (überall). Außerhalb der
  // Grundfläche (Rand; bei gedrehter Ansicht die Zwickel in den Bildecken) wirkt
  // die linke Taste wie auf der freien Fläche: Ziehen verschiebt, Klick wählt ab
  svg.addEventListener("pointerdown", (event) => {
    if (event.button === 1) startPan(event);
    else if (event.button === 0 && event.target === svg) {
      if (event.shiftKey) startMarquee(event);
      else startPan(event, { deselectOnClick: true });
    }
  });
  // Autoscroll der mittleren Maustaste unterdrücken
  svg.addEventListener("auxclick", (event) => {
    if (event.button === 1) event.preventDefault();
  });

  setupContextMenu(svg);

  el("zoom-in").addEventListener("click", () => zoomAt(viewCenter(), 1 / 1.25));
  el("zoom-out").addEventListener("click", () => zoomAt(viewCenter(), 1.25));
  el("rotate-left").addEventListener("click", () => rotateView(-15));
  el("rotate-right").addEventListener("click", () => rotateView(15));
  el("rotate-reset").addEventListener("click", resetViewRotation);
  // Winkel frei eingeben (beliebige Gradzahl)
  el("rotate-level").addEventListener("change", () => {
    const target = Number(el("rotate-level").value) || 0;
    rotateView(target - currentViewAngle());
  });
  for (const button of document.querySelectorAll("[data-pan]")) {
    button.addEventListener("click", () => panView(...button.dataset.pan.split(",").map(Number)));
  }
  el("zoom-reset").addEventListener("click", () => { fitView(); refreshView(); });
}

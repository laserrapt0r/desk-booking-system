/* Zeichnen des Editor-Plans (SVG) inkl. Auswahl-Umrissen. */
import { el, fmtNumber } from "../common.js";
import { roomCorners, rotatedCorners } from "../geometry.js";
import { t } from "../i18n.js";
import { TYPE_LABELS } from "../object-types.js";
import { SVG_NS, deskVisual, elementShape, keepTextReadable } from "../plan-render.js";
import { renderGuides, startMarquee } from "./align.js";
import { baseSurface, bringIntoView, currentViewAngle, handleRadius, startPan, updateView } from "./camera.js";
import { enableMoveDrag } from "./drag.js";
import { renderHandles } from "./handles.js";
import { isMisplaced } from "./placement.js";
import { focusProps } from "./props-panel.js";
import { select, toggleMultiSelect } from "./selection.js";
import { SCALE, state, toM } from "./state.js";

let shapes = new Map();  // Objekt -> seine Form im Plan
let redrawing = false;   // Fokus wird nur wiederhergestellt, nicht neu gesetzt

/** Objekt, dessen Form den Tastaturfokus hat. */
export const focusedItem = () => [...shapes].find(([, shape]) => shape === document.activeElement)?.[0] ?? null;

/** Fokus auf die Form eines Objekts, sonst auf die Zeichenfläche. */
export function focusItem(item) {
  (shapes.get(item) || el("editor-svg")).focus({ preventScroll: true });
}

export function render() {
  const svg = el("editor-svg");
  const focused = focusedItem();
  svg.innerHTML = "";
  shapes = new Map();
  updateView();

  const surface = baseSurface();
  const defs = document.createElementNS(SVG_NS, "defs");
  defs.innerHTML = `
    <pattern id="grid" width="${SCALE}" height="${SCALE}" patternUnits="userSpaceOnUse">
      <path d="M ${SCALE} 0 L 0 0 0 ${SCALE}" fill="none" stroke="#e2e8f0" stroke-width="1"/>
    </pattern>`;
  svg.appendChild(defs);
  // Weltgruppe: trägt die (optionale) Drehung der Ansicht
  const world = document.createElementNS(SVG_NS, "g");
  world.setAttribute("transform", state.worldTransform.toString());
  svg.appendChild(world);
  const bg = document.createElementNS(SVG_NS, "rect");
  bg.setAttribute("x", surface.x);
  bg.setAttribute("y", surface.y);
  bg.setAttribute("width", surface.w);
  bg.setAttribute("height", surface.h);
  bg.setAttribute("fill", "#fafaf9");
  bg.setAttribute("stroke", "#d1d5db");
  world.appendChild(bg);
  const grid = document.createElementNS(SVG_NS, "rect");
  grid.setAttribute("x", surface.x);
  grid.setAttribute("y", surface.y);
  grid.setAttribute("width", surface.w);
  grid.setAttribute("height", surface.h);
  grid.setAttribute("fill", "url(#grid)");
  // Freie Fläche: mit linker Maustaste ziehen (Pan); reiner Klick wählt ab.
  // Der Hand-Cursor (grab) signalisiert die Zieh-Möglichkeit.
  grid.classList.add("pan-surface");
  grid.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    // Umschalt: Auswahlrahmen aufziehen statt die Ansicht zu verschieben
    if (event.shiftKey) startMarquee(event);
    else startPan(event, { deselectOnClick: true });
  });
  world.appendChild(grid);

  // Reihenfolge: Gangabschnitte immer zuunterst → Zimmer → sonstige → Tische
  const viewAngle = currentViewAngle();
  const order = { corridor: 0, room: 1 };
  const sortedElements = [...state.layout.elements]
    .sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sortedElements) {
    const shape = elementShape(element, state.desks);
    if (element.type === "label" && !element.text?.trim()) shape.appendChild(emptyLabel(element));
    keepTextReadable(shape, viewAngle);
    makeInteractive(shape, element, "element");
    world.appendChild(shape);
  }
  for (const desk of state.desks) {
    const shape = deskVisual(desk, { fill: desk.is_active === false ? "#e5e7eb" : desk.color });
    shape.appendChild(deskName(desk));
    keepTextReadable(shape, viewAngle, true);
    makeInteractive(shape, desk, "desk");
    world.appendChild(shape);
  }
  renderHandles(world);
  renderGuides(world);
  describeShapes();
  if (focused) {  // das Neuzeichnen hat die angesteuerte Form ersetzt; nach „Rückgängig“ ist das Objekt ein neues
    redrawing = true;
    focusItem(shapes.has(focused) ? focused : [...shapes.keys()].find((item) => item.id != null && item.id === focused.id));
    redrawing = false;
  }
}

/** Name und Zustand der Formen für Screenreader (nach renderHandles: dort wird die Lage geprüft). */
function describeShapes() {
  const selected = new Set([state.selected?.ref, ...state.multiSelection.map((s) => s.ref)]);
  for (const [item, shape] of shapes) {
    shape.setAttribute("aria-pressed", String(selected.has(item)));
    shape.setAttribute("aria-label", itemName(item) + (isMisplaced(item) ? `, ${t("ungültige Lage")}` : ""));
  }
}

/** "Schreibtisch A1", "Zimmer Labor", "Wand, X 2,4 m, Y 1,1 m" (ohne Beschriftung unterscheidet nur die Lage). */
export function itemName(item) {
  if (item.type === undefined) return t("Schreibtisch {name}", { name: item.name });
  const type = TYPE_LABELS[item.type] || item.type;
  if (item.text) return `${type} ${item.text}`;
  return `${type}, ${item.room_number ? t("Raum {number}", { number: item.room_number }) : itemPosition(item)}`;
}

export const itemPosition = (item) =>
  t("X {x} m, Y {y} m", { x: fmtNumber(toM(item.x)), y: fmtNumber(toM(item.y)) });

/** Platzhalter für eine Beschriftung ohne Text: sie wäre sonst unsichtbar und nicht anklickbar. */
function emptyLabel(element) {
  const rect = document.createElementNS(SVG_NS, "rect");
  for (const [name, value] of [["x", element.x], ["y", element.y], ["width", element.w], ["height", element.h]]) {
    rect.setAttribute(name, value);
  }
  rect.setAttribute("class", "empty-label");
  return rect;
}

/** Tischname auf der Tischplatte, bei langen Namen entsprechend kleiner. */
function deskName(desk) {
  const text = document.createElementNS(SVG_NS, "text");
  const size = Math.max(6, Math.min(14, (desk.w - 12) / (0.6 * Math.max(1, desk.name.length))));
  text.setAttribute("x", desk.x + desk.w / 2);
  text.setAttribute("y", desk.y + desk.h / 2 + size * 0.36);
  text.setAttribute("text-anchor", "middle");
  text.setAttribute("font-size", size);
  text.setAttribute("class", "desk-name");
  text.textContent = desk.name;
  return text;
}

export function makeInteractive(shape, item, kind) {
  shape.classList.add("desk-shape");
  shape.setAttribute("tabindex", "0");
  shape.setAttribute("role", "button");
  shapes.set(item, shape);
  shape.addEventListener("focus", () => {
    if (!redrawing && shape.matches(":focus-visible")) bringIntoView(item);
  });

  enableMoveDrag(shape, item, kind);
  shape.addEventListener("keydown", (event) => {
    // Pfeiltasten behandelt der globale Editor-Handler (siehe init)
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (event.ctrlKey || event.metaKey || event.shiftKey) toggleMultiSelect({ kind, ref: item });
      else if (state.selected?.ref === item && state.multiSelection.length < 2) focusProps();
      else select({ kind, ref: item });
    }
  });
}

export function handleCircle(svg, x, y, title, className = "handle") {
  const circle = document.createElementNS(SVG_NS, "circle");
  circle.setAttribute("cx", x);
  circle.setAttribute("cy", y);
  circle.setAttribute("r", handleRadius());
  circle.setAttribute("class", className);
  const titleEl = document.createElementNS(SVG_NS, "title");
  titleEl.textContent = title;
  circle.appendChild(titleEl);
  svg.appendChild(circle);
  return circle;
}

/** Auswahl-Rahmen eines Objekts als SVG in der Weltgruppe zeichnen. */
export function drawSelOutline(svg, item, invalid = false, reference = false) {
  let outline;
  if (item.type === "room") {
    outline = document.createElementNS(SVG_NS, "polygon");
    outline.setAttribute("points", roomCorners(item).map((p) => `${p.x},${p.y}`).join(" "));
  } else if (item.type === "corridor" && item.corners?.length) {
    outline = document.createElementNS(SVG_NS, "polygon");
    outline.setAttribute("points", item.corners.map((p) => `${p.x},${p.y}`).join(" "));
  } else {
    // Rechteck des Objekts, um seinen Mittelpunkt gedreht (hugt das Objekt)
    outline = document.createElementNS(SVG_NS, "rect");
    outline.setAttribute("x", item.x);
    outline.setAttribute("y", item.y);
    outline.setAttribute("width", item.w);
    outline.setAttribute("height", item.h);
    if (item.rotation) {
      const rcx = item.x + item.w / 2;
      const rcy = item.y + item.h / 2;
      outline.setAttribute("transform", `rotate(${item.rotation} ${rcx} ${rcy})`);
    }
  }
  outline.setAttribute("class", reference ? "sel-outline sel-reference" : "sel-outline");
  svg.appendChild(outline);
  if (invalid) {
    drawMarker(svg, item.type === "room" ? roomCorners(item)
      : item.corners?.length ? item.corners : rotatedCorners(item), "invalid-marker");
  }
}

/** Fläche hervorheben: ungültige Lage (rot) oder Hinweis (orange). */
export function drawMarker(svg, corners, className) {
  const marker = document.createElementNS(SVG_NS, "polygon");
  marker.setAttribute("points", corners.map((p) => `${p.x},${p.y}`).join(" "));
  marker.setAttribute("class", className);
  svg.appendChild(marker);
}

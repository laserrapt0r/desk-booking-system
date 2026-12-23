/* Raumplan: Kamera (Pan + Zoom), Zeichnen, Tooltips und Symbol-Legende. */
import { compareNames, el, escapeHtml, fmtBookingTime, setText } from "../common.js";
import { t } from "../i18n.js";
import { CUSTOM_TYPES, HOVER_DEFAULTS, PICTOGRAM_TYPES, TYPE_LABELS, isCustomType, typeName } from "../object-types.js";
import { RESCUE_SIGNS, SVG_NS, deskFeatureText, keepTextReadable, deskVisual, elementShape, signFor } from "../plan-render.js";
import { openDialog } from "./dialog.js";
import { STATE_COLORS, STATE_LABELS, deskState, settings, state } from "./state.js";

export function planLayout() {
  return state.currentRoom?.layout || { width: 1000, height: 600, elements: [] };
}

export function updatePlanView() {
  const svg = el("plan-svg");
  if (!state.planView) return;
  svg.setAttribute("viewBox", `${state.planView.x} ${state.planView.y} ${state.planView.w} ${state.planView.h}`);
  const matrix = svg.getScreenCTM();
  if (matrix?.a) svg.style.setProperty("--px", `${1 / matrix.a}px`);
  const layout = planLayout();
  setText(el("zoom-level"), `${Math.round((layout.width / state.planView.w) * 100)} %`);
}

export function fitPlanView() {
  const layout = planLayout();
  state.planView = { x: 0, y: 0, w: layout.width, h: layout.height };
  updatePlanView();
}

export function zoomPlanAt(point, factor) {
  if (!state.planView) fitPlanView();
  const layout = planLayout();
  const newW = Math.min(layout.width * 4, Math.max(layout.width / 8, state.planView.w * factor));
  const scale = newW / state.planView.w;
  state.planView.x = point.x - (point.x - state.planView.x) * scale;
  state.planView.y = point.y - (point.y - state.planView.y) * scale;
  state.planView.w *= scale;
  state.planView.h *= scale;
  updatePlanView();
}

export function planSvgPoint(event) {
  const svg = el("plan-svg");
  const p = svg.createSVGPoint();
  p.x = event.clientX;
  p.y = event.clientY;
  return p.matrixTransform(svg.getScreenCTM().inverse());
}

/** Zentriert den Plan auf das Zimmer des Tischs (behält den aktuellen Zoom bei), auf den
 *  Tisch selbst, wenn er in keinem Zimmer steht oder sonst nicht im Bild wäre. */
export function centerPlanOnDesk(desk, zimmer) {
  if (!state.planView) fitPlanView();
  const view = state.planView;
  const center = (item) => ({ x: item.x + item.w / 2, y: item.y + item.h / 2 });
  const at = center(desk);
  let target = zimmer ? center(zimmer) : at;
  if (Math.abs(at.x - target.x) > (view.w - desk.w) / 2 || Math.abs(at.y - target.y) > (view.h - desk.h) / 2) target = at;
  view.x = target.x - view.w / 2;
  view.y = target.y - view.h / 2;
  updatePlanView();
}

/** Ausschnitt um ein Viertel verschieben (Knöpfe): Ziehen mit der Maus ist nicht jedem möglich. */
export function panPlan(stepX, stepY) {
  if (!state.currentRoom) return;
  if (!state.planView) fitPlanView();
  state.planView.x += stepX * state.planView.w * 0.25;
  state.planView.y += stepY * state.planView.h * 0.25;
  updatePlanView();
}

/** Mit der Tastatur angesteuerter Tisch: in den Ausschnitt holen und seinen Tooltip zeigen. */
function showFocusedDesk(shape, desk) {
  if (!shape.matches(":focus-visible")) return;  // ein Mausklick soll den Plan nicht bewegen
  const view = state.planView;
  const cx = desk.x + desk.w / 2;
  const cy = desk.y + desk.h / 2;
  if (cx < view.x || cy < view.y || cx > view.x + view.w || cy > view.y + view.h) centerPlanOnDesk(desk);
  const box = shape.getBoundingClientRect();
  showTooltip(deskTooltipHtml(desk), { clientX: box.left, clientY: box.bottom });
}

/* Tooltip beim Überfahren eines Schreibtischs: wer hat wann gebucht */

let tooltipEl = null;

export function deskTooltip() {
  if (!tooltipEl) {
    tooltipEl = document.createElement("div");
    tooltipEl.className = "desk-tooltip";
    tooltipEl.hidden = true;
    tooltipEl.setAttribute("aria-hidden", "true");  // Screenreader nutzen das aria-label des Tischs
    document.body.appendChild(tooltipEl);
  }
  return tooltipEl;
}

export function deskTooltipHtml(desk) {
  const occupancy = deskState(desk);
  const lines = [];
  if (occupancy === "unknown") {
    return `<strong>${escapeHtml(desk.name)}</strong><br>${STATE_LABELS.unknown}`;
  }
  if (occupancy === "inactive") {
    lines.push(t("Dieser Schreibtisch ist nicht buchbar."));
  } else if (occupancy === "assigned") {
    lines.push(t("Fester Arbeitsplatz") + (desk.assigned_to ? `: ${escapeHtml(desk.assigned_to)}` : ""));
  } else {
    const bookings = state.availability.bookings?.[desk.id] || [];
    if (!bookings.length) {
      lines.push(t("Keine Buchungen am gewählten Tag."));
    }
    for (const b of bookings) {
      const time = fmtBookingTime(b);
      // Ist "Buchende anzeigen" deaktiviert, liefert die API keinen Namen
      lines.push(`${time}: ${b.booked_for ? escapeHtml(b.booked_for) : t("belegt")}`);
    }
  }
  return `<strong>${escapeHtml(desk.name)}</strong> – ${STATE_LABELS[occupancy]}<br>${lines.join("<br>")}`;
}

export function moveDeskTooltip(event) {
  const tip = deskTooltip();
  const pad = 14;
  const rect = tip.getBoundingClientRect();
  let x = event.clientX + pad;
  let y = event.clientY + pad;
  if (x + rect.width > window.innerWidth - 8) x = event.clientX - rect.width - pad;
  if (y + rect.height > window.innerHeight - 8) y = event.clientY - rect.height - pad;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}

function showTooltip(html, position) {
  const tip = deskTooltip();
  tip.innerHTML = html;
  tip.hidden = false;
  moveDeskTooltip(position);
}

document.addEventListener("keydown", (event) => { if (event.key === "Escape") hideDeskTooltip(); });

export function hideDeskTooltip() {
  if (tooltipEl) tooltipEl.hidden = true;
}

/** Zeigt ein Layout-Objekt ein Mouseover? Objekt-Einstellung ("on"/"off")
 *  übersteuert das Standardverhalten aus Administration → Objekte. */
export function elementHoverEnabled(element) {
  if (element.hover === "on") return true;
  if (element.hover === "off") return false;
  return Boolean(settings().object_hover?.[element.type] ?? HOVER_DEFAULTS[element.type]);
}

export function attachElementTooltip(shape, element) {
  const label = typeName(element.type);
  const text = element.text && element.text !== label
    ? `${escapeHtml(label)} – ${escapeHtml(element.text)}`
    : escapeHtml(label);
  shape.addEventListener("pointerenter", (event) => showTooltip(text, event));
  shape.addEventListener("pointermove", moveDeskTooltip);
  shape.addEventListener("pointerleave", hideDeskTooltip);
}

/** Textalternative für Angaben, die der Plan nur als Symbol oder gekürzt zeigt (Zeichen, eigene Objekte, Raumtechnik); sonst "". */
function elementLabel(element) {
  if (PICTOGRAM_TYPES.has(element.type) || isCustomType(element.type)) return [typeName(element.type), element.text].filter(Boolean).join(", ");
  if (element.type !== "room" || !(element.viko || element.beamer)) return "";
  return [element.text, element.room_number && t("Raum {number}", { number: element.room_number }),
    element.viko && t("Viko-Anlage vorhanden"), element.beamer && t("Beamer vorhanden")].filter(Boolean).join(", ");
}

export function renderPlan() {
  const svg = el("plan-svg");
  svg.innerHTML = "";
  if (!state.currentRoom) return;
  const layout = planLayout();
  if (!state.planView) fitPlanView();
  else updatePlanView();

  // a11y-Name als aria-label statt <title>-Element: ein <title> erzeugt beim
  // Hovern einen nativen Browser-Tooltip („Raumplan …“), der die eigenen
  // Schreibtisch-/Objekt-Tooltips nach kurzer Zeit überblendet
  svg.setAttribute("aria-label", t("Raumplan {name} ({number})", { name: state.currentRoom.name, number: state.currentRoom.room_number }));

  // Boden; das Verschieben (Pan) fängt der pointerdown-Handler des SVG ab
  const floor = document.createElementNS(SVG_NS, "rect");
  floor.setAttribute("x", -10000);
  floor.setAttribute("y", -10000);
  floor.setAttribute("width", 20000 + layout.width);
  floor.setAttribute("height", 20000 + layout.height);
  floor.setAttribute("fill", "#fafaf9");
  floor.classList.add("pan-surface");
  svg.appendChild(floor);

  // Gangabschnitte immer zuunterst, dann Zimmer, dann alles andere
  const order = { corridor: 0, room: 1 };
  const sorted = [...(layout.elements || [])].sort((a, b) => (order[a.type] ?? 2) - (order[b.type] ?? 2));
  for (const element of sorted) {
    const shape = elementShape(element, state.currentRoom.desks);
    const label = elementLabel(element);
    if (label) {
      shape.setAttribute("role", "img");
      shape.setAttribute("aria-label", label);
    }
    if (elementHoverEnabled(element)) attachElementTooltip(shape, element);
    svg.appendChild(shape);
  }

  for (const desk of state.currentRoom.desks) {
    const occupancy = deskState(desk);
    const bookings = state.availability.bookings?.[desk.id] || [];
    // Anwählbar nur, wenn buchbar: feste Plätze nie; ganztägig belegte nur,
    // wenn man selbst gebucht hat oder für einen gebucht wurde (zum Stornieren)
    const selectable = occupancy !== "assigned" && occupancy !== "inactive" && occupancy !== "unknown"
      && (occupancy !== "booked" || bookings.some((b) => b.mine));
    const shape = deskVisual(desk, { fill: STATE_COLORS[occupancy] });
    shape.dataset.focusKey = `plan-${desk.id}`;
    const features = deskFeatureText(desk);
    const baseLabel = `${t("Schreibtisch {name}", { name: desk.name })}, ${STATE_LABELS[occupancy]}${features ? ", " + features : ""}`;
    if (selectable) {
      shape.classList.add("desk-shape");
      shape.setAttribute("tabindex", "0");
      shape.setAttribute("role", "button");
      shape.setAttribute("aria-label", baseLabel);
    } else {
      // Nicht anwählbar: kein Klickziel (Pan funktioniert darüber), nur Anzeige
      shape.setAttribute("role", "img");
      shape.setAttribute("aria-label", `${baseLabel} – ${t("nicht anwählbar")}`);
    }

    const cx = desk.x + desk.w / 2;
    const cy = desk.y + desk.h / 2;
    // Lange Texte kleiner, sonst liefen sie auf den Nachbartisch
    const fitted = (text, size) => Math.max(6, Math.min(size, (desk.w - 8) / (0.56 * Math.max(1, text.length))));
    const name = document.createElementNS("http://www.w3.org/2000/svg", "text");
    name.classList.add("desk-label");
    name.setAttribute("x", cx);
    name.setAttribute("y", cy + 2);
    name.setAttribute("text-anchor", "middle");
    name.setAttribute("font-size", fitted(desk.name, 15));
    name.textContent = desk.name;
    const stateText = document.createElementNS("http://www.w3.org/2000/svg", "text");
    stateText.classList.add("desk-state");
    stateText.setAttribute("x", cx);
    stateText.setAttribute("y", cy + 18);
    stateText.setAttribute("text-anchor", "middle");
    stateText.textContent = occupancy === "assigned" ? (desk.assigned_to || STATE_LABELS[occupancy]) : STATE_LABELS[occupancy];
    stateText.setAttribute("font-size", fitted(stateText.textContent, 12));
    // Texte innerhalb der (ggf. rotierten) Gruppe anhängen, damit sie mitdrehen,
    // bei gegenüberstehenden Tischen aber nicht kopfüber stehen
    const texts = document.createElementNS("http://www.w3.org/2000/svg", "g");
    texts.classList.add("text-block");
    texts.append(name, stateText);
    shape.appendChild(texts);
    keepTextReadable(shape, 0, true);

    if (selectable) {
      shape.addEventListener("focus", () => showFocusedDesk(shape, desk));
      shape.addEventListener("blur", hideDeskTooltip);
      const open = () => { hideDeskTooltip(); openDialog(desk); };
      shape.addEventListener("click", open);
      shape.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          open();
        }
      });
    }
    // Tooltip: Buchungen (wer, wann) beim Überfahren mit der Maus
    shape.addEventListener("pointerenter", (event) => showTooltip(deskTooltipHtml(desk), event));
    shape.addEventListener("pointermove", moveDeskTooltip);
    shape.addEventListener("pointerleave", hideDeskTooltip);
    svg.appendChild(shape);
  }
}

/* Ansicht verschieben (ein Zeiger) und zoomen (zwei Finger). Der Punkt unter den
   Zeigern bleibt dabei unter ihnen – gemessen an der tatsächlichen Abbildung, die bei
   hohen Plänen Ränder hat. Ein reiner Klick bleibt wirkungslos. */
const pointers = new Map();  // Zeiger-ID -> letzte Position

/** Mittelpunkt aller Zeiger und (bei zweien) ihr Abstand. */
function gesture() {
  const all = [...pointers.values()];
  return {
    clientX: all.reduce((sum, p) => sum + p.clientX, 0) / all.length,
    clientY: all.reduce((sum, p) => sum + p.clientY, 0) / all.length,
    spread: all.length === 2 ? Math.hypot(all[0].clientX - all[1].clientX, all[0].clientY - all[1].clientY) : 0,
  };
}

function movePlanPointer(event) {
  if (!pointers.has(event.pointerId) || !state.planView) return;
  const before = gesture();
  pointers.set(event.pointerId, { clientX: event.clientX, clientY: event.clientY });
  const after = gesture();
  const anchor = planSvgPoint(before);
  if (before.spread && after.spread) zoomPlanAt(anchor, before.spread / after.spread);
  const now = planSvgPoint(after);
  state.planView.x += anchor.x - now.x;
  state.planView.y += anchor.y - now.y;
  updatePlanView();
}

function endPlanPointer(event) {
  pointers.delete(event.pointerId);
  if (pointers.size) return;
  window.removeEventListener("pointermove", movePlanPointer);
  // Loslassen oder abgebrochener Zeiger (pointercancel) beenden das Verschieben
  window.removeEventListener("pointerup", endPlanPointer);
  window.removeEventListener("pointercancel", endPlanPointer);
  el("plan-svg").classList.remove("panning");
}

export function startPlanPan(event) {
  if (pointers.size >= 2) return;
  if (!pointers.size) {
    window.addEventListener("pointermove", movePlanPointer);
    window.addEventListener("pointerup", endPlanPointer);
    window.addEventListener("pointercancel", endPlanPointer);
    el("plan-svg").classList.add("panning");
  }
  pointers.set(event.pointerId, { clientX: event.clientX, clientY: event.clientY });
}

/** Legenden-Symbole für Sicherheits-Schilder aus den ECHTEN Piktogrammen des
 *  Plans befüllen (RESCUE_SIGNS), damit Legende und Plan identisch aussehen. */
export function fillLegendSigns() {
  document.querySelectorAll("#symbol-legend svg[data-sign]").forEach((svg) => {
    const sign = RESCUE_SIGNS[svg.dataset.sign];
    if (!sign) return;
    svg.setAttribute("viewBox", sign.viewBox);
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    svg.innerHTML = sign.markup;
  });
}

/** Legende der übrigen Piktogramme und der eigenen Objektarten mit Bild, soweit im Bereich vorhanden. */
function addPictograms(row, elements) {
  row.querySelectorAll(".legend-extra").forEach((span) => span.remove());
  const listed = new Set(["first_aid", "fire_extinguisher", "defibrillator"]);  // stehen fest in der Seite
  const types = [...new Set(elements.map((e) => e.type))].filter((type) => PICTOGRAM_TYPES.has(type) && !listed.has(type));
  for (const type of types.sort((a, b) => compareNames(TYPE_LABELS[a], TYPE_LABELS[b]))) {
    const span = document.createElement("span");
    span.className = "legend-extra";
    const image = CUSTOM_TYPES.get(type)?.image;
    const icon = image ? document.createElement("img") : document.createElementNS(SVG_NS, "svg");
    icon.setAttribute("class", "legend-icon");
    if (image) {
      icon.src = image;
      icon.alt = "";
    } else {
      const { viewBox, markup } = signFor(type);
      icon.setAttribute("viewBox", viewBox);
      icon.innerHTML = markup;
    }
    span.append(icon, TYPE_LABELS[type]);
    row.append(span);
  }
  return types.length > 0;
}

/** Symbol-Legende: nur Symbole zeigen, die im angezeigten Bereich vorkommen. */
export function updateSymbolLegend() {
  const elements = state.currentRoom?.layout?.elements || [];
  const desks = state.currentRoom?.desks || [];
  const present = {
    height: desks.some((d) => ["true", "false"].includes(d.params?.["Höhenverstellbar"])),
    webcam: desks.some((d) => d.params?.["Webcam"] === "true"),
    beamer: elements.some((e) => e.type === "room" && e.beamer),
    viko: elements.some((e) => e.type === "room" && e.viko),
    first_aid: elements.some((e) => e.type === "first_aid"),
    fire: elements.some((e) => e.type === "fire_extinguisher"),
    defi: elements.some((e) => e.type === "defibrillator"),
  };
  const row = el("symbol-legend");
  let any = addPictograms(row, elements);
  row.querySelectorAll("[data-symbol]").forEach((span) => {
    const show = Boolean(present[span.dataset.symbol]);
    span.hidden = !show;
    if (show) any = true;
  });
  row.hidden = !any;
}

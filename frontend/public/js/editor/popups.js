/* Schwebende Bedienelemente: Kontextmenü, Wandlängen-Feld,
   Eckwinkel-Feld und Grad-Anzeige beim Drehen. */
import { compareNames } from "../common.js";
import { t } from "../i18n.js";
import { cornerInteriorAngle, midPt, roomCorners, roomPolygon } from "../geometry.js";
import { hasClipboard, pasteClipboard } from "./group.js";
import { svgPoint, worldToScreen } from "./camera.js";
import { addObject } from "./objects.js";
import { focusItem, focusedItem, render } from "./render.js";
import { applyWallLength, fixCornerAngle, fixedCornerAngle, insertCorner, releaseCornerAngle } from "./rooms.js";
import { select } from "./selection.js";
import { nearestRoomEdge } from "./snapping.js";
import { GRID, snap, state, toM } from "./state.js";

let contextMenuEl = null;

/** Kontextmenü schließen (z. B. wenn die Objekte ausgetauscht werden). */
export function hideContextMenu() {
  if (contextMenuEl) contextMenuEl.hidden = true;
}

/** Kontextmenü (Rechtsklick auf die Zeichenfläche): alle Objekte lassen sich
 *  auch hierüber hinzufügen – an der Stelle, an der geklickt wurde. */
export function setupContextMenu(svg) {
  const menu = document.createElement("div");
  contextMenuEl = menu;
  menu.id = "editor-context-menu";
  menu.setAttribute("role", "menu");
  menu.setAttribute("aria-label", t("Objekt an dieser Stelle hinzufügen"));
  menu.hidden = true;
  document.body.appendChild(menu);

  let target = null;  // Plan-Koordinate des Rechtsklicks
  /** Neue Ecke auf der Wand, null direkt an einer vorhandenen (es entstünde eine Wand mit 0 m). */
  const newVertex = ({ room, index, point }) => {
    const corners = roomCorners(room);
    const a = corners[index];
    const b = corners[(index + 1) % corners.length];
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const exact = Math.hypot(point.x - a.x, point.y - a.y);
    // Abstand zur vorigen Ecke auf 10 cm runden (sofern die Wand lang genug ist)
    const rounded = Math.round(exact / GRID) * GRID;
    const along = (rounded > 0 && rounded < length ? rounded : exact) / (length || 1);
    const vertex = { x: snap(a.x + (b.x - a.x) * along), y: snap(a.y + (b.y - a.y) * along) };
    return [a, b].some((p) => Math.hypot(p.x - vertex.x, p.y - vertex.y) < GRID / 2) ? null : vertex;
  };
  let edgeTarget = null;  // nächstgelegene Zimmerwand (für neuen Eckpunkt)
  // Spezial-Eintrag: neuen Eckpunkt in eine Zimmerwand einfügen
  const vertexItem = document.createElement("button");
  vertexItem.type = "button";
  vertexItem.setAttribute("role", "menuitem");
  vertexItem.hidden = true;
  vertexItem.addEventListener("click", () => {
    menu.hidden = true;
    if (!edgeTarget) return;
    const { room: roomEl, index } = edgeTarget;
    const vertex = newVertex(edgeTarget);
    if (!vertex) return;
    insertCorner(roomEl, index, vertex);
    select({ kind: "element", ref: roomEl });
  });
  menu.appendChild(vertexItem);

  const pasteItem = document.createElement("button");
  pasteItem.type = "button";
  pasteItem.setAttribute("role", "menuitem");
  pasteItem.textContent = t("Kopie hier einfügen");
  pasteItem.addEventListener("click", () => {
    menu.hidden = true;
    if (target) pasteClipboard(target);
  });
  menu.appendChild(pasteItem);

  const title = document.createElement("div");
  title.className = "context-title";
  title.setAttribute("role", "presentation");
  title.textContent = t("Hier hinzufügen:");
  menu.appendChild(title);
  // Einträge bei jedem Öffnen aus der Objektpalette ableiten (eigene Objektarten können sich ändern),
  // alphabetisch sortiert für schnelles Auffinden
  const fillObjects = () => {
    while (title.nextSibling) title.nextSibling.remove();
    const paletteButtons = [...document.querySelectorAll("[data-add]")].sort((a, b) =>
      compareNames(a.textContent.replace(/^\+\s*/, ""), b.textContent.replace(/^\+\s*/, "")));
    for (const paletteButton of paletteButtons) {
      const item = document.createElement("button");
      item.type = "button";
      item.setAttribute("role", "menuitem");
      item.textContent = paletteButton.textContent.replace(/^\+\s*/, "");
      item.addEventListener("click", () => {
        menu.hidden = true;
        if (target) addObject(paletteButton.dataset.add, target);
      });
      menu.appendChild(item);
    }
  };

  const hide = () => { menu.hidden = true; };
  // Tastatur: Pfeile, Pos1 und Ende wandern durch das Menü, Esc und Tab schließen es
  let returnTo = null;
  menu.addEventListener("click", (event) => {
    if (event.detail === 0) focusItem(state.selected?.ref ?? returnTo);  // per Tastatur ausgelöst, der Eintrag ist jetzt weg
  });
  menu.addEventListener("keydown", (event) => {
    event.stopPropagation();  // sonst verschöben die Pfeiltasten das gewählte Objekt
    const items = [...menu.querySelectorAll('[role="menuitem"]:not([hidden])')];
    const index = items.indexOf(document.activeElement);
    const next = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: items.length - 1 }[event.key];
    if (next !== undefined) {
      event.preventDefault();
      items[(next + items.length) % items.length].focus();
    } else if (event.key === "Escape" || event.key === "Tab") {
      event.preventDefault();
      hide();
      focusItem(returnTo);
    }
  });
  svg.addEventListener("contextmenu", (event) => {
    returnTo = focusedItem();
    event.preventDefault();
    target = svgPoint(event);
    // Nahe einer Zimmerwand? Dann "Eckpunkt hinzufügen" anbieten
    edgeTarget = nearestRoomEdge(target, Math.max(12, state.view.w / 60));
    if (edgeTarget && newVertex(edgeTarget)) {
      const label = edgeTarget.room.room_number || edgeTarget.room.text || t("Zimmer");
      vertexItem.textContent = t("Eckpunkt hinzufügen ({label})", { label });
      vertexItem.hidden = false;
    } else {
      vertexItem.hidden = true;
    }
    pasteItem.hidden = !hasClipboard();
    fillObjects();
    menu.hidden = false;
    // Am Bildschirmrand nicht überstehen
    const rect = menu.getBoundingClientRect();
    const x = Math.min(event.clientX, window.innerWidth - rect.width - 8);
    const y = Math.min(event.clientY, window.innerHeight - rect.height - 8);
    menu.style.left = `${Math.max(4, x)}px`;
    menu.style.top = `${Math.max(4, y)}px`;
    menu.querySelector('[role="menuitem"]:not([hidden])').focus({ preventScroll: true });
  });
  document.addEventListener("click", hide);
  // Klicks in den Plan zeichnen ihn neu – dann kommt oben kein „click“ an
  document.addEventListener("pointerdown", (event) => { if (!menu.contains(event.target)) hide(); }, true);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") hide();
  });
  window.addEventListener("scroll", hide, { passive: true });
}

let wallEditorEl = null;

export function hideWallEditor() {
  if (wallEditorEl) wallEditorEl.hidden = true;
  hideCornerEditor();
}

/** Die Wände eines Zimmers sind neu nummeriert: gewählte Wand vergessen, sonst gälte das Feld einer anderen. */
export function closeWallEditor() {
  state.selectedWallIndex = null;
  hideWallEditor();
}

/** Kleines schwebendes Feld an der angeklickten Wand: Länge in Metern eingeben.
 *  Verschwindet, sobald die Wand abgewählt wird. */
export function showWallEditor(item, index, { focus = true } = {}) {
  if (!wallEditorEl) {
    wallEditorEl = document.createElement("div");
    wallEditorEl.id = "wall-editor";
    wallEditorEl.innerHTML = `
      <label for="wall-editor-input">${t("Wand {n} (m)", { n: '<span id="wall-editor-nr"></span>' })}</label>
      <input type="number" id="wall-editor-input" step="0.1" min="0.2">`;
    document.body.appendChild(wallEditorEl);
    wallEditorEl.addEventListener("pointerdown", (event) => event.stopPropagation());
  }
  const corners = roomCorners(item);
  const a = corners[index];
  const b = corners[(index + 1) % corners.length];
  const input = wallEditorEl.querySelector("#wall-editor-input");
  wallEditorEl.querySelector("#wall-editor-nr").textContent = String(index + 1);
  input.value = toM(Math.hypot(b.x - a.x, b.y - a.y));
  input.onchange = () => {
    applyWallLength(item, index, Number(input.value));
    if (!wallEditorEl.hidden) showWallEditor(item, index, { focus: false });  // neu positionieren
  };
  input.onkeydown = (event) => {
    if (event.key === "Escape") { closeWallEditor(); render(); }
  };
  const mid = worldToScreen(midPt(a, b));
  wallEditorEl.style.left = `${window.scrollX + Math.max(4, Math.min(mid.x + 12, window.innerWidth - 180))}px`;
  wallEditorEl.style.top = `${window.scrollY + Math.max(4, mid.y + 12)}px`;
  wallEditorEl.hidden = false;
  if (!focus) return;
  input.focus();
  input.select();
}

let rotateIndicatorEl = null;

/** Kleine Grad-Anzeige neben dem Mauszeiger, solange gedreht wird. */
export function showRotateIndicator(worldPoint, degrees) {
  if (!rotateIndicatorEl) {
    rotateIndicatorEl = document.createElement("div");
    rotateIndicatorEl.id = "rotate-indicator";
    document.body.appendChild(rotateIndicatorEl);
  }
  const screen = worldToScreen(worldPoint);
  rotateIndicatorEl.style.left = `${Math.round(screen.x + 16)}px`;
  rotateIndicatorEl.style.top = `${Math.round(screen.y - 30)}px`;
  rotateIndicatorEl.textContent = `${Math.round(degrees)}°`;
  rotateIndicatorEl.hidden = false;
}

export function hideRotateIndicator() {
  if (rotateIndicatorEl) rotateIndicatorEl.hidden = true;
}

let cornerEditorEl = null;

let cornerEditorHideTimer = null;

export function hideCornerEditor() {
  if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
  if (cornerEditorEl) cornerEditorEl.hidden = true;
}

/** Solange der Fokus im Fenster steht, bleibt es, wohin der Mauszeiger auch wandert:
 *  Verschwände es, ginge die Eingabe verloren, und Entf beträfe das Zimmer. */
const cornerEditorFocused = () => Boolean(cornerEditorEl && !cornerEditorEl.hidden
  && cornerEditorEl.contains(document.activeElement));

/** Steht ein getippter, noch nicht übernommener Winkel im Fenster? Dann gilt es weiter seiner Ecke. */
export const cornerEditorInUse = () => cornerEditorFocused()
  && cornerEditorEl.querySelector("#corner-editor-input").value !== cornerEditorEl.dataset.shown;

/** Verzögertes Ausblenden: lässt dem Mauszeiger Zeit, vom Eckgriff in das
 *  Fensterchen zu wechseln (dort wird der Timer wieder abgebrochen). */
export function scheduleCornerEditorHide() {
  if (cornerEditorHideTimer) clearTimeout(cornerEditorHideTimer);
  cornerEditorHideTimer = setTimeout(() => {
    cornerEditorHideTimer = null;
    if (cornerEditorEl && !cornerEditorFocused()) cornerEditorEl.hidden = true;
  }, 350);
}

/** Kleines schwebendes Feld nahe einer Zimmerecke: Innenwinkel anzeigen und
 *  fest vorgeben oder wieder auf Automatisch stellen. Öffnet sich, sobald der
 *  Mauszeiger in die Nähe des Eckgriffs kommt. */
export function showCornerEditor(item, index) {
  if (!cornerEditorEl) {
    cornerEditorEl = document.createElement("div");
    cornerEditorEl.id = "corner-editor";
    cornerEditorEl.innerHTML = `
      <label for="corner-editor-input">${t("Ecke {n} – Winkel (°)", { n: '<span id="corner-editor-nr"></span>' })}</label>
      <input type="number" id="corner-editor-input" step="0.1" min="1" max="359">
      <button type="button" id="corner-editor-auto" class="secondary">${t("Automatisch")}</button>
      <span id="corner-editor-state"></span>`;
    document.body.appendChild(cornerEditorEl);
    cornerEditorEl.addEventListener("pointerdown", (event) => event.stopPropagation());
    cornerEditorEl.addEventListener("pointerenter", () => {
      if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
    });
    cornerEditorEl.addEventListener("pointerleave", scheduleCornerEditorHide);
    cornerEditorEl.addEventListener("focusout", () => {
      if (!cornerEditorEl.matches(":hover")) scheduleCornerEditorHide();
    });
  }
  if (cornerEditorHideTimer) { clearTimeout(cornerEditorHideTimer); cornerEditorHideTimer = null; }
  const points = roomPolygon(item) ? item.points : roomCorners(item);
  if (index >= points.length) return;
  const input = cornerEditorEl.querySelector("#corner-editor-input");
  const stateLabel = cornerEditorEl.querySelector("#corner-editor-state");
  const fixedValue = fixedCornerAngle(item, index);
  cornerEditorEl.querySelector("#corner-editor-nr").textContent = String(index + 1);
  input.value = fixedValue != null
    ? fixedValue
    : Math.round(cornerInteriorAngle(points, index) * 10) / 10;
  cornerEditorEl.dataset.shown = input.value;
  stateLabel.textContent = fixedValue != null ? t("fest") : t("automatisch");
  // Zustand und Position auffrischen; ein inzwischen geschlossenes Fenster bleibt zu
  const refresh = () => { if (!cornerEditorEl.hidden) showCornerEditor(item, index); };
  input.onchange = () => {
    const value = Number(input.value);
    if (!Number.isFinite(value) || value < 1 || value > 359) return;
    if (index >= roomCorners(item).length || fixedCornerAngle(item, index) === value) return;
    fixCornerAngle(item, index, value);
    refresh();  // abgelehnt: bisherigen Wert wieder anzeigen
  };
  input.onkeydown = (event) => {
    if (event.key === "Escape") hideCornerEditor();
    // Auch den angezeigten Wert unverändert festlegen (dafür gibt es kein „change“)
    if (event.key === "Enter") {
      event.preventDefault();
      input.onchange();
    }
  };
  cornerEditorEl.querySelector("#corner-editor-auto").onclick = () => {
    releaseCornerAngle(item, index);
    refresh();
  };
  const screen = worldToScreen(points[index]);
  cornerEditorEl.style.left = `${window.scrollX + Math.max(4, Math.min(screen.x + 14, window.innerWidth - 300))}px`;
  cornerEditorEl.style.top = `${window.scrollY + Math.max(4, screen.y + 14)}px`;
  cornerEditorEl.hidden = false;
}

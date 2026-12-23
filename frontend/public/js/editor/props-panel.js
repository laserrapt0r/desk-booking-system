/* Eigenschaften-Panel (rechts) und Bereichs-Parameter. */
import { api } from "../api.js";
import { el, escapeHtml, latestOnly, setText, showStatus } from "../common.js";
import { cornerInteriorAngle, movePt, polygonSelfIntersects, roomCorners, roomPolygon, unitVec } from "../geometry.js";
import { t, tName } from "../i18n.js";
import { ELEMENT_COLORS, FIXED_COLOR_TYPES, FREE_LABEL_TYPES, typeName } from "../object-types.js";
import { elementLabelAnchor, roomLabelAnchor, roomLabelShift, roomTextStyle } from "../plan-render.js";
import { addCorridorSegment, branchCorridorAt, corridorQuad, corridorWidth, coupleCorridor, decoupleCorridor, dragCorridorCorner, setCorridorWidth, syncCorridorBBox } from "./corridors.js";
import { applyCarry, carriedContents, resizeKeepingAnchor } from "./drag.js";
import { updateAlignActions } from "./align.js";
import { updateGroupActions } from "./group.js";
import { moveRoomCorner } from "./handles.js";
import { deskCrossesWall, isMisplaced, placementValid } from "./placement.js";
import { closeWallEditor } from "./popups.js";
import { focusItem, render } from "./render.js";
import { applyWallLength, fixCornerAngle, fixedCornerAngle, insertCorner, releaseCornerAngle, removeCorner, shiftRoomLabel } from "./rooms.js";
import { deleteSelected, select } from "./selection.js";
import { GRID, markDirty, state, status, toM, toPx } from "./state.js";
import { pushUndo } from "./undo.js";

const searchUsers = latestOnly((query) => api(`/api/users/search?q=${encodeURIComponent(query)}`));

export function numField(id, label, value, step = 0.1) {
  return `
    <div class="field">
      <label for="${id}">${label}</label>
      <input type="number" id="${id}" value="${escapeHtml(value)}" step="${step}">
    </div>`;
}

/** Farbe für <input type="color">: dieses kennt nur #rrggbb und zeigte Kurz-
 *  (#rgb) und Alpha-Formen (#rrggbbaa, z. B. aus Importen) sonst als Schwarz. */
function colorInputValue(color, fallback = "#e5e7eb") {
  const hex = /^#[0-9a-f]+$/i.test(color || "") ? color.slice(1) : "";
  if (hex.length >= 6) return `#${hex.slice(0, 6).toLowerCase()}`;
  if (hex.length >= 3) return `#${[...hex.slice(0, 3)].map((c) => c + c).join("").toLowerCase()}`;
  return fallback;
}

/** Vom Objekt im Plan zu seinem ersten Eigenschaftsfeld. */
export function focusProps() {
  el("props-form").querySelector("input:not(:disabled), select:not(:disabled)")?.focus();
}

let cornersOpen = false;  // Abschnitt „Ecken“ bleibt beim Neuaufbau aufgeklappt

/** Lage der Ecken und der Beschriftung als [Feld-ID, Wert]: Was sich im Plan ziehen lässt, geht auch über Felder. */
function shapeValues(item) {
  const values = [];
  const corners = item.type === "room" ? roomCorners(item) : item.type === "corridor" ? corridorQuad(item) || [] : [];
  corners.forEach((corner, i) => {
    values.push([`prop-corner-${i}-x`, toM(corner.x)], [`prop-corner-${i}-y`, toM(corner.y)]);
    if (item.type === "room") {
      values.push([`prop-corner-${i}-angle`, fixedCornerAngle(item, i) ?? Math.round(cornerInteriorAngle(corners, i) * 10) / 10]);
    }
  });
  if (corners.length && item.type === "corridor") values.push(["prop-length", toM(Math.hypot(corners[1].x - corners[0].x, corners[1].y - corners[0].y))]);
  if (hasLabelPosition(item)) {
    const anchor = labelAnchor(item);
    values.push(["prop-label-x", toM(anchor.x)], ["prop-label-y", toM(anchor.y)]);
    if (item.type !== "room") values.push(["prop-label-rotation", item.label_rotation || 0]);
  }
  return values;
}

const hasLabelPosition = (item) => item.type === "room" || (FREE_LABEL_TYPES.has(item.type) && Boolean(item.text));
/** Lage der Beschriftung, wie sie im Plan steht: In Zimmern weicht sie Tischen aus. */
function labelAnchor(item) {
  if (item.type !== "room") return elementLabelAnchor(item);
  const anchor = roomLabelAnchor(item);
  return { x: anchor.x, y: anchor.y + roomLabelShift(item) };
}

/** Teile des Panels, die je nach Zustand erscheinen, ein- und ausblenden. Umschalten statt neu aufbauen –
 *  sonst verlöre das gerade angesteuerte Feld den Fokus und ein begonnener Klick sein Ziel. */
function showOptionalParts(item) {
  const parts = [["prop-label-place", hasLabelPosition(item)], ["prop-label-reset", item.label_x != null]];
  if (item.type === "room") {
    parts.push(["prop-rectify", Boolean(roomPolygon(item))]);
    roomCorners(item).forEach((_, i) => parts.push([`prop-corner-${i}-auto`, fixedCornerAngle(item, i) != null]));
  }
  for (const [id, visible] of parts) if (el(id)) el(id).hidden = !visible;
}

const angleMode = (item, i) => `(${fixedCornerAngle(item, i) != null ? t("fest") : t("automatisch")})`;

/** Felder je Ecke, bei Zimmern auch Winkel, Entfernen und Einfügen. */
function cornersHtml(item) {
  const value = Object.fromEntries(shapeValues(item));
  const isRoom = item.type === "room";
  const corners = isRoom ? roomCorners(item) : corridorQuad(item) || [];
  return `<details id="prop-corners"${cornersOpen ? " open" : ""}><summary>${t("Ecken")}</summary>${corners.map((_, i) => {
    const id = `prop-corner-${i}`;
    const name = t("Ecke {n}", { n: i + 1 });
    return `<fieldset><legend>${name}</legend>
      ${numField(`${id}-x`, t("X-Position (m)"), value[`${id}-x`])}
      ${numField(`${id}-y`, t("Y-Position (m)"), value[`${id}-y`])}
      ${isRoom ? `${numField(`${id}-angle`, `${t("Winkel (°)")} <span class="hint" id="${id}-mode">${angleMode(item, i)}</span>`, value[`${id}-angle`])}
      <button type="button" class="secondary small" id="${id}-auto" aria-label="${t("Automatisch")}: ${name}">${t("Automatisch")}</button>
      <button type="button" class="secondary small" id="${id}-insert" aria-label="${t("Ecke danach einfügen")}: ${name}">${t("Ecke danach einfügen")}</button>
      <button type="button" class="secondary small" id="${id}-remove" aria-label="${t("Ecke entfernen")}: ${name}">${t("Ecke entfernen")}</button>` : ""}
    </fieldset>`;
  }).join("")}</details>`;
}

/** Hinweis im Panel, solange das Objekt ungültig liegt (im Plan rot). */
function showMisplaced(item) {
  setText(el("prop-misplaced"), isMisplaced(item) ? t("⚠ Ungültige Lage (im Plan rot): So lässt sich der Plan nicht speichern.") : "");
}

export function renderProps(rebuild = true) {
  if (rebuild) {
    updateGroupActions();
    updateAlignActions();
  }
  const form = el("props-form");
  el("props-empty").hidden = Boolean(state.selected);
  const focusId = rebuild && form.contains(document.activeElement) ? document.activeElement.id : "";
  if (!state.selected) {
    form.innerHTML = "";
    if (focusId) focusItem(null);
    return;
  }
  const isMulti = state.multiSelection.length > 1;
  const item = state.selected.ref;
  const isDesk = state.selected.kind === "desk";
  const isCorridor = !isDesk && item.type === "corridor";
  const isRoom = !isDesk && item.type === "room";

  if (!rebuild) {
    const xInput = el("prop-x");
    const yInput = el("prop-y");
    if (xInput && item.x !== undefined) xInput.value = toM(item.x);
    if (yInput && item.y !== undefined) yInput.value = toM(item.y);
    const wInput = el("prop-w");
    const hInput = el("prop-h");
    if (wInput) wInput.value = toM(item.w);
    if (hInput) hInput.value = toM(item.type === "corridor" ? corridorWidth(item) : item.h);
    const rotInput = el("prop-rotation");
    if (rotInput) rotInput.value = item.rotation || 0;
    if (el("prop-active")) el("prop-active").checked = item.is_active !== false;
    for (const [id, value] of shapeValues(item)) if (el(id)) el(id).value = value;
    if (!isDesk) showOptionalParts(item);
    showMisplaced(item);
    if (item.type === "room") {
      const corners = roomCorners(item);
      corners.forEach((_, i) => setText(el(`prop-corner-${i}-mode`), angleMode(item, i)));
      corners.forEach((a, i) => {
        const b = corners[(i + 1) % corners.length];
        const wallInput = el(`prop-wall-${i}`);
        if (wallInput) wallInput.value = toM(Math.hypot(b.x - a.x, b.y - a.y));
      });
    }
    return;
  }

  let html = `<p><strong>${isDesk ? (item.desk_type === "meeting" ? t("Besprechungstisch") : t("Schreibtisch")) : escapeHtml(typeName(item.type))}</strong></p>
    <p class="hint" id="prop-misplaced"></p>`;
  if (isDesk) {
    html += `<div class="field"><label for="prop-name">${t("Name")}</label>
      <input type="text" id="prop-name" value="${escapeHtml(item.name)}" maxlength="255" required></div>`;
    if (deskCrossesWall(item)) {
      html += `<p class="hint" id="desk-wall-hint">${t("⚠ Der Tisch ragt durch eine Wand (orange markiert). Speichern ist möglich, solange seine Mitte im Zimmer liegt.")}</p>`;
    }
  } else {
    if (isRoom) {
      // Wichtigstes Zimmer-Feld zuerst: die Raumnummer
      html += `<div class="field">
        <label for="prop-room-number">${t("Raumnummer")}</label>
        <input type="text" id="prop-room-number" value="${escapeHtml(item.room_number || "")}"
               maxlength="64" placeholder="${t("z. B. 1.014")}">
      </div>`;
    }
    html += `<div class="field"><label for="prop-text">${t("Beschriftung")}</label>
      <input type="text" id="prop-text" value="${escapeHtml(item.text || "")}" maxlength="5000"></div>`;
  }

  if (isCorridor) {
    html += numField("prop-h", t("Gangbreite (m)"), toM(corridorWidth(item)));
    html += numField("prop-length", t("Länge (m)"), Object.fromEntries(shapeValues(item))["prop-length"] ?? "");
    html += cornersHtml(item);
    html += `<p class="hint">${t("Jeder Gangabschnitt ist ein <strong>eigenes Element</strong>: einzeln löschbar (Entf), an- und abkoppelbar, mit <strong>eigener Breite</strong>. <strong>Eckgriffe</strong> formen den Abschnitt frei (auch trapezförmig) und rasten magnetisch an den Ecken anderer Gangabschnitte ein; <strong>Kantengriffe</strong> verschieben jede Seite einzeln (wie bei Zimmern); der <strong>Rotationsgriff</strong> (Kreis im Abschnitt, bei schmalen darüber) dreht den Abschnitt in 15°-Schritten.")}</p>
      <button type="button" class="secondary small" id="prop-add-start">${t("Gangabschnitt anfügen (Anfang)")}</button>
      <button type="button" class="secondary small" id="prop-add-end">${t("Gangabschnitt anfügen (Ende)")}</button>
      <div class="field"><label for="prop-branch-corner">${t("Ecke für den Abzweig")}</label>
        <select id="prop-branch-corner">${[0, 1, 2, 3].map((i) =>
          `<option value="${i}"${i === (state.selectedCorridorVertex ?? 0) ? " selected" : ""}>${t("Ecke {n}", { n: i + 1 })}</option>`).join("")}</select></div>
      <button type="button" class="secondary small" id="prop-branch">${t("Abzweig ab gewählter Ecke")}</button>
      <button type="button" class="secondary small" id="prop-couple">${t("Ankoppeln an nächsten Gangabschnitt")}</button>
      <button type="button" class="secondary small" id="prop-decouple">${t("Abkoppeln (freistellen)")}</button>
      <p class="hint">${t("Angefügte Abschnitte teilen sich die Kante mit dem bestehenden – die Verbindung ist nahtlos, bleibt aber trennbar (Abschnitt wählen und löschen oder abkoppeln).")}</p>`;
  } else if (isRoom) {
    html += numField("prop-x", t("X-Position (m)"), toM(item.x));
    html += numField("prop-y", t("Y-Position (m)"), toM(item.y));
    // Wandabschnitte einzeln konfigurieren (statt Länge/Breite)
    const wallCorners = roomCorners(item);
    html += `<p class="hint">${t("<strong>Wandabschnitte:</strong> Länge je Wand in Metern. Eine Änderung verschiebt nur die Nachbarwand parallel; alle Winkel bleiben erhalten. Neue Ecke: <strong>Rechtsklick auf eine Wand</strong>; Ecke entfernen: <strong>Rechtsklick auf den Eckgriff</strong>. Eckgriffe rasten auf 90° sowie an Wänden und Gängen ein.")}</p>`;
    for (let i = 0; i < wallCorners.length; i += 1) {
      const a = wallCorners[i];
      const b = wallCorners[(i + 1) % wallCorners.length];
      const len = toM(Math.hypot(b.x - a.x, b.y - a.y));
      html += numField(`prop-wall-${i}`, t("Wand {n} (m)", { n: i + 1 }), len);
    }
    html += cornersHtml(item);
    html += `<button type="button" class="secondary small" id="prop-rectify">${t("In Rechteckform umwandeln")}</button>`;
  } else {
    html += numField("prop-x", t("X-Position (m)"), toM(item.x));
    html += numField("prop-y", t("Y-Position (m)"), toM(item.y));
    html += numField("prop-w", t("Länge (m)"), toM(item.w));
    html += numField("prop-h", t("Tiefe (m)"), toM(item.h));
    html += numField("prop-rotation", t("Drehung (Grad)"), item.rotation || 0, 1);
  }
  if (isRoom || (!isDesk && FREE_LABEL_TYPES.has(item.type))) {
    const anchor = labelAnchor(item);
    html += `<fieldset id="prop-label-place"><legend>${t("Lage der Beschriftung")}</legend>
      ${numField("prop-label-x", t("X-Position (m)"), toM(anchor.x))}
      ${numField("prop-label-y", t("Y-Position (m)"), toM(anchor.y))}
      ${isRoom ? "" : numField("prop-label-rotation", t("Drehung (Grad)"), item.label_rotation || 0, 1)}
      <button type="button" class="secondary small" id="prop-label-reset" aria-label="${t("Zurücksetzen")}: ${t("Lage der Beschriftung")}">${t("Zurücksetzen")}</button>
    </fieldset>`;
  }
  // Genormte Schilder (Rettungszeichen, Fluchtwege, WC) haben feste Farben –
  // keine Farbwahl (Katalog: object-types.js, fixedColor)
  if (isDesk || !FIXED_COLOR_TYPES.has(item.type)) {
    html += `<div class="field"><label for="prop-color">${t("Farbe")}</label>
      <input type="color" id="prop-color" value="${colorInputValue(item.color, ELEMENT_COLORS[item.type])}"></div>`;
  }
  if (item.type === "label") {
    html += numField("prop-font-size", t("Schriftgröße"), item.font_size || 14, 1);
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-bold" ${item.bold ? "checked" : ""}>
        <label for="prop-bold">${t("Fett")}</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-italic" ${item.italic ? "checked" : ""}>
        <label for="prop-italic">${t("Kursiv")}</label>
      </div>`;
  }

  if (!isDesk) {
    // Mouseover im Buchungsplan: Standard laut Administration ("Objekte"),
    // je Objekt übersteuerbar
    html += `<div class="field">
      <label for="prop-hover">${t("Mouseover im Buchungsplan")}</label>
      <select id="prop-hover">
        <option value=""${!item.hover ? " selected" : ""}>${t("Standard (laut „Objekte“)")}</option>
        <option value="on"${item.hover === "on" ? " selected" : ""}>${t("Anzeigen")}</option>
        <option value="off"${item.hover === "off" ? " selected" : ""}>${t("Nicht anzeigen")}</option>
      </select>
    </div>`;
  }

  if (item.type === "stairs") {
    // Treppenhaus: Richtung des Pfeils (rauf/runter)
    html += `<div class="field">
      <label for="prop-direction">${t("Treppenrichtung")}</label>
      <select id="prop-direction">
        <option value=""${item.direction !== "down" ? " selected" : ""}>${t("Hinauf ↑")}</option>
        <option value="down"${item.direction === "down" ? " selected" : ""}>${t("Hinab ↓")}</option>
      </select>
    </div>`;
  }

  if (isRoom) {
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-beamer" ${item.beamer ? "checked" : ""}>
        <label for="prop-beamer">${t("Beamer vorhanden")}</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-viko" ${item.viko ? "checked" : ""}>
        <label for="prop-viko">${t("Viko-Anlage vorhanden")}</label>
      </div>
      <div class="checkbox-row">
        <input type="checkbox" id="prop-show-area" ${item.show_area !== false ? "checked" : ""}>
        <label for="prop-show-area">${t("Raumgröße (m²) anzeigen")}</label>
      </div>`;
    // Schriftbild der drei Textausgaben (Beschriftung/Raumnummer/Fläche)
    html += `<h3 class="props-subheading">${t("Schriftbild")}</h3>`;
    for (const [key, label] of [["name", t("Beschriftung")], ["number", t("Raumnummer")], ["area", t("Fläche")]]) {
      const style = roomTextStyle(item, key);
      html += `
        <div class="field"><label for="prop-ts-${key}-size">${t("{label}: Schriftgröße", { label })}</label>
          <input type="number" id="prop-ts-${key}-size" min="6" max="80" step="1"
                 value="${style.font_size}" class="w-6"></div>
        <div class="field"><label for="prop-ts-${key}-color">${t("{label}: Schriftfarbe", { label })}</label>
          <input type="color" id="prop-ts-${key}-color" value="${colorInputValue(style.color)}"></div>
        <div class="checkbox-row">
          <input type="checkbox" id="prop-ts-${key}-bold" ${style.bold ? "checked" : ""}>
          <label for="prop-ts-${key}-bold">${t("{label}: Fett", { label })}</label>
        </div>
        <div class="checkbox-row">
          <input type="checkbox" id="prop-ts-${key}-italic" ${style.italic ? "checked" : ""}>
          <label for="prop-ts-${key}-italic">${t("{label}: Kursiv", { label })}</label>
        </div>`;
    }
  }

  if (isDesk) {
    html += `
      <div class="checkbox-row">
        <input type="checkbox" id="prop-active" ${item.is_active !== false ? "checked" : ""}>
        <label for="prop-active">${t("Buchbar (aktiv)")}</label>
      </div>
      <div class="field">
        <label for="prop-assigned">${t("Fest zugewiesen an")} <span class="hint">${t("(Benutzername, leer = Shared Desk)")}</span></label>
        <input type="text" id="prop-assigned" value="${escapeHtml(item.assigned_username || "")}"
               placeholder="${t("z. B. mmuster")}" list="user-suggestions">
        <datalist id="user-suggestions"></datalist>
        ${item.assigned_display_name ? `<span class="hint" id="prop-assigned-name">${t("Aktuell: {name}", { name: escapeHtml(item.assigned_display_name) })}</span>` : ""}
      </div>
      <fieldset><legend>${t("Ausstattung")}</legend>`;
    for (const def of state.paramDefs.filter((d) => d.applies_to === "desk" || d.applies_to === "both")) {
      const value = item.params?.[def.name] ?? "";
      const fieldId = `deskparam-${def.id}`;
      if (def.value_type === "bool") {
        html += `<div class="checkbox-row">
          <input type="checkbox" id="${fieldId}" data-param="${escapeHtml(def.name)}" ${value === "true" ? "checked" : ""}>
          <label for="${fieldId}">${escapeHtml(tName(def.name))}</label></div>`;
      } else {
        html += `<div class="field"><label for="${fieldId}">${escapeHtml(tName(def.name))}</label>
          <input type="${def.value_type === "int" ? "number" : "text"}" id="${fieldId}"
                 data-param="${escapeHtml(def.name)}" maxlength="255" value="${escapeHtml(value)}"></div>`;
      }
    }
    html += `</fieldset>`;
  }
  html += `<button type="button" class="danger" id="prop-delete">${t("Objekt löschen (Entf)")}</button>`;
  if (isMulti) {
    // Mehrfachauswahl: Eigenschaften des zuletzt gewählten Objekts anzeigen,
    // aber AUSGEGRAUT (nicht bearbeitbar) – gemeinsames Bearbeiten wäre
    // mehrdeutig; Verschieben geht per Maus und Pfeiltasten
    html = `<p class="hint" id="multi-hint">${t("<strong>{n} Objekte ausgewählt</strong> (Strg/Umschalt+Klick wählt an und ab). Gemeinsames Verschieben mit Maus oder Pfeiltasten; <strong>Duplizieren</strong> und <strong>Drehen</strong> über die Schaltflächen über dem Plan; Entf löscht alle. Eigenschaften sind bei Mehrfachauswahl nicht bearbeitbar.", { n: state.multiSelection.length })}</p>` + html;
  }
  form.innerHTML = html;
  if (!isDesk) showOptionalParts(item);
  showMisplaced(item);
  // Der Neuaufbau hat das bediente Feld ersetzt; gibt es keines mehr dafür, weiter beim Objekt
  if (focusId) {
    const field = el(focusId);
    if (field && !field.disabled && !isMulti) field.focus({ preventScroll: true });
    else focusItem(item);
  }
  if (isMulti) {
    for (const control of form.querySelectorAll("input, select, button")) {
      control.disabled = true;
    }
    return;
  }

  const PLACEMENT_KEYS = ["x", "y", "w", "h", "rotation", "is_active"];
  const applyChecked = (candidate, kind) => {
    // Nur Änderungen an Lage und Größe prüfen: Name oder Farbe eines Tischs, der schon
    // ungültig liegt, bleiben änderbar
    if (PLACEMENT_KEYS.some((key) => candidate[key] !== item[key]) && !placementValid(candidate, kind, item)) {
      showStatus(status(), t("Ungültige Position/Größe: Tische müssen in einem Zimmer liegen und dürfen andere Einrichtung nicht überlappen."), "error");
      renderProps(false);  // bisherige Werte wieder zeigen
      return false;
    }
    return true;
  };
  // Zimmer-Verschiebung über X/Y: der Inhalt wandert mit (ermittelt am
  // Zimmer selbst – der Kandidat ist nur eine Kopie und "besitzt" keinen Inhalt).
  // Erst NACH dem Undo-Schnappschuss anwenden, sonst enthielte er schon verschobene Objekte.
  let pendingCarry = null;
  const bind = (id, apply, live = false) => {
    const input = el(id);
    if (!input) return;
    let sessionUndo = false;  // Live-Felder: ein Undo-Schritt je Bearbeitung
    const run = (event, once) => {
      if (input.type === "number") {
        if (input.value === "") {  // geleert oder keine Zahl: bisherigen Wert behalten
          input.value = input.defaultValue;
          renderProps(false);
          return;
        }
        input.defaultValue = input.value;
      }
      const candidate = { ...item };
      pendingCarry = null;
      if (apply(candidate, event.target) === false) {  // abgelehnt, mit Meldung
        renderProps(false);
        return;
      }
      if (!applyChecked(candidate, state.selected.kind)) return;
      if (!once || !sessionUndo) {
        pushUndo();
        sessionUndo = true;
      }
      Object.assign(item, candidate);
      if (pendingCarry) {
        applyCarry(pendingCarry.carry, pendingCarry.dx, pendingCarry.dy);
        pendingCarry = null;
      }
      markDirty(); render();
      if (event.type === "change") {  // begrenzte, abgelehnte und mitgeänderte Werte zeigen
        if (id === "prop-name") input.value = item.name;
        renderProps(false);
      }
    };
    input.addEventListener("change", (event) => run(event, live));
    if (live) {
      // Beschriftungen sofort bei jedem Tastendruck übernehmen – so geht
      // nichts verloren, wenn direkt danach ein anderes Objekt angeklickt wird
      input.addEventListener("input", (event) => run(event, true));
      input.addEventListener("focus", () => { sessionUndo = false; });
    }
  };
  bind("prop-name", (c, input) => { c.name = input.value.trim() || c.name; }, true);
  bind("prop-text", (c, input) => { c.text = input.value; }, true);
  bind("prop-x", (c, input) => {
    const newX = toPx(Number(input.value));
    const dx = newX - c.x;
    pendingCarry = { carry: carriedContents([item]), dx, dy: 0 };
    if (roomPolygon(c)) {
      c.points = c.points.map((p) => ({ x: p.x + dx, y: p.y }));
    }
    shiftRoomLabel(c, dx, 0);
    c.x = newX;
  });
  bind("prop-y", (c, input) => {
    const newY = toPx(Number(input.value));
    const dy = newY - c.y;
    pendingCarry = { carry: carriedContents([item]), dx: 0, dy };
    if (roomPolygon(c)) {
      c.points = c.points.map((p) => ({ x: p.x, y: p.y + dy }));
    }
    shiftRoomLabel(c, 0, dy);
    c.y = newY;
  });
  bind("prop-w", (c, input) => {
    resizeKeepingAnchor(c, Math.max(GRID, toPx(Number(input.value))), c.h);
  });
  bind("prop-h", (c, input) => {
    // Wände dürfen wie beim Ziehen dünner als das Raster sein
    const newH = Math.max(c.type === "wall" ? 2 : GRID, toPx(Number(input.value)));
    if (c.type === "corridor") {
      // Gangbreite exakt setzen (Anker: Seite 0-1 bleibt stehen)
      if (corridorQuad(c)) setCorridorWidth(c, newH);
      else c.h = newH;
      return;
    }
    resizeKeepingAnchor(c, c.w, newH);
  });
  bind("prop-rotation", (c, input) => { c.rotation = Number(input.value) % 360; });
  bind("prop-color", (c, input) => { c.color = input.value; });
  bind("prop-hover", (c, input) => { c.hover = input.value; });
  bind("prop-direction", (c, input) => { c.direction = input.value; });
  bind("prop-font-size", (c, input) => {
    c.font_size = Math.max(6, Math.min(80, Number(input.value) || 14));
  });
  bind("prop-bold", (c, input) => { c.bold = input.checked; });
  bind("prop-italic", (c, input) => { c.italic = input.checked; });
  // Zimmer: Schriftbild je Textausgabe (liest alle vier Felder der Gruppe)
  for (const key of ["name", "number", "area"]) {
    const applyStyle = (c) => {
      c.text_styles = {
        ...(item.text_styles || {}),
        [key]: {
          font_size: Math.max(6, Math.min(80, Number(el(`prop-ts-${key}-size`)?.value) || 12)),
          color: el(`prop-ts-${key}-color`)?.value || "",
          bold: !!el(`prop-ts-${key}-bold`)?.checked,
          italic: !!el(`prop-ts-${key}-italic`)?.checked,
        },
      };
    };
    for (const suffix of ["size", "color", "bold", "italic"]) {
      bind(`prop-ts-${key}-${suffix}`, applyStyle);
    }
  }
  bind("prop-active", (c, input) => { c.is_active = input.checked; });
  bind("prop-beamer", (c, input) => { c.beamer = input.checked; });
  bind("prop-viko", (c, input) => { c.viko = input.checked; });
  bind("prop-show-area", (c, input) => { c.show_area = input.checked; });
  bind("prop-room-number", (c, input) => { c.room_number = input.value.trim(); }, true);
  bind("prop-assigned", (c, input) => {
    c.assigned_username = input.value.trim().toLowerCase();
    delete c.assigned_display_name;  // gehört zur bisherigen Person
    el("prop-assigned-name")?.remove();
  });
  // Vorschläge für die feste Zuweisung (Benutzersuche)
  el("prop-assigned")?.addEventListener("input", async (event) => {
    const query = event.target.value.trim();
    if (query.length < 2) return;
    try {
      // Nur die Antwort der zuletzt gestellten Suche anzeigen (Tipp-Race)
      const response = await searchUsers(query);
      if (response.stale) return;
      const results = response.value;
      el("user-suggestions").innerHTML = results
        .map((u) => `<option value="${escapeHtml(u.username)}">${escapeHtml(u.display_name)}</option>`)
        .join("");
    } catch { /* Suche optional */ }
  });
  for (const input of form.querySelectorAll("[data-param]")) {
    input.addEventListener("change", () => {
      pushUndo();
      item.params = item.params || {};
      item.params[input.dataset.param] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty(); render();
    });
  }
  if (isRoom) {
    roomCorners(item).forEach((_, i) => {
      // Gleiche Logik wie das Inline-Längenfeld
      el(`prop-wall-${i}`)?.addEventListener("change", (event) => {
        if (event.target.value === "") renderProps(false);
        else applyWallLength(item, i, Number(event.target.value));
      });
    });
  }
  el("prop-corners")?.addEventListener("toggle", (event) => { cornersOpen = event.target.open; });
  const corners = isRoom ? roomCorners(item) : isCorridor ? corridorQuad(item) || [] : [];
  corners.forEach((_, i) => {
    const id = `prop-corner-${i}`;
    const move = () => {
      const [x, y] = [el(`${id}-x`), el(`${id}-y`)];
      if (x.value === "" || y.value === "") return renderProps(false);
      const pos = { x: toPx(Number(x.value)), y: toPx(Number(y.value)) };
      if (isRoom) return moveRoomCorner(item, i, pos);
      pushUndo();
      dragCorridorCorner(item, i, pos, true);
      markDirty(); render();
      return renderProps(false);
    };
    el(`${id}-x`).addEventListener("change", move);
    el(`${id}-y`).addEventListener("change", move);
    el(`${id}-angle`)?.addEventListener("change", (event) => {
      const value = Number(event.target.value);
      if (event.target.value === "" || value < 1 || value > 359 || !fixCornerAngle(item, i, value)) renderProps(false);
    });
    el(`${id}-auto`)?.addEventListener("click", () => {
      releaseCornerAngle(item, i);
      el(`${id}-angle`)?.focus();  // der Knopf ist jetzt weg
    });
    el(`${id}-insert`)?.addEventListener("click", () => {
      if (!insertCorner(item, i)) return;
      render(); renderProps();
      el(`prop-corner-${i + 1}-x`)?.focus();
    });
    el(`${id}-remove`)?.addEventListener("click", () => removeCorner(item, i));
  });
  bind("prop-length", (c, input) => {
    const quad = corridorQuad(c);
    const along = unitVec(quad[1].x - quad[0].x, quad[1].y - quad[0].y);
    const distance = Math.max(GRID, toPx(Number(input.value))) - Math.hypot(quad[1].x - quad[0].x, quad[1].y - quad[0].y);
    const corners = quad.map((p, i) => (i === 1 || i === 2 ? movePt(p, along, distance) : { ...p }));
    if (polygonSelfIntersects(corners)) {  // Trapez: die kürzere Gegenseite klappte um
      showStatus(status(), t("Mit dieser Länge würden sich die Seiten des Gangabschnitts überschneiden."), "error");
      return false;
    }
    c.corners = corners;
    syncCorridorBBox(c);
    return true;
  });
  const moveLabel = (c) => {
    c.label_x = toPx(Number(el("prop-label-x").value));
    c.label_y = toPx(Number(el("prop-label-y").value));
  };
  bind("prop-label-x", moveLabel);
  bind("prop-label-y", moveLabel);
  bind("prop-label-rotation", (c, input) => { c.label_rotation = Math.round((((Number(input.value) % 360) + 360) % 360) * 100) / 100; });
  el("prop-label-reset")?.addEventListener("click", () => {
    pushUndo();
    delete item.label_x;
    delete item.label_y;
    if (!isRoom) delete item.label_rotation;  // bei Zimmern gehört sie zur Lage des Zimmers
    markDirty(); render(); renderProps();
    el("prop-label-x").focus();
  });
  el("prop-rectify")?.addEventListener("click", () => {
    // Polygon-Zimmer zurück in ein Rechteck (Hüllrechteck) wandeln; fest
    // vorgegebene Eckwinkel gehörten zur alten Form
    pushUndo();
    delete item.points;
    delete item.corner_angles;
    // Mit dem Zimmer gedrehte Beschriftung (in gedrehter Ansicht eingefügt)
    // steht im Rechteck wieder gerade
    delete item.label_rotation;
    closeWallEditor();
    markDirty();
    select({ kind: "element", ref: item });
  });
  el("prop-add-end")?.addEventListener("click", () => addCorridorSegment(item, "end"));
  el("prop-add-start")?.addEventListener("click", () => addCorridorSegment(item, "start"));
  el("prop-branch")?.addEventListener("click", () => {
    branchCorridorAt(item, Number(el("prop-branch-corner").value));
  });
  el("prop-couple")?.addEventListener("click", () => coupleCorridor(item));
  el("prop-decouple")?.addEventListener("click", () => decoupleCorridor(item));
  el("prop-delete").addEventListener("click", deleteSelected);
}

export function renderRoomParams() {
  const box = el("room-params");
  const defs = state.paramDefs.filter((d) => d.applies_to === "room" || d.applies_to === "both");
  if (!defs.length) {
    box.innerHTML = `<p class="hint">${t("Keine Bereichs-Parameter definiert.")}</p>`;
    return;
  }
  box.innerHTML = defs
    .map((def) => {
      const value = state.roomParams[def.name] ?? "";
      const fieldId = `roomparam-${def.id}`;
      if (def.value_type === "bool") {
        return `<div class="checkbox-row">
          <input type="checkbox" id="${fieldId}" data-roomparam="${escapeHtml(def.name)}" ${value === "true" ? "checked" : ""}>
          <label for="${fieldId}">${escapeHtml(tName(def.name))}</label></div>`;
      }
      return `<div class="field"><label for="${fieldId}">${escapeHtml(tName(def.name))}</label>
        <input type="${def.value_type === "int" ? "number" : "text"}" id="${fieldId}"
               data-roomparam="${escapeHtml(def.name)}" maxlength="255" value="${escapeHtml(value)}"></div>`;
    })
    .join("");
  for (const input of box.querySelectorAll("[data-roomparam]")) {
    input.addEventListener("change", () => {
      pushUndo();
      state.roomParams[input.dataset.roomparam] = input.type === "checkbox" ? String(input.checked) : input.value;
      markDirty();
    });
  }
}

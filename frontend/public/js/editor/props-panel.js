/* Eigenschaften-Panel (rechts) und Bereichs-Parameter. */
import { api } from "../api.js";
import { el, escapeHtml, latestOnly, showStatus } from "../common.js";
import { roomCorners, roomPolygon } from "../geometry.js";
import { t, tName } from "../i18n.js";
import { ELEMENT_COLORS, FIXED_COLOR_TYPES, TYPE_LABELS } from "../object-types.js";
import { roomTextStyle } from "../plan-render.js";
import { addCorridorSegment, branchCorridorAt, corridorQuad, corridorWidth, coupleCorridor, decoupleCorridor, setCorridorWidth } from "./corridors.js";
import { applyCarry, carriedContents, resizeKeepingAnchor } from "./drag.js";
import { updateAlignActions } from "./align.js";
import { updateGroupActions } from "./group.js";
import { deskCrossesWall, placementValid } from "./placement.js";
import { render } from "./render.js";
import { applyWallLength, shiftRoomLabel } from "./rooms.js";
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

export function renderProps(rebuild = true) {
  if (rebuild) {
    updateGroupActions();
    updateAlignActions();
  }
  const form = el("props-form");
  el("props-empty").hidden = Boolean(state.selected);
  if (!state.selected) { form.innerHTML = ""; return; }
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
    if (item.type === "room") {
      const corners = roomCorners(item);
      corners.forEach((a, i) => {
        const b = corners[(i + 1) % corners.length];
        const wallInput = el(`prop-wall-${i}`);
        if (wallInput) wallInput.value = toM(Math.hypot(b.x - a.x, b.y - a.y));
      });
    }
    return;
  }

  let html = `<p><strong>${isDesk ? (item.desk_type === "meeting" ? t("Besprechungstisch") : t("Schreibtisch")) : escapeHtml(TYPE_LABELS[item.type] || item.type)}</strong></p>`;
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

  const isPolygonRoom = isRoom && Boolean(roomPolygon(item));
  if (isCorridor) {
    html += numField("prop-h", t("Gangbreite (m)"), toM(corridorWidth(item)));
    html += `<p class="hint">${t("Jeder Gangabschnitt ist ein <strong>eigenes Element</strong>: einzeln löschbar (Entf), an- und abkoppelbar, mit <strong>eigener Breite</strong>. <strong>Eckgriffe</strong> formen den Abschnitt frei (auch trapezförmig) und rasten magnetisch an den Ecken anderer Gangabschnitte ein; <strong>Kantengriffe</strong> verschieben jede Seite einzeln (wie bei Zimmern); der <strong>Rotationsgriff</strong> (Kreis im Abschnitt, bei schmalen darüber) dreht den Abschnitt in 15°-Schritten.")}</p>
      <button type="button" class="secondary small" id="prop-add-start">${t("Gangabschnitt anfügen (Anfang)")}</button>
      <button type="button" class="secondary small" id="prop-add-end">${t("Gangabschnitt anfügen (Ende)")}</button>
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
    if (isPolygonRoom) {
      html += `<button type="button" class="secondary small" id="prop-rectify">${t("In Rechteckform umwandeln")}</button>`;
    }
  } else {
    html += numField("prop-x", t("X-Position (m)"), toM(item.x));
    html += numField("prop-y", t("Y-Position (m)"), toM(item.y));
    html += numField("prop-w", t("Länge (m)"), toM(item.w));
    html += numField("prop-h", t("Tiefe (m)"), toM(item.h));
    html += numField("prop-rotation", t("Drehung (Grad)"), item.rotation || 0, 1);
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
    html += `<h4 class="props-subheading">${t("Schriftbild")}</h4>`;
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
        ${item.assigned_display_name ? `<span class="hint">${t("Aktuell: {name}", { name: escapeHtml(item.assigned_display_name) })}</span>` : ""}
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
                 data-param="${escapeHtml(def.name)}" value="${escapeHtml(value)}"></div>`;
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
      renderProps();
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
      apply(candidate, event.target);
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
  bind("prop-assigned", (c, input) => { c.assigned_username = input.value.trim().toLowerCase(); });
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
  el("prop-rectify")?.addEventListener("click", () => {
    // Polygon-Zimmer zurück in ein Rechteck (Hüllrechteck) wandeln; fest
    // vorgegebene Eckwinkel gehörten zur alten Form
    pushUndo();
    delete item.points;
    delete item.corner_angles;
    // Mit dem Zimmer gedrehte Beschriftung (in gedrehter Ansicht eingefügt)
    // steht im Rechteck wieder gerade
    delete item.label_rotation;
    markDirty();
    select({ kind: "element", ref: item });
  });
  el("prop-add-end")?.addEventListener("click", () => addCorridorSegment(item, "end"));
  el("prop-add-start")?.addEventListener("click", () => addCorridorSegment(item, "start"));
  el("prop-branch")?.addEventListener("click", () => {
    if (state.selectedCorridorVertex === null || state.selectedCorridorVertex === undefined) {
      showStatus(status(), t("Bitte zuerst im Plan eine Ecke des Gangabschnitts anklicken – dort beginnt der Abzweig."), "error");
      return;
    }
    branchCorridorAt(item, Math.min(state.selectedCorridorVertex, 3));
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
               data-roomparam="${escapeHtml(def.name)}" value="${escapeHtml(value)}"></div>`;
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

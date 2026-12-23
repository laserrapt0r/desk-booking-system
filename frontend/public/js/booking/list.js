/* Listenansicht der Schreibtische mit Such- und Ausstattungsfiltern. */
import { compareNames, el, escapeHtml, nameAction, setText } from "../common.js";
import { t, tName } from "../i18n.js";
import { openDialog } from "./dialog.js";
import { centerPlanOnDesk } from "./plan.js";
import { STATE_LABELS, deskState, state, zimmerContaining } from "./state.js";

export function paramsText(params) {
  return Object.entries(params || {})
    .map(([k, v]) => `${tName(k)}: ${v === "true" ? t("ja") : v === "false" ? t("nein") : v}`)
    .join(", ") || "–";
}

/** Wechselt zur Planansicht und zentriert das Zimmer des Schreibtischs. */
export function showDeskInPlan(desk) {
  setView("plan");
  const zimmer = zimmerContaining(desk.x + desk.w / 2, desk.y + desk.h / 2);
  centerPlanOnDesk(desk, zimmer);
  el("view-plan").focus({ preventScroll: true });  // die Liste mit dem gedrückten Knopf ist jetzt ausgeblendet
}

/** Such- und Ausstattungsfilter der Schreibtisch-Liste: Die Suche greift nur
 *  auf Schreibtisch und Raum; die Checkboxen filtern nach Ausstattung.
 *  Raum-Gruppenzeilen bleiben nur sichtbar, solange sie sichtbare Tische haben. */
export function applyDeskSearch() {
  const query = el("desk-search").value.trim().toLowerCase();
  const needMin2 = el("filter-min2").checked;
  const needDock = el("filter-dock").checked;
  const needHeight = el("filter-height").checked;
  const needSingle = el("filter-single").checked;
  const needBeamer = el("filter-beamer").checked;
  const needWebcam = el("filter-webcam").checked;
  const rows = el("desk-table").querySelectorAll("tbody tr");
  let visible = 0;
  const groupHasVisible = {};
  rows.forEach((row) => {
    if (row.classList.contains("desk-group")) return;
    const match = (!query || (row.dataset.search || "").includes(query))
      && (!needMin2 || row.dataset.min2 === "1")
      && (!needDock || row.dataset.dock === "1")
      && (!needHeight || row.dataset.height === "1")
      && (!needSingle || row.dataset.single === "1")
      && (!needBeamer || row.dataset.beamer === "1")
      && (!needWebcam || row.dataset.webcam === "1");
    row.hidden = !match;
    if (match) {
      visible += 1;
      groupHasVisible[row.dataset.group] = true;
    }
  });
  rows.forEach((row) => {
    if (row.classList.contains("desk-group")) {
      row.hidden = !groupHasVisible[row.dataset.group];
    }
  });
  const filtered = query || needMin2 || needDock || needHeight || needSingle || needBeamer || needWebcam;
  setText(el("desk-search-empty"), !filtered || !rows.length ? ""
    : visible ? t("Gefundene Schreibtische: {n}", { n: visible }) : t("Keine Schreibtische passen zur Suche."));
}

export function renderList() {
  const tbody = el("desk-table").querySelector("tbody");
  tbody.innerHTML = "";
  if (!state.currentRoom) return;

  // Je Zimmer-Element eine Gruppe (nicht je Nummer/Beschriftung: zwei gleich
  // benannte Zimmer bleiben getrennt); Gruppen aufsteigend nach Raumnummer,
  // Tische innerhalb der Gruppe aufsteigend nach Name
  const groups = new Map();  // Zimmer-Element (null = ohne) -> { key, zimmerEl, zimmer, desks }
  for (const desk of state.currentRoom.desks) {
    const zimmerEl = zimmerContaining(desk.x + desk.w / 2, desk.y + desk.h / 2) || null;
    if (!groups.has(zimmerEl)) {
      const zimmer = (zimmerEl?.room_number || "").trim() || (zimmerEl?.text || "").trim();
      groups.set(zimmerEl, { key: String(groups.size), zimmerEl, zimmer, desks: [] });
    }
    groups.get(zimmerEl).desks.push(desk);
  }
  const sortedGroups = [...groups.values()].sort((a, b) => {
    // Tische ohne Zimmer bzw. unbenannte Zimmer ("Raum –") ans Ende
    if (!a.zimmer || !b.zimmer) return Number(!a.zimmer) - Number(!b.zimmer);
    return compareNames(a.zimmer, b.zimmer);
  });

  for (const { key, zimmerEl, zimmer, desks } of sortedGroups) {
    const roomTech = [zimmerEl?.viko && t("Viko-Anlage vorhanden"), zimmerEl?.beamer && t("Beamer vorhanden")].filter(Boolean).join(", ");
    const groupRow = document.createElement("tr");
    groupRow.className = "desk-group";
    groupRow.dataset.group = key;
    groupRow.innerHTML = `<th scope="colgroup" colspan="5">${t("Raum {room}", { room: escapeHtml(zimmer || "–") })}</th>`;
    tbody.appendChild(groupRow);

    desks.sort((a, b) => compareNames(a.name, b.name));
    for (const desk of desks) {
      const occupancy = deskState(desk);
      const stateLabel = occupancy === "assigned" && desk.assigned_to
        ? t("fest: {name}", { name: desk.assigned_to }) : STATE_LABELS[occupancy];
      const badge = occupancy === "free" ? "green"
        : ["partial", "inactive", "unknown"].includes(occupancy) ? "gray"
        : occupancy === "assigned" ? "blue" : "red";
      const typeHint = desk.desk_type === "meeting" ? ` (${t("Besprechungstisch")})` : "";
      const row = document.createElement("tr");
      row.innerHTML = `
        <th scope="row">${escapeHtml(desk.name)}${typeHint}</th>
        <td>${escapeHtml(zimmer || "–")}${roomTech ? `<div class="hint">${roomTech}</div>` : ""}</td>
        <td>${escapeHtml(paramsText(desk.params))}</td>
        <td><span class="badge ${badge}">${escapeHtml(stateLabel)}</span></td>
        <td></td>`;
      // Suchtext (nur Schreibtisch + Raum) und Ausstattungs-Flags für die Filter
      const params = desk.params || {};
      row.dataset.group = key;
      row.dataset.search = `${desk.name} ${zimmer}`.toLowerCase();
      row.dataset.min2 = Number(params["Anzahl Bildschirme"] || 0) >= 2 ? "1" : "0";
      row.dataset.dock = params["Dockingstation"] === "true" ? "1" : "0";
      row.dataset.height = params["Höhenverstellbar"] === "true" ? "1" : "0";
      // Einzelbüro: der Tisch steht alleine in seinem Zimmer
      row.dataset.single = zimmerEl && desks.length === 1 ? "1" : "0";
      // Beamer: Eigenschaft des Zimmers, in dem der Tisch steht
      row.dataset.beamer = zimmerEl?.beamer ? "1" : "0";
      row.dataset.webcam = params["Webcam"] === "true" ? "1" : "0";
      const actions = row.lastElementChild;
      if (occupancy !== "inactive" && occupancy !== "unknown") {
        // Nicht buchbare Tische: kein Buchen-Knopf (nur Anzeige + "Zum Raumplan")
        const details = document.createElement("button");
        details.type = "button";
        details.dataset.focusKey = `list-${desk.id}`;
        details.className = "small";
        details.textContent = t("Details / Buchen");
        nameAction(details, desk.name);
        details.addEventListener("click", () => openDialog(desk));
        actions.append(details);
      }
      const toPlan = document.createElement("button");
      toPlan.type = "button";
      toPlan.className = "small secondary";
      toPlan.style.marginLeft = "0.3rem";
      toPlan.textContent = t("Zum Raumplan");
      nameAction(toPlan, desk.name);
      toPlan.addEventListener("click", () => showDeskInPlan(desk));
      actions.append(toPlan);
      tbody.appendChild(row);
    }
  }
  applyDeskSearch();
}

export function setView(which) {
  el("plan-view").hidden = which !== "plan";
  el("list-view").hidden = which !== "list";
  el("view-plan").setAttribute("aria-pressed", String(which === "plan"));
  el("view-list").setAttribute("aria-pressed", String(which === "list"));
}

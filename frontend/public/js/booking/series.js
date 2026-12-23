/* Serienbuchung im Buchungsdialog: Wochentage, Rhythmus, letzter Tag und Vorschau der Termine. */
import { api } from "../api.js";
import { el, escapeHtml, fmtDate, latestOnly, weekdayIso, setText } from "../common.js";
import { locale, t } from "../i18n.js";
import { state } from "./state.js";

const weekdayFmt = new Intl.DateTimeFormat(locale, { weekday: "short", timeZone: "UTC" });
/** Kurzname eines Wochentags, 0 = Montag (der 1.1.2024 war einer). */
const weekdayName = (day) => weekdayFmt.format(new Date(Date.UTC(2024, 0, 1 + day)));
const mondayBased = (iso) => (weekdayIso(iso) + 6) % 7;

const dayInputs = () => [...el("series-days").querySelectorAll("input")];

export const seriesActive = () => !el("series-box").hidden && el("series-on").checked;

/** Angaben zur Serie als Ergänzung der Buchungsanfrage. */
export function seriesFields() {
  return {
    until: el("series-until").value,
    weekdays: dayInputs().filter((input) => input.checked).map((input) => Number(input.value)),
    every_weeks: Number(el("series-weeks").value),
    skip_holidays: el("series-skip").checked,
  };
}

/** Meldung, was noch fehlt, sonst "". */
export function seriesProblem() {
  const { until, weekdays } = seriesFields();
  if (!weekdays.length) return t("Bitte mindestens einen Wochentag wählen.");
  if (!until || until < el("booking-date").value) return t("Bitte den letzten Tag der Serie wählen.");
  return "";
}

/** Beim Öffnen des Dialogs: keine Serie, vorbelegt mit dem Wochentag des gewählten Datums. */
export function resetSeries() {
  const date = el("booking-date").value;
  const { permissions } = state.me.user;
  el("series-box").hidden = !(permissions.includes("booking.series") && permissions.includes("booking.create"));
  el("series-on").checked = false;
  el("series-weeks").value = "1";
  el("series-skip").checked = true;
  el("series-until").min = date;
  el("series-until").max = el("booking-date").max;
  el("series-until").value = el("booking-date").max;
  for (const input of dayInputs()) input.checked = Boolean(date) && Number(input.value) === mondayBased(date);
  syncSeries();
}

function syncSeries() {
  const active = seriesActive();
  el("series-options").hidden = !active;
  // Ausgeblendet dürfte ein ungültiges Datum das Absenden sonst stumm blockieren
  el("series-until").disabled = !active;
  el("dialog-book").textContent = active ? t("Serie buchen") : t("Buchen");
}

const fetchPreview = latestOnly((body) => api("/api/bookings/series", { method: "POST", body }));
let timer = null;

/** Termine mit Grund, falls einer entfällt. */
export function seriesListHtml(days) {
  return `<ul>${days.map((day) => {
    const holiday = day.ok && day.holiday ? ` <span class="badge blue">${escapeHtml(day.holiday)}</span>` : "";
    const reason = day.ok ? "" : ` – ${escapeHtml(day.reason)}${day.holiday ? ` (${escapeHtml(day.holiday)})` : ""}`;
    return `<li${day.ok ? "" : ' class="series-skipped"'}>${weekdayName(mondayBased(day.date))}, ${fmtDate(day.date)}${holiday}${reason}</li>`;
  }).join("")}</ul>`;
}

/** Vorschau erneuern; `targetProblem()` nennt, was zur Person noch fehlt, `payload()` liefert die Anfrage. */
function updatePreview(targetProblem, payload) {
  clearTimeout(timer);
  fetchPreview.invalidate();
  /** Vorgelesen wird nur die Zusammenfassung, nicht bei jeder Eingabe die ganze Terminliste. */
  const show = (summary, list = "") => {
    if (el("series-summary").innerHTML !== summary) el("series-summary").innerHTML = summary;
    el("series-list").innerHTML = list;
  };
  const note = (text) => show(`<span class="hint">${escapeHtml(text)}</span>`);
  if (!seriesActive()) return show("");
  const problem = seriesProblem() || targetProblem();
  if (problem) return note(problem);
  const body = payload();
  timer = setTimeout(async () => {
    try {
      const response = await fetchPreview({ ...body, preview: true });
      if (response.stale) return;
      const { days, booked } = response.value;
      show(`<strong>${t("{n} von {total} Terminen buchbar", { n: booked, total: days.length })}</strong>`, seriesListHtml(days));
    } catch (err) {
      note(err.message);
    }
  }, 250);
  return undefined;
}

export function setupSeries(targetProblem, payload) {
  el("series-days").innerHTML = [0, 1, 2, 3, 4, 5, 6].map((day) => `
    <label class="inline-check"><input type="checkbox" value="${day}"> ${weekdayName(day)}</label>`).join("");
  // Jede Eingabe im Formular kann die möglichen Termine ändern (Zeit, Person, Serie)
  el("booking-form").addEventListener("change", () => {
    syncSeries();
    updatePreview(targetProblem, payload);
  });
  el("desk-dialog").addEventListener("close", () => {
    clearTimeout(timer);
    fetchPreview.invalidate();
    setText(el("series-summary"), "");
    el("series-list").innerHTML = "";
  });
}

/* Profilseite: Kontodaten anzeigen, Passwort ändern (nur lokale Konten). */
import { api, clearMe } from "./api.js";
import { initShell, showStatus, escapeHtml, fieldError, guard, refocus } from "./common.js";
import { LANGUAGES, t } from "./i18n.js";

const status = document.getElementById("page-status");

/** Kalender-Abo: Der Link ist nur direkt nach dem Erzeugen sichtbar (der Server speichert nur seinen Hash).
 *  Rückgabe: Funktion, die das Abo als beendet anzeigt. */
async function setupCalendar() {
  const el = (id) => document.getElementById(id);
  const { enabled, active } = await api("/api/me/calendar");
  if (!enabled && !active) return () => {};
  let current = active;
  const show = () => {
    el("calendar-state").textContent = current ? t("Es ist ein Kalenderlink eingerichtet.") : t("Es ist kein Kalenderlink eingerichtet.");
    el("calendar-create").textContent = current ? t("Neuen Link erzeugen") : t("Link erzeugen");
    el("calendar-create").hidden = !enabled;
    el("calendar-delete").hidden = !current;
  };
  const ended = () => {
    current = false;
    el("calendar-link").value = "";
    el("calendar-link-box").hidden = true;
    show();
  };
  el("calendar-create").addEventListener("click", guard(async () => {
    if (current && !confirm(t("Der bisherige Link funktioniert danach nicht mehr. Neuen Link erzeugen?"))) return;
    const { path } = await api("/api/me/calendar", { method: "POST" });
    current = true;
    el("calendar-link").value = location.origin + path;
    el("calendar-link-box").hidden = false;
    show();
    el("calendar-link").select();
  }, status));
  el("calendar-delete").addEventListener("click", guard(async () => {
    if (!confirm(t("Kalender-Abo abschalten? Der Link funktioniert danach nicht mehr."))) return;
    await api("/api/me/calendar", { method: "DELETE" });
    ended();
    showStatus(status, t("Das Kalender-Abo ist abgeschaltet."), "success");
    refocus("#calendar-create:not([hidden])");
  }, status));
  el("calendar-copy").addEventListener("click", async () => {
    el("calendar-link").select();
    try {
      await navigator.clipboard.writeText(el("calendar-link").value);
      showStatus(status, t("Link kopiert."), "success");
    } catch {  // nur über HTTPS erlaubt: Der Link ist markiert
      showStatus(status, t("Der Link ist markiert, bitte mit Strg+C kopieren."), "info");
    }
  });
  show();
  el("calendar-card").hidden = false;
  return ended;
}

async function init() {
  const me = await initShell(null);
  const user = me.user;
  const forced = user.must_change_password;
  if (forced) {
    showStatus(status,
      t("Bitte ändern Sie Ihr Passwort, bevor Sie das System weiter nutzen können."), "warning");
  }
  document.getElementById("profile-data").innerHTML = `
    <dt>${t("Name")}</dt><dd>${escapeHtml(user.display_name)}</dd>
    <dt>${t("Benutzername")}</dt><dd>${escapeHtml(user.username)}</dd>
    <dt>${t("E-Mail")}</dt><dd>${escapeHtml(user.email || "–")}</dd>
    <dt>${t("Kontotyp")}</dt><dd>${user.auth_source === "ldap" ? "Active Directory (AD)" : t("Lokales Konto")}</dd>
    <dt>${t("Berechtigungen")}</dt><dd>${user.permissions.map(escapeHtml).join(", ") || "–"}</dd>`;

  const language = document.getElementById("language");
  for (const [code, name] of Object.entries(LANGUAGES)) language.add(new Option(name, code));
  language.value = user.forced_language || user.language || "";
  if (user.forced_language) {
    language.disabled = true;
    document.getElementById("language-save").hidden = true;
    document.getElementById("language-hint").textContent = t("Die Sprache ist durch Ihre Rolle vorgegeben. Sie gilt für die Oberfläche und für E-Mails an Sie.");
  }
  // Erst auf Knopfdruck: Beim Blättern mit den Pfeiltasten lüde die Seite sonst nach jeder Sprache neu
  document.getElementById("language-save").addEventListener("click", guard(async () => {
    await api("/api/me/language", { method: "PUT", body: { language: language.value } });
    clearMe();
    location.reload();
  }, status));

  const calendarEnded = forced ? () => {} : await setupCalendar();

  if (user.auth_source === "local") {
    document.getElementById("password-card").hidden = false;
    document.getElementById("password-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const newPassword = document.getElementById("new-password").value;
      if (newPassword !== document.getElementById("new-password2").value) {
        fieldError(document.getElementById("new-password2"), status, t("Die neuen Passwörter stimmen nicht überein."));
        return;
      }
      try {
        await api("/api/me/password", {
          method: "POST",
          body: {
            current_password: document.getElementById("current-password").value,
            new_password: newPassword,
          },
        });
        event.target.reset();
        clearMe();
        if (forced) {
          // Pflichtwechsel erledigt: Sitzung neu laden und zur Startseite
          showStatus(status, t("Das Passwort wurde geändert. Sie werden weitergeleitet…"), "success");
          location.href = "/";
          return;
        }
        calendarEnded();  // der Server hat den Link mit dem alten Passwort widerrufen
        showStatus(status, t("Das Passwort wurde geändert."), "success");
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
  }
}

init().catch((err) => showStatus(status, err.message, "error"));

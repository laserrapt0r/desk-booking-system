/* Gemeinsames Gerüst der Administrationsseiten: Shell + Unternavigation + Zugriffsschutz. */
import { initShell } from "./common.js";
import { t } from "./i18n.js";

const ADMIN_NAV = [
  { href: "/admin/", label: t("Übersicht"), key: "dashboard", perm: null },
  { href: "/admin/benutzer.html", label: t("Benutzer"), key: "benutzer", perm: "admin.users" },
  { href: "/admin/rollen.html", label: t("Rollen & AD-Gruppen"), key: "rollen", perm: "admin.users" },
  { href: "/admin/standorte.html", label: t("Standorte"), key: "standorte", perm: "admin.rooms" },
  { href: "/admin/raeume.html", label: t("Bereiche"), key: "raeume", perm: "admin.rooms" },
  { href: "/admin/buchungen.html", label: t("Buchungen"), key: "buchungen", perm: "admin.rooms" },
  { href: "/admin/objektmasse.html", label: t("Objekte"), key: "objekte", perm: "admin.settings" },
  { href: "/admin/einstellungen.html", label: t("Buchung & System"), key: "einstellungen", perm: "admin.settings" },
  { href: "/admin/ldap.html", label: t("LDAP & SSO"), key: "ldap", perm: "admin.settings" },
  { href: "/admin/mail.html", label: t("E-Mail"), key: "mail", perm: "admin.settings" },
  { href: "/admin/fehlermeldungen.html", label: t("Fehlermeldungen"), key: "fehler", perm: "admin.settings" },
];

export async function initAdmin(activeKey, requiredPerm) {
  const me = await initShell("admin");
  if (!me.user.is_admin || (requiredPerm && !me.user.permissions.includes(requiredPerm))) {
    document.getElementById("main").innerHTML =
      `<h1>${t("Kein Zugriff")}</h1><p class="alert error">${t("Sie haben keine Berechtigung für diesen Bereich.")}</p>`;
    throw new Error(t("Keine Berechtigung"));
  }
  const nav = document.getElementById("admin-nav");
  if (nav) {
    const items = ADMIN_NAV.filter((item) => !item.perm || me.user.permissions.includes(item.perm))
      .map(
        (item) =>
          `<li><a href="${item.href}" ${item.key === activeKey ? 'aria-current="page"' : ""}>${item.label}</a></li>`
      );
    nav.innerHTML = `<ul>${items.join("")}</ul>`;
  }
  return me;
}

/** Warum ein Knopf gesperrt ist, steht auch sichtbar daneben: Sein Tooltip ist per Tastatur nicht erreichbar. */
export function showReason(cell, reason) {
  if (!reason) return;
  const hint = document.createElement("div");
  hint.className = "hint";
  hint.textContent = reason;
  cell.appendChild(hint);
}

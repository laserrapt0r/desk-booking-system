/* Gemeinsames Gerüst der Administrationsseiten: Shell + Unternavigation + Zugriffsschutz. */
import { initShell } from "./common.js";

const ADMIN_NAV = [
  { href: "/admin/", label: "Übersicht", key: "dashboard", perm: null },
  { href: "/admin/benutzer.html", label: "Benutzer", key: "benutzer", perm: "admin.users" },
  { href: "/admin/rollen.html", label: "Rollen & AD-Gruppen", key: "rollen", perm: "admin.users" },
  { href: "/admin/standorte.html", label: "Standorte", key: "standorte", perm: "admin.rooms" },
  { href: "/admin/raeume.html", label: "Bereiche", key: "raeume", perm: "admin.rooms" },
  { href: "/admin/buchungen.html", label: "Buchungen", key: "buchungen", perm: "admin.rooms" },
  { href: "/admin/parameter.html", label: "Parameter", key: "parameter", perm: "admin.settings" },
  { href: "/admin/objektmasse.html", label: "Objekt-Maße", key: "objekte", perm: "admin.settings" },
  { href: "/admin/einstellungen.html", label: "Buchung & System", key: "einstellungen", perm: "admin.settings" },
  { href: "/admin/ldap.html", label: "LDAP & SSO", key: "ldap", perm: "admin.settings" },
  { href: "/admin/mail.html", label: "E-Mail", key: "mail", perm: "admin.settings" },
  { href: "/admin/fehlermeldungen.html", label: "Fehlermeldungen", key: "fehler", perm: "admin.settings" },
];

export async function initAdmin(activeKey, requiredPerm) {
  const me = await initShell("admin");
  if (!me.user.is_admin || (requiredPerm && !me.user.permissions.includes(requiredPerm))) {
    document.getElementById("main").innerHTML =
      '<h1>Kein Zugriff</h1><p class="alert error">Sie haben keine Berechtigung für diesen Bereich.</p>';
    throw new Error("Keine Berechtigung");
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

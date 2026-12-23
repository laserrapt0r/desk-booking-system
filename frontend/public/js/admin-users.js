/* Admin: Benutzerverwaltung (lokal anlegen, bearbeiten, Rollen zuweisen, Passwort zurücksetzen). */
import { api } from "./api.js";
import { initAdmin, showReason } from "./admin-common.js";
import { showStatus, escapeHtml, nameAction, refocus } from "./common.js";
import { t, tName } from "./i18n.js";

const status = document.getElementById("page-status");
let roles = [];
let editUser = null;
let ownId = null;
let ownPerms = new Set();  // Rollen mit fremden Rechten darf der Handelnde nicht zuweisen/entziehen

// Wie backend services/authz.py: nur admin.*-Rechte werden verglichen
const isLocked = (role) => role.permissions.some((p) => p.startsWith("admin.") && !ownPerms.has(p));

/** Schaltfläche sperren, wenn das Backend die Aktion ohnehin ablehnt. */
function disable(button, reason) {
  button.disabled = Boolean(reason);
  button.title = reason || "";
}

function roleCheckboxes(container, prefix, selectedIds = []) {
  container.innerHTML = roles
    .map((role) => {
      const locked = isLocked(role);
      return `
      <div class="checkbox-row">
        <input type="checkbox" id="${prefix}-role-${role.id}" value="${role.id}"
               ${selectedIds.includes(role.id) ? "checked" : ""} ${locked ? "disabled" : ""}>
        <label for="${prefix}-role-${role.id}">${escapeHtml(tName(role.name))}${locked
          ? ` <span class="hint">${t("– enthält Administrationsrechte, die Sie selbst nicht besitzen")}</span>` : ""}</label>
      </div>`;
    })
    .join("");
}

function selectedRoleIds(container) {
  return [...container.querySelectorAll("input:checked")].map((input) => Number(input.value));
}

async function loadUsers() {
  let users;
  // Rollen mitladen: seit dem Öffnen der Seite können neue dazugekommen sein
  [users, { roles }] = await Promise.all([api("/api/admin/users"), api("/api/admin/roles")]);
  const tbody = document.getElementById("users-body");
  tbody.innerHTML = "";
  for (const user of users) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(user.username)}</th>
      <td>${escapeHtml(user.display_name)}</td>
      <td><span class="badge ${user.auth_source === "ldap" ? "blue" : "gray"}">${user.auth_source === "ldap" ? t("AD") : t("lokal")}</span></td>
      <td>${user.roles.map((r) => escapeHtml(tName(r.name))).join(", ") || "–"}</td>
      <td><span class="badge ${user.is_active ? "green" : "red"}">${user.is_active ? t("aktiv") : t("deaktiviert")}</span></td>
      <td></td>`;
    const actions = row.lastElementChild;
    const foreign = user.id !== ownId && user.roles.some((r) => isLocked(roles.find((x) => x.id === r.id) || { permissions: [] }))
      ? t("Dieses Konto hat Administrationsrechte, die Sie selbst nicht besitzen") : "";

    const editButton = document.createElement("button");
    editButton.className = "small secondary";
    editButton.textContent = t("Bearbeiten");
    editButton.dataset.edit = user.id;
    editButton.addEventListener("click", () => openEdit(user));
    nameAction(editButton, user.username);
    disable(editButton, foreign);
    actions.appendChild(editButton);

    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.style.marginLeft = "0.4rem";
    deleteButton.textContent = t("Löschen");
    nameAction(deleteButton, user.username);
    disable(deleteButton, user.id === ownId ? t("Das eigene Konto kann nicht gelöscht werden") : foreign);
    deleteButton.addEventListener("click", async () => {
      if (!confirm(t("Benutzer '{name}' wirklich löschen?", { name: user.username }))) return;
      try {
        await api(`/api/admin/users/${user.id}`, { method: "DELETE" });
        showStatus(status, t("Benutzer gelöscht."), "success");
        await loadUsers();
        refocus();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    actions.appendChild(deleteButton);
    showReason(actions, deleteButton.title);
    tbody.appendChild(row);
  }
}

function openEdit(user) {
  editUser = user;
  document.getElementById("edit-title").textContent = t("Benutzer '{name}' bearbeiten", { name: user.username });
  document.getElementById("edit-display").value = user.display_name;
  document.getElementById("edit-email").value = user.email;
  // AD-Angaben überschreibt die nächste Anmeldung ohnehin
  const fromDirectory = user.auth_source === "ldap";
  document.getElementById("edit-display").disabled = fromDirectory;
  document.getElementById("edit-email").disabled = fromDirectory;
  document.getElementById("edit-directory-hint").hidden = !fromDirectory;
  document.getElementById("edit-password").value = "";
  document.getElementById("edit-must-change").checked = user.must_change_password;
  document.getElementById("edit-password-field").hidden = user.auth_source !== "local";
  document.getElementById("edit-active").checked = user.is_active;
  roleCheckboxes(document.getElementById("edit-roles"), "edit", user.roles.map((r) => r.id));
  document.getElementById("edit-status").textContent = "";
  document.getElementById("edit-dialog").showModal();
}

async function init() {
  const me = await initAdmin("benutzer", "admin.users");
  ownPerms = new Set(me.user.permissions);
  ownId = me.user.id;
  roles = (await api("/api/admin/roles")).roles;
  roleCheckboxes(document.getElementById("new-roles"), "new",
    roles.filter((r) => r.name === "Benutzer").map((r) => r.id));

  document.getElementById("create-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/users", {
        method: "POST",
        body: {
          username: document.getElementById("new-username").value.trim(),
          display_name: document.getElementById("new-display").value.trim(),
          email: document.getElementById("new-email").value.trim(),
          password: document.getElementById("new-password").value,
          must_change_password: document.getElementById("new-must-change").checked,
          role_ids: selectedRoleIds(document.getElementById("new-roles")),
        },
      });
      showStatus(status, t("Benutzer wurde angelegt."), "success");
      event.target.reset();
      await loadUsers();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("edit-cancel").addEventListener("click", () =>
    document.getElementById("edit-dialog").close());

  document.getElementById("edit-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const user = editUser;  // während des Speicherns kann schon ein anderes Konto geöffnet werden
    const dialog = document.getElementById("edit-dialog");
    // Nur Geändertes senden: Hat inzwischen jemand anderes das Konto deaktiviert oder eine
    // Rolle entzogen, machte das veraltete Formular das sonst rückgängig
    const body = {};
    const change = (key, value, before) => { if (value !== before) body[key] = value; };
    change("display_name", document.getElementById("edit-display").value.trim(), user.display_name);
    change("email", document.getElementById("edit-email").value.trim(), user.email);
    change("is_active", document.getElementById("edit-active").checked, user.is_active);
    // Rollen als Unterschied zum angezeigten Stand: Was das Formular nicht kennt, bleibt unberührt
    const boxes = [...document.querySelectorAll("#edit-roles input")];
    const flipped = (checked) => boxes.filter((box) => box.checked === checked && box.defaultChecked !== checked)
      .map((box) => Number(box.value));
    const [added, removed] = [flipped(true), flipped(false)];
    if (added.length) body.add_role_ids = added;
    if (removed.length) body.remove_role_ids = removed;
    const password = document.getElementById("edit-password").value;
    if (password) body.password = password;
    if (user.auth_source === "local") {
      const mustChange = document.getElementById("edit-must-change").checked;
      change("must_change_password", mustChange, password ? null : user.must_change_password);
    }
    try {
      await api(`/api/admin/users/${user.id}`, { method: "PUT", body });
      if (editUser === user) dialog.close();
    } catch (err) {
      showStatus(editUser === user && dialog.open ? document.getElementById("edit-status") : status, err.message, "error");
      return;
    }
    if (user.id === ownId && (added.length || removed.length)) {
      location.reload();  // eigene Rechte geändert: Menü und Seite danach aufbauen
      return;
    }
    try {
      await loadUsers();
      showStatus(status, t("Änderungen gespeichert."), "success");
      if (!dialog.open) refocus(`[data-edit="${user.id}"]`);
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  await loadUsers();
}

init().catch((err) => showStatus(status, err.message, "error"));

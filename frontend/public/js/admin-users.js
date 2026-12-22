/* Admin: Benutzerverwaltung (lokal anlegen, bearbeiten, Rollen zuweisen, Passwort zurücksetzen). */
import { api } from "./api.js";
import { initAdmin } from "./admin-common.js";
import { showStatus, escapeHtml } from "./common.js";

const status = document.getElementById("page-status");
let roles = [];
let editUser = null;
let ownPerms = new Set();  // Rollen mit fremden Rechten darf der Handelnde nicht zuweisen/entziehen

function roleCheckboxes(container, prefix, selectedIds = []) {
  container.innerHTML = roles
    .map((role) => {
      // Wie backend services/authz.py: nur admin.*-Rechte werden verglichen
      const locked = role.permissions.some((p) => p.startsWith("admin.") && !ownPerms.has(p));
      return `
      <div class="checkbox-row">
        <input type="checkbox" id="${prefix}-role-${role.id}" value="${role.id}"
               ${selectedIds.includes(role.id) ? "checked" : ""} ${locked ? "disabled" : ""}>
        <label for="${prefix}-role-${role.id}">${escapeHtml(role.name)}${locked
          ? ' <span class="hint">– enthält Administrationsrechte, die Sie selbst nicht besitzen</span>' : ""}</label>
      </div>`;
    })
    .join("");
}

function selectedRoleIds(container) {
  return [...container.querySelectorAll("input:checked")].map((input) => Number(input.value));
}

async function loadUsers() {
  const users = await api("/api/admin/users");
  const tbody = document.getElementById("users-body");
  tbody.innerHTML = "";
  for (const user of users) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(user.username)}</th>
      <td>${escapeHtml(user.display_name)}</td>
      <td><span class="badge ${user.auth_source === "ldap" ? "blue" : "gray"}">${user.auth_source === "ldap" ? "AD" : "lokal"}</span></td>
      <td>${user.roles.map((r) => escapeHtml(r.name)).join(", ") || "–"}</td>
      <td><span class="badge ${user.is_active ? "green" : "red"}">${user.is_active ? "aktiv" : "deaktiviert"}</span></td>
      <td></td>`;
    const actions = row.lastElementChild;

    const editButton = document.createElement("button");
    editButton.className = "small secondary";
    editButton.textContent = "Bearbeiten";
    editButton.addEventListener("click", () => openEdit(user));
    actions.appendChild(editButton);

    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.style.marginLeft = "0.4rem";
    deleteButton.textContent = "Löschen";
    deleteButton.addEventListener("click", async () => {
      if (!confirm(`Benutzer '${user.username}' wirklich löschen?`)) return;
      try {
        await api(`/api/admin/users/${user.id}`, { method: "DELETE" });
        showStatus(status, "Benutzer gelöscht.", "success");
        await loadUsers();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    actions.appendChild(deleteButton);
    tbody.appendChild(row);
  }
}

function openEdit(user) {
  editUser = user;
  document.getElementById("edit-title").textContent = `Benutzer '${user.username}' bearbeiten`;
  document.getElementById("edit-display").value = user.display_name;
  document.getElementById("edit-email").value = user.email;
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
      showStatus(status, "Benutzer wurde angelegt.", "success");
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
    const body = {
      display_name: document.getElementById("edit-display").value.trim(),
      email: document.getElementById("edit-email").value.trim(),
      role_ids: selectedRoleIds(document.getElementById("edit-roles")),
      is_active: document.getElementById("edit-active").checked,
    };
    const password = document.getElementById("edit-password").value;
    if (password) body.password = password;
    if (editUser.auth_source === "local") {
      body.must_change_password = document.getElementById("edit-must-change").checked;
    }
    try {
      await api(`/api/admin/users/${editUser.id}`, { method: "PUT", body });
      document.getElementById("edit-dialog").close();
      showStatus(status, "Änderungen gespeichert.", "success");
      await loadUsers();
    } catch (err) {
      showStatus(document.getElementById("edit-status"), err.message, "error");
    }
  });

  await loadUsers();
}

init().catch((err) => showStatus(status, err.message, "error"));

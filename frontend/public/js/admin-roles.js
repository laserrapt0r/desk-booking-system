/* Admin: Rollen mit Berechtigungen sowie AD-Gruppen-Zuordnungen. */
import { api } from "./api.js";
import { initAdmin, showReason } from "./admin-common.js";
import { showStatus, escapeHtml, nameAction, refocus } from "./common.js";
import { LANGUAGES, t, tName } from "./i18n.js";

const status = document.getElementById("page-status");
let catalog = {};
let roles = [];
let editRole = null;  // bearbeitete Rolle, wie sie beim Öffnen des Formulars war
let ownPerms = new Set();  // Rechte des Handelnden: nur diese darf er vergeben/entziehen

const NEW_ROLE = ["booking.series"];  // Vorauswahl neuer Rollen
const REVOCABLE = new Set(["booking.series", "feedback.features"]);  // auch Systemrollen entziehbar (wie security.py)

const LOCKED_REASON = t("Die Rolle enthält Administrationsrechte, die Sie selbst nicht besitzen");
const isLocked = (role) => Boolean(role?.permissions.some((p) => p.startsWith("admin.") && !ownPerms.has(p)));

/** Rechte-Checkboxen. Gesperrt (Backend lehnt sonst mit 400/403 ab):
    - Rechte, die der Handelnde selbst nicht hat,
    - bei Systemrollen das Abwählen bereits vorhandener Rechte. */
function renderPermCheckboxes(selected = [], { system = false } = {}) {
  document.getElementById("role-perms").innerHTML = Object.entries(catalog)
    .map(([perm, label]) => {
      const checked = selected.includes(perm);
      // Wie backend services/authz.py: nur admin.*-Rechte sind geschützt
      const notOwn = perm.startsWith("admin.") && !ownPerms.has(perm);
      const systemLocked = system && checked && !REVOCABLE.has(perm);
      const why = notOwn ? t("Sie besitzen dieses Administrationsrecht selbst nicht")
        : systemLocked ? t("Systemrollen können keine Rechte entzogen werden") : "";
      return `
      <div class="checkbox-row">
        <input type="checkbox" id="perm-${escapeHtml(perm)}" value="${escapeHtml(perm)}"
          ${checked ? "checked" : ""} ${notOwn || systemLocked ? "disabled" : ""}>
        <label for="perm-${escapeHtml(perm)}">${escapeHtml(label)} <span class="hint">(${escapeHtml(perm)})</span>
          ${why ? `<span class="hint"> – ${why}</span>` : ""}</label>
      </div>`;
    })
    .join("");
}

function setNameLocked(locked) {
  const name = document.getElementById("role-name");
  name.readOnly = locked;
  name.title = locked ? t("Systemrollen können nicht umbenannt werden") : "";
}

function resetRoleForm() {
  editRole = null;
  document.getElementById("role-id").value = "";
  document.getElementById("role-form").reset();
  setNameLocked(false);
  renderPermCheckboxes(NEW_ROLE);
  document.getElementById("role-form-title").textContent = t("Neue Rolle anlegen");
  document.getElementById("role-submit").textContent = t("Rolle anlegen");
  document.getElementById("role-reset").hidden = true;
}

async function loadRoles() {
  const data = await api("/api/admin/roles");
  catalog = data.catalog;
  roles = data.roles;
  const tbody = document.getElementById("roles-body");
  tbody.innerHTML = "";
  for (const role of roles) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <th scope="row">${escapeHtml(tName(role.name))}${role.is_system ? ` <span class="badge gray">${t("System")}</span>` : ""}
        <div class="hint">${escapeHtml(tName(role.description))}</div></th>
      <td>${role.permissions.map((p) => escapeHtml(catalog[p] || p)).join("<br>") || "–"}${role.language ? `<div class="hint">${t("Sprache vorgegeben: {name}", { name: LANGUAGES[role.language] })}</div>` : ""}</td>
      <td></td>`;
    const actions = row.lastElementChild;
    const editButton = document.createElement("button");
    editButton.className = "small secondary";
    editButton.textContent = t("Bearbeiten");
    nameAction(editButton, tName(role.name));
    editButton.addEventListener("click", () => {
      editRole = role;
      document.getElementById("role-id").value = role.id;
      document.getElementById("role-name").value = role.name;
      document.getElementById("role-desc").value = role.description;
      document.getElementById("role-language").value = role.language;
      setNameLocked(role.is_system);
      renderPermCheckboxes(role.permissions, { system: role.is_system });
      document.getElementById("role-form-title").textContent = t("Rolle '{name}' bearbeiten", { name: tName(role.name) });
      document.getElementById("role-submit").textContent = t("Speichern");
      document.getElementById("role-reset").hidden = false;
      document.getElementById("role-name").focus();
    });
    actions.appendChild(editButton);
    if (!role.is_system) {
      const deleteButton = document.createElement("button");
      deleteButton.className = "small danger";
      deleteButton.style.marginLeft = "0.4rem";
      deleteButton.textContent = t("Löschen");
      nameAction(deleteButton, tName(role.name));
      deleteButton.disabled = isLocked(role);
      deleteButton.title = isLocked(role) ? LOCKED_REASON : "";
      deleteButton.addEventListener("click", async () => {
        if (!confirm(t("Rolle '{name}' wirklich löschen?", { name: tName(role.name) }))) return;
        try {
          await api(`/api/admin/roles/${role.id}`, { method: "DELETE" });
          if (document.getElementById("role-id").value === String(role.id)) resetRoleForm();
          showStatus(status, t("Rolle gelöscht."), "success");
          await loadRoles();
          await loadMappings();
          refocus();
        } catch (err) {
          showStatus(status, err.message, "error");
        }
      });
      actions.appendChild(deleteButton);
      showReason(actions, deleteButton.title);
    }
    tbody.appendChild(row);
  }
  const select = document.getElementById("mapping-role");
  select.innerHTML = roles.filter((r) => !isLocked(r))
    .map((r) => `<option value="${r.id}">${escapeHtml(tName(r.name))}</option>`).join("");
}

async function loadMappings() {
  const mappings = await api("/api/admin/ad-mappings");
  const tbody = document.getElementById("mappings-body");
  tbody.innerHTML = "";
  for (const mapping of mappings) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${escapeHtml(mapping.group_dn)}</td>
      <td>${escapeHtml(tName(mapping.role?.name) || "–")}</td>
      <td></td>`;
    const deleteButton = document.createElement("button");
    deleteButton.className = "small danger";
    deleteButton.textContent = t("Löschen");
    nameAction(deleteButton, mapping.group_dn);
    const locked = isLocked(roles.find((r) => r.id === mapping.role?.id));
    deleteButton.disabled = locked;
    deleteButton.title = locked ? LOCKED_REASON : "";
    deleteButton.addEventListener("click", async () => {
      try {
        await api(`/api/admin/ad-mappings/${mapping.id}`, { method: "DELETE" });
        showStatus(status, t("Zuordnung gelöscht."), "success");
        await loadMappings();
        refocus();
      } catch (err) {
        showStatus(status, err.message, "error");
      }
    });
    row.lastElementChild.appendChild(deleteButton);
    showReason(row.lastElementChild, deleteButton.title);
    tbody.appendChild(row);
  }
}

/** Vor dem ersten Laden anmelden: Schlägt es fehl, ginge der eingegebene Text beim Absenden sonst verloren. */
function setupForms() {
  document.getElementById("role-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const roleId = document.getElementById("role-id").value;
    const role = editRole;  // während des Speicherns kann schon eine andere Rolle geöffnet werden
    const body = {
      name: document.getElementById("role-name").value.trim(),
      description: document.getElementById("role-desc").value.trim(),
      language: document.getElementById("role-language").value,
      permissions: [...document.getElementById("role-perms").querySelectorAll("input:checked")]
        .map((input) => input.value),
    };
    try {
      if (roleId) {
        // Nur Geändertes senden: Hat inzwischen jemand anderes der Rolle ein Recht
        // entzogen, machte das veraltete Formular das sonst rückgängig
        const change = { grant: body.permissions.filter((p) => !role.permissions.includes(p)),
          revoke: role.permissions.filter((p) => !body.permissions.includes(p)) };
        for (const key of ["name", "description", "language"]) {
          if (body[key] !== role[key]) change[key] = body[key];
        }
        await api(`/api/admin/roles/${roleId}`, { method: "PUT", body: change });
      } else {
        await api("/api/admin/roles", { method: "POST", body });
      }
      showStatus(status, t("Rolle gespeichert."), "success");
      if (editRole === role) resetRoleForm();
      await loadRoles();
      await loadMappings();  // zeigt die Rollennamen
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });

  document.getElementById("role-reset").addEventListener("click", () => {
    resetRoleForm();
    document.getElementById("role-name").focus();  // der Knopf ist jetzt ausgeblendet
  });

  document.getElementById("mapping-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/admin/ad-mappings", {
        method: "POST",
        body: {
          group_dn: document.getElementById("mapping-dn").value.trim(),
          role_id: Number(document.getElementById("mapping-role").value),
        },
      });
      document.getElementById("mapping-dn").value = "";
      showStatus(status, t("Zuordnung angelegt."), "success");
      await loadMappings();
    } catch (err) {
      showStatus(status, err.message, "error");
    }
  });
}

async function init() {
  setupForms();
  const me = await initAdmin("rollen", "admin.users");
  ownPerms = new Set(me.user.permissions);
  for (const [code, name] of Object.entries(LANGUAGES)) document.getElementById("role-language").add(new Option(name, code));
  await loadRoles();
  renderPermCheckboxes(NEW_ROLE);
  await loadMappings();
}

init().catch((err) => showStatus(status, err.message, "error"));

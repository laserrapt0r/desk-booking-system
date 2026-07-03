/* Login-Seite: lokale/LDAP-Anmeldung und optional Kerberos-SSO. */
import { api, clearMe } from "./api.js";
import { showStatus, clearStatus } from "./common.js";

const form = document.getElementById("login-form");
const status = document.getElementById("login-status");

function nextTarget() {
  const next = new URLSearchParams(location.search).get("next") || "/";
  // Nur relative Ziele erlauben (Open-Redirect vermeiden)
  return next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

async function init() {
  try {
    const methods = await api("/auth/methods");
    document.getElementById("app-title").textContent = methods.app_name;
    document.title = `Anmelden – ${methods.app_name}`;
    if (methods.kerberos) document.getElementById("sso-box").hidden = false;
  } catch { /* Standardtitel behalten */ }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearStatus(status);
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    clearMe();
    const data = await api("/auth/login", {
      method: "POST",
      body: {
        username: document.getElementById("username").value.trim(),
        password: document.getElementById("password").value,
      },
    });
    location.href = data.user.must_change_password ? "/profil.html?pflicht=1" : nextTarget();
  } catch (err) {
    showStatus(status, err.message, "error");
    button.disabled = false;
  }
});

init();

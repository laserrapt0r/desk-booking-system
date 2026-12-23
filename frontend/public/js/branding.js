/* Name, Logo, Impressum und Datenschutzerklärung der Installation (Angaben aus /api/me bzw. /auth/methods). */
import { t } from "./i18n.js";

const MARK = `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true">
  <rect x="2" y="6" width="20" height="3" rx="1" fill="currentColor"/>
  <rect x="4" y="9" width="2.6" height="9" rx="1" fill="currentColor"/>
  <rect x="17.4" y="9" width="2.6" height="9" rx="1" fill="currentColor"/>
  <rect x="8" y="12" width="8" height="2.2" rx="1" fill="currentColor" opacity="0.55"/>
</svg>`;

function logoImage(logo, className) {
  const image = document.createElement("img");
  image.src = logo.url;
  image.alt = logo.alt;
  image.className = className;
  return image;
}

/** Kopfzeile: Logo links ersetzt das Symbol vor dem Namen, rechts steht es am Rand. */
function fillHeader(info) {
  const brand = document.querySelector("header.site .brand");
  if (!brand) return;
  brand.innerHTML = MARK;
  if (info.logo?.position === "left") brand.replaceChildren(logoImage(info.logo, "brand-logo"));
  const name = document.createElement("span");
  name.textContent = info.app_name;
  brand.append(name);
  const inner = brand.parentElement;
  inner.querySelector(".site-logo")?.remove();
  if (info.logo?.position === "right") inner.append(logoImage(info.logo, "site-logo"));
}

/** Kopf- und Fußzeile einer Seite. `version` nur für Angemeldete. */
export function applyBranding(info, version = "") {
  fillHeader(info);
  const footer = document.querySelector("footer.site");
  if (!footer) return;
  const parts = version ? [`${info.app_name} · ${t("Version")} ${version}`] : [];
  for (const { title, url } of info.legal) {
    const link = document.createElement("a");
    link.href = url;
    link.textContent = title;
    link.rel = "noopener";
    parts.push(link);
  }
  footer.replaceChildren(...parts.flatMap((part, index) => (index ? [" · ", part] : [part])));
}

/** Anmeldeseite: Das Logo steht unabhängig von seiner Position über dem Namen. */
export function applyLoginLogo(info) {
  if (!info.logo) return;
  const mark = document.querySelector(".brand-mark");
  mark.removeAttribute("aria-hidden");  // nur das vorgegebene Zeichen ist reiner Schmuck
  mark.replaceChildren(logoImage(info.logo, "login-logo"));
}

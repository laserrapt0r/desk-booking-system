/* Administration → Objekte: eigene Objektarten anlegen, ändern, mit Bild versehen und löschen. */
import { api } from "./api.js";
import { compareNames, el, escapeHtml, guard, nameAction, refocus, showStatus } from "./common.js";
import { IMAGE_ACCEPT, imageForm, scanNotice } from "./image-upload.js";
import { t } from "./i18n.js";

const PATH = "/api/admin/object-types";
const pathOf = (type) => `${PATH}/${encodeURIComponent(type.key)}`;
let editType = null;  // geladener Stand der Objektart im Formular

function fill(type) {
  editType = type;
  el("own-title").textContent = type ? t("„{name}“ bearbeiten", { name: type.name }) : t("Neue Objektart anlegen");
  el("own-name").value = type?.name ?? "";
  el("own-w").value = type?.w ?? 100;
  el("own-h").value = type?.h ?? 100;
  el("own-color").value = type?.color ?? "#94a3b8";
  el("own-hover").checked = type?.hover ?? true;
  el("own-furniture").checked = type?.furniture ?? false;
  el("own-file").value = "";
  showImage(type);
  el("own-reset").hidden = !type;
}

function showImage(type) {
  el("own-preview").hidden = el("own-image-remove").hidden = !type?.image;
  if (type?.image) el("own-preview").src = type.image;
}

function row(type, status) {
  const line = document.createElement("tr");
  line.innerHTML = `
    <td>${type.image ? `<img class="type-image" src="${escapeHtml(type.image)}" alt="">` : '<span class="type-color"></span>'}</td>
    <th scope="row">${escapeHtml(type.name)}</th>
    <td>${type.w} × ${type.h}</td>
    <td>${type.hover ? t("Ja") : t("Nein")}</td>
    <td>${type.furniture ? t("Nein") : t("Ja")}</td>
    <td></td>`;
  const swatch = line.querySelector(".type-color");
  if (swatch) swatch.style.background = type.color;
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "small secondary";
  edit.textContent = t("Bearbeiten");
  edit.dataset.ownEdit = type.key;
  nameAction(edit, type.name);
  edit.addEventListener("click", () => {
    fill(type);
    el("own-name").focus();
  });
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "small danger";
  remove.textContent = t("Löschen");
  nameAction(remove, type.name);
  remove.addEventListener("click", guard(async () => {
    if (!confirm(t("Objektart „{name}“ wirklich löschen?", { name: type.name }))) return;
    await api(pathOf(type), { method: "DELETE" });
    if (editType?.key === type.key) fill(null);
    showStatus(status, t("Objektart gelöscht."), "success");
    await load(status);
    refocus("#own-name");
  }, status));
  line.lastElementChild.append(edit, " ", remove);
  return line;
}

async function load(status) {
  const types = await api("/api/object-types");
  types.sort((a, b) => compareNames(a.name, b.name));
  el("own-body").replaceChildren(...types.map((type) => row(type, status)));
  el("own-table").hidden = !types.length;
  el("own-empty").hidden = types.length > 0;
}

/** Formular speichern; bis dahin ist es gesperrt, damit nichts doppelt angelegt oder überschrieben wird. */
async function save(status) {
  el("own-form").inert = true;
  try {
    const before = editType;  // aus der Liste kann inzwischen eine andere Art geöffnet werden
    const file = el("own-file").files[0];
    const formData = file ? await imageForm(file, t("Bild")) : null;  // unlesbar: noch nichts anlegen
    const values = {
      name: el("own-name").value.trim(), w: Number(el("own-w").value), h: Number(el("own-h").value),
      color: el("own-color").value, hover: el("own-hover").checked, furniture: el("own-furniture").checked,
    };
    let saved = before
      // Nur Geändertes senden, damit ein veraltetes Formular nichts zurückschreibt
      ? await api(pathOf(before), { method: "PUT", body: Object.fromEntries(Object.entries(values).filter(([key, value]) => value !== before[key])) })
      : await api(PATH, { method: "POST", body: values });
    if (formData) {
      try {
        saved = await api(`${pathOf(saved)}/image`, { method: "PUT", formData });
      } catch (err) {
        // Die Angaben sind gespeichert, nur das Bild fehlt: im Formular bleiben, ohne sie doppelt anzulegen
        if (editType === before) fill(saved);
        await load(status);
        throw new Error(t("Die Angaben sind gespeichert, das Bild nicht: {error}", { error: err.message }));
      }
    }
    if (editType === before) fill(null);
    showStatus(status, t("Objektart „{name}“ gespeichert.", { name: saved.name }), "success");
    await load(status);
  } finally {
    el("own-form").inert = false;
    refocus("#own-name");  // das Sperren hat den Fokus verworfen
  }
}

export async function setupOwnTypes(status, scanned) {
  el("own-scan").textContent = scanNotice(scanned);
  el("own-file").accept = IMAGE_ACCEPT;
  fill(null);

  el("own-form").addEventListener("submit", guard(async (event) => {
    event.preventDefault();
    await save(status);
  }, status));

  el("own-reset").addEventListener("click", () => {
    fill(null);
    el("own-name").focus();  // der Knopf ist jetzt ausgeblendet
  });

  el("own-image-remove").addEventListener("click", guard(async () => {
    const type = editType;
    if (!confirm(t("Bild von „{name}“ entfernen? Im Plan erscheint dann eine Farbfläche mit dem Namen.", { name: type.name }))) return;
    const saved = await api(`${pathOf(type)}/image`, { method: "DELETE" });
    if (editType === type) {
      editType = saved;  // begonnene Änderungen in den übrigen Feldern bleiben stehen
      showImage(saved);
    }
    showStatus(status, t("Bild entfernt."), "success");
    await load(status);
    refocus("#own-file");
  }, status));

  await load(status);
}

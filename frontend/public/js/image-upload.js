/* Bilder zum Hochladen vorbereiten (Logo, eigene Objektarten). Der Server nimmt nur Pixelbilder an:
   SVG-Dateien können Programmcode enthalten, der Browser zeichnet sie deshalb hier in ein PNG um. */
import { appendUpload, readUploadFile } from "./common.js";
import { t } from "./i18n.js";

export const IMAGE_ACCEPT = "image/png,image/jpeg,image/webp,image/gif,image/svg+xml,.svg";
const LONG_SIDE = 1024;

/** Hinweis neben dem Dateifeld, ob ein Virenscanner die Uploads prüft. */
export const scanNotice = (scanned) => (scanned
  ? t("Hochgeladene Dateien prüft der eingerichtete Virenscanner.")
  : t("Es ist kein Virenscanner eingerichtet (siehe Betriebshandbuch). Das Bild wird in jedem Fall aus seinen Bildpunkten neu erzeugt; alles andere in der Datei geht dabei verloren."));

const isSvg = (file) => file.type === "image/svg+xml" || /\.svg$/i.test(file.name);

async function drawSvg(file, label) {
  const unreadable = () => new Error(t("Die SVG-Datei lässt sich nicht zeichnen. Bitte als PNG speichern und erneut hochladen."));
  const root = new DOMParser().parseFromString(await (await readUploadFile(file, label)).text(), "image/svg+xml").documentElement;
  if (root.localName !== "svg" || root.querySelector("parsererror")) throw unreadable();
  // Ohne Maße zeichnet mancher Browser nichts: aus der viewBox ergänzen
  const box = (root.getAttribute("viewBox") || "").trim().split(/[\s,]+/).map(Number);
  const own = ["width", "height"].map((name) => (/^[\d.]+(px)?$/.test(root.getAttribute(name) || "") ? parseFloat(root.getAttribute(name)) : 0));
  const [w, h] = box.length === 4 && box[2] > 0 && box[3] > 0 ? box.slice(2) : own;
  if (!(w > 0 && h > 0)) throw unreadable();
  if (!root.hasAttribute("viewBox")) root.setAttribute("viewBox", `0 0 ${w} ${h}`);
  const scale = LONG_SIDE / Math.max(w, h);
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(w * scale));
  canvas.height = Math.max(1, Math.round(h * scale));
  root.setAttribute("width", canvas.width);
  root.setAttribute("height", canvas.height);
  const image = new Image();
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(root))}`;
  try {
    await image.decode();
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => { canvas.toBlob(resolve, "image/png"); });
    return new File([blob], file.name.replace(/\.svg$/i, "") + ".png", { type: "image/png" });
  } catch {
    throw unreadable();
  }
}

/** Formulardaten mit dem Bild als Feld "file". */
export async function imageForm(file, label) {
  const formData = new FormData();
  await appendUpload(formData, "file", isSvg(file) ? await drawSvg(file, label) : file, label);
  return formData;
}

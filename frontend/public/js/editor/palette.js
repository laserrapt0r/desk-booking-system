/* Objektpalette: Gruppen auf- und zuklappen (im Browser gemerkt), eigene Objektarten ergänzen. */
import { compareNames, el } from "../common.js";
import { CUSTOM_TYPES } from "../object-types.js";
import { addObject } from "./objects.js";

const STORAGE_KEY = "sdb_palette";

function rememberGroups(groups) {
  let stored = {};
  try {
    stored = JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch { /* Speicher gesperrt oder unlesbar: Voreinstellung */ }
  for (const group of groups) {
    const { palette } = group.dataset;
    if (palette in stored) group.open = Boolean(stored[palette]);
    group.addEventListener("toggle", () => {
      stored[palette] = group.open;
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
      } catch { /* Speicher gesperrt */ }
    });
  }
}

/** Gruppe „Eigene Objekte“ mit den derzeitigen Objektarten füllen. */
export function fillOwnPalette() {
  const own = el("palette-own");
  own.replaceChildren();
  for (const type of [...CUSTOM_TYPES.values()].sort((a, b) => compareNames(a.name, b.name))) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.dataset.add = type.key;
    button.textContent = `+ ${type.name}`;
    button.addEventListener("click", () => addObject(type.key));
    own.append(button);
  }
  own.closest("details").hidden = !CUSTOM_TYPES.size;
}

export function setupPalette() {
  rememberGroups(document.querySelectorAll("[data-palette]"));
  for (const button of document.querySelectorAll("[data-add]")) {
    button.addEventListener("click", () => addObject(button.dataset.add));
  }
  fillOwnPalette();
}

/* Eigene Objektarten laden, bevor ein Plan gezeichnet wird. */
import { api } from "./api.js";
import { registerCustomTypes } from "./object-types.js";

export async function loadCustomTypes() {
  registerCustomTypes(await api("/api/object-types"));
}

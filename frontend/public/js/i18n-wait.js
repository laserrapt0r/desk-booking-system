/* Läuft vor dem ersten Zeichnen: blendet die Seite aus, bis i18n.js die deutschen Texte
   übersetzt hat (höchstens 3 s, falls etwas nicht lädt). */
if (!/(?:^|; )sdb_lang=de/.test(document.cookie)) {
  document.documentElement.classList.add("i18n-wait");
  setTimeout(() => document.documentElement.classList.remove("i18n-wait"), 3000);
}

"""Gleichzeitigkeit in der Oberfläche: Doppelklicks und zwei offene Editoren."""
import time

from hilfen import tisch


def test_doppelklick_legt_nichts_doppelt_an(oeffne, admin, suffix):
    page = oeffne(admin, "/feedback.html")

    def verzoegert(route):
        time.sleep(0.3)
        route.continue_()
    page.route("**/api/features", verzoegert)
    page.route("**/api/bugreports", verzoegert)
    page.set_input_files("#bug-form input[type=file]", {
        "name": "bild.png", "mimeType": "image/png", "buffer": b"\x89PNG\r\n\x1a\n"})
    for formular, feld in (("feature-form", "Wunsch"), ("bug-form", "Fehler")):
        page.evaluate("""([id, text]) => {
          const form = document.getElementById(id);
          for (const e of form.elements) if (e.required && e.type !== "file") e.value = text;
          form.requestSubmit(); form.requestSubmit();
        }""", [formular, f"{feld} {suffix}"])
        page.wait_for_timeout(1500)
    assert [f["title"] for f in admin.get("/api/features").json()].count(f"Wunsch {suffix}") == 1
    assert [b["title"] for b in admin.get("/api/bugreports/mine").json()].count(f"Fehler {suffix}") == 1


def test_zwei_editoren(oeffne, admin, neuer_bereich):
    """Der zweite Editor überschreibt den ersten nur nach Rückfrage."""
    bereich = neuer_bereich(tische=[tisch("A", 100, 100)])
    pfad = f"/admin/editor.html?id={bereich['id']}"
    page = oeffne(admin, pfad, dialoge=False)
    page.erlaubt.add(409)
    fragen, antwort = [], [False]

    def dialog(d):
        fragen.append(d.message)
        d.accept() if antwort[0] else d.dismiss()
    page.on("dialog", dialog)
    # Inzwischen legt jemand anderes einen Tisch an
    r = admin.put(f"/api/admin/rooms/{bereich['id']}/layout", json={
        "layout": bereich["layout"], "desks": [*bereich["desks"], tisch("B", 300, 100)], "room_params": {}})
    assert r.ok, r.text

    def tische():
        return [t["name"] for t in admin.get(f"/api/admin/rooms/{bereich['id']}").json()["desks"]]
    for knopf in ("#publish-btn", "#draft-btn"):
        page.click(knopf)
        page.locator("#page-status", has_text="zwischenzeitlich").wait_for()
        assert tische() == ["A", "B"] and "überschreiben" in fragen[-1]
    antwort[0] = True
    page.click("#publish-btn")
    page.locator("#page-status", has_text="veröffentlicht").wait_for()
    assert tische() == ["A"]
    # Danach passt der eigene Stand wieder: keine weitere Rückfrage
    anzahl = len(fragen)
    page.click("#draft-btn")
    page.locator("#page-status", has_text="Entwurf gespeichert").wait_for()
    page.click("#publish-btn")
    page.locator("#page-status", has_text="Entwurf veröffentlicht").wait_for()
    assert len(fragen) == anzahl

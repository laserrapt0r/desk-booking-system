"""Alle Seiten laden fehlerfrei – als Volladmin, als einfacher Benutzer und als Teil-Admin."""
import pytest

from hilfen import FRONTEND, anmelden, pruefe_seite

SEITEN = sorted("/" + str(p.relative_to(FRONTEND)) for p in FRONTEND.rglob("*.html"))
ADMINSEITEN = [s for s in SEITEN if s.startswith("/admin/")]
OHNE_ANMELDUNG = {"/login.html", "/passwort-reset.html", "/rechtliches.html"}

# Recht je Seite (wie ADMIN_NAV in admin-common.js)
RECHT = {
    "/admin/index.html": None,
    "/admin/benutzer.html": "admin.users", "/admin/rollen.html": "admin.users",
    "/admin/standorte.html": "admin.rooms", "/admin/raeume.html": "admin.rooms",
    "/admin/buchungen.html": "admin.rooms", "/admin/editor.html": "admin.rooms",
    "/admin/objektmasse.html": "admin.settings", "/admin/einstellungen.html": "admin.settings",
    "/admin/ldap.html": "admin.settings", "/admin/mail.html": "admin.settings",
    "/admin/fehlermeldungen.html": "admin.settings",
}


def adresse(seite):
    return seite + "?id=1" if seite.endswith("editor.html") else seite


@pytest.mark.parametrize("seite", SEITEN)
def test_seite(oeffne, admin, seite):
    page = oeffne(None if seite in OHNE_ANMELDUNG else admin, adresse(seite))
    pruefe_seite(page)
    assert page.locator("h1").first.is_visible()
    assert page.locator(".alert.error:visible").count() == 0
    if seite not in OHNE_ANMELDUNG:
        assert "Version" in page.locator("footer.site").inner_text()


def test_bearbeiten_formulare(oeffne, admin):
    """Formulare, die erst nach einem Klick entstehen."""
    for seite, fertig in (("/admin/benutzer.html", "#edit-roles input"),
                          ("/admin/rollen.html", "#role-reset:visible"),
                          ("/admin/raeume.html", "#room-reset:visible")):
        page = oeffne(admin, seite)
        page.get_by_role("button", name="Bearbeiten:").first.click()
        page.locator(fertig).first.wait_for()
        pruefe_seite(page)


@pytest.mark.parametrize("recht", ["admin.rooms", "admin.users", "admin.settings"])
def test_teiladmin(oeffne, admin, neuer_benutzer, recht):
    """Mit nur einem Administrationsrecht: eigene Seiten fehlerfrei, fremde gesperrt."""
    assert set(RECHT) == set(ADMINSEITEN), "Neue Admin-Seite bitte in RECHT eintragen"
    client = anmelden(*neuer_benutzer(rechte=["booking.create", recht]))
    for seite in ADMINSEITEN:
        erlaubt = RECHT[seite] in (None, recht)
        page = oeffne(client, adresse(seite))
        pruefe_seite(page)
        assert (page.get_by_text("Kein Zugriff").count() == 0) == erlaubt, seite
        assert page.locator(".alert.error:visible").count() == (0 if erlaubt else 1), seite
        if erlaubt:
            ziele = [a.get_attribute("href") for a in page.locator("#admin-nav a").all()]
            erwartet = {s.replace("index.html", "") for s, r in RECHT.items() if r in (None, recht)}
            assert set(ziele) == erwartet - {"/admin/editor.html"}


def test_teiladmin_einstellungen(oeffne, neuer_benutzer):
    """Sicherheitskritische Felder sind gesperrt, die übrigen bleiben speicherbar."""
    client = anmelden(*neuer_benutzer(rechte=["admin.settings"]))
    for seite, gesperrt in (("/admin/einstellungen.html", "app.base_url"),
                            ("/admin/mail.html", "mail.host"), ("/admin/ldap.html", "ldap.host")):
        page = oeffne(client, seite)
        assert page.locator(f'[data-key="{gesperrt}"]').is_disabled()
        page.get_by_text("Nur Volladministratoren").first.wait_for()
        page.locator("#settings-form button[type=submit]").first.click()
        page.get_by_text("Einstellungen gespeichert.").wait_for()
        pruefe_seite(page)


def test_teiladmin_rollen(oeffne, neuer_benutzer):
    """Fremde Administrationsrechte sind bei Rollen und Benutzern nicht anwählbar."""
    client = anmelden(*neuer_benutzer(rechte=["admin.users"]))
    page = oeffne(client, "/admin/rollen.html")
    assert page.locator('[id="perm-admin.settings"]').is_disabled()
    assert page.locator('[id="perm-admin.users"]').is_enabled()
    page = oeffne(client, "/admin/benutzer.html")
    zeile = page.locator("#new-roles .checkbox-row", has_text="Administrator")
    assert zeile.locator("input").is_disabled()

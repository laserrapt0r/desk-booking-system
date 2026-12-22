"""Anmeldung und erzwungener Passwortwechsel."""
from hilfen import Client, pruefe_seite


def test_startkonto(admin):
    """Das Startkonto muss sein Passwort ändern (Ablauf in der Fixture admin)."""
    assert admin.get("/api/me").json()["user"]["must_change_password"] is False


def test_pflichtwechsel(oeffne, neuer_benutzer):
    benutzer, passwort = neuer_benutzer(rechte=["booking.create"], must_change_password=True)
    page = oeffne(pfad="/login.html")
    page.erlaubt = {403}
    page.fill("#username", benutzer["username"])
    page.fill("#password", passwort)
    page.click("#login-form button[type=submit]")
    page.wait_for_url("**/profil.html?pflicht=1")
    page.get_by_text("Bitte ändern Sie Ihr Passwort").wait_for()
    # Jede andere Seite führt zurück zum Profil
    for pfad in ("/", "/meine-buchungen.html", "/feedback.html", "/hilfe.html"):
        page.goto(pfad)
        page.wait_for_url("**/profil.html?pflicht=1")
    page.locator("#password-card").wait_for()

    def aendern(alt, neu, wiederholt):
        page.fill("#current-password", alt)
        page.fill("#new-password", neu)
        page.fill("#new-password2", wiederholt)
        page.click("#password-form button[type=submit]")

    neu = passwort + "-Neu"
    aendern(passwort, neu, neu + "x")
    page.get_by_text("stimmen nicht überein").wait_for()
    page.erlaubt = {400, 403, 422}
    aendern(passwort, passwort, passwort)  # bisheriges Passwort wird abgelehnt
    page.locator("#page-status.error").wait_for()
    aendern(passwort, neu, neu)
    page.wait_for_url(lambda url: url.endswith("/"))
    page.locator("#booking-date").wait_for()
    pruefe_seite(page)
    assert Client().login(benutzer["username"], passwort).status_code == 401
    assert Client().login(benutzer["username"], neu).status_code == 200


def test_anmeldung(oeffne, neuer_benutzer):
    benutzer, passwort = neuer_benutzer(rechte=[])
    page = oeffne(pfad="/login.html?next=/hilfe.html")
    page.erlaubt = {401}
    page.fill("#username", benutzer["username"])
    page.fill("#password", "falsch-falsch")
    page.click("#login-form button[type=submit]")
    page.locator("#login-status.error").wait_for()
    page.fill("#password", passwort)
    page.click("#login-form button[type=submit]")
    page.wait_for_url("**/hilfe.html")
    page.click("#logout-btn")
    page.wait_for_url("**/login.html")
    page.goto("/meine-buchungen.html")
    page.wait_for_url("**/login.html?next=*")

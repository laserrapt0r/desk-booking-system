"""Tests: Hilfe/Markdown-Viewer, Sicherheits-Header, statische Seiten, Injection-Versuche."""
import requests

from conftest import ADMIN_PASSWORD, BASE, Client


def test_help_docs_role_based(admin, normal_user, suffix):
    """Dreistufige Hilfe-Sichtbarkeit: Benutzer nur Benutzerhandbuch; Fachadmins
    zusätzlich Adminhandbuch (aber KEINE Entwicklungsdokumente); Volladmins alles."""
    admin_keys = {d["key"] for d in admin.get("/api/help/docs").json()}
    assert {"benutzerhandbuch", "adminhandbuch", "anforderungen", "userstories", "quellcode"} <= admin_keys

    user_keys = {d["key"] for d in normal_user["client"].get("/api/help/docs").json()}
    assert user_keys == {"benutzerhandbuch"}
    # Admin-Dokumente sind für normale Benutzer nicht abrufbar
    assert normal_user["client"].get("/api/help/docs/adminhandbuch").status_code == 404
    assert normal_user["client"].get("/api/help/docs/quellcode").status_code == 404

    # Fachadmin (nur admin.rooms): Adminhandbuch ja, Entwicklungsdokumente nein
    role = admin.post("/api/admin/roles", json={
        "name": f"Fachadmin-{suffix}", "permissions": ["admin.rooms", "booking.create"],
    }).json()
    fachadmin_user = admin.post("/api/admin/users", json={
        "username": f"fachadmin-{suffix}", "display_name": "Fachadmin",
        "password": "Fachadmin-Pw1!", "role_ids": [role["id"]],
    }).json()
    fachadmin = Client()
    assert fachadmin.login(fachadmin_user["username"], "Fachadmin-Pw1!").status_code == 200
    fach_keys = {d["key"] for d in fachadmin.get("/api/help/docs").json()}
    assert "adminhandbuch" in fach_keys
    assert not ({"anforderungen", "userstories", "quellcode"} & fach_keys), \
        "Entwicklungsdokumente dürfen für Fachadmins nicht sichtbar sein"
    assert fachadmin.get("/api/help/docs/anforderungen").status_code == 404
    assert fachadmin.get("/api/help/docs/quellcode").status_code == 404
    admin.delete(f"/api/admin/users/{fachadmin_user['id']}")
    admin.delete(f"/api/admin/roles/{role['id']}")

    handbook = normal_user["client"].get("/api/help/docs/benutzerhandbuch").json()
    assert handbook["title"] == "Benutzerhandbuch"
    assert "<h1" in handbook["html"]
    # Keine technischen Betriebsinhalte in der In-App-Hilfe
    assert "docker" not in handbook["html"].lower()
    admin_handbook = admin.get("/api/help/docs/adminhandbuch").json()
    assert "docker" not in admin_handbook["html"].lower()
    assert ADMIN_PASSWORD not in handbook["html"] and ADMIN_PASSWORD not in admin_handbook["html"]


def test_help_requires_login():
    assert requests.get(f"{BASE}/api/help/docs", timeout=10).status_code == 401


def test_help_rejects_unknown_doc(admin):
    assert admin.get("/api/help/docs/../../etc/passwd").status_code in (404, 422)
    assert admin.get("/api/help/docs/unbekannt").status_code == 404


def test_frontend_pages_served():
    for path in ("/", "/login.html", "/meine-buchungen.html", "/hilfe.html", "/profil.html",
                 "/feedback.html", "/passwort-reset.html",
                 "/admin/", "/admin/benutzer.html", "/admin/rollen.html", "/admin/raeume.html",
                 "/admin/editor.html", "/admin/objektmasse.html",
                 "/admin/einstellungen.html", "/admin/ldap.html", "/admin/mail.html",
                 "/admin/standorte.html", "/admin/fehlermeldungen.html"):
        response = requests.get(BASE + path, timeout=10)
        assert response.status_code == 200, path
        assert 'lang="de"' in response.text, path
    # Die frühere Parameter-Seite wurde in "Objekte" integriert und entfällt
    assert requests.get(BASE + "/admin/parameter.html", timeout=10).status_code == 404


def test_security_headers_frontend():
    headers = requests.get(BASE + "/", timeout=10).headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    csp = headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp


def test_security_headers_api():
    # Header werden von nginx UND Backend gesetzt (Defense in Depth) und können
    # daher als kommagetrennte Liste erscheinen.
    headers = requests.get(f"{BASE}/api/health", timeout=10).headers
    assert "nosniff" in headers["X-Content-Type-Options"]
    assert "no-store" in headers["Cache-Control"]


def test_sql_injection_attempts_rejected(admin):
    # Login mit Injection-Versuch
    response = Client().login("admin' OR '1'='1", "x' OR '1'='1")
    assert response.status_code == 401
    # Suche mit Injection-Versuch liefert leer/kein Fehler 500
    response = admin.get("/api/users/search?q=%27%3B%20DROP%20TABLE%20users%3B--")
    assert response.status_code == 200
    # System funktioniert weiterhin
    assert admin.get("/api/admin/users").status_code == 200


def test_xss_payload_stored_safely(admin, test_room, suffix):
    """Ein XSS-Payload als Tischname wird gespeichert, aber nie als HTML interpretiert
    (Frontend nutzt escapeHtml/textContent; API liefert JSON)."""
    payload_name = f"<script>alert(1)</script>-{suffix}"
    desks = [dict(test_room["desks"][0])]
    desks[0]["name"] = payload_name
    saved = admin.put(f"/api/admin/rooms/{test_room['id']}/layout", json={
        "layout": test_room["layout"], "desks": desks, "room_params": {},
    })
    assert saved.status_code == 200
    assert saved.headers["content-type"].startswith("application/json")
    assert any(d["name"] == payload_name for d in saved.json()["desks"])


def test_api_docs_disabled():
    # OpenAPI/Swagger ist im Produktivbetrieb deaktiviert
    assert requests.get(f"{BASE}/api/openapi.json", timeout=10).status_code in (401, 404)

"""Tests: Hilfe/Markdown-Viewer, Sicherheits-Header, statische Seiten, Injection-Versuche."""
import requests

from conftest import BASE, Client


def test_help_docs_list_and_content(admin):
    docs = admin.get("/api/help/docs").json()
    keys = {d["key"] for d in docs}
    assert "anleitung" in keys
    anleitung = admin.get("/api/help/docs/anleitung").json()
    assert anleitung["title"] == "Anleitung"
    assert "<h1" in anleitung["html"]
    assert "Shared-Desk-Buchung" in anleitung["html"]


def test_help_requires_login():
    assert requests.get(f"{BASE}/api/help/docs", timeout=10).status_code == 401


def test_help_rejects_unknown_doc(admin):
    assert admin.get("/api/help/docs/../../etc/passwd").status_code in (404, 422)
    assert admin.get("/api/help/docs/unbekannt").status_code == 404


def test_frontend_pages_served():
    for path in ("/", "/login.html", "/meine-buchungen.html", "/hilfe.html", "/profil.html",
                 "/admin/", "/admin/benutzer.html", "/admin/rollen.html", "/admin/raeume.html",
                 "/admin/editor.html", "/admin/parameter.html", "/admin/einstellungen.html",
                 "/admin/ldap.html", "/admin/mail.html"):
        response = requests.get(BASE + path, timeout=10)
        assert response.status_code == 200, path
        assert 'lang="de"' in response.text, path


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

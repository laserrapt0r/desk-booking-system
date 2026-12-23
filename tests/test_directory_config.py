"""Tests: LDAP-/SSO-Konfiguration ohne echtes Verzeichnis (mit: tests/integration/)."""
import io

import requests
from conftest import BASE


def test_unknown_default_role_rejected(admin):
    for name in ("Gibt-es-nicht", ""):
        response = admin.put("/api/admin/settings", json={"ldap.default_role": name})
        assert response.status_code == 422, name
    assert admin.get("/api/admin/settings").json()["ldap.default_role"] == "Benutzer"


def test_invalid_keytab_rejected(admin):
    response = admin.post("/api/admin/kerberos/keytab", files={"file": ("k", io.BytesIO(b"keine Keytab"))})
    assert response.status_code == 422
    assert admin.get("/api/admin/settings").json()["kerberos.keytab_present"] is False


def test_sso_error_page_links_to_login():
    response = requests.get(f"{BASE}/auth/sso", timeout=10)
    assert response.status_code == 404
    assert response.headers["Content-Type"].startswith("text/html")
    assert 'href="/login.html?next=%2F"' in response.text and "<script" not in response.text

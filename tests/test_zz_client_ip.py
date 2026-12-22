"""Läuft bewusst zuletzt (Dateiname): danach ist die Client-Adresse der Suite gesperrt."""
from conftest import BASE, Client


def test_forged_client_ip_headers_do_not_bypass_lockout():
    """Jeder Versuch mit anderem Namen und anderer vorgetäuschter Adresse: Zählt der
    Server die echte Adresse, greift spätestens nach 30 Fehlversuchen die Sperre."""
    codes = []
    for i in range(32):
        fake = f"198.51.100.{i + 1}"
        response = Client().session.post(
            f"{BASE}/auth/login", json={"username": f"tarnung-{i}", "password": "falsch"},
            headers={"X-Forwarded-For": fake, "X-Real-IP": fake}, timeout=15)
        codes.append(response.status_code)
    assert set(codes) <= {401, 429}, codes
    assert codes[-1] == 429, codes

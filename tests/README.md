# Automatische Tests

End-to-End-Tests der API gegen das laufende Docker-System.
Zusätzlich gibt es **Browser-Tests** für Editor-Interaktionen (magnetisches
Snapping per Maus-Drag) unter [`tests/browser/`](browser/README.md).

## Voraussetzungen

- Das System läuft: `docker compose up -d --build`
- Python mit `pytest` und `requests`:

```bash
python3 -m venv .venv
.venv/bin/pip install pytest requests
```

## Ausführen

```bash
.venv/bin/pytest tests/ -v
```

Konfiguration über Umgebungsvariablen (optional):

| Variable | Standard | Bedeutung |
|----------|----------|-----------|
| `TEST_BASE_URL` | `http://localhost:8080` | Basis-URL des Frontends |
| `TEST_ADMIN_USER` | `admin` | Admin-Benutzername |
| `TEST_ADMIN_PASSWORD` | – (**Pflicht**, kein Standard) | Admin-Passwort = `INITIAL_ADMIN_PASSWORD` des Teststacks |

Hinweise:

- Der Brute-Force-Test sperrt absichtlich Anmeldeversuche; die Testsuite räumt die
  Sperrtabelle vor und nach dem Lauf über `docker compose exec db psql …` auf
  (best effort – funktioniert auch mit `sudo`).
- Die Tests legen eigene Räume/Benutzer mit Zufallssuffix an und räumen sie wieder ab.
- Auf einer frischen Installation verlangt das Konto `admin` einen Passwortwechsel;
  die Fixture `admin` erledigt das (Wechsel auf ein Zwischenpasswort und zurück auf
  `TEST_ADMIN_PASSWORD`).

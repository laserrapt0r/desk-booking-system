# Automatische Tests

End-to-End-Tests der API gegen ein laufendes System.
Zusätzlich gibt es **Browser-Tests** (alle Seiten, Editor-Rundlauf je Objekttyp, Buchen,
Rechte, Einrasten per Maus; Start mit `tests/browser/lauf.sh`) unter [`tests/browser/`](browser/README.md).

## Ausführen

Nur Docker ist nötig. Der Wegwerf-Stack nutzt eine eigene Datenbank und einen eigenen Port;
`./data` bleibt unberührt.

```bash
tests/stack.sh test                 # alles: API-Tests, Hintergrundjobs (jobs_check.py), Wettläufe (auth_race_check.py)
tests/stack.sh test -k import -x    # Argumente gehen an pytest
tests/upgrade.sh                    # Upgrade von 0.15.2 mit Daten
tests/stack.sh down                 # Stack samt Testdatenbank entfernen
```

**LDAP/Kerberos gegen echte Server** ([`tests/integration/`](integration/)): OpenLDAP mit
gültigem, selbstsigniertem und abgelaufenem Zertifikat, Samba als AD-Domänencontroller und
ein MIT-KDC. Alles in Wegwerf-Containern ohne zusätzliche Rechte, Dauer rund 4 Minuten:

```bash
tests/integration/lauf.sh                       # aufbauen, testen, abräumen
tests/integration/lauf.sh up                    # nur aufbauen, danach z. B.:
tests/integration/lauf.sh test test_sso.py -x   # Argumente gehen an pytest
tests/integration/lauf.sh down
```

Gegen ein anderes laufendes System (mit `pytest` und `requests`):
`TEST_ADMIN_PASSWORD=… pytest tests/ --ignore=tests/browser --ignore=tests/integration`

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
- `test_zz_client_ip.py` läuft zuletzt: Danach ist die Adresse der Suite 15 Minuten gesperrt.
- Die Tests legen eigene Räume/Benutzer mit Zufallssuffix an und räumen sie wieder ab.
- Auf einer frischen Installation verlangt das Konto `admin` einen Passwortwechsel;
  die Fixture `admin` erledigt das (Wechsel auf ein Zwischenpasswort und zurück auf
  `TEST_ADMIN_PASSWORD`).

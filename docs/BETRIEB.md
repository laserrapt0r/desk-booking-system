# Betriebshandbuch (technisch) – Shared-Desk-Buchung

Dieses Dokument richtet sich an den **technischen Betrieb** (Installation, Server,
Datensicherung). Es wird bewusst **nicht** im integrierten Hilfe-Viewer der Anwendung
angezeigt.

---

## 1. Installation & Start

Voraussetzungen: Docker mit Compose-Plugin.

```bash
cp .env.example .env       # Werte anpassen (siehe unten)!
docker compose up -d --build
```

Die Anwendung ist danach unter **http://localhost:8080** erreichbar.

### 1.1 Umgebungsvariablen (.env)

| Variable | Bedeutung |
|----------|-----------|
| `POSTGRES_PASSWORD` | Passwort der PostgreSQL-Datenbank (z. B. `openssl rand -hex 24`) |
| `SECRET_KEY` | Geheimer Anwendungsschlüssel (z. B. `openssl rand -hex 32`) |
| `INITIAL_ADMIN_PASSWORD` | Startpasswort des Kontos `admin` (nur bei Erstbefüllung wirksam) |

### 1.2 Erstanmeldung

Bei der Erstinbetriebnahme wird das Konto **`admin`** mit dem Passwort aus
`INITIAL_ADMIN_PASSWORD` angelegt (Auslieferungswert: `Bitte-aendern!1`).

> **Wichtig:** Dieses Passwort nach der ersten Anmeldung sofort ändern
> (in der Anwendung: Profil → Passwort ändern). Passwörter werden ausschließlich
> als Argon2-Hash gespeichert.

Außerdem werden zwei Beispiel-Gänge (G1, G2) mit je 14 Zimmern und 28 Schreibtischen
angelegt.

## 2. Architektur / Container

| Container | Aufgabe | Persistenz (Bind-Mounts nach außen) |
|-----------|---------|-------------------------------------|
| `frontend` | nginx: statische Web-App + Reverse-Proxy `/api`, `/auth` → Backend | – |
| `backend` | FastAPI (Python 3.12): REST-API, Auth, Hintergrund-Jobs | `./data/app` (`/data`: Keytab, Mail-Zertifikat, Screenshots) inkl. **Logs** unter `./data/app/logs/backend.log` (rotierend) |
| `db` | PostgreSQL 16 | `./data/db` (kompletter Datenbank-Datenbestand) |

Nur der Frontend-Port (8080) ist nach außen exponiert. Die **Datenbank ist persistent**:
Alle Daten liegen außerhalb der Container im Projektverzeichnis `./data/` und überleben
`docker compose down` sowie Image-Updates. Container-Logs (stdout) sind zusätzlich über
`docker compose logs` abrufbar und per json-file-Treiber rotiert (10 MB × 5).

## 3. Betrieb

```bash
docker compose logs -f backend      # Logs
docker compose exec db psql -U deskbooking deskbooking   # DB-Shell
docker compose up -d --build backend                     # Backend aktualisieren
```

### 3.1 Datensicherung

```bash
docker compose exec db pg_dump -U deskbooking deskbooking > backup.sql
```

Alternativ/zusätzlich genügt eine Dateisicherung des Verzeichnisses `./data/`
(Datenbank, hochgeladene Keytab-/Zertifikatsdateien, Screenshots, Logs).

### 3.2 HTTPS / Produktion

Für den Produktivbetrieb einen HTTPS-Reverse-Proxy (z. B. nginx/Traefik mit TLS) vor
den Frontend-Container schalten und anschließend in der Administration unter
*Buchung & System* das **Secure-Flag** für Session-Cookies aktivieren.

### 3.3 Kerberos-SSO (Serverseite)

- Im AD einen Service-Principal registrieren, z. B. `HTTP/buchung.firma.de`
  (`setspn`/`ktpass`), und die Keytab exportieren.
- Keytab in der Administration (*LDAP & SSO*) hochladen; Service-Principal eintragen.
- Clients benötigen Integrated Windows Authentication für die Site
  (Intranet-Zone bzw. Browser-Richtlinie).

## 3a. Lieferketten-Sicherheit (Abhängigkeiten)

- **Gehashtes Lockfile:** Das Backend installiert Python-Pakete ausschließlich
  aus `backend/requirements.lock` (vollständig gepinnt, SHA256-Hashes; pip
  `--require-hashes`). Die direkten Abhängigkeiten stehen in
  `backend/requirements.txt`.
- **Abhängigkeit aktualisieren/ergänzen:** Eintrag in `requirements.txt`
  anpassen, dann das Lockfile neu erzeugen und das Image neu bauen:

```bash
pip install pip-tools               # einmalig (benötigt libkrb5-dev für gssapi)
cd backend
pip-compile --generate-hashes --strip-extras -o requirements.lock requirements.txt
docker compose build backend
```

- **Automatische Scans:** Der GitHub-Actions-Workflow
  `.github/workflows/supply-chain.yml` prüft bei jedem Push/PR und wöchentlich
  per **pip-audit** (OSV-Datenbank: Schwachstellen und bekannt bösartige
  Pakete) und **Trivy** (eigene Images + postgres-Basisimage inkl.
  OS-Schichten; CRITICAL/HIGH mit Fix ⇒ Lauf schlägt fehl).
- **Dependabot** (`.github/dependabot.yml`) schlägt wöchentlich Updates für
  Python-Pakete, Docker-Basisimages und GitHub Actions vor – mit **7 Tagen
  Karenzzeit** gegen frisch kompromittierte Releases.
- Der Produktionsserver braucht dafür keinen Internetzugang – Scans laufen in
  der CI, die Hash-Prüfung beim Image-Build.

## 4. Automatische Tests

End-to-End-Testsuite gegen das laufende System (Details: `tests/README.md`):

```bash
python3 -m venv .venv && .venv/bin/pip install pytest requests
.venv/bin/pytest tests/ -v
```

## 5. Zurücksetzen auf Auslieferungszustand

**Achtung, löscht alle Daten:**

```bash
docker compose down && rm -rf ./data && docker compose up -d --build
```

## 5a. Dateirechte des Datenverzeichnisses

Das Verzeichnis `./data/app` (im Container `/data`) muss für den
Container-Benutzer **UID 1000** (appuser) beschreibbar sein – dort liegen
Keytab, Mail-Zertifikat, Screenshots und die Anwendungs-Logs.

**Ab Version 0.13 repariert sich das selbst:** Der Backend-Container startet
kurz als root, setzt per `chown` die Rechte von `/data` auf den
Anwendungsbenutzer und wechselt dann sofort zu diesem unprivilegierten
Benutzer (`backend/entrypoint.sh`). Ein manueller Eingriff ist nicht nötig.

Bei älteren Versionen (oder falls das `chown` im Container fehlschlägt –
der Start protokolliert dann eine Warnung) hilft auf dem Host:

```bash
sudo chown -R 1000 ./data/app
```

## 5b. Versionierung & Datenbank-Upgrades

Die Anwendungsversion steht in `backend/app/config.py` (`APP_VERSION`, aktuell **0.15.2**)
und wird in der Fußzeile sowie unter `/api/health` angezeigt. Änderungen werden in
`docs/CHANGELOG.md` dokumentiert.

Beim Start prüft das Backend die in der Tabelle `schema_info` gespeicherte
Schema-Version und führt alle neueren Migrationen aus `backend/app/migrations.py`
aus – **automatisch von jeder älteren Version**. Für ein Update genügt daher:

```bash
git pull && docker compose build --pull && docker compose up -d
```

Neue Versionen: `APP_VERSION` erhöhen, Migrationseintrag in `migrations.py`
anhängen (niemals bestehende ändern), Changelog pflegen und den **Asset-Cache-Buster**
in den HTML-Dateien aktualisieren, damit Browser die neuen JS/CSS-Dateien laden:

```bash
# ?v=<alt> durch die neue Version ersetzen (statische Referenzen auf /js und /css)
grep -rl '?v=' frontend/public --include="*.html" \
  | xargs sed -i -E 's#(/(js/[a-z0-9-]+\.js|css/app\.css))\?v=[0-9.]+#\1?v=NEUE_VERSION#g'
```

## 6. Abhängigkeiten aktuell halten

Bei jedem `docker compose build` werden automatisch aktualisiert: Basis-Images
(`python:3.12-slim`, `nginx:alpine`), Systempakete (`apt-get upgrade` / `apk upgrade`)
und Python-Pakete (kompatible `~=`-Versionsbereiche, `pip install --upgrade`).
Das Frontend verwendet bewusst keine externen JavaScript-Bibliotheken (kein npm) –
regelmäßige Rebuilds genügen:

```bash
docker compose build --pull && docker compose up -d
```

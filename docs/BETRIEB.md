# Betriebshandbuch (technisch) – Shared-Desk-Buchung

Dieses Dokument richtet sich an den **technischen Betrieb** (Installation, Server,
Datensicherung). Es wird bewusst **nicht** im integrierten Hilfe-Viewer der Anwendung
angezeigt.

---

## 1. Installation & Start

Voraussetzungen: Docker mit Compose-Plugin; für den Produktivbetrieb zusätzlich ein
HTTPS-Reverse-Proxy (siehe [3.2](#32-https--produktion)).

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # Werte anpassen (siehe unten)!
docker compose up -d --build
```

Die Anwendung ist danach unter **http://localhost:8080** erreichbar.

### 1.1 Umgebungsvariablen (.env)

| Variable | Bedeutung |
|----------|-----------|
| `POSTGRES_PASSWORD` | Passwort der PostgreSQL-Datenbank (z. B. `openssl rand -hex 24`) – **Pflicht**. Die Datenbank übernimmt es nur beim allerersten Start; spätere Änderung siehe unten |
| `SECRET_KEY` | Geheimer Anwendungsschlüssel (z. B. `openssl rand -hex 32`); wird von `docker-compose.yml` erwartet, vom Backend derzeit aber nicht verwendet (Reserve) |
| `INITIAL_ADMIN_PASSWORD` | Startpasswort des Kontos `admin` – **Pflicht beim ersten Start** (leere Datenbank); ohne Wert startet das Backend nicht. Danach wirkungslos |
| `APP_LANGUAGE` | Optional: `de`, `en`, `fr`, `es`, `it` oder `pt` – Sprache der Beispieldaten und Voreinstellung bei der Erstinstallation; leer = Beispieldaten deutsch, Oberfläche nach dem Browser |
| `TIMEZONE` | Optional: Zeitzone der Installation, z. B. `Europe/Paris`; leer = `Europe/Berlin` |
| `PUBLIC_BASE_URL` | Optional: öffentliche Adresse der Anwendung, z. B. `https://buchung.firma.de` – Fallback, falls in der Administration keine **Basis-URL** (`app.base_url`) eingetragen ist. Nötig für Links in E-Mails (Passwort vergessen) |
| `TRUSTED_PROXY` | Optional: Adresse eines vorgelagerten HTTPS-Proxys (siehe 3.2); leer = keiner |
| `COMPOSE_PROFILES`, `CLAMAV_HOST` | Optional: Virenscanner für hochgeladene Bilder (siehe 3.6); leer = ohne |
| `HTTP_BIND` | Optional: Port oder Adresse und Port auf dem Server, z. B. `127.0.0.1:8080`; leer = `8080` |

Werte mit `$` oder `#` in einfache Anführungszeichen setzen (`'a$b#c'`), sonst verändert
Docker Compose sie.

**Zeitzone:** `TIMEZONE` gilt für alle Standorte ohne eigene Zeitzone sowie für Protokolle und technische
Zeiten. Bei einem unbekannten Namen startet das Backend nicht. Nach einer späteren Änderung
`docker compose up -d` ausführen; vorhandene Buchungen behalten ihre Uhrzeit.

**Datenbankpasswort später ändern:** neuen Wert in die `.env` eintragen, dann

```bash
docker compose up -d --wait db
docker compose exec db passwort-uebernehmen      # Wert aus der .env in die Datenbank
docker compose up -d
```

Ohne den mittleren Schritt kennt die Datenbank weiter das alte Passwort; das Backend startet
dann nicht („password authentication failed" im Log).

### 1.2 Erstanmeldung

Bei der Erstinbetriebnahme wird das Konto **`admin`** mit dem Passwort aus
`INITIAL_ADMIN_PASSWORD` angelegt. Leere Werte und öffentlich bekannte Vorlagenwerte (z. B. `bitte-aendern`) werden bei der Neuinstallation abgelehnt – der Container startet dann nicht. Bestehende Installationen sind nicht betroffen.

> **Wichtig:** Bei der ersten Anmeldung **erzwingt** die Anwendung einen
> Passwortwechsel (alle anderen Funktionen bleiben bis dahin gesperrt).
> Passwörter werden ausschließlich als Argon2-Hash gespeichert.

Außerdem werden zwei Beispiel-Gänge (G1, G2) mit je 14 Zimmern und 42 Schreibtischen
angelegt.

## 2. Architektur / Container

| Container | Aufgabe | Persistenz (Bind-Mounts nach außen) |
|-----------|---------|-------------------------------------|
| `frontend` | nginx: statische Web-App + Reverse-Proxy `/api`, `/auth` → Backend | – |
| `backend` | FastAPI (Python 3.12): REST-API, Auth, Hintergrund-Jobs | `./data/app` (`/data`: Keytab, Mail-Zertifikat, Logo, Screenshots) inkl. **Logs** unter `./data/app/logs/backend.log` (rotierend) |
| `db` | PostgreSQL 16 | `./data/db` (kompletter Datenbank-Datenbestand) |
| `clamav` | Virenscanner, nur auf Wunsch ([3.6](#36-virenscanner-für-hochgeladene-bilder)) | `./data/clamav` (Signaturen, müssen nicht gesichert werden) |

Nur der Frontend-Port (8080) ist nach außen exponiert. Die **Datenbank ist persistent**:
Alle Daten liegen außerhalb der Container im Projektverzeichnis `./data/` und überleben
`docker compose down` sowie Image-Updates. Container-Logs (stdout) sind zusätzlich über
`docker compose logs` abrufbar und per json-file-Treiber rotiert (10 MB × 5).

**Zugriffslogs:** Nur nginx protokolliert Zugriffe. Das Backend läuft mit
`--no-access-log`, damit sich nicht ablesen lässt, wann von welcher Adresse eine
Anwesenheit gebucht wurde (Anforderung V3-01). Ein vorgelagerter Proxy sollte
`/api/presence` und `/api/calendar/` ebenfalls nicht protokollieren: Die Adresse eines
Kalender-Abos enthält den geheimen Link der Person.

## 3. Betrieb

```bash
docker compose logs -f backend      # Logs
docker compose exec db psql -U deskbooking deskbooking   # DB-Shell
docker compose up -d --build backend                     # Backend aktualisieren
```

### 3.1 Datensicherung

Gesichert werden **drei** Dinge: die Datenbank, `./data/app` (Keytab, Zertifikate,
Logo, Screenshots, Logs) und die `.env`. Im laufenden Betrieb:

```bash
docker compose exec -T db pg_dump -U deskbooking deskbooking > backup.sql
sudo tar czf backup-app.tar.gz data/app .env
```

`-T` ist wichtig für Aufrufe aus Skripten und cron. Prüfen Sie, dass `backup.sql` mit
`PostgreSQL database dump complete` endet. Die Sicherungen enthalten Zugangsdaten und
gehören an einen geschützten Ort.

**`./data/db` nicht im laufenden Betrieb kopieren:** Die Dateien passen dann nicht
zusammen, und die Kopie startet womöglich nicht. Wer das ganze Verzeichnis `./data/` sichern
möchte, hält vorher alles an (`docker compose down`) und startet danach wieder.

**Wiederherstellen** (ersetzt alle jetzigen Daten). Die Datenbank muss dafür leer und das
Backend gestoppt sein; das Einspielen in eine laufende Anwendung vermischt alte und neue
Daten:

```bash
docker compose down
sudo mv data/app data/app.alt                  # sonst blieben später hinzugekommene Dateien wirksam (Logo, Zertifikate)
sudo tar xzf backup-app.tar.gz                 # data/app und .env
docker compose up -d --wait db
docker compose stop backend
docker compose exec -T db dropdb -U deskbooking --force deskbooking
docker compose exec -T db createdb -U deskbooking deskbooking
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U deskbooking -d deskbooking < backup.sql
docker compose exec -T db passwort-uebernehmen  # Datenbankpasswort aus der eingespielten .env
docker compose up -d
```

`data/app.alt` kann danach weg.

Die Sicherung darf aus einer älteren Version stammen: Das Backend hebt sie beim Start an.
Eine Sicherung aus einer **neueren** Version nicht in eine ältere Anwendung einspielen.

### 3.2 HTTPS / Produktion

Für den Produktivbetrieb einen HTTPS-Reverse-Proxy (z. B. nginx/Traefik mit TLS) vor
den Frontend-Container schalten und anschließend in der Administration unter
*Buchung & System* das **Secure-Flag** für Session-Cookies aktivieren. Erst einschalten, wenn
HTTPS funktioniert: Über reines `http://` verwirft der Browser jede Anmeldung (siehe
[3.3a](#33a-administration-ausgesperrt)).

**Große Uploads und lange Importe:** Der mitgelieferte nginx nimmt 27 MB je Vorgang an und wartet
bei Importen bis zu 5 Minuten. Der vorgeschaltete Proxy muss das auch tun; ein nginx lässt ab Werk
nur 1 MB und 60 Sekunden zu. In seinem `server`-Block:

```nginx
client_max_body_size 27m;
proxy_read_timeout 300s;
```

**Basis-URL:** Links in E-Mails (Passwort vergessen) werden ausschließlich aus der
konfigurierten Basis-URL gebaut – Einstellung `app.base_url` in der Administration,
ersatzweise Umgebungsvariable `PUBLIC_BASE_URL`. Request-Header (`Origin`/`Host`)
werden dafür bewusst nicht verwendet, weil ein Angreifer sie fälschen und so
Reset-Links auf seinen eigenen Server umleiten könnte. Ohne Basis-URL wird **keine**
Reset-Mail versendet (Fehlereintrag im Backend-Log).

**Vorgeschalteter Proxy und Client-IP:** Der Brute-Force-Schutz zählt Fehlversuche
auch je IP-Adresse. Das Backend nimmt dazu `X-Real-IP`, sonst den **letzten**
Eintrag von `X-Forwarded-For` (den der direkt vorgeschaltete Proxy anhängt); der
erste Eintrag stammt vom Client und wäre fälschbar.
Steht vor dem mitgelieferten nginx ein weiterer HTTPS-Proxy, muss dessen Adresse
als **`TRUSTED_PROXY`** in der `.env` stehen (z. B. `TRUSTED_PROXY=172.18.0.5`): Nur von
dieser Adresse übernimmt nginx die Client-IP aus `X-Forwarded-For`. Ohne Eintrag sehen
Backend und Sperrlogik nur die Adresse des Proxys – alle Nutzer teilen sich dann einen
Zähler; gefälschte `X-Forwarded-For`-/`X-Real-IP`-Header bleiben wirkungslos.

- **Nur die Adresse des Proxys selbst eintragen**, kein ganzes Netz. Mehrere Adressen
  durch Komma trennen. Netze sind nur eng erlaubt (IPv4 ab `/16`, IPv6 ab `/48`);
  jedes `/0` und weitere Netze lehnt der Frontend-Container beim Start mit einer
  Fehlermeldung ab (ebenso ungültige Werte) – er startet dann nicht.
- **Port 8080 nur lokal binden**, wenn der Proxy auf demselben Rechner läuft
  (`HTTP_BIND=127.0.0.1:8080` in der `.env`). Sonst können Clients den Proxy umgehen und
  direkt mit dem Container sprechen.
- **Proxy direkt auf demselben Rechner (nicht im Container):** Der Frontend-Container sieht
  ihn dann nicht unter `127.0.0.1`, sondern unter der Gateway-Adresse des Docker-Netzes.
  Diese eintragen:

  ```bash
  docker inspect "$(docker compose ps -q frontend)" \
    -f '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}'
  ```

  Nach `docker compose down` kann sich die Adresse ändern. Fest wird sie mit einer Datei
  `docker-compose.override.yml` (freies Netz wählen):

  ```yaml
  networks:
    default:
      ipam:
        config:
          - subnet: 172.30.50.0/24
            gateway: 172.30.50.1
  ```
- **Prüfen:** `docker compose logs frontend` muss die Adressen der Clients zeigen. Steht dort
  überall dieselbe Adresse, wirkt der Eintrag nicht, und 30 Fehlversuche sperren alle aus.
- Umsetzung: `frontend/docker-entrypoint.d/15-trusted-proxy.sh` schreibt beim Start
  `set_real_ip_from`/`real_ip_header X-Forwarded-For`/`real_ip_recursive on` nach
  `/etc/nginx/conf.d/00-trusted-proxy.conf`. Die Meldung dazu steht im Container-Log.

**Anmeldesperre:** Gesperrt wird nach 10 Fehlversuchen in 15 Minuten für die
Kombination **Benutzername + Client-IP** (niemand kann so fremde Konten, z. B.
`admin`, von seiner Adresse aus aussperren). Zusätzlich gelten je IP 30 und je
Benutzername insgesamt 100 Fehlversuche – das begrenzt verteiltes Raten über viele
Adressen. UPN und sAMAccountName desselben AD-Kontos teilen sich die Sperre je
Client-IP. Ist das AD nicht erreichbar, zählt die Anmeldung nicht als Fehlversuch (außer
bei einem falschen Passwort für ein lokales Konto). Fehlversuche beim eigenen Passwortwechsel werden je Konto gezählt
(10 in 15 Minuten).

**Kerberos-SSO:** Angenommen werden nur Kennungen aus dem erwarteten Realm
(`kerberos.realm`, sonst der Realm des Service-Principals). Lässt sich kein Realm
ermitteln, wird jede SSO-Anmeldung abgelehnt (403, Fehlereintrag im Backend-Log).

**Zeitgrenzen AD:** Verbindungsaufbau und jede Antwort höchstens 5 Sekunden, ein Vorgang
insgesamt 10. Höchstens 8 Vorgänge laufen gleichzeitig, weitere warten kurz und erhalten
sonst „nicht erreichbar" (503) – ein hängendes AD blockiert die Anwendung so nicht.

**Datenbankverbindungen:** Das Backend nutzt höchstens 40 Verbindungen (Pool 10 +
30 Überlauf, passend zu den 40 Worker-Threads) – unter dem PostgreSQL-Standard
`max_connections = 100`.

**Datenbank-Upgrades:** Scheitert beim Start ein Migrationsschritt, bricht das
Backend mit einer Meldung im Log ab („Datenbank-Upgrade auf Version … fehlgeschlagen");
die Datenbank bleibt unverändert auf dem alten Stand.

**Nur ein Worker-Prozess:** Das Backend läuft bewusst mit einem uvicorn-Prozess.
Die Hintergrundjobs (Erinnerungsmails, Auto-Anwesenheit, Aufräumen) laufen im
Anwendungsprozess; mehrere Worker würden sie mehrfach ausführen.

### 3.3 Kerberos-SSO (Serverseite)

- Im AD einen Service-Principal registrieren, z. B. `HTTP/buchung.firma.de`
  (`setspn`/`ktpass`), und die Keytab exportieren.
- Service-Principal in der Administration (*LDAP & SSO*) eintragen, dann die Keytab
  hochladen. Der Realm gehört in den Service-Principal
  (`HTTP/buchung.firma.de@FIRMA.DE`) oder in das Feld für den zulässigen Realm.
- Clients benötigen Integrated Windows Authentication für die Site
  (Intranet-Zone bzw. Browser-Richtlinie). Ohne Ticket zeigt der Browser eine
  Hinweisseite mit Link zur Anmeldung per Passwort.
- **Große Tickets:** Ein AD-Ticket enthält alle Gruppen der Person und kann bis 64 KB
  groß werden. Der Frontend-Container nimmt das an (`large_client_header_buffers`); ein
  **vorgelagerter HTTPS-Proxy** muss es ebenfalls, bei nginx mit
  `large_client_header_buffers 4 64k;` im `server`-Block. Sonst erhalten Personen in
  vielen Gruppen „400 Bad Request".

### 3.3a Administration ausgesperrt

Passwort eines lokalen Kontos neu setzen (fragt das neue Passwort ab, hebt Anmeldesperre und
Deaktivierung auf, beendet alte Sitzungen):

```bash
docker compose exec -u appuser backend python -m app.notzugang passwort admin
```

Das Passwort braucht mindestens 10 Zeichen und muss bei der nächsten Anmeldung geändert werden.

Wurde das **Secure-Flag** aktiviert, obwohl die Anwendung nur über `http://` erreichbar ist,
verwirft der Browser jede Anmeldung. Zurückstellen:

```bash
docker compose exec -u appuser backend python -m app.notzugang http
```

Damit auch „Passwort vergessen" funktioniert, sollte das Konto `admin` eine E-Mail-Adresse haben.

**Vor dem Abschalten von LDAP** bei weiter aktivem Kerberos: AD-Konten bleiben nur zugeordnet,
wenn die Domäne ihres Anmeldenamens (`name@firma.de`) dem Kerberos-Realm entspricht. Sonst wird
die SSO-Anmeldung abgelehnt (403, Eintrag im Backend-Log).

### 3.4 Interne Zertifizierungsstelle für LDAPS/StartTLS

Stammt das Zertifikat des Domänencontrollers von einer firmeneigenen CA, legen Sie deren
Zertifikat (PEM, bei Bedarf mehrere hintereinander) auf dem Docker-Host ab:

```bash
cp firmen-ca.pem ./data/app/ldap-ca.pem
```

Ein Neustart ist nicht nötig. Liegt die Datei vor, vertraut die LDAP-Anbindung **nur**
diesen Zertifikaten, sonst den öffentlichen CAs des Containers. Als Server den Hostnamen
aus dem Zertifikat eintragen, nicht die IP-Adresse.

### 3.5 Fehlersuche

Das Backend-Log steht in `docker compose logs backend` und in `./data/app/logs/backend.log`.

| Anzeichen | Ursache und Lösung |
|-----------|--------------------|
| Compose bricht mit „bitte in der Datei .env setzen" ab | In der `.env` fehlt `POSTGRES_PASSWORD` |
| „INITIAL_ADMIN_PASSWORD ist nicht gesetzt" oder „… ist ein öffentlich bekannter Vorlagenwert" im Backend-Log | Neuinstallation ohne eigenes Startpasswort: `INITIAL_ADMIN_PASSWORD` setzen ([1.2](#12-erstanmeldung)) |
| „password authentication failed" im Backend-Log | Das Passwort in der `.env` weicht von dem in der Datenbank ab: übernehmen ([1.1](#11-umgebungsvariablen-env)) |
| „Datenbank-Upgrade auf Version … fehlgeschlagen" im Backend-Log | Ein Migrationsschritt ist gescheitert. Die Datenbank ist unverändert auf dem vorigen Stand; die Ursache steht im Log |
| Frontend-Container startet nicht; sein Log zeigt „FEHLER: TRUSTED_PROXY …" mit „ungültigen Wert" oder „ein zu weites Netz" | `TRUSTED_PROXY` berichtigen ([3.2](#32-https--produktion)) |
| Anmeldung scheint zu klappen, man ist aber sofort wieder abgemeldet | Secure-Flag ohne HTTPS eingeschaltet: ausschalten ([3.3a](#33a-administration-ausgesperrt)) |
| Anmeldung gesperrt | Zu viele Fehlversuche ([3.2](#32-https--produktion)): warten oder Notzugang nutzen ([3.3a](#33a-administration-ausgesperrt)) |
| Alle sind gleichzeitig gesperrt | `TRUSTED_PROXY` fehlt oder ist falsch, alle teilen sich dadurch eine Adresse ([3.2](#32-https--produktion)) |
| Keine Mails zum Zurücksetzen des Passworts; „Passwort-Reset für … nicht versendet: Basis-URL fehlt" im Backend-Log | Basis-URL setzen ([3.2](#32-https--produktion)). Ohne diesen Eintrag prüfen, ob der Mailserver eingerichtet ist |
| SSO antwortet mit 403; „SSO abgelehnt: …" im Backend-Log | Realm unbekannt oder nicht zugelassen ([3.3](#33-kerberos-sso-serverseite)) |
| SSO antwortet bei einzelnen Personen mit „400 Bad Request" | Großes Kerberos-Ticket: Header-Puffer des vorgelagerten Proxys vergrößern ([3.3](#33-kerberos-sso-serverseite)) |
| Hochladen meldet „zu groß", obwohl die Datei klein genug ist, oder ein langer Import endet mit „Server nicht erreichbar" | Grenzen des vorgelagerten Proxys anheben ([3.2](#32-https--produktion)) |
| AD „nicht erreichbar" (503) | Der AD-Server hat nicht rechtzeitig geantwortet ([3.2](#32-https--produktion)) |
| „Das Datenverzeichnis /data ist NICHT beschreibbar" oder „WARNUNG: /data konnte nicht angepasst werden" im Backend-Log | Dateirechte berichtigen ([5a](#5a-dateirechte-des-datenverzeichnisses)) |
| Hochladen eines Bildes meldet „Der Virenscanner ist nicht erreichbar" | Der Scanner lädt nach dem ersten Start noch Signaturen, läuft nicht oder `CLAMAV_HOST` ist falsch ([3.6](#36-virenscanner-für-hochgeladene-bilder)) |

### 3.6 Virenscanner für hochgeladene Bilder

Das Logo und die Bilder eigener Objekte setzt der Server immer aus ihren Bildpunkten neu zusammen; Schadcode in der
Datei wird dadurch nicht übernommen. Zusätzlich lässt sich der Virenscanner **ClamAV** als eigener Container zuschalten.
Er ist aus, weil er dauerhaft rund 1,5 GB und beim Aktualisieren der Signaturen bis zu 3 GB Arbeitsspeicher braucht. In der `.env`:

```
COMPOSE_PROFILES=virenscan
CLAMAV_HOST=clamav:3310
```

```bash
docker compose up -d
docker compose logs -f clamav      # beim ersten Start lädt er die Signaturen, das dauert einige Minuten
```

Beim Aktualisieren der Anwendung (Abschnitt 5b) erneuert `docker compose pull --ignore-buildable` auch den Scanner. Ausschalten:
`docker compose rm -sf clamav`, danach beide Zeilen aus der `.env` entfernen und `docker compose up -d` ausführen.

Der Container aktualisiert die Signaturen selbst und braucht dafür Zugang zum Internet (`database.clamav.net`). Ein
vorhandener `clamd` im eigenen Netz geht auch: dann nur `CLAMAV_HOST=name:port` setzen, ohne Profil. Die Verbindung ist
unverschlüsselt und gehört in ein vertrauenswürdiges Netz.

Ist `CLAMAV_HOST` gesetzt, nimmt die Anwendung ohne Prüfergebnis **keine** Bilder an, auch nicht beim Raumimport. Funde
stehen als „Upload abgelehnt" im Backend-Log. Ob ein Scanner eingerichtet ist, zeigt die Administration unter
*Buchung & System* beim Logo und unter *Objekte*. Screenshots zu Fehlermeldungen prüft der Scanner ebenfalls. SVG-Dateien erreichen den
Server nicht: Der Browser zeichnet sie vor dem Hochladen in ein PNG um, und nur dieses wird geprüft und angenommen.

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
  Pakete) und **Trivy** (eigene Images für Backend, Frontend und Datenbank inkl.
  OS-Schichten; CRITICAL/HIGH mit Fix ⇒ Lauf schlägt fehl).
- **Dependabot** (`.github/dependabot.yml`) schlägt wöchentlich Updates für
  Python-Pakete, Docker-Basisimages und GitHub Actions vor – mit **7 Tagen
  Karenzzeit** gegen frisch kompromittierte Releases.
- Der Produktionsserver braucht dafür keinen Internetzugang – Scans laufen in
  der CI, die Hash-Prüfung beim Image-Build.

## 4. Automatische Tests

Die Tests laufen in einem eigenen Wegwerf-Stack (eigene Datenbank, eigener Port; `./data`
bleibt unberührt). Details: `tests/README.md`.

```bash
tests/stack.sh test     # API-Tests und Hintergrundjobs
tests/upgrade.sh        # Upgrade von 0.15.2 mit Daten
tests/stack.sh down     # Stack samt Testdatenbank entfernen
```

## 5. Zurücksetzen auf Auslieferungszustand

**Achtung, löscht alle Daten:**

```bash
docker compose down && sudo rm -rf ./data && docker compose up -d --build
```

## 5a. Dateirechte des Datenverzeichnisses

Das Verzeichnis `./data/app` (im Container `/data`) muss für den
Container-Benutzer **UID 1000** (appuser) beschreibbar sein – dort liegen
Keytab, Mail-Zertifikat, Logo, Screenshots und die Anwendungs-Logs.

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

Die Anwendungsversion steht in `backend/app/config.py` (`APP_VERSION`)
und wird in der Fußzeile sowie unter `/api/health` angezeigt. Änderungen werden in
`docs/CHANGELOG.md` dokumentiert.

Beim Start prüft das Backend die in der Tabelle `schema_info` gespeicherte
Schema-Version und führt alle neueren Migrationen aus `backend/app/migrations.py`
aus – **automatisch von jeder älteren Version**. Einen Rückweg auf eine ältere Version gibt es
nur über eine Sicherung, deshalb vor jedem Update sichern (Abschnitt 3.1). Danach:

```bash
git pull && docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d
```

Eigene Anpassungen gehören in die `.env` oder in `docker-compose.override.yml`, nicht in
`docker-compose.yml` – sonst kann `git pull` abbrechen. Wer dort bisher `127.0.0.1:8080:80`
eingetragen hatte: **zuerst** `HTTP_BIND=127.0.0.1:8080` in die `.env` schreiben, dann die eigene
Änderung mit `git checkout docker-compose.yml` zurücknehmen und aktualisieren.

Neue Versionen: `APP_VERSION` erhöhen, Migrationseintrag in `migrations.py`
anhängen (niemals bestehende ändern), Changelog pflegen und `tests/upgrade.sh` ausführen.
Ein Cache-Busting der JS/CSS-Dateien ist nicht nötig: nginx lässt Browser sie bei jedem
Aufruf auf Änderungen prüfen.

## 6. Abhängigkeiten aktuell halten

Ein Rebuild mit `--pull` aktualisiert Basis-Images (`python:3.12-slim`, `nginx:alpine`,
`postgres:16-alpine`) und Systempakete (`apt-get upgrade` / `apk upgrade`), sofern Docker die
Schicht nicht aus dem Cache nimmt (sicher mit `--no-cache`).

**Python-Pakete aktualisiert ein Rebuild NICHT:** Sie sind im gehashten Lockfile
`backend/requirements.lock` festgeschrieben. Sicherheitsupdates erfordern ein neues Lockfile
(Abschnitt 3a) – Hinweise darauf geben die CI-Scans und Dependabot. Das Frontend verwendet
bewusst keine externen JavaScript-Bibliotheken (kein npm).

```bash
docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d
```

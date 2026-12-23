# Shared-Desk-Buchung – Arbeitsplatzbuchung für Desk Sharing, selbst gehostet

[English](README.md) · **Deutsch** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português (Brasil)](README.pt-BR.md)

**Open-Source-Buchungssystem für Schreibtische in Büros mit geteilten Arbeitsplätzen**
(Desk Sharing, Hot Desking): Beschäftigte buchen ihren Platz im interaktiven Raumplan, die
Verwaltung zeichnet Grundrisse im grafischen Editor. Läuft per Docker Compose auf dem
eigenen Server, mit Anmeldung über Active Directory (LDAP, Kerberos-SSO) oder lokale Konten,
Rollen und Rechten, freiwilliger Anwesenheitsliste und Erinnerungsmails. Die Oberfläche gibt
es auf Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch (Brasilien). Management-Überblick: [Featureübersicht](docs/FEATUREUEBERSICHT.md).

![Buchungsseite mit den heutigen Reservierungen, Anwesenheit, Datumsauswahl und dem Raumplan eines Gangs](docs/bilder/de-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/de-editor.png" alt="Grafischer Raumeditor mit ausgewähltem Zimmer und Eigenschaften"></td>
<td width="37%" valign="top"><img src="docs/bilder/de-meine-buchungen.png" alt="Meine Buchungen: Liste zum Stornieren und Übernehmen in den Kalender"><br><img src="docs/bilder/de-einstellungen.png" alt="Administration: Einstellungen für Buchung und System"></td>
<td width="23%" valign="top"><img src="docs/bilder/de-handy.png" alt="Buchungsseite auf dem Handy"></td>
</tr>
<tr><td align="center">Raumeditor</td><td align="center">Meine Buchungen und Einstellungen</td><td align="center">Auf dem Handy</td></tr>
</table>

## Funktionen

### Buchen

- **Interaktiver Raumplan** mit Zoom; jeder Tisch zeigt seinen Zustand als Farbe und Text
- **Listenansicht** mit Suche und Filtern: zwei Bildschirme, Dockingstation, höhenverstellbar, Webcam, Beamer, Einzelbüro
- Tage- oder stundenweise buchen – für sich selbst, für andere oder für externe Gäste
- **Serienbuchungen** an gewählten Wochentagen, jede bis alle vier Wochen, mit Vorschau
- „Meine Buchungen“ mit Stornierung, **Kalenderdatei oder Kalender-Abo**, Erinnerungsmails
- Freiwillige **Anwesenheitsliste** mit Raumnummer, jede Nacht geleert

### Raumeditor

- Büros **maßstabsgetreu** zeichnen: Zimmer mit beliebig vielen Ecken, Gänge, Wände, Türen, Fenster, Möbel – mehr als 50 Objektarten, dazu eigene mit Bild
- Ziehen mit **Einrasten, Hilfslinien, Ausrichten und gleichen Abständen**, auch in schrägen Räumen
- Genaue Werte in Metern und Grad, Mehrfachauswahl, Kopieren und Einfügen, Rückgängig
- Prüft den Plan: Tische nur in Zimmern, keine überlappenden Möbel
- **Entwürfe**, die erst beim Veröffentlichen sichtbar werden; Import und Export als JSON

### Standorte und Kalender

- Standorte, Stockwerke und Bereiche; je Standort eigenes **Land, Region und Zeitzone**
- **Feiertage** für über 200 Länder, dazu eigene freie Tage
- Buchbare Uhrzeiten, Buchungshorizont und Tageslimits sind einstellbar

### Administration

- Benutzer, **Rollen mit einzelnen Rechten** und Zuordnung von Active-Directory-Gruppen
- **Feste Arbeitsplätze** für einzelne Personen, Ausstattungskatalog, Besprechungstische
- **Auslastung** je Bereich und Wochentag ohne Personenbezug
- Featurewünsche mit Abstimmung (optional, je Rolle freischaltbar), Fehlermeldungen mit Screenshots
- Mailserver samt Client-Zertifikat; Einstellungen exportier- und importierbar
- Eigenes **Logo**, Impressum und Datenschutzerklärung; auf Wunsch **Virenprüfung** (ClamAV) hochgeladener Bilder

### Anmeldung

- Lokale Konten mit Zurücksetzen des Passworts per E-Mail
- **Active Directory** über LDAP/LDAPS und **Windows-Anmeldung** ohne Passworteingabe (Kerberos-SSO)

### Sicherheit, Datenschutz und Barrierefreiheit

- Argon2-Passworthashes, serverseitige Sitzungen, CSRF-Schutz, strenge Content Security Policy, Sperre nach Fehlversuchen
- Datenschutz als Voreinstellung: Namen ausblendbar, Buchungen werden 30 Tage nach ihrem Ende gelöscht, nichts wird von fremden Servern geladen
- Ausgelegt auf **BITV 2.0 und WCAG 2.1 AA**; läuft auf Rechner und Smartphone
- **Sechs Sprachen**: Deutsch, Englisch, Französisch, Spanisch, Italienisch, Portugiesisch (Brasilien) – je Person, Rolle oder Installation wählbar

## Architektur

| Container | Technik | Aufgabe |
|-----------|---------|---------|
| `frontend` | nginx + statische Web-App (HTML/CSS/JS, ES-Module) | Oberfläche, Reverse-Proxy auf die API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | REST-API, Authentifizierung, Geschäftslogik |
| `db` | PostgreSQL 16 (Open Source) | Datenhaltung |

## Schnellstart

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # alle drei Passwörter/Schlüssel darin setzen!
docker compose up -d --build
```

Anwendung: **http://localhost:8080** – Erstanmeldung und Betrieb:
siehe [docs/BETRIEB.md](docs/BETRIEB.md) (Startpasswort, Backup, HTTPS, Kerberos).

Mit `APP_LANGUAGE=de` in der `.env` vor dem ersten Start ist Deutsch die Voreinstellung, sonst
richtet sich die Sprache nach dem Browser. `TIMEZONE` legt die Zeitzone fest (Standard
`Europe/Berlin`); jeder Standort kann eine eigene haben.

Bei Erstinbetriebnahme werden zwei Beispiel-Gänge („Gang 1", „Gang 2") angelegt –
je 14 Zimmer entlang des Flurs (7 gegenüber 7) mit 2 oder 4 links/rechts
gegenüberliegenden Schreibtischen (ohne Spinde in der Voreinstellung); anpassbar
im grafischen Editor der Administration.

## Dokumentation

- [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) – normale Benutzung (im System unter „Hilfe" für alle)
- [Adminhandbuch](docs/ADMINHANDBUCH.md) – Administration in der Anwendung (im System nur für Admins)
- [Betriebshandbuch](docs/BETRIEB.md) – technischer Betrieb (bewusst **nicht** in der Anwendung abrufbar)
- Englische Fassungen: [docs/en/](docs/en/); Benutzer- und Adminhandbuch auch auf [Französisch](docs/fr/),
  [Spanisch](docs/es/), [Italienisch](docs/it/) und [Portugiesisch](docs/pt/)
- [Anforderungen](docs/ANFORDERUNGEN.md) · [User Stories](docs/USER_STORIES.md) · [Quellcode-Referenz](docs/QUELLCODE_REFERENZ.md)
- [Changelog](docs/CHANGELOG.md) · [Lizenzen der Fremdbestandteile](docs/LIZENZEN.md)
- [Tests](tests/README.md) – über 300 automatische Tests (API, Anmeldung per LDAP/Kerberos, Browser)

## Entwicklung

```bash
# Logs verfolgen
docker compose logs -f backend

# Datenbank-Shell
docker compose exec db psql -U deskbooking deskbooking
```

Die `.env` enthält Datenbank-Passwort, Secret-Key und das initiale Admin-Passwort.

## KI-Hinweis

Diese Software wurde mit Unterstützung von **künstlicher Intelligenz** entwickelt: Große
Teile von Quellcode, Tests und Dokumentation hat Claude (Anthropic) nach Vorgaben des
Projektinhabers erstellt und geprüft; die Beteiligung ist in der Git-Historie vermerkt.
Automatische Tests und Sicherheitsprüfungen laufen bei jeder Änderung. KI-erzeugter Code
kann trotzdem Fehler enthalten – vor dem Einsatz mit echten Daten bitte selbst prüfen.

Die **Anwendung selbst enthält keine KI-Funktionen** und sendet keine Daten an KI-Dienste.

## Lizenz

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE): Nutzung, Änderung und Weitergabe sind
frei, auch kommerziell, solange der Lizenztext erhalten bleibt. Es gibt keine Gewährleistung.

Rettungs- und Brandschutzzeichen nach ISO 7010: Wikimedia Commons, von MaxxL, AnonMoos,
M!dgard und Clemenspool (gemeinfrei bzw. CC0), siehe [Piktogramme](docs/LIZENZEN.md#piktogramme).

Die verwendeten Fremdbestandteile stehen unter eigenen, überwiegend freizügigen Lizenzen
(MIT, BSD, Apache-2.0, ISC, PostgreSQL License); `ldap3` und `psycopg` unter der **LGPL-3.0**.
Die vollständige Liste und was bei einer Weitergabe zu beachten ist:
[docs/LIZENZEN.md](docs/LIZENZEN.md).

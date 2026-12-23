# Shared-Desk-Buchung – Arbeitsplatzbuchung für Desk Sharing, selbst gehostet

[English](README.md) · **Deutsch** · [Português (Brasil)](README.pt-BR.md)

**Open-Source-Buchungssystem für Schreibtische in Büros mit geteilten Arbeitsplätzen**
(Desk Sharing, Hot Desking): Beschäftigte buchen ihren Platz im interaktiven Raumplan, die
Verwaltung zeichnet Grundrisse im grafischen Editor. Läuft per Docker Compose auf dem
eigenen Server, mit Anmeldung über Active Directory (LDAP, Kerberos-SSO) oder lokale Konten,
Rollen und Rechten, freiwilliger Anwesenheitsliste und Erinnerungsmails. Die Oberfläche gibt
es auf Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch (Brasilien). Management-Überblick: [Featureübersicht](docs/FEATUREUEBERSICHT.md).

![Buchungsplan mit freien, teilweise und ganztägig belegten Schreibtischen](docs/bilder/buchungsplan.png)

![Grafischer Raumeditor mit ausgewähltem Zimmer und Eigenschaften](docs/bilder/raumeditor.png)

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

## Wichtige Merkmale

- Buchung tage- oder stundenweise über interaktiven, **zoombaren** Raumplan (SVG),
  barrierefreie Listenansicht oder **filterbare Liste freier Zimmer** (z. B. höhenverstellbar,
  mind. 2 Monitore)
- Raumplan zeigt Zimmer entlang des Flurs, **Monitore auf den Tischen** und ein
  **↕-Icon** für Höhenverstellbarkeit
- „Meine Buchungen" mit Stornierung; Buchung für Dritte (AD-Nutzer oder Externe)
- **Serienbuchungen** mit Vorschau (Recht je Rolle); Buchungen als **Kalenderdatei oder Abo**;
  **Auslastung** je Bereich ohne Personenbezug
- Grafischer Raumeditor: **freie Grundfläche in alle Richtungen** (Fläche passt sich
  automatisch an), **Mausrad-Zoom + Pan per mittlerer Maustaste**, Zimmer mit
  **Wandmaßen in Metern** (numerisch oder durch **Ziehen der Wände mit Snap-in**),
  Flure **ums Eck** (Polylinie), Drag & Drop, **Rotations- und Größen-Griffe**,
  **Entf-Taste und Undo (Strg+Z)**, Treppenhäuser/Türen/Fenster/Schränke/**Spinde**
  mit frei wählbaren Farben, **Default-Maße konfigurierbar**, Platzierungsregeln
  (Tische nur in Zimmern, keine Überlappung), **Ausrichten mit Hilfslinien** und gleichen Abständen, auch in
  schrägen Räumen; JSON-Export/-Import
- Administration für sämtliche Funktionen: Benutzer, Rollen/Rechte, AD-Gruppen-Mapping,
  LDAP/Kerberos, Parameterkatalog, Buchungsregeln, Mailserver (inkl. Client-Zertifikat),
  Erinnerungsmails
- **Startseite**: heutige Reservierungen mit Freigabe; **Anwesenheitsliste** mit
  An-/Abwesend-Buchung (optional Raumnummer); optionale Auto-Anwesenheit je Buchung
  (Default aus, Uhrzeit wählbar, Reset am Tagesende – kein Verlauf)
- **Kalender**: heute vorausgewählt (am Wochenende der Montag); gesetzliche Feiertage
  von über 200 Ländern samt Regionen, je Standort einstellbar, für Deutschland auch einzeln wählbar;
  eigene freie Tage ergänzbar; Horizont standardmäßig 4 Wochen
- **Mehrere Standorte in verschiedenen Ländern**: je Standort Land, Region und Zeitzone; Buchungen
  gelten immer in der Ortszeit des Standorts
- **Gebäudestruktur**: Standorte (mit Adresse) → sortierbare Stockwerke → sortierbare Gänge;
  Besprechungstische (buchbar ein/aus), Beamer je Zimmer, **feste Arbeitsplätze**
  (dauerhafte Zuweisung an lokale/AD-Nutzer), Server/Kopierer/Büromittelschrank sowie
  Feuerlöscher/Defi/Erste-Hilfe-Icons im Editor
- **Konten**: Passwort-vergessen per E-Mail, erzwungener Passwortwechsel beim nächsten
  Login, konfigurierbare LDAP-Attribute (UUID, UPN, Vor-/Nachname, Anzeigename, E-Mail)
- **Feedback**: Featurewünsche mit 👍-Voting; Fehlermeldungen mit Screenshots und
  Status-Workflow für Admins; Einstellungen als JSON exportier-/importierbar
- Sicherheit: Argon2-Passworthashes, serverseitige Sessions (HttpOnly/SameSite), CSRF-Token,
  ORM-Parametrisierung gegen SQL-Injection, strikte CSP, Brute-Force-Sperre;
  **Privacy & Security by Default**
- Auf Barrierefreiheit nach BITV 2.0 / WCAG 2.1 AA ausgelegt; responsive (Desktop + iOS-Smartphone)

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

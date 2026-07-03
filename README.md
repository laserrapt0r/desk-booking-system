# Shared-Desk-Buchung

Webbasiertes Buchungssystem für Shared-Desk-Büros mit grafischem Raumeditor,
lokaler und Active-Directory-Authentifizierung (LDAP + Kerberos-SSO),
Rollen-/Rechtekonzept und konfigurierbaren Erinnerungsmails.

## Architektur

| Container | Technik | Aufgabe |
|-----------|---------|---------|
| `frontend` | nginx + statische Web-App (HTML/CSS/JS, ES-Module) | Oberfläche, Reverse-Proxy auf die API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | REST-API, Authentifizierung, Geschäftslogik |
| `db` | PostgreSQL 16 (Open Source) | Datenhaltung |

## Schnellstart

```bash
docker compose up -d --build
```

Anwendung: **http://localhost:8080** – Erstanmeldung und Betrieb:
siehe [docs/BETRIEB.md](docs/BETRIEB.md) (Startpasswort, Backup, HTTPS, Kerberos).

Bei Erstinbetriebnahme werden zwei Beispiel-Gänge („Gang 1", „Gang 2") angelegt –
je 14 Zimmer entlang des Flurs (7 gegenüber 7) mit 2 oder 4 links/rechts
gegenüberliegenden Schreibtischen sowie Spinden am Flur; anpassbar im grafischen
Editor der Administration.

## Dokumentation

- [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) – normale Benutzung (im System unter „Hilfe" für alle)
- [Adminhandbuch](docs/ADMINHANDBUCH.md) – Administration in der Anwendung (im System nur für Admins)
- [Betriebshandbuch](docs/BETRIEB.md) – technischer Betrieb (bewusst **nicht** in der Anwendung abrufbar)
- [Anforderungen](docs/ANFORDERUNGEN.md) · [User Stories](docs/USER_STORIES.md) · [Quellcode-Referenz](docs/QUELLCODE_REFERENZ.md)
- [Tests](tests/README.md) – 60+ End-to-End-Tests

## Wichtige Merkmale

- Buchung tage- oder stundenweise über interaktiven, **zoombaren** Raumplan (SVG),
  barrierefreie Listenansicht oder **filterbare Liste freier Zimmer** (z. B. höhenverstellbar,
  mind. 2 Monitore)
- Raumplan zeigt Zimmer entlang des Flurs, **Monitore auf den Tischen** und ein
  **↕-Icon** für Höhenverstellbarkeit
- „Meine Buchungen" mit Stornierung; Buchung für Dritte (AD-Nutzer oder Externe)
- Grafischer Raumeditor: **freie Grundfläche in alle Richtungen** (Fläche passt sich
  automatisch an), **Mausrad-Zoom + Pan per mittlerer Maustaste**, Zimmer mit
  **Wandmaßen in Metern** (numerisch oder durch **Ziehen der Wände mit Snap-in**),
  Flure **ums Eck** (Polylinie), Drag & Drop, **Rotations- und Größen-Griffe**,
  **Entf-Taste und Undo (Strg+Z)**, Treppenhäuser/Türen/Fenster/Schränke/**Spinde**
  mit frei wählbaren Farben, **Default-Maße konfigurierbar**, Platzierungsregeln
  (Tische nur in Zimmern, keine Überlappung); JSON-Export/-Import
- Administration für sämtliche Funktionen: Benutzer, Rollen/Rechte, AD-Gruppen-Mapping,
  LDAP/Kerberos, Parameterkatalog, Buchungsregeln, Mailserver (inkl. Client-Zertifikat),
  Erinnerungsmails
- Sicherheit: Argon2-Passworthashes, serverseitige Sessions (HttpOnly/SameSite), CSRF-Token,
  ORM-Parametrisierung gegen SQL-Injection, strikte CSP, Brute-Force-Sperre
- Barrierefreiheit nach BITV 2.0 / WCAG 2.1 AA; responsive (Desktop + iOS-Smartphone)

## Entwicklung

```bash
# Logs verfolgen
docker compose logs -f backend

# Datenbank-Shell
docker compose exec db psql -U deskbooking deskbooking
```

Die `.env` enthält Datenbank-Passwort, Secret-Key und das initiale Admin-Passwort.

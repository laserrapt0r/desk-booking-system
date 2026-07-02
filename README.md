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

Anwendung: **http://localhost:8080** – Erstanmeldung: Benutzer `admin`,
Passwort siehe [docs/ANLEITUNG.md](docs/ANLEITUNG.md) bzw. `.env`
(`INITIAL_ADMIN_PASSWORD`). Nach der ersten Anmeldung bitte ändern.

Bei Erstinbetriebnahme werden zwei Beispielbereiche („Gang 1", „Gang 2") mit je
8 Schreibtischen angelegt – anpassbar im grafischen Editor der Administration.

## Dokumentation

- [Anleitung](docs/ANLEITUNG.md) – Nutzung & Administration (auch im System unter „Hilfe")
- [Anforderungen](docs/ANFORDERUNGEN.md)
- [User Stories](docs/USER_STORIES.md)
- [Quellcode-Referenz](docs/QUELLCODE_REFERENZ.md)

## Wichtige Merkmale

- Buchung tage- oder stundenweise über interaktiven Raumplan (SVG) oder barrierefreie Liste
- „Meine Buchungen" mit Stornierung; Buchung für Dritte (AD-Nutzer oder Externe)
- Grafischer Raumeditor: Maße in Metern, Objekte (Schreibtische, Wände, Gänge, Türen,
  Fenster, Schränke, Beschriftungen) mit frei wählbaren Farben; JSON-Export/-Import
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

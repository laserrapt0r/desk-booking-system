# Changelog – Shared-Desk-Buchung

Alle nennenswerten Änderungen der Anwendung. Das Schema der Datenbank wird beim
Start automatisch von jeder älteren Version auf die aktuelle angehoben
(versionierter Upgradepfad, siehe `backend/app/migrations.py`).

## Version 0.1 (03.07.2026) – Erstveröffentlichung

Erster versionierter Stand mit vollem Funktionsumfang:

### Buchung
- Interaktiver, zoombarer Raumplan (SVG) mit Zimmern entlang der Flure;
  Listenansicht und filterbare Liste „Freie Zimmer" (Ausstattung, Beamer)
- Buchung tage- oder stundenweise; Buchung für Dritte (AD-Nutzer oder Externe);
  „Meine Buchungen" mit Stornierung; Standard-Buchungshorizont 4 Wochen (konfigurierbar)
- Kalender: Vorauswahl des nächsten Arbeitstags (Mo–Fr); Anzeige bundesweiter und
  bayerischer Feiertage inkl. Mariä Himmelfahrt und Augsburger Friedensfest
- Besprechungstische (buchbar ein/aus); feste Arbeitsplätze (dauerhafte Zuweisung
  an lokale/AD-Nutzer, von der freien Buchung ausgenommen)

### Startseite & Anwesenheit
- Heutige Reservierungen mit Freigeben-Funktion
- Anwesenheitsliste mit An-/Abwesend-Buchung (optionale Raumnummer);
  nur aktueller Zustand, nächtliche Leerung (Privacy by default)
- Optionale automatische Anwesenheitsanzeige je Buchung (Default aus, Uhrzeit
  wählbar, Standard 8 Uhr)

### Gebäudestruktur & grafischer Editor
- Standorte (optional mit Adresse) → sortierbare Stockwerke → sortierbare Gänge
- Editor mit freier Grundfläche (Auto-Größe), Mausrad-Zoom, Pan (mittlere Maustaste),
  Drag & Drop, Rotations-/Größen-Griffen, Undo (Strg+Z), Entf-Taste
- Zimmer mit ziehbaren Wänden (Snap-in), Wandmaße in Metern, Beamer-Kennzeichnung,
  abschaltbare Raumgrößen-Anzeige (m², Default an); Flure auch ums Eck
- Objekte: Schreibtische, Besprechungstische, Schränke, Spinde, Büromittelschränke,
  Kopierer, Server, Treppenhäuser, Türen, Fenster, Feuerlöscher, Defibrillator,
  Erste-Hilfe-Koffer, Beschriftungen – Farben und Default-Maße konfigurierbar
- Platzierungsregeln: Tische nur in Zimmern, keine Überlappung von Einrichtung
- Raumkonfiguration als JSON exportier-/importierbar

### Verwaltung
- Rollen-/Rechtekonzept mit AD-Gruppen-Mapping; lokale Konten und Active Directory
  (LDAP, konfigurierbare Attribute für UID, Vor-/Nachname, Anzeigename, E-Mail);
  Kerberos-SSO; Passwort-vergessen per E-Mail; erzwungener Passwortwechsel
- Mailserver mit Client-Zertifikat; konfigurierbare Erinnerungsmails
- Einstellungen als JSON exportier-/importierbar; Anwendungsname konfigurierbar
- Fehlermeldungen mit Screenshots und Status-Workflow; Featurewünsche mit 👍-Voting
- Rollenbasierte In-App-Hilfe (Benutzerhandbuch für alle, Adminhandbuch und
  Featureübersicht für Admins, Entwicklungsdokumente nur für Volladministratoren)

### Betrieb & Sicherheit
- Drei Docker-Container (Frontend nginx, Backend FastAPI, PostgreSQL);
  persistente Daten und Logs als Bind-Mounts unter `./data/`
- Privacy & Security by Default: Argon2-Hashes, serverseitige Sessions,
  CSRF-Schutz, strikte CSP, Brute-Force-Sperre, kein Anwesenheitsverlauf
- Abhängigkeiten werden bei jedem Image-Build aktualisiert
- Versionierter Datenbank-Upgradepfad (Tabelle `schema_info`)
- Barrierefreiheit nach BITV 2.0 / WCAG 2.1 AA

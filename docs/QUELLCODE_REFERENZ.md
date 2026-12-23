# Quellcode-Referenz – „Shared-Desk-Buchung"

Vollständige Referenz des Quellcodes: Architektur, alle Module mit ihren Funktionen,
API-Endpunkte, Datenmodell, Einstellungsschlüssel und Austauschformate.

---

## 1. Architekturüberblick

```
┌──────────────┐   HTTP :8080   ┌───────────────────┐   :8000    ┌──────────────┐
│   Browser    │ ─────────────▶ │ frontend (nginx)  │ ─────────▶ │   backend    │
│ Desktop/iOS  │                │ statische Web-App │  /api,     │  (FastAPI)   │
└──────────────┘                │ + Reverse-Proxy   │  /auth     └──────┬───────┘
                                └───────────────────┘                   │ SQL (ORM)
                                                                ┌──────▼───────┐
                                                                │ db (Postgres │
                                                                │     16)      │
                                                                └──────────────┘
```

- **frontend**: reine statische Dateien (HTML/CSS/JS als ES-Module, kein Build-Schritt),
  nginx leitet `/api/` und `/auth/` an das Backend weiter und setzt Security-Header/CSP.
- **backend**: REST-API (JSON), Session-Cookie-Authentifizierung, Geschäftslogik,
  Hintergrundjobs (Erinnerungsmails, Auto-Anwesenheit, Löschfristen).
- **db**: PostgreSQL 16 (`./data/db`); Datei-Uploads (Keytab, Mail-Zertifikat) im
  `./data/app` (im Container `/data`).

## 2. Verzeichnisstruktur

```
raumbuchungssystem/
├── docker-compose.yml        # Orchestrierung der drei Container
├── .env / .env.example       # Secrets (DB-Passwort, Secret-Key, Admin-Startpasswort)
├── README.md               # Projektseite (Englisch); README.de|fr|es|it|pt-BR.md: weitere Sprachen
├── docs/                     # Anforderungen, User Stories, Handbücher, diese Referenz; Fassungen in docs/en/, fr/, es/, it/, pt/
├── .github/
│   ├── workflows/tests.yml        # CI: API-, Browser-, Upgrade- und LDAP-/Kerberos-Tests
│   ├── workflows/supply-chain.yml # CI: pip-audit (OSV) + Trivy-Image-Scans, wöchentlich + je Push
│   └── dependabot.yml        # Update-PRs (pip/Docker/Actions) mit 7 Tagen Karenzzeit
├── backend/
│   ├── Dockerfile            # python:3.12-slim + krb5 (für Kerberos-SSO); installiert NUR requirements.lock (--require-hashes)
│   ├── requirements.lock     # vollständig gepinnt + SHA256-Hashes (pip-compile --generate-hashes)
│   ├── entrypoint.sh         # Start als root: chown /data (UID 1000), dann Wechsel zu appuser
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # App-Einstieg, Middleware, Router-Registrierung
│       ├── config.py         # Konstanten & Umgebungsvariablen
│       ├── db.py             # SQLAlchemy-Engine, Session, get_db()
│       ├── models.py         # ORM-Datenmodell
│       ├── security.py       # Hashing, Sessions, CSRF-Token, Brute-Force-Schutz
│       ├── fields.py         # Eingabetypen (einzeilige Namen, Sortierung), Prüfung auf unspeicherbare Zeichen
│       ├── locks.py          # Transaktionsweite Advisory-Locks (Konten, Einstellungen, Raum-Import, Anwesenheitskreis, Objektarten)
│       ├── branding.py       # Name, Logo, Impressum/Datenschutz (öffentliche Angaben)
│       ├── object_types.py   # eigene Objektarten: Grenzen, Bild, Verwendung in Plänen
│       ├── images.py         # hochgeladene Bilder aus ihren Bildpunkten neu aufbauen (Pillow)
│       ├── virus_scan.py     # optionaler Virenscan über ClamAV (CLAMAV_HOST)
│       ├── markdown_view.py  # Markdown → HTML (Hilfe, Impressum/Datenschutz)
│       ├── i18n.py, lang/    # Servertexte in mehreren Sprachen
│       ├── clock.py          # Ortszeit je Standort
│       ├── holidays.py       # Feiertage je Land und Region, eigene freie Tage
│       ├── deps.py           # FastAPI-Dependencies (Auth, Berechtigungen)
│       ├── settings_service.py # Key-Value-Systemeinstellungen inkl. Defaults
│       ├── seed.py           # Erstbefüllung (Rollen, Admin, Parameter, 2 Gänge)
│       ├── ldap_auth.py      # AD/LDAP: Login, Suche, Gruppen→Rollen-Mapping
│       ├── kerberos_auth.py  # SPNEGO/Negotiate (Kerberos-SSO)
│       ├── mailer.py         # SMTP inkl. Client-Zertifikat
│       ├── scheduler.py      # Hintergrundjobs (Mails, Auto-Anwesenheit, Löschfristen)
│       ├── migrations.py     # versionierter Upgradepfad (schema_info)
│       ├── notzugang.py      # Notbefehle auf dem Server (Admin-Passwort, HTTP-Zugang)
│       ├── geometry.py       # Layout-Geometrie: Zimmer, Punkt-in-Zimmer, Platzierungsregeln
│       ├── roomio.py         # JSON-Austauschformat: Export/-Import der Raumkonfiguration
│       ├── services/         # Geschäftslogik (von Routern genutzt, keine HTTP-Routen)
│       │   ├── assignments.py # feste Arbeitsplätze
│       │   ├── authz.py      # Schutz vor Rechteausweitung (Vergleich der admin.*-Rechte)
│       │   ├── booking_rules.py # Statuskonstanten, Datumsfenster, Stornierung, Tischsperren
│       │   ├── series.py     # Serienbuchung: Termine aufzählen, Vorschau, Storno ab einem Termin
│       │   ├── calendar.py   # Buchungen als iCalendar
│       │   ├── occupancy.py  # Auslastung je Bereich (nur Anzahlen)
│       │   ├── bookings.py   # Buchung anlegen (Zeitfenster, Zielperson, Limits, Konflikte)
│       │   ├── layout.py     # Editor: Layout veröffentlichen, Entwurf, Zimmer-Schriftbild
│       │   ├── parameters.py # Parameterwerte lesen (gebündelt) und schreiben
│       │   ├── rooms.py      # Standard-Layout, Standort/Stockwerk, Sortierung
│       │   └── users.py      # Benutzer auflösen (lokal/AD), SSO-Konto
│       └── routers/          # nur HTTP-Schicht; Router importieren nicht voneinander
│           ├── auth.py       # Login/Logout/SSO, /api/me, Passwortänderung, Passwort vergessen
│           ├── rooms.py      # Räume & Verfügbarkeit (Buchungsansicht)
│           ├── bookings.py   # Buchungen, Meine Buchungen, Nutzersuche
│           ├── calendar.py   # Kalenderdatei, Abo-Link, öffentlicher Abruf
│           ├── extras.py     # Feiertage, Anwesenheit, Featurewünsche, Fehlermeldungen
│           ├── help.py       # Markdown-Viewer-API
│           ├── site.py       # Logo, Impressum, Datenschutzerklärung (ohne Anmeldung)
│           ├── object_types.py # eigene Objektarten: Liste und Bilder
│           └── admin/        # Administrations-API (Präfix /api/admin)
│               ├── __init__.py  # Sammel-Router, bindet die Teilmodule ein
│               ├── dashboard.py # Kennzahlen, Buchungsübersicht
│               ├── users.py     # Benutzer, Rollen, AD-Gruppen-Zuordnung
│               ├── rooms.py     # Bereiche, Editor (Layout/Entwurf/Textstile), Export/Import
│               ├── locations.py # Standorte und Stockwerke
│               ├── object_types.py # eigene Objektarten anlegen, ändern, löschen
│               ├── config.py    # Parameterkatalog, Einstellungen (+Export/Import), LDAP-Test, Keytab, Mail
│               ├── feedback.py  # Fehlermeldungen und Featurewünsche
│               └── common.py    # gemeinsame Konstanten (Importgröße)
├── frontend/
│   ├── Dockerfile            # nginx:alpine
│   ├── nginx.conf            # Proxy, statische Dateien
│   ├── security-headers.conf # CSP & Security-Header (von nginx.conf eingebunden)
│   └── public/
│       ├── index.html            # Buchungsseite (Raumplan + Liste)
│       ├── login.html / meine-buchungen.html / hilfe.html / profil.html / feedback.html / passwort-reset.html / rechtliches.html
│       ├── admin/                # Admin-Seiten (index, benutzer, rollen, standorte,
│       │                         #  raeume, buchungen, editor, objektmasse,
│       │                         #  einstellungen, ldap, mail, fehlermeldungen)
│       ├── css/app.css           # zentrales Stylesheet (responsive, barrierefrei)
│       └── js/                   # ES-Module (siehe Abschnitt 6)
└── tests/                    # pytest-Suite (API, Browser, LDAP/Kerberos; über 400 Testfunktionen), siehe tests/README.md
```

---

## 3. Backend-Module

### 3.1 `config.py`
Konstanten: `APP_NAME`, `APP_VERSION`, `DATABASE_URL`, `DATABASE_PASSWORD`, `INITIAL_ADMIN_PASSWORD`
(Pflicht bei leerer Datenbank, kein Standardwert), `PUBLIC_BASE_URL` (Fallback für
`app.base_url`), `DATA_DIR`, `DOCS_DIR`, `SESSION_COOKIE` (= `sdb_session`), `SESSION_LIFETIME_HOURS` (12),
`LOGIN_MAX_FAILURES` (10) / `LOGIN_WINDOW_MINUTES` (15), Pfade `KEYTAB_PATH`,
`LDAP_CA_PATH`, `MAIL_CERT_PATH`, `MAIL_KEY_PATH`, `LOGO_PATH`, `CLAMAV_HOST`, `APP_LANGUAGE`, `TIMEZONE` (Umgebungsvariable `TZ`),
`BOOKING_RETENTION_DAYS` (30).

### 3.2 `db.py`
- `engine`, `SessionLocal`, deklarative `Base`.
- `get_db()` – FastAPI-Dependency: liefert die request-gebundene Session aus
  `request.state.db`; Commit/Rollback übernimmt die Middleware in `main.py`
  (vor dem Senden der Antwort).

### 3.3 `models.py` (Datenmodell)

| Tabelle | Klasse | Wichtige Felder / Zweck |
|---------|--------|--------------------------|
| `users` | `User` | `username` (unique), `display_name`, `email`, `password_hash` (Argon2, nur lokale Konten), `auth_source` (`local`/`ldap`), `is_active`; Properties `permissions`, `has_perm()`, `has_any_admin_perm()` |
| `roles` | `Role` | `name`, `description`, `is_system` (Systemrollen unlöschbar), `language` (vorgegebene Sprache, leer = keine; wirksam über `User.forced_language`/`preferred_language`) |
| `role_permissions` | `RolePermission` | Berechtigungs-Strings je Rolle |
| `user_roles` | – | m:n Benutzer↔Rollen |
| `ad_group_mappings` | `AdGroupMapping` | `group_dn` (DN oder CN) → `role_id` |
| `rooms` | `Room` | `name`, `room_number` (unique), `description`, `layout` (JSONB, s. Abschnitt 7), `draft` (JSONB: unveröffentlichter Editor-Entwurf `{layout, desks, room_params}`), `revision` (zählt Änderungen an Plan und Entwurf), `is_active` |
| `desks` | `Desk` | `room_id`, `name` (unique je Raum), Geometrie `x,y,w,h,rotation`, `color`, `is_active` |
| `parameter_definitions` | `ParameterDefinition` | Katalog: `name`, `applies_to` (`desk`/`room`/`both`), `value_type` (`int`/`bool`/`text`) |
| `parameter_values` | `ParameterValue` | Wert je Definition und Desk **oder** Raum |
| `object_types` | `ObjectType` | eigene Objektarten: `key` (`custom:` + 12 Hexziffern, zugleich `type` im Layout), `name`, `w`/`h`, `hover`, `furniture`, `color`, `image` (PNG), `image_hash` |
| `bookings` | `Booking` | `desk_id`, `user_id` (für wen; NULL bei Externen), `external_name`, `booked_by_id` (wer buchte), `start_at`/`end_at`, `is_full_day`, `status` (`active`/`cancelled`), `reminder_sent`; `booked_for_label()` |
| `settings` | `Setting` | Key-Value (JSON-kodiert) |
| `sessions` | `SessionRecord` | `token_hash` (SHA-256 des Cookies), `csrf_token`, `expires_at` |
| `login_failures` | `LoginFailure` | Fehlversuche und Drosselung je Schlüssel: `ui:` (Name und Adresse), `u:<name>`, `ip:<addr>`, `pw:<user_id>`, `reset-u:`/`reset-ip:` |
| `bug_report_comments` | `BugReportComment` | Admin-Kommentare je Fehlermeldung (Verlauf; `report_id` CASCADE, `user_id` SET NULL) |

### 3.4 `security.py`
- `PERMISSIONS` – Berechtigungskatalog:
  `booking.create`, `booking.others`, `booking.series`, `presence.view`, `admin.rooms`, `admin.users`, `admin.settings`,
  `feedback.features`. `REVOCABLE_PERMS`: auch Systemrollen entziehbar (`booking.series`, `feedback.features`);
  `OPT_IN_PERMS`: in keiner Rolle vorgegeben, auch nicht beim Administrator (`feedback.features`).
- `hash_password()` / `verify_password()` – Argon2id, höchstens 4 gleichzeitig
  (Semaphore gegen Speicherspitzen); `burn_verify()` prüft bei unbekannten bzw.
  nicht lokalen Konten gegen einen Wegwerf-Hash (gleiche Laufzeit).
- `create_session()` → `(session_token, csrf_token)`; nur der SHA-256-Hash des Tokens
  wird gespeichert. `get_session()`, `destroy_session()`, `cleanup_expired_sessions()`,
  `token_hash()`. `cleanup_expired()` räumt zusätzlich abgelaufene Reset-Links und Fehlversuche ab (Nachtlauf).
- `revoke_credentials(db, user, keep_token=None)` – nach Passwortänderung/-reset:
  beendet alle übrigen Sessions des Benutzers und entwertet offene Reset-Links.
- Brute-Force-Schutz: `is_login_blocked()` (≥10 Fehlversuche je Benutzername+IP,
  ≥30 je IP, ≥100 je Benutzername insgesamt in 15 min), `record_failure(db, *keys)` /
  `record_login_failure(db, username, ip)` (verwirft die Request-Session per Rollback
  und committet nur die Fehlversuche – nie zwei Pool-Verbindungen je Request),
  `clear_login_failures(db, username, ip=None)`; Passwortwechsel:
  `password_change_blocked()` / `record_password_change_failure()` (10 je Konto).
- `reset_request_allowed(db, account, ip)` – Drosselung „Passwort vergessen"
  (5 je Eingabe, 20 je IP in 15 min) über eigene Schlüssel `reset-u:`/`reset-ip:`,
  die den Login nicht sperren.

### 3.5 `deps.py`
- `get_current_session()` – liest Cookie, validiert Session (401 sonst).
- `get_current_user()` – liefert den Benutzer.
- `require_perms(*perms)` – Dependency-Fabrik, prüft Berechtigungen (403 sonst).
- `require_any_admin_perm` – mindestens eine `admin.*`-Berechtigung (Dashboard).

### 3.6 `settings_service.py`
- `DEFAULTS` – alle Einstellungsschlüssel mit Standardwerten (siehe Abschnitt 8).
- `SECRET_KEYS` – maskierte Schlüssel (`ldap.bind_password`, `mail.password`).
- `get(db, key)` / `get_all(db)` – lesen über die gemeinsame Dekodierung `_decode()`
  (Dict-Einstellungen werden mit dem Default zusammengeführt).
- `normalize(key, value)` – Typprüfung anhand des Defaults (`parse_bool()` parst
  Strings wie „false" explizit), Wertebereiche (`_RANGES`), Auswahlwerte
  (`mail.security`), URL-Prüfung (`app.base_url`); `ValueError` bei Ungültigem.
- `set_many(db, updates)` / `set_value(db, key, value)` – prüft alles, dann
  `check_consistency()` (z. B. `day_start < day_end`), erst danach speichern
  (Advisory-Lock ordnet parallele Änderungen, `ON CONFLICT DO UPDATE`).
- `sanitize_text_style()` – gemeinsame Bereinigung von Schriftbildern
  (Größe 6–80, Farbe nur `#rrggbb`).

### 3.7 `seed.py`
Erstbefüllung bei leerer Datenbank:
- Rollen **Administrator**, **Buchungsverwalter**, **Benutzer** (Systemrollen).
- Admin-Konto `admin` mit `INITIAL_ADMIN_PASSWORD` (Argon2-gehasht) und
  `must_change_password = true`; ohne `INITIAL_ADMIN_PASSWORD` oder mit einem bekannten Vorlagenwert bricht der Start ab.
- Parameter (get-or-create): *Anzahl Bildschirme* (int), *Dockingstation*,
  *Höhenverstellbar*, *Webcam* (bool, Desk).
- Zwei vorkonfigurierte Gänge **G1/G2** (`_corridor_layout()`): Außenwände, **Flur als
  Polylinie** in der Mitte, **14 Zimmer (7 oben, 7 unten, je 3 m × 4 m)** mit Tür zur
  Flurseite (**ohne Spinde** in der Voreinstellung); die Zimmer enthalten abwechselnd **2 oder
  4 Schreibtische, links und rechts gegenüber** angeordnet (Rotation 90°/270°, 42 Tische
  je Gang). Konstanten: `ZIMMER_W/H`, `GANG_BREITE`, `ZIMMER_JE_REIHE`.

### 3.8 `ldap_auth.py`
- `_directory(cfg)` / `_server()` / `_bound()` – ldap3-Verbindung (LDAPS/StartTLS,
  Zertifikatsprüfung, eigene CA aus `/data/ldap-ca.pem`) als Kontextmanager mit
  Gesamtfrist (`_Deadline`) und höchstens 8 gleichzeitigen Vorgängen; `unbind` erfolgt
  immer. Verzeichnis nicht erreichbar → `DirectoryUnavailable` (503, zählt nicht als
  Fehlversuch), abgelehnter Bind → `BindRejected`.
- `test_connection(db, overrides)` – „Verbindung testen" der Admin-UI.
- `fetch_user(db, username)` – Service-Bind → Benutzersuche (Filter mit `{username}`,
  Injection-sicher via `escape_filter_chars`); mehrdeutige Treffer, im AD deaktivierte
  und Computerkonten werden abgelehnt. Auch für Kerberos-SSO und Fremdbuchung.
- `verify_password(db, dn, password)` – Bind mit Nutzer-DN. Die Anmeldung übernimmt das
  Konto danach über `services/users.login_directory_user()`.
- `_map_roles(db, groups)` – vergleicht Gruppen-DNs **und** CNs (case-insensitiv)
  mit `AdGroupMapping` (ohne Standardrollen-Fallback).
- `sync_ad_roles(db, user, groups, cfg)` – synchronisiert bei der Anmeldung NUR die
  AD-verwalteten Rollen (Merker `users.ad_role_names`): gemappte Rollen werden
  gesetzt/entzogen, **manuell zugewiesene bleiben erhalten**; Standardrolle, solange
  keine Gruppe eine Rolle liefert, auch neben manuellen Rollen (zählt als AD-verwaltet;
  von Hand entzogen bleibt sie weg, solange eine andere Rolle besteht).
- `upsert_ldap_user(...)` – legt AD-Konten an bzw. aktualisiert sie (Zuordnung über
  UUID, sonst Anmeldename). Übernimmt **nur** Konten mit `auth_source = "ldap"`;
  Kollision mit einem lokalen Konto → `AccountConflict` (Anmeldung abgelehnt).
- `search_users(db, query)` – AD-Suche für „Buchung für andere".

### 3.9 `kerberos_auth.py`
- `GSSAPI_AVAILABLE` – Feature-Flag (python-gssapi optional importiert).
- `keytab_present()` / `apply_keytab_env()` – setzt `KRB5_KTNAME` auf die hochgeladene Keytab.
- `reset_keytab_env()` – entfernt `KRB5_KTNAME` nach dem Löschen der Keytab.
- `check_keytab(path, spn)` – prüft eine hochgeladene Keytab, bevor sie die bisherige ersetzt.
- `service_principal(cfg)` – Service-Principal, bei fehlendem Realm um diesen ergänzt.
- `accept_negotiate(header, spn)` – SPNEGO-Handshake, liefert `(principal, antwort_token)`
  mit vollständigem Principal `name@REALM`.
- `split_principal()` / `expected_realm(cfg)` – Kurzname und Realm; zulässiger Realm
  aus `kerberos.realm`, sonst aus dem Service-Principal.

### 3.10 `mailer.py`
- `_ssl_context(cfg)` – lädt optional das Client-Zertifikat (`load_cert_chain`).
- `check_client_cert()` – prüft vor dem Ersetzen, ob Zertifikat und Schlüssel zusammenpassen (sonst 422).
- `send_mail(db, to, subject, body)` – SMTP mit `none`/`starttls`/`ssl`,
  Login optional, Client-Zertifikat optional.
- `send_test_mail(db, to)`.

### 3.11 `scheduler.py`
- `start()` / `shutdown()` – APScheduler (`config.TIMEZONE`), Jobs im 60-s-Intervall bzw. per Cron.
- `process_reminders()` – (endgültig abgelehnte Mails werden nicht wiederholt, bei gestörtem Mailserver 5 Minuten Pause) wenn `reminder.enabled` und `mail.enabled`: aktive Buchungen
  mit `start_at` im Vorlauffenster, `reminder_sent = false` → Erinnerungsmail in der Sprache der Person
  an die E-Mail des Buchungsempfängers, danach `reminder_sent = true` – je Buchung
  sofort committet (max. 1 Mail je Buchung, auch wenn eine spätere Mail scheitert).
- `process_auto_presence()` – automatische Anwesenheit; löscht zuvor Einträge vergangener Tage (je Standort
  gleich nach dessen Mitternacht, kein Verlauf) und setzt die `auto_presence*`-Felder beendeter Buchungen zurück.
- `reminder_text(booking, app_name)` – Betreff und Text der Erinnerungsmail.
- `cleanup_old_bookings()` – löscht Buchungen endgültig, deren Ende länger als
  `config.BOOKING_RETENTION_DAYS` (30 Tage) zurückliegt; läuft nachts (02:30) und
  einmal beim Start.

### 3.12 `roomio.py` (JSON-Austauschformat)
- Pydantic-Schemata: `ExportFile` → `ExportRoom` → `ExportLayout`/`ExportElement`
  (inkl. `points` für Flur-Polylinien im Altformat bzw. Polygon-Zimmer, `corners`
  für die ab 0.6 eigenständigen Viereck-Gangabschnitte, `hover` für den
  Mouseover-Override je Objekt, `direction` für die Treppenrichtung,
  `label_x`/`label_y`/`label_rotation` für den frei platzierten
  Zimmer-Beschriftungsblock sowie `font_size`/`bold`/`italic` für das
  Schriftbild des Objekts „Beschriftung" und `text_styles`
  (`TextStyle`/`RoomTextStyles`) für das Schriftbild der drei
  Zimmer-Textausgaben und `corner_angles` für fest vorgegebene
  Zimmer-Innenwinkel je Ecken-Index)/`ExportDesk`, `ExportParameter`, `Point`.
  Formatkennung `FORMAT_ID`, **Version 2**
  (`SUPPORTED_VERSIONS = (1, 2)`).
- `export_rooms(db)` – vollständiger Export (Bereiche, Layouts, Tische, Parameterwerte).
- `import_rooms(db, data)` – validiert, **upsertet** Bereiche per Raumnummer und Tische
  per Name; nicht mehr enthaltene Tische werden deaktiviert; unbekannte Parameter werden
  angelegt. **V1-Kompatibilität:** Layouts ohne Zimmer-Elemente erhalten automatisch ein
  Zimmer um alle Schreibtische. Liefert `{"stats": …, "warnings": […]}`; `warnings` nennt
  Verstöße gegen die Platzierungsregeln (höchstens `MAX_WARNINGS`). Unbekannte oder
  deaktivierte Personen in `assigned_username` → 422.
- Geometrie: Typen `Coord` (±50 000), `Size`/`PositiveSize` (bis 50 000), `Angle`
  (±36 000), `FontSize` (0–1000), jeweils ohne NaN/Unendlich; Höchstzahlen
  `MAX_ELEMENTS` 5000, `MAX_POINTS` 100, `MAX_DESKS` 2000, `MAX_ROOMS` 1000,
  `MAX_PARAMS` 200 (gelten auch für den Editor, `services/layout.py`). Beim Lesen
  bereinigt `geometry.desk_box()` nicht endliche Altwerte.
- Farbfelder werden geprüft (`COLOR_PATTERN` für Tische, `OPTIONAL_COLOR_PATTERN`
  für Layout-Elemente/Textstile); doppelte Tischnamen je Bereich → 422.
  Beim Import werden Buchungen deaktivierter Tische storniert. Die
  Platzierungsregeln werden beim Import bewusst **nicht** erzwungen (ältere
  Exporte bleiben importierbar).

### 3.12a `geometry.py` (Layout-Geometrie)
- `room_rects(layout)`, `point_in_polygon()`, `point_in_zimmer(zimmer, x, y)`,
  `zimmer_at(layout, x, y)`,
  `zimmer_label_for_desk(desk)`, `zimmer_number_for_desk(desk)` (nur Raumnummer).
- `validate_furniture(layout, desks, own_furniture)` – prüft „aktive Tische nur in Zimmern" und
  „keine Überlappung von Einrichtung" (Grobtest über Hüllrechtecke, dann exakt über
  Trennachsen: `rotated_corners`/`rects_overlap`, 1,6 px Toleranz (Konstante in beiden Funktionen) – gleiche Rechnung wie
  `frontend/public/js/geometry.js`; Änderungen immer an beiden Stellen).

### 3.12b `services/` (Geschäftslogik)
- `booking_rules.py` – `STATUS_ACTIVE`/`STATUS_CANCELLED`,
  `validate_date_in_range(db, day, for_booking=, cfg=None)` (bereits geladene
  Einstellungen werden wiederverwendet), `cancel_future_bookings()` (bei
  Benutzerlöschung/-deaktivierung, Tisch-Deaktivierung und fester Zuweisung),
  `cancel_booking()`, `clear_auto_presence()`, `purge_stale_presence()`,
  `reset_auto_presence()`,
  `lock_desks_of_rooms()` (Tische nach ID sortiert per `FOR NO KEY UPDATE` sperren –
  Editor und Import, damit Stornierung und gleichzeitige Buchung sich nicht überholen).
- `authz.py` – `ensure_can_grant()`, `ensure_can_manage()`, `role_perms()`:
  verglichen werden nur `admin.*`-Rechte. `lock_accounts()` vor und
  `ensure_full_admin_remains()` nach jeder Änderung an Benutzern, Rollen und Zuordnungen:
  Advisory-Lock, erneute Rechteprüfung, 409 beim Verlust des letzten Volladministrators
  (Rollen aus `ad_role_names` zählen nicht als sicher).
- `bookings.py` – `BookingPayload`, `create_booking(db, payload, actor)` inkl.
  Tageslimits (`_lock_people()` sperrt Buchenden und Zielperson nach ID sortiert per
  `FOR NO KEY UPDATE` – ordnet auch Löschen/Deaktivieren der Person, verträgt sich mit
  Fremdschlüssel-Sperren, kein Deadlock bei Kreuzbuchungen) und
  Doppelbuchungsschutz (Tisch per `FOR NO KEY UPDATE`, aktueller Stand per
  `populate_existing`).
- `assignments.py` – feste Arbeitsplätze für Editor und Import: `find_assignee()`,
  `assign_desk()`.
- `layout.py` – `DeskPayload`/`LayoutPayload` (`base_revision`: bearbeiteter Stand; weicht er ab → 409
  `BEREICH_GEAENDERT`, `null` = überschreiben), `advance_revision()`, `save_layout()`, `save_draft()`,
  `apply_room_text_styles()`.
- `parameters.py` – `params_for_desks(db, ids)` / `params_for_rooms(db, ids)`
  (EINE Abfrage statt N+1), `desk_params()`, `room_params()`,
  `apply_param_values(..., delete_empty=True)` (Import: `delete_empty=False`).
- `rooms.py` – `default_layout()`, `layout_or_default()`, `location_floor_names()`,
  `room_sort_key()`.
- `users.py` – `get_or_fetch_user()` (lokal, sonst aus dem AD übernehmen; 404/409),
  `sso_user()` (Kontozuordnung nach Kerberos-SSO, Standardrolle für neue Konten).

### 3.13 `main.py`
- `lifespan` – erkennt eine leere Datenbank, `create_all`, `migrations.run_upgrades(fresh=…)`,
  `seed()`, Keytab-Umgebung, Scheduler-Start/-Stop.
- `request_middleware` – sämtliche DB-Arbeit (Session öffnen, CSRF, Commit/Rollback,
  Schließen) per `run_in_threadpool`; nach der CSRF-Prüfung wird die Verbindung bis
  zum Handler freigegeben. EINE DB-Session je Request: ① CSRF: mutierende Methoden
  benötigen Header `X-CSRF-Token` passend zur Session (ausgenommen Login/Logout/SSO/
  Passwort-Reset); ② Commit vor dem Senden der Antwort (Status < 400), sonst Rollback;
  ③ Security-Header auf **jeder** Antwort, auch auf 403 (nosniff, X-Frame-Options,
  Referrer-Policy, `Cache-Control: no-store`, API-CSP).
- `reject_unsafe_json` (`fields.py`, Dependency aller Routen) – 422 bei NUL oder einzelnen
  Surrogaten im JSON-Body, auch in Schlüsselnamen.
- `german_message()` (`fields.py`) – übersetzt Eingabefehler von Pydantic für die Oberfläche.
- `EXPECTED_ERRORS`/`error_response()` – Datenbankfehler aus Handler ODER Commit als 409
  (Konflikt), 422 (ungültiger Wert) bzw. 503 (Datenbank nicht erreichbar).
- OpenAPI/Swagger deaktiviert (`docs_url=None`, …).
- `GET /api/health` – Statusendpunkt.

---

## 4. API-Referenz (Backend)

Alle Endpunkte liefern JSON; Authentifizierung über Session-Cookie; mutierende Aufrufe
erfordern den Header `X-CSRF-Token`.

### 4.1 Authentifizierung (`routers/auth.py`)

| Methode & Pfad | Berechtigung | Beschreibung |
|---|---|---|
| `GET /auth/methods` | öffentlich | Loginverfahren (LDAP/Kerberos), Name, Logo und Rechtslinks für Seiten ohne Anmeldung |
| `POST /auth/login` | öffentlich | Login lokal, sonst LDAP; 429 bei Brute-Force-Sperre; setzt Session-Cookie (HttpOnly, SameSite=Lax, optional Secure), rotiert Session |
| `POST /auth/logout` | Session | Session serverseitig löschen, Cookie entfernen |
| `GET /auth/sso` | öffentlich | Kerberos-SSO: 401 + `WWW-Authenticate: Negotiate`, nach Handshake Redirect `next` (`/`) mit Session |
| `PUT /api/me/language` | Session | eigene Sprache; 403, wenn eine Rolle sie vorgibt |
| `GET /api/me` | Session | Benutzer, Berechtigungen, CSRF-Token, UI-relevante Einstellungen |
| `POST /api/me/password` | Session | eigenes Passwort ändern (nur lokale Konten, aktuelles Passwort nötig, min. 10 Zeichen); beendet alle anderen Sessions |
| `POST /auth/password-reset/request` | öffentlich | Reset-Link per Mail; Link nur aus `app.base_url`/`PUBLIC_BASE_URL` (nie aus Request-Headern); immer gleiche Antwort; gedrosselt; Suche/Token/Mail als Hintergrundaufgabe nach der Antwort |
| `POST /auth/password-reset/confirm` | öffentlich | neues Passwort per Token; beendet alle Sessions des Kontos |

### 4.2 Buchungsansicht (`routers/rooms.py`)

| Methode & Pfad | Berechtigung | Beschreibung |
|---|---|---|
| `GET /api/rooms` | Session | aktive Bereiche inkl. Layout, aktiver Tische und Parameter |
| `GET /api/availability?date=&room_id=` | Session | Buchungen je Tisch für einen Tag; respektiert Horizont, `history_enabled` (Vergangenheit) und `show_booker` (Namen); markiert `mine`/`can_cancel` |
| `GET /api/parameters` | Session | Parameterkatalog (für Filter-UI der Freie-Zimmer-Liste) |
| `GET /api/free-rooms?date=[&start_hour=&end_hour=][&filter=Name%3DWert]*` | Session | **Liste freier Zimmer** eines Tages (optional Stundenfenster): je Zimmer Bereich, Gesamt-/Frei-Anzahl und freie Tische. Filter typabhängig: `int` = Mindestwert, `bool` = Merkmal ja/nein, `text` = exakter Wert; Raum-Parameter filtern den ganzen Bereich (`_parse_filters`, `_matches`) |

### 4.3 Buchungen (`routers/bookings.py`)

| Methode & Pfad | Berechtigung | Beschreibung |
|---|---|---|
| `POST /api/bookings` | `booking.create` | Tages- oder Stundenbuchung; validiert Modus-Erlaubnis, Zeitfenster, Horizont, Vergangenheit, **Tageslimits** (`booking.limit_self_per_day` je Ziel-Person, `booking.limit_others_per_day` je buchender Person für interne+externe Fremdbuchungen; 0 = unbegrenzt → 422); `for_username`/`external_name` nur mit `booking.others`; Konfliktprüfung mit `SELECT … FOR NO KEY UPDATE` (409) |
| `GET /api/bookings/mine?include_past=` | Session | eigene + von mir angelegte Buchungen; Vergangenheit nur bei aktivierter Historie |
| `DELETE /api/bookings/{id}` | Session | stornieren (Empfänger, Bucher oder Admin) |
| `POST /api/bookings/series` | `booking.create` + `booking.series` | Serie: zusätzlich `until`, `weekdays` (0 = Montag), `every_weeks` (1–4), `skip_holidays`; `preview: true` bucht nichts. Antwort je Tag mit `ok`/`reason`. Jeder Termin ist eine gewöhnliche Buchung mit gemeinsamer `series_id` |
| `DELETE /api/bookings/{id}?following=true` | Session | diesen und alle späteren Termine der Serie stornieren |
| `GET /api/bookings/{id}/calendar` | Session | eigene Buchung als `.ics` |
| `GET/POST/DELETE /api/me/calendar` | Session | Kalender-Abo: Stand, neuer Link (nur Hash in `users.calendar_token`), löschen |
| `GET /api/calendar/{token}.ics` | öffentlich (geheimer Link) | eigene Buchungen; 404 bei ungültigem Link oder ausgeschaltetem Abo; Token erscheint in keinem Protokoll |
| `GET /api/users/search?q=` | `booking.others` oder `admin.rooms` | Suche lokale + AD-Benutzer für Fremdbuchung und feste Plätze (ohne E-Mail-Adresse) |

### 4.4 Hilfe (`routers/help.py`)

| Methode & Pfad | Beschreibung |
|---|---|
| `GET /api/help/docs` | verfügbare Dokumente, **dreistufig rollenbasiert** (Whitelist verhindert Path Traversal): Stufe `user` = `benutzerhandbuch` (alle); Stufe `admin` = `adminhandbuch`, `features` (jede admin.*-Berechtigung, auch Fachadmins); Stufe `fulladmin` = `anforderungen`, `userstories`, `quellcode`, `changelog` (nur Volladministratoren mit allen admin.*-Rechten, `User.has_all_admin_perms()`) |
| `GET /api/help/docs/{key}` | Markdown → HTML gerendert (`markdown_view.render_markdown`, Extensions: tables, fenced_code, toc); rohes HTML in den Dokumenten wird escaped; nicht sichtbare Dokumente liefern 404; Fassung in der Sprache der Anfrage, sonst englisch mit Hinweis |

Die technische Betriebsdokumentation (`docs/BETRIEB.md`, u. a. Docker und initiales
Adminpasswort) ist bewusst **nicht** über die Anwendung abrufbar.

### 4.5 Administration (`routers/admin/`, Präfix `/api/admin`)

| Bereich | Endpunkte | Berechtigung |
|---|---|---|
| Statistik | `GET /stats` | beliebige `admin.*` |
| Auslastung | `GET /occupancy?start=&end=` (höchstens 400 Tage; nur Anzahlen) | `admin.rooms` |
| Benutzer | `GET/POST /users`, `PUT/DELETE /users/{id}` (Anzeigename, E-Mail, Passwort-Reset, Rollen – ganz oder einzeln über `add_role_ids`/`remove_role_ids` –, aktiv; Selbst-Löschung/-Deaktivierung blockiert; Konten mit Rechten, die der Handelnde nicht hat, sind tabu; Passwort-Reset beendet die Sessions des Kontos; Löschen storniert künftige Buchungen der Person) | `admin.users` |
| Rollen | `GET/POST /roles`, `PUT/DELETE /roles/{id}` (Berechtigungen validiert; nur eigene Rechte vergeb-/entziehbar; Systemrollen unlöschbar, nicht umbenennbar, außer `REVOCABLE_PERMS` keine Rechte entziehbar; `language`: vorgegebene Sprache, beim `PUT` bleibt Fehlendes unverändert, `grant`/`revoke` ändern einzelne Rechte) | `admin.users` |
| AD-Mapping | `GET/POST /ad-mappings`, `DELETE /ad-mappings/{id}` (nur auf Rollen mit eigenen Rechten) | `admin.users` |
| Räume | `GET/POST /rooms`, `GET/PUT/DELETE /rooms/{id}` (Löschen blockiert bei zukünftigen Buchungen; Deaktivieren mit solchen → 409 `BESTAETIGUNG_ERFORDERLICH` mit `future_bookings`, mit `cancel_bookings: true` werden sie storniert), `PUT /rooms/{id}/layout` (**Veröffentlichen**: Layoutelemente, Tische anlegen/ändern/entfernen – mit Buchungen nur deaktivieren bzw. nach Rückfrage `BESTAETIGUNG_ERFORDERLICH` löschen, Parameterwerte, Raumparameter; **Platzierungsvalidierung** über `geometry.validate_furniture` → 422 bei Tischen außerhalb von Zimmern oder Überlappungen; löscht einen gespeicherten Entwurf), `PUT/DELETE /rooms/{id}/draft` (**Entwurf** speichern/verwerfen – unveröffentlicht, unter „Buchen" nicht sichtbar), `POST /rooms/{id}/apply-room-text-styles` (Standard-Schriftbild `editor.room_text_styles` auf alle Zimmer des Bereichs anwenden, inkl. Entwurf) | `admin.rooms` |
| Editor-Daten | `GET /editor-config` (`{parameters, settings}` – Parameterkatalog und nur die `editor.*`-Einstellungen) | `admin.rooms` |
| Parameter | `GET/POST /parameters`, `DELETE /parameters/{id}` | `admin.settings` |
| Einstellungen | `GET /settings` (Geheimnisse maskiert + `.is_set`-Flags, Keytab-/Zertifikatsstatus), `PUT /settings` (partiell, alles-oder-nichts; Typen/Wertebereiche geprüft → 422; leeres Passwort = unverändert; neues LDAP-/Mail-Ziel bei gespeichertem Passwort nur mit Neueingabe, sonst 422; `ldap.default_role` nur mit eigenen Admin-Rechten, sonst 403), `GET /settings/export`, `POST /settings/import` | `admin.settings` |
| LDAP | `POST /ldap/test` (mit ungespeicherten Formularwerten testbar, Modell `LdapTestPayload`; weichen Host/Port/SSL/StartTLS/Zertifikatsprüfung vom Gespeicherten ab, muss das Bind-Passwort neu eingegeben werden → sonst 422) | `admin.settings` |
| Kerberos | `POST/DELETE /kerberos/keytab` (Upload nach `/data`, chmod 600) | `admin.settings` |
| Mail | `POST/DELETE /mail/cert` (PEM-Zertifikat+Key), `POST /mail/test` | `admin.settings` |
| Export/Import | `GET /export` (Download `raumkonfiguration.json`), `POST /import` (Datei-Upload, max. 25 MB) | `admin.rooms` |
| Eigene Objektarten | `POST /object-types`, `PUT/DELETE /object-types/{key}`, `PUT/DELETE /object-types/{key}/image` (Löschen einer verwendeten Art → 409); Liste und Bilder für alle Angemeldeten: `GET /api/object-types`, `GET /api/object-types/{key}/image` | `admin.settings` |
| Logo | `POST/DELETE /logo`; öffentlich: `GET /api/logo`, `GET /api/legal/{impressum\|datenschutz}` | `admin.settings` |

---

## 5. Frontend: nginx (`frontend/nginx.conf`)

- `location /api/`, `/auth/` → `proxy_pass http://$be` (`backend:8000`, laufend neu aufgelöst; inkl. `X-Forwarded-For`,
  Negotiate-Header werden durchgereicht).
- Security-Header + strikte CSP aus `frontend/security-headers.conf` (`default-src 'self'`, kein Inline-Script/Style,
  `frame-ancestors 'none'`).
- `client_max_body_size` 1m, für `/api/bugreports` und `/api/admin/` 27m (Import/Uploads/Raumpläne). Ohne Sitzung
  weist das Backend alles über 64 KB ab (`main.py`, `MAX_ANONYMOUS_BODY`).

## 6. Frontend: JavaScript-Module (`frontend/public/js/`)

| Modul | Zweck / wichtigste Funktionen |
|---|---|
| `api.js` | `api(path, opts)` – fetch-Wrapper: JSON, automatischer `X-CSRF-Token`, `ApiError`; gleiche, noch laufende Schreibzugriffe werden zusammengefasst (Doppelklick); `fetchMe()`, `requireSession()` (Redirect zur Login-Seite mit `next`-Parameter, nur relative Ziele), `clearMe()` |
| `session.js` | `watchSession(me)` – Hinweis zehn Minuten vor dem Sitzungsende (`session_seconds` aus `/api/me`); erkennt eine Neuanmeldung desselben Kontos in einem anderen Tab |
| `common.js` | `initShell(activeKey)` – Kopfzeile/Navigation/Logout aus `/api/me`; `escapeHtml()`, `showStatus()`/`clearStatus()` (aria-live), Datums-Helfer `fmtDate`, `fmtDateTime`, `todayIso`, `addDaysIso`; `readUploadFile()` liest Upload-Dateien vor dem Absenden ein und übersetzt Sandbox-Lesefehler (Snap/Flatpak-Browser) in eine verständliche Meldung (genutzt vom Mail-Zertifikat- und Keytab-Upload) |
| `login.js` | Login-Formular, neutrale Fehleranzeige, SSO-Button falls Kerberos aktiv, Open-Redirect-Schutz |
| `booking/` (Einstieg `main.js`; `state`, `plan`, `list`, `dialog`, `series`, `presence`) | Buchungsseite: Bereichs-Tabs, **Datumswahl** (nur Datum; Zeitraum erst im Dialog), **zoombarer** SVG-Raumplan (`renderPlan` auf Basis von `plan-render.js`: Zimmer, Flure, Monitore, ↕-Icon; anwählbare Tische fokussierbar mit aria-Label inkl. Ausstattung (feste Plätze und **deaktivierte** nie anwählbar – deaktivierte Tische werden grau mit Status „nicht buchbar" angezeigt –, ganztägig belegte nur bei eigener Buchung – `mine`-Flag), tagesbasierte Zustandsfarben grün/gelb/rot/lila via `deskState` **und** Textstatus; Hover-**Tooltip** mit Buchungen des Tages; **Objekt-Mouseover** mit Typnamen via `elementHoverEnabled`/`attachElementTooltip`, Standard aus `settings.object_hover`), dynamische **Symbol-Legende** (`updateSymbolLegend` – zeigt nur im Plan vorkommende Symbole), Plan-Name als `aria-label` statt SVG-`<title>` (kein nativer Tooltip, der eigene Tooltips überblendet), **Liste alle Schreibtische** (nach Raum gruppiert, aufsteigend nach Raumnummer, Gruppe ohne Zimmernummer zuletzt; Suche nur Schreibtisch/Raum plus Ausstattungsfilter „Mindestens zwei Bildschirme“/„Dockingstation“/„Schreibtisch höhenverstellbar“/„Einzelbüro“/„Beamer im Raum“/„Webcam“, `applyDeskSearch`), Buchungsdialog (`openDialog`) mit **Zeitraum-Wahl** (Ganzer Tag/Zeitspanne, `dialogInterval`), Ausstattung, Tagesbuchungen, Storno, „Buchen für“ (selbst/AD-Suche/extern; Auto-Anwesenheit nur bei „Mich selbst“, Fehlermeldung erlischt nach Benutzerwahl) |
| `mybookings.js` | „Meine Buchungen": Tabelle, Storno mit Bestätigung, Vergangenheits-Toggle (nur bei aktivierter Historie) |
| `branding.js`, `legal.js` | Name, Logo und Fußzeile aus `/api/me` bzw. `/auth/methods`; Seite für Impressum und Datenschutzerklärung |
| `object-types.js`, `custom-types.js`, `pictograms.js` | Katalog der Objektarten, Laden der eigenen Arten, eingebettete Piktogramme |
| `image-upload.js`, `admin-eigene-objekte.js` | Bilder zum Hochladen vorbereiten (SVG wird im Browser zu PNG); Verwaltung der eigenen Objektarten |
| `help.js` | Markdown-Viewer: Dokument-Tabs, gerendertes HTML vom Backend |
| `profil.js` | Kontodaten, Passwortänderung (nur lokale Konten) |
| `admin-common.js` | `initAdmin(activeKey, requiredPerm)` – Admin-Unternavigation + Zugriffsschutz |
| `admin-dashboard.js` | Kennzahlen-Kacheln (`/api/admin/stats`) |
| `admin-users.js` | Benutzer-CRUD, Rollen-Checkboxen, Passwort-Reset, Edit-Dialog |
| `admin-roles.js` | Rollen-CRUD mit Berechtigungskatalog; AD-Gruppen-Mappings |
| `admin-rooms.js` | Raum-CRUD, Link zum Editor, JSON-Export (Download) und -Import (Upload) |
| `settings-form.js` | generischer Mechanismus: Felder mit `data-key` (Kontrollkästchen mit `data-option` bilden ein Objekt) ↔ `/api/admin/settings` (`fillSettings`, `collectSettings`, `bindSettingsForm`) |
| `admin-settings.js` | Buchungs-/Anzeige-/Sicherheitseinstellungen + **Default-Maße** neuer Editor-Objekte |
| `admin-ldap.js` | LDAP-Formular, „Verbindung testen" (mit ungespeicherten Werten), Keytab-Upload/-Löschung |
| `admin-mail.js` | SMTP-Formular, Client-Zertifikat-Upload, Erinnerungen, Testmail |
| `plan-render.js` | **Gemeinsames SVG-Rendering** für Buchungsplan und Editor: `keepTextReadable()` (Text steht in gedrehter Ansicht nicht auf dem Kopf), `elementShape()` (Zimmer mit Wänden und frei platzier-/rotierbarem Beschriftungsblock via `roomLabelAnchor()`/`label_x`/`label_y`/`label_rotation`, Gangabschnitt-Vierecke (`corners`) bzw. Altformat-Flur-Polylinie via `corridorPoints()`, Wand, Tür, Fenster, Schrank, **Treppenhaus** mit Stufen und **mittigem Richtungspfeil** (`direction`: hinauf/hinab), **WC-Schilder** (WC Damen/Herren/barrierefrei – vektorisierte Piktogramme in `RESCUE_SIGNS`), **Dusche** (`showerIcon`), **Rettungs-/Brandschutzzeichen** (`rescueSignIcon`/`RESCUE_SIGNS`: eingebettete Vektorgrafiken für Fluchtweg links/rechts – rechts als Vorlage, links gespiegelt –, Erste-Hilfe, Defibrillator und Feuerlöscher F001; Presentation-Attribute statt style wegen strikter CSP), **Aktenvernichter**, **Küchenzeile/Kaffeemaschine/Kühlschrank/Spülmaschine/Wasserspender**, Beschriftung, Zone), `deskVisual()` (Tischplatte, Stuhl, **Monitore** je „Anzahl Bildschirme", **↕-Icon** für Höhenverstellbar ja/nein, **Webcam-Linse** bei Parameter Webcam), `deskFeatureText()` (aria-Texte), Zoom des Buchungsplans: `zoomPlanAt()` in `booking/plan.js` (+/−/100 % und Strg+Mausrad, 25–800 %) |
| `editor/` (Einstieg `main.js`; `state`, `undo`, `placement`, `camera`, `snapping`, `corridors`, `rooms`, `popups`, `render`, `handles`, `drag`, `selection`, `group` (Duplizieren, Kopieren/Einfügen, Drehen der Auswahl samt Zimmerinhalt), `align` (Hilfslinien, Ausrichten, Verteilen, Drehung angleichen, Auswahlrahmen; gerechnet im Achsensystem des Bezugsobjekts), `props-panel`, `objects`, `palette`, `persistence`) | **Grafischer Raumeditor**: Maßstab 1 m = 100 px (`toM`/`toPx`), Verschieben auf **globalem 1-cm-Raster** (`snap`), Pfeiltasten 10 cm / Shift 1 cm (Delta um den Ansichtswinkel gedreht); **freie Grundfläche** – Kamera-`view` (viewBox) getrennt von der automatisch mit dem Inhalt wachsenden/schrumpfenden Fläche (`contentBBox`/`baseSurface`), **Mausrad-Zoom um den Zeiger** (`zoomAt`, Anzeige-Raum via `displayPoint`/`displaySurface`), **Pan mit mittlerer Maustaste**, „Einpassen" (`fitView`); Maßstab des Ausschnitts über `viewScale` (knappere Richtung – Zoomanzeige, Pan und Fangradius); **drehbare Ansicht** (`worldTransform`-DOMMatrix, `rotateView`, ↺/↻/Zurücksetzen um die Bildmitte, Gradzahl-Feld; neue Objekte werden passend zum Winkel eingefügt und in dieser Lage auf freien Platz geprüft; Speichern/Veröffentlichen behalten die Ansicht); Objektpalette (Zimmer, Schreibtisch, Gangabschnitt, Wand, Tür, Fenster, Schrank, Spind, Büromittelschrank, Kopierer, Server, Treppenhaus, Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank, Spülmaschine, WC Damen/Herren/barrierefrei, Dusche, Fluchtweg links/rechts, Viko-System, Tischkicker, Aktenvernichter, Sicherheits-Icons, Beschriftung, Zone) mit **Default-Maßen aus der Administration** (`typeDefaults`), Einfügen auch per **Kontextmenü an der Klickposition**; **Drag & Drop** (`enableMoveDrag` – ungültige Position rot markiert und beim Loslassen zurückgesetzt); **Bündig-Magnet** für Wände und Gangabschnitte (`flushSnapTargets`/`flushSnapDelta`: Ecke-an-Ecke bevorzugt, T-Stöße; Ziele: Wände, Gangkanten, Zimmerwände; Fangradius zoom-abhängig via `snapToleranceWorld`; Gänge und Wände docken aneinander an der **Wand-Außenkante** an – `flushSnapTargets(…, "outline")`/`wallOutlineCorners`, in `wallSnapDelta` getrennte Kandidaten Mittellinie/Umriss –, Wände untereinander an der Mittellinie; Zimmer im „outline"-Modus über den **sichtbaren Außenrand des Wandstrichs** (`roomOuterCorners`: Umriss + `ROOM_WALL_STROKE`/2, Ecken gemitert); **Zimmer-Magnet** `roomSnapDelta` (an Zimmer/Wände über den Umriss – Wandstriche überlagern sich –, an Gangkanten über den eigenen Außenrand `outerOutline`); je Ziel-Segment schlägt eine nahe Ecke den eigenen Linien-Treffer, segmentübergreifend gilt `snapRank` (sehr nahe Ecken gewinnen immer, sonst Distanz); **Umkehr-Regel** legt Ziel-Ecken auf die eigene Fläche), Gang-**Kantengriffe** legen die Kante exakt durch nahe Ecken bzw. an Ziellinien (bewegungsparallele Linien ausgenommen); **Umschalt-Taste = Magnet aus** (alle Magnet-Pfade – Verschieben, Gang-/Zimmer-Ecken und -Kanten, Tür-/Fenster-Andocken – prüfen `evt.shiftKey`/`magnetOff`; nur das 1-cm-Raster bleibt; Umschalt+Klick ohne Bewegung toggelt die Mehrfachauswahl erst beim Loslassen – `shiftClick`/`dragMoved` in `enableMoveDrag`); Browser-Testfälle unter `tests/browser/snap_tests.py`; **Live-Grad-Anzeige** beim Drehen (`showRotateIndicator`/`hideRotateIndicator`, `#rotate-indicator`); **Türen/Fenster docken an Wände** (`nearestWallSegment`/`snapOpeningToWall`: Wanddicke, parallel, deckend); **Rotationsgriff** (15°-Schritte; Shift/Strg = gradgenau) und **Größen-Ziehgriff** (an der echten rotierten Objektecke; mit **Shift** bleibt das Seitenverhältnis erhalten – die stärker gezogene Achse führt; Wände stattdessen mit **getrennten Griffen für Länge und Breite** am Wandende bzw. an der Langseite) an der Auswahl (`renderHandles`), SVG-Auswahlrahmen `.sel-outline` in der Weltebene; **Zimmer-Wandgriffe** für alle Formen (Kante senkrecht verschieben, `renderHandles` mit `edgeSnap`), Klick auf Wand öffnet **Inline-Längenfeld** (`showWallEditor`/`applyWallLength` – letzte Wand schließt und ergibt sich), **Eckwinkel-Fensterchen** am Eckgriff-Hover (`showCornerEditor`/`#corner-editor`; `cornerInteriorAngle`/`polygonWinding` messen den Innenwinkel, `applyCornerAngle` dreht die auslaufende Wand samt Folge-Ecken starr um die Ecke – Wandlängen bleiben, die schließende Wand gleicht aus; feste Winkel in `corner_angles` je Ecken-Index, nach Ecken-/Wand-Zügen via `applyFixedCornerAngles` wiederhergestellt, Indizes wandern beim Einfügen/Entfernen von Ecken mit (`shiftCornerAngles`), feste Ecken violett markiert `.fixed-angle`, „Automatisch" löst die Vorgabe), **Eckpunkte** per Rechtsklick hinzufügen/entfernen (min. 3, immer geschlossen); **Zimmer-Beschriftung** frei verschiebbar (gelber Griff, `label_x/y`, wandert via `shiftRoomLabel` mit); **Objekt-Beschriftungen** von Büromittelschrank/Spind (`FREE_LABEL_TYPES`) nur bei eingegebenem Text, frei verschieb- und drehbar (`elementLabelAnchor`, Griffe im Handle-Layer, Objekt-Rotation wird beim Rendern neutralisiert); **Flur-Eckpunktgriffe** (`dragCorridorCorner` – magnetisch auf Ecken anderer Gangabschnitte, dann bündig via `flushSnapDelta` an Wand-Enden/-Linien und Zimmerwänden, sonst achsweise; + Eckpunkt hinzufügen/entfernen); **Platzierungsregeln** clientseitig gespiegelt (`centerInAnyRoom`, `overlapsOther` mit Ausnahme des Originals – exakte Prüfung gedrehter Rechtecke via `rotatedRectsOverlap`/SAT nach Hüllrechteck-Grobtest, Ungültig-Rahmen als gedrehtes Polygon –, `placementValid`); **Mehrfachauswahl** per Strg+Klick (`multiSelection`/`toggleMultiSelect`; gemeinsames Verschieben via `positionSnapshot`/`applySnapshotDelta`/`applyMultiDelta` mit Ganz-oder-gar-nicht-Validierung, Panel ausgegraut, Umrisse via `drawSelOutline`); **Entf-Taste** (`deleteSelected`, löscht die gesamte Mehrfachauswahl) und **Undo** (Snapshot-Stack `pushUndo`/`undo`, Strg+Z, max. 60 Schritte); Eigenschaften-Panel in Metern inkl. Farbe und Ausstattungsparametern (Textfelder mit **Live-Übernahme** je Tastendruck – ein Undo-Schritt je Bearbeitung; `flushPendingPropEdit` wendet offene Eingaben beim Objektwechsel an); **Entwurfs-Workflow**: „Entwurf speichern" → `PUT /rooms/{id}/draft`, „Entwurf veröffentlichen" → `PUT /rooms/{id}/layout` (`normalizeForSave` in positive Koordinaten), „Letzten Entwurf wiederherstellen", „Verwerfen und zurück zur Bereichsliste" |

## 7. Layout-JSON (Raumdarstellung)

In `rooms.layout` (und im Export, Formatversion 2) gespeichert:

```json
{
  "width": 2130,
  "height": 1030,
  "elements": [
    { "id": "g1-z01", "type": "room", "x": 15, "y": 15, "w": 300, "h": 400,
      "rotation": 0, "text": "Zimmer G1.01", "color": "#f8fafc", "points": [] },
    { "id": "g1-gang", "type": "corridor", "x": 0, "y": 0, "w": 0, "h": 200,
      "rotation": 0, "text": "Gang", "color": "#e5e7eb",
      "points": [{ "x": 15, "y": 515 }, { "x": 2115, "y": 515 }] }
  ]
}
```

- Einheiten: Pixel; 100 px ≙ 1 m.
- `type` ∈ `room | wall | corridor | door | window | label | cabinet | locker | stairs |
  zone | server | copier | supply_cabinet | fire_extinguisher | defibrillator | first_aid |
  elevator | water_dispenser | kitchen | coffee_machine | fridge | dishwasher | wc_women | wc_men |
  wc_accessible | shower | shredder | escape_route_left | escape_route_right | viko_system | kicker`.
  Einrichtung mit Überlappungsprüfung: `cabinet, locker, server, copier, supply_cabinet, shredder,
  viko_system, kicker` (`FURNITURE_ELEMENT_TYPES`); die Sicherheits-Icons (Feuerlöscher, Defi, Erste-Hilfe)
  sind wandmontiert und ausgenommen.
- Zimmer-Elemente können über `points` (≥ 3 Eckpunkte) eine **freie Form (z. B. Trapez)**
  haben; `x/y/w/h` führen dann das Hüllrechteck. Backend: `point_in_polygon`
  (Ray-Casting) in `point_in_polygon`; Frontend: `roomPolygon()`/`roomArea()`
  (Shoelace) in `plan-render.js`, Eckgriffe mit Snapping (`dragRoomCorner`,
  `snapPointToAxes`/`wallSnapCandidates` in `editor/snapping.js`: Nachbarecken = 90°-Snap,
  Ecken anderer Zimmer und Gangabschnitte; Achsen der Welt oder – bei einem in gedrehter
  Ansicht gezeichneten Element – des Bildschirms).
- Zimmer-Elemente besitzen zusätzlich die Felder `beamer: bool`, `viko: bool` (Videokonferenz),
  `show_area: bool` (Default true – zeigt die aus `w`×`h` berechnete Fläche in m² im Plan)
  und `room_number: str` (**Raumnummer je Zimmer** – Gänge/Bereiche haben nur die
  technische Kennung `Room.room_number`).
- Schreibtische haben `desk_type` (`desk`/`meeting` = Besprechungstisch) und optional
  `assigned_username` (fester Arbeitsplatz).
- **`room`** = Zimmer (Wände als Rahmen; Wandlängen = `w`/`h`). Schreibtische müssen mit
  ihrem Mittelpunkt in einem Zimmer liegen.
- **`corridor`** (ab 0.6) = **eigenständiger Gangabschnitt** als freies Viereck
  (`corners` = 4 Eckpunkte: Anfang links, Ende links, Ende rechts, Anfang rechts;
  auch trapezförmig). Abschnitte werden über **gemeinsame Eckkoordinaten** angekoppelt
  und randlos gezeichnet → nahtlose Übergänge. **Altformat**: Polylinie (`points`,
  Dicke = `h`) – wird im Buchungsplan weiterhin gerendert; der Editor zerlegt es beim
  Öffnen via `upgradeCorridors()`/`corridorQuadsFromPolyline()` (Gehrung) und speichert
  im neuen Format. Alte Rechteck-Gänge (ohne `points`) werden weiterhin umgerechnet.
- Schreibtische liegen **nicht** im Layout, sondern als eigene Datensätze (`desks`),
  da Buchungen auf sie verweisen.

## 7b. Mehrsprachigkeit

Der deutsche Text im Code ist zugleich der Schlüssel, die Übersetzungen stehen in
`frontend/public/lang/<sprache>.json` und `backend/app/lang/<sprache>.json` (en, fr, es, it, pt); ohne Eintrag erscheint Deutsch.

- **Oberfläche** (`js/i18n.js`): `t("Text {name}", { name })`; Werte für `innerHTML` vorher
  maskieren. `translateTree()` übersetzt die Texte der HTML-Seiten beim Laden. Enthält ein Satz
  Auszeichnung, darf der ganze Inhalt des Elements als Schlüssel dienen. `tName()` übersetzt nur
  mitgelieferte Namen aus der Datenbank (Systemrollen, Merkmale; Schlüssel `name:…`);
  gespeichert bleiben sie deutsch. Braucht ein Wort je nach Bezug eine andere Beugung, trennt ein Zusatz die
  Schlüssel: `t("Buchung::aktiv")` zeigt auf Deutsch „aktiv“, auf Französisch „active“.
- **Server** (`i18n.py`): `tr("Text {name}", name=…)`, nie auf Modulebene. Die Middleware setzt die
  Sprache je Anfrage (Cookie `sdb_lang`, sonst `Accept-Language`), Hintergrundmails nutzen
  `use_language(mail_language(db, user.preferred_language))`.
- Der erste Parameter ist immer **ein** Text in doppelten Anführungszeichen, denn
  `tests/i18n_check.py` liest ihn aus dem Quelltext und meldet fehlende und ungenutzte Einträge.
- **Weitere Sprache:** beide `lang/<code>.json`, `LANGUAGES` in `i18n.js` und `i18n.py`, die
  Schreibweise von Datum und Zahlen (`locale`, `fmt_date`), `LanguageChoice` in `i18n.py`
  und das Auswahlfeld in `einstellungen.html` sowie der Name neuer Zimmer beim Kopieren (`editor/group.js`).
- **Dokumente:** Benutzer- und Adminhandbuch gibt es in jeder Sprache (`docs/<code>/`), die übrigen auf Deutsch und
  Englisch; `TRANSLATIONS` in `routers/help.py` ordnet sie zu. Ohne eigene Fassung erscheint die englische mit Hinweis.
  `tests/test_sprache.py` prüft, dass alle Fassungen gleich gegliedert sind.

## 7c. Ortszeit und Feiertage je Standort

- `bookings.start_at`/`end_at` sind Uhrzeiten **ohne Zeitzone in der Ortszeit des Standorts**. Sie werden nie
  umgerechnet; dadurch ändern weder Sommerzeit noch eine neue Zeitzone eine Buchung.
- Nur „jetzt“ und „heute“ brauchen die Zeitzone (`locations.timezone`, leer = `config.TIMEZONE`): `clock.room_now(room)`
  in Python, `clock.booking_now(db, …)` in Abfragen. Für Buchungen nie `datetime.now()` verwenden; das ist die
  Systemzeit für Sitzungen, Sperren und Anlagedaten.
- Die Anwesenheit merkt sich, welche Mitternacht sie löscht (`presence.timezone`).
- Oberfläche: `parseServerDate()` und die `fmt…`-Funktionen zeigen Uhrzeiten unverändert, `todayIso(zone)` liefert den
  Tag am Standort, `zoneNote(zone)` den Hinweis bei abweichender Uhr. `timezone` und `can_cancel` liefert der Server.
- `holidays.py`: Deutschland aus dem eigenen Katalog, übrige Länder aus dem Paket `holidays`; Auswahl für die
  Formulare: `GET /api/admin/places` und `/places/{land}` (`js/places.js`).

## 8. Einstellungsschlüssel (`settings_service.DEFAULTS`)

| Schlüssel | Default | Bedeutung |
|---|---|---|
| `app.name` | "" | Anzeigename der Anwendung; leer = vorgegebener Name in der Sprache der Person |
| `app.logo_position` / `app.logo_alt` | "left" / "" | Logo links oder rechts (`right`), Textalternative; Datei `/data/logo.png` |
| `legal.imprint_*` / `legal.privacy_*` | "off", "", je Sprache "" | Impressum und Datenschutzerklärung: `mode` (`off`, `link`, `text`), `url`, `text` |
| `app.base_url` | "" | öffentliche Basis-URL für Links in E-Mails (Passwort-Reset); leer = Umgebungsvariable `PUBLIC_BASE_URL` |
| `booking.horizon_days` | 28 | Buchungshorizont in Tagen |
| `booking.allow_hourly` / `allow_daily` | true / true | erlaubte Buchungsarten |
| `booking.day_start` / `day_end` | 6 / 20 | Buchungszeitfenster (Stunden) |
| `booking.show_booker` | true | Buchernamen anzeigen |
| `booking.limit_self_per_day` | 1 | Tageslimit eigene Buchungen je Person (0 = unbegrenzt) |
| `booking.limit_others_per_day` | 6 | Tageslimit Buchungen für andere (intern+extern) je buchender Person (0 = unbegrenzt) |
| `booking.history_enabled` | false | Vergangenheitsansicht |
| `holidays.country` / `holidays.region` | "DE" / "" | Land und Region für Standorte ohne eigene Angabe |
| `holidays.active` | bundesweite | nur bei Deutschland: angezeigte Feiertage (`{schlüssel: bool}`); Katalog für die Auswahl: `GET /api/admin/holidays` |
| `holidays.custom` | [] | eigene Feiertage und Zeiträume: `[{name, start, end, yearly}]`, höchstens 200 |
| `app.language` | "auto" | Sprache ohne eigene Wahl (`auto`, `de`, `en`, `fr`, `es`, `it`, `pt`); es gehen vor: `roles.language`, dann `users.language` |
| `calendar.feed_enabled` | true | Kalender-Abo über geheimen Link erlauben |
| `presence.visibility` | "all" | Anwesenheitsliste: `all`, `permission` (Recht `presence.view`) oder `off`; Ausschalten und Erweitern leeren die Liste (`clear_all_presence()`) |
| `security.cookie_secure` | false | Secure-Flag des Session-Cookies (HTTPS) |
| `ldap.enabled`, `ldap.host`, `ldap.port`, `ldap.use_ssl`, `ldap.use_starttls`, `ldap.verify_cert`, `ldap.bind_dn`, `ldap.bind_password`*, `ldap.base_dn`, `ldap.user_filter`, `ldap.attr_uuid`, `ldap.attr_upn`, `ldap.attr_display_name`, `ldap.attr_first_name`, `ldap.attr_last_name`, `ldap.attr_email`, `ldap.attr_groups`, `ldap.default_role` | – | AD-Anbindung (* = maskiert); `user_filter`-Default akzeptiert **UPN oder sAMAccountName** |
| `kerberos.enabled`, `kerberos.service_principal`, `kerberos.realm` | false, "", "" | SSO (Keytab als Datei-Upload); `realm` = zulässiger Realm (leer = Realm des Service-Principals) |
| `mail.enabled`, `mail.host`, `mail.port`, `mail.security`, `mail.username`, `mail.password`*, `mail.from`, `mail.use_client_cert` | – | SMTP (* = maskiert) |
| `reminder.enabled`, `reminder.lead_hours` | false, 24 | Erinnerungsmails |
| `editor.object_sizes` | je Objekttyp `{w, h}` in cm | Default-Maße neuer Editor-Objekte (Administration „Objekte") |
| `editor.object_hover` | je Objekttyp bool | Mouseover-Standard je Objekttyp im Buchungsplan |
| `editor.label_style` | Größe 14, `#334155` | Standard-Schriftbild des Objekts „Beschriftung" |
| `editor.room_text_styles` | name/number/area | Standard-Schriftbild der Zimmer-Textausgaben |

## 9. Sicherheitsmechanismen (Implementierungsorte)

| Maßnahme | Ort |
|---|---|
| SQL-Injection-Schutz | durchgängig SQLAlchemy-ORM/parametrisierte Queries (`models.py`, alle Router) |
| LDAP-Injection-Schutz | `ldap3.utils.conv.escape_filter_chars` (`ldap_auth.py`) |
| XSS-Schutz | Frontend: `escapeHtml()`/`textContent`; strikte CSP ohne Inline-Skripte (`security-headers.conf`, `main.py`) |
| CSRF | sessiongebundener Token, Pflicht-Header für Mutationen (`main.py::request_middleware`, `api.js`) |
| Cookie-Sicherheit | HttpOnly, SameSite=Lax, optional Secure; nur Token-Hash in DB (`security.py`, `auth.py`) |
| Session-Fixation | neues Token bei jedem Login (`create_session`) |
| Brute-Force | Sperrlogik je Benutzer/IP (`security.py`), neutrale Fehlermeldungen; Client-IP aus `X-Real-IP` bzw. letztem `X-Forwarded-For`-Eintrag (`auth._client_ip`) |
| Sessions nach Passwortwechsel | übrige Sessions beendet, Reset-Links entwertet (`security.revoke_credentials`) |
| Kontoübernahme AD/SSO | nur `auth_source = "ldap"` übernehmbar, Realm-Prüfung (`ldap_auth.upsert_ldap_user`, `services/users.sso_user`, `kerberos_auth.expected_realm`) |
| Rechteausweitung | nur eigene Rechte vergeb-/entziehbar (`services/authz.py::ensure_can_grant`); sicherheitskritische Einstellungen nur für Volladmins (`settings_service.is_security_critical`, `authz.ensure_can_change_settings`, `deps.require_full_admin`) |
| Passwortspeicherung | Argon2id (`security.py`) |
| Berechtigungen | serverseitig je Endpunkt (`deps.require_perms`) |
| Path-Traversal | Dokumenten-Whitelist im Hilfe-Router (`help.py`) |
| Clickjacking | `X-Frame-Options: DENY`, `frame-ancestors 'none'` |

## 9a. Ausbaustufe 3 (Kurzreferenz)

**Neue Tabellen** (`models.py`): `locations` (Standorte, `sort_order`), `floors`
(Stockwerke je Standort, frei benennbar, sortierbar; `rooms.floor_id`/`rooms.sort_order`),
`presence` (Anwesenheit – nur aktueller Zustand, PK = user_id), `password_resets`
(Token-Hash, 2 h), `bug_reports` + `bug_report_images` (Dateien unter `DATA_DIR`),
`feature_requests` + `feature_votes` (Unique je Nutzer). Erweiterungen: `users`
(`first_name`, `last_name`, `must_change_password`), `desks` (`desk_type`,
`assigned_user_id`), `bookings` (`auto_presence`, `auto_presence_hour`,
`auto_presence_done`). Bestands-DBs werden per `migrations.run_upgrades()`
(`ADD COLUMN IF NOT EXISTS`) nachgezogen.

**Neue Module/Jobs**: `holidays.py` (Gauß-Osterformel; Katalog
`HOLIDAYS` aller gesetzlichen Feiertage mit Ländern, Auswahl per `holidays.active`); Scheduler-Jobs
`process_auto_presence` (minütlich; setzt Anwesenheit ab konfigurierter Uhrzeit des
Buchungstags, max. 1× je Buchung, und leert die Liste nach Mitternacht vor Ort).

**Neue Endpunkte** (`routers/extras.py`, Session): `GET /api/holidays`,
`GET|POST /api/presence` (POST validiert eine angegebene Raumnummer gegen die
vergebenen Zimmer-Raumnummern → 422 mit Fehlermeldung bei unbekannter Nummer;
leer = ohne Raumangabe), `GET /api/room-numbers` (sortierte Liste der vergebenen
Zimmer-Raumnummern, speist das Autocomplete-`datalist` der Anwesenheitsbuchung;
UI zeigt zustandsabhängig nur die passende Schaltfläche an), `GET|POST /api/features`,
`POST|DELETE /api/features/{id}/vote` (Recht `feedback.features`), `POST /api/bugreports` (multipart, max.
5 Bilder à 5 MB), `GET /api/bugreports/mine` (inkl. `description`/`steps`/`comments`
für die aufklappbaren Meldungszeilen der Feedback-Seite; Kommentare stammen von
`POST /api/admin/bugreports/{id}/comments`). — `routers/auth.py`: `POST /auth/password-reset/request`
(immer generische Antwort) und `/confirm`; Login/Me liefern `must_change_password`;
`deps.get_current_user` blockiert bei gesetztem Flag alle Pfade außer
`/api/me` + `/api/me/password` (403 `PASSWORT_AENDERN`, Frontend leitet zur Profilseite).
— `routers/admin/locations.py`: CRUD `locations`/`floors` (inkl. Sortierung), Räume mit
`floor_id`/`sort_order`, `GET /settings/export` + `POST /settings/import` (ohne
Geheimnisse), `bugreports` (Liste, Status, Bilder, Löschen), `features` (done/löschen);
Layout-PUT: `confirm_desk_deletion`-Flag – entfernte Tische mit heutigen/zukünftigen
Buchungen lösen 409 `BESTAETIGUNG_ERFORDERLICH` aus, bestätigtes Löschen entfernt Tisch
samt Buchungen (CASCADE); feste Zuweisung über `assigned_username` (AD-Lookup bei Bedarf).
— Buchung: `auto_presence`/`auto_presence_hour` (Default 8, AUS), feste Plätze → 409.
— `GET /api/rooms` sortiert nach Standort → Stockwerk → Reihenfolge und liefert
`location`/`floor`; `free-rooms` überspringt feste Plätze und liefert `beamer`.

**Einstellungen neu**: `app.name` (konfigurierbarer Anwendungsname, Standard
„Shared-Desk-Buchung"), `booking.horizon_days` Standard **28**, `ldap.attr_first_name`
(`givenName`), `ldap.attr_last_name` (`sn`).

**Frontend neu**: Startseite mit „Meine Reservierungen heute" (+ Freigeben) und
Anwesenheits-Karte; Feiertagshinweis + Vorauswahl nächster Arbeitstag (Mo–Fr) in
`booking/`; Auto-Anwesenheits-Option im Buchungsdialog; `feedback.html/js`
(Wünsche mit 👍-Toggle, Fehlermeldung mit Screenshots), `passwort-reset.html/js`,
`admin/standorte.html` (+`admin-standorte.js`), `admin/fehlermeldungen.html`
(+`admin-bugs.js`); Editor: neue Objektpalette (Besprechungstisch, Büromittelschrank,
Kopierer, Server, Feuerlöscher, Defi, Erste-Hilfe), Zimmer-Beamer-Checkbox, Feld
„Fest zugewiesen an" mit Suchvorschlägen, Lösch-Warn-Dialog; `api.js` behandelt
403 `PASSWORT_AENDERN`.

**Version 0.3** (`migrations.py`-Eintrag `0.3`): entfernt den Bereichsparameter
`Beamer` (`DELETE FROM parameter_definitions WHERE name='Beamer' AND applies_to='room'`).
Weitere Änderungen: **Buchungsplan** nutzt eine viewBox-Kamera mit Pan (Ziehen auf der
`pan-surface`, Hand-Cursor) und Zoom (`booking/plan.js`: `planView`, `startPlanPan` (ein Finger verschiebt, zwei zoomen),
`zoomPlanAt`, `centerPlanOnDesk`); „Zum Raumplan" zentriert über `zimmerContaining`
(Punkt-in-Polygon). Anwesenheit ohne Zeitstempel; eigene Autocomplete-Liste
(`setupRoomAutocomplete`, Quelle `GET /api/room-numbers`); Buttons zustandsabhängig
(globaler CSS-Fix `[hidden]{display:none!important}`, da `button{display:inline-flex}`
das `hidden`-Attribut überschrieb). Filter: Checkboxen
(`applyDeskSearch`), „Mindestens zwei Bildschirme" nach „Anzahl Bildschirme" ≥ 2. Editor:
Gangabschnitte an beiden Enden (`addCorridorSegment`), Abzweige (`branchCorridorAt`,
bündig ab `selectedCorridorVertex`), Ankoppeln/Abkoppeln
(`coupleCorridor`/`decoupleCorridor`), Eck-/Kantengriffe (`dragCorridorCorner`,
Kantengriff verschiebt eine Seite einzeln), Breite je Abschnitt
(`corridorWidth`/`setCorridorWidth`); Corridor-Label
„Gangabschnitt". E-Mail-Validierung `field_validator` (`_check_email`, nur bei
nicht-leerer Eingabe). nginx: `Cache-Control: no-cache` für statische Dateien.

**Version 0.2** (`migrations.py`-Eintrag `0.2`): `users.ldap_uuid` (unique) und
`users.upn` per `ADD COLUMN IF NOT EXISTS`. **AD/LDAP** (`ldap_auth.py`): Zuordnung
vorrangig über `ldap_uuid` (aus `ldap.attr_uuid`/objectGUID, `_uuid()` normalisiert
Binärwerte zu Hex), Fallback auf `username` (= UPN aus `ldap.attr_upn`, `_login_name()`);
`upsert_ldap_user(..., ldap_uuid=, upn=)`. **Zimmer-Raumnummern**: `ExportElement.room_number`
(nur `type="room"`), im Plan (`plan-render.js`) und in `free-rooms` (`room_number`) sowie
im Editor je Zimmer pflegbar; Gang-UI zeigt „Kennung" statt „Raumnummer". **Default-Maße
aller Objekte**: dict-Setting `editor.object_sizes` (`{typ: {w, h}}`, `_sanitize_object_sizes`
merged fehlende Typen), Einstellung `editor.object_hover` (Mouseover-Defaults
je Objekttyp, gleiche Merge-Logik), eigener Admin-Menüpunkt **Objekte**
(`admin/objektmasse.html` + `admin-objektmasse.js`: Maße, Mouseover, Standard-Schriftbilder (Beschriftung/Zimmer, in der Objektzeile), Zimmer-Schriftbild auf Bereich anwenden und Parameterkatalog beim Objekt Schreibtisch, inkl. „Auf Standardwerte
zurücksetzen"); `typeDefaults` (`editor/objects.js`) liest daraus. **Editor-Pan**: `startPan()`
für mittlere Maustaste (überall) und linke Maustaste auf freier Fläche
(`.pan-surface`, Cursor `grab`/`grabbing`); Flur-Ecken `stroke-linejoin="miter"` (Winkel
statt Bogen). Seed ohne Spinde.

**Versionierung** (`config.APP_VERSION`, `migrations.py`): Schema-Version in
Tabelle `schema_info`; `run_upgrades()` führt beim Start alle Migrationen aus, deren
Version neuer als die gespeicherte ist (idempotente Statements, Bestands-DBs ohne
Eintrag = Version „0" → kompletter Upgradepfad). Version sichtbar in Fußzeile
(`/api/me → app_version`) und `/api/health`; Changelog: `docs/CHANGELOG.md`
(im Hilfe-Viewer nur für Volladministratoren).

**Build-Aktualität**: Backend-Dockerfile führt `apt-get upgrade` aus und installiert
Python-Pakete ausschließlich aus dem gehashten `requirements.lock` (`--require-hashes`); Frontend nutzt den
gleitenden Tag `nginx:alpine` + `apk upgrade` und bewusst keine externen
JS-Bibliotheken (kein npm).

## 10. Testsuite (`tests/`)

End-to-End-Tests (pytest + requests) gegen das laufende System – Details in
`tests/README.md`:

- `conftest.py` – `Client` (Session + auto-CSRF), Fixtures `admin`, `normal_user`
  (Wegwerf-Benutzer), `test_room` (Wegwerf-Raum mit 2 Tischen, räumt auf),
  Entsperren der Login-Fehlversuche.
- `test_auth.py` – Health, Loginverfahren, falsche/neutrale Fehler, Logout &
  Session-Invalidierung, Cookie-Flags, CSRF-Pflicht, Passwortänderung (eigen/Admin,
  Mindestlänge), Brute-Force-Sperre (429).
- `test_bookings.py` – Tages-/Stundenbuchung, Konflikte (409), angrenzende Zeiten,
  Zeitfenster/Horizont/Vergangenheit (422), Fremd-/Externbuchung inkl.
  Berechtigungsprüfung, Meine Buchungen + Storno, fremdes Storno verboten,
  Verfügbarkeitsanzeige, Wirkung der Einstellungen (`history`, `show_booker`, `allow_daily`),
  Admin-Buchungsübersicht (`/api/admin/bookings`: Datumsspanne, Zugriffsschutz, Aufheben).
- `test_admin.py` – Zugriffsschutz aller Admin-Endpunkte, Benutzer-/Rollen-/Mapping-/
  Parameter-CRUD inkl. Fehlerfällen, Wirksamkeit von Rollenänderungen,
  Einstellungs-Roundtrip, Maskierung von Geheimnissen, LDAP-/Mail-Testendpunkte, Statistik.
- `test_security.py` – Sicherheitskorrekturen 0.16: Session-Widerruf nach
  Passwortwechsel, Rechteausweitung über Rollen/AD-Mappings, Systemrollen,
  LDAP-Test mit geändertem Ziel, Einstellungsvalidierung, Passwort-Reset ohne Basis-URL. Zweite Runde: neues LDAP-/Mail-Ziel nur mit Passwort,
  Standardrolle, Benutzerverwalter und normale Konten, Reset-Drosselung ohne
  Login-Sperre, 25 parallele Fehl-Logins (läuft zuletzt).
- `test_fixes.py` – Fehlerkorrekturen 0.16: Stornierungen bei Benutzerlöschung,
  Tisch-Deaktivierung und fester Zuweisung, Import-Validierung (doppelte Namen,
  Farben), Feedback-Upload ohne Teilbestand, Voting, Security-Header auf 403. Zweite
  Runde: Rollenrecht hinzufügen, Tischnamen tauschen, **parallele Requests**
  (100 gleichzeitige Aufrufe, Kreuzbuchungen A↔B, Deaktivieren während des
  Buchens), Import mit fester Zuweisung/Entwurf, `editor-config`.
- `test_hardening.py` – Härtung nach der Sicherheitsprüfung: sicherheitskritische
  Einstellungen/Tests/Zertifikate nur für Volladmins (auch Import), keine rohen
  Netzwerkfehler, Passwortwechsel (gleiches Passwort, Drosselung), Sperre je
  Name+IP, Rollen umbenennen/Standardrolle, NaN/Unendlich/Grenzen in Editor und
  Import, Namenslänge/NUL, Buchungsrechte nur mit `admin.rooms`, Fehlermeldungen je Tag.
- `test_rooms.py` – Bereichs-CRUD, vorkonfigurierte Gänge (14 Zimmer, Flur-Polylinie,
  Türen, 42 Tische, gegenüberliegende Platzierung), Editor-Speichern (Farben, Drehung,
  neue Tische, Parameterwerte, doppelte Namen), **Platzierungsregeln** (Tisch außerhalb
  eines Zimmers und Überlappungen → 422), Deaktivieren statt Löschen bei Buchungen,
  Löschblockade, Export/Import-Roundtrip (v2 inkl. Flur-`points`), **V1-Import-
  Kompatibilität**, Import-Validierung.
- `test_regression_0161.py` – Korrekturen 0.16.1 und Zugriffsgrenzen einzelner Adminrechte.
- `test_regression_0170.py` – Korrekturen 0.17.0 und Lücken aus einem Mutationstest.
- `test_regression_0180.py` – Korrekturen 0.18.0 (Fehlermeldungen, Mail-Zertifikat).
- `test_anwesenheit.py` – Sichtbarkeit der Anwesenheitsliste je Stufe.
- `test_regression_0200.py` – Buchungsübersicht, Prüfung überschnittener Zimmerwände, Aufzug.
- `test_runden_0210.py` – Korrekturen 0.21.0 (Import, veraltete Formulare, Anwesenheit).
- `browser/test_runden_0210.py` – dieselbe Version in der Oberfläche.
- `browser/test_editor_zufall.py` – zufällige Editor-Abläufe (`ZUFALL=von-bis`, Standard 1–6).
- `test_buchungsserien.py` – Serien (Recht, Vorschau, Feiertage, Storno), Kalenderdatei und -Abo, Auslastung.
- `test_standorte.py` – Land, Region und Zeitzone je Standort; `test_sprache.py` – Sprachdateien und Sprachwahl;
  `test_directory_config.py` – Einstellungen der Verzeichnisanbindung.
- `test_modell.py` – zufällige Buchungsabläufe gegen ein Referenzmodell (`MODELL_SEED`, `MODELL_SCHRITTE`).
- `test_zz_client_ip.py` – gefälschte IP-Header umgehen die Anmeldesperre nicht (läuft zuletzt).
- `jobs_check.py` – Hintergrundjobs mit gestellter Uhr, läuft im Backend-Container.
- `upgrade.sh`/`upgrade_check.py` – Upgrade einer 0.15.2-Installation mit Daten.
- `auth_race_check.py` – Wettläufe bei Anmeldung und Passwort, läuft im Backend-Container.
- `i18n_check.py` – Sprachdateien gegen den Code, ohne laufende Anwendung.
- `test_extras.py` – Standorte und Stockwerke, Anwesenheit, Feiertage, feste Plätze, Besprechungstische,
  Einstellungs-Export/-Import, Feedback; `test_regression_fuzz.py` – unspeicherbare Zeichen, Wettläufe, Randwerte.
- `browser/` – die Oberfläche in Chromium (Playwright): Buchen, Serien, Standorte, Konto, Handy, alle Seiten,
  Übersetzungen, Barrierefreiheit (axe-core) und der Raumeditor (`test_editor*.py`, `test_ausrichten.py`, `test_einrasten.py`).
- `integration/` – LDAP gegen OpenLDAP, Anmeldung gegen Samba-AD, Kerberos-SSO mit echten Tickets.
- `test_free_rooms.py` – Liste freier Zimmer: Grundfunktion, Stundenfenster,
  Bool-/Zahlen-Filter, unbekannter Filter → 422.
- `test_misc.py` – Markdown-Viewer (**rollenbasiert**: Benutzerhandbuch für alle,
  Adminhandbuch nur für Admins), statische Seiten, Security-Header,
  SQL-Injection-/XSS-Versuche, deaktivierte OpenAPI-Doku.

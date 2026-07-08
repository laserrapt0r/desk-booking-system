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
- **db**: PostgreSQL 16 (Volume `dbdata`); Datei-Uploads (Keytab, Mail-Zertifikat) im
  Volume `appdata` (`/data`).

## 2. Verzeichnisstruktur

```
raumbuchungssystem/
├── docker-compose.yml        # Orchestrierung der drei Container
├── .env / .env.example       # Secrets (DB-Passwort, Secret-Key, Admin-Startpasswort)
├── README.md
├── docs/                     # Anforderungen, User Stories, Anleitung, diese Referenz
├── .github/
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
│       ├── deps.py           # FastAPI-Dependencies (Auth, Berechtigungen)
│       ├── settings_service.py # Key-Value-Systemeinstellungen inkl. Defaults
│       ├── seed.py           # Erstbefüllung (Rollen, Admin, Parameter, 2 Gänge)
│       ├── ldap_auth.py      # AD/LDAP: Login, Suche, Gruppen→Rollen-Mapping
│       ├── kerberos_auth.py  # SPNEGO/Negotiate (Kerberos-SSO)
│       ├── mailer.py         # SMTP inkl. Client-Zertifikat
│       ├── scheduler.py      # Hintergrundjobs (Mails, Auto-Anwesenheit, Löschfristen)
│       ├── roomio.py         # JSON-Export/-Import der Raumkonfiguration
│       └── routers/
│           ├── auth.py       # Login/Logout/SSO, /api/me, Passwortänderung
│           ├── rooms.py      # Räume & Verfügbarkeit (Buchungsansicht)
│           ├── bookings.py   # Buchungen, Meine Buchungen, Nutzersuche
│           ├── help.py       # Markdown-Viewer-API
│           └── admin.py      # gesamte Administrations-API
├── frontend/
│   ├── Dockerfile            # nginx:1.27-alpine
│   ├── nginx.conf            # Proxy, CSP & Security-Header
│   └── public/
│       ├── index.html            # Buchungsseite (Raumplan + Liste)
│       ├── login.html / meine-buchungen.html / hilfe.html / profil.html
│       ├── admin/                # Admin-Seiten (index, benutzer, rollen, standorte,
│       │                         #  raeume, buchungen, editor, parameter, objektmasse,
│       │                         #  einstellungen, ldap, mail, fehlermeldungen)
│       ├── css/app.css           # zentrales Stylesheet (responsive, barrierefrei)
│       └── js/                   # ES-Module (siehe Abschnitt 6)
└── tests/                    # pytest-E2E-Suite (87 Tests), siehe tests/README.md
```

---

## 3. Backend-Module

### 3.1 `config.py`
Konstanten: `APP_NAME`, `DATABASE_URL`, `SECRET_KEY`, `INITIAL_ADMIN_PASSWORD`,
`DATA_DIR`, `DOCS_DIR`, `SESSION_COOKIE` (= `sdb_session`), `SESSION_LIFETIME_HOURS` (12),
`LOGIN_MAX_FAILURES` (10) / `LOGIN_WINDOW_MINUTES` (15), Pfade `KEYTAB_PATH`,
`MAIL_CERT_PATH`, `MAIL_KEY_PATH`.

### 3.2 `db.py`
- `engine`, `SessionLocal`, deklarative `Base`.
- `get_db()` – FastAPI-Dependency: liefert Session, committet bei Erfolg,
  rollt bei Ausnahmen zurück.

### 3.3 `models.py` (Datenmodell)

| Tabelle | Klasse | Wichtige Felder / Zweck |
|---------|--------|--------------------------|
| `users` | `User` | `username` (unique), `display_name`, `email`, `password_hash` (Argon2, nur lokale Konten), `auth_source` (`local`/`ldap`), `is_active`; Properties `permissions`, `has_perm()`, `has_any_admin_perm()` |
| `roles` | `Role` | `name`, `description`, `is_system` (Systemrollen unlöschbar) |
| `role_permissions` | `RolePermission` | Berechtigungs-Strings je Rolle |
| `user_roles` | – | m:n Benutzer↔Rollen |
| `ad_group_mappings` | `AdGroupMapping` | `group_dn` (DN oder CN) → `role_id` |
| `rooms` | `Room` | `name`, `room_number` (unique), `description`, `layout` (JSONB, s. Abschnitt 7), `draft` (JSONB: unveröffentlichter Editor-Entwurf `{layout, desks, room_params}`), `is_active` |
| `desks` | `Desk` | `room_id`, `name` (unique je Raum), Geometrie `x,y,w,h,rotation`, `color`, `is_active` |
| `parameter_definitions` | `ParameterDefinition` | Katalog: `name`, `applies_to` (`desk`/`room`/`both`), `value_type` (`int`/`bool`/`text`) |
| `parameter_values` | `ParameterValue` | Wert je Definition und Desk **oder** Raum |
| `bookings` | `Booking` | `desk_id`, `user_id` (für wen; NULL bei Externen), `external_name`, `booked_by_id` (wer buchte), `start_at`/`end_at`, `is_full_day`, `status` (`active`/`cancelled`), `reminder_sent`; `booked_for_label()` |
| `settings` | `Setting` | Key-Value (JSON-kodiert) |
| `sessions` | `SessionRecord` | `token_hash` (SHA-256 des Cookies), `csrf_token`, `expires_at` |
| `login_failures` | `LoginFailure` | Fehlversuche je `u:<name>` und `ip:<addr>` |
| `bug_report_comments` | `BugReportComment` | Admin-Kommentare je Fehlermeldung (Verlauf; `report_id` CASCADE, `user_id` SET NULL) |

### 3.4 `security.py`
- `PERMISSIONS` – Berechtigungskatalog:
  `booking.create`, `booking.others`, `admin.rooms`, `admin.users`, `admin.settings`.
- `hash_password()` / `verify_password()` – Argon2id.
- `create_session()` → `(session_token, csrf_token)`; nur der SHA-256-Hash des Tokens
  wird gespeichert. `get_session()`, `destroy_session()`, `cleanup_expired_sessions()`.
- Brute-Force-Schutz: `is_login_blocked()` (≥10 Fehlversuche je Benutzername bzw.
  ≥30 je IP in 15 min), `record_login_failure()` (committet sofort, damit der
  anschließende 401 die Zählung nicht zurückrollt), `clear_login_failures()`.

### 3.5 `deps.py`
- `get_current_session()` – liest Cookie, validiert Session (401 sonst).
- `get_current_user()` – liefert den Benutzer.
- `require_perms(*perms)` – Dependency-Fabrik, prüft Berechtigungen (403 sonst).

### 3.6 `settings_service.py`
- `DEFAULTS` – alle Einstellungsschlüssel mit Standardwerten (siehe Abschnitt 8).
- `SECRET_KEYS` – maskierte Schlüssel (`ldap.bind_password`, `mail.password`).
- `get(db, key)` / `get_all(db)` / `set_value(db, key, value)` (typisiert anhand Default).

### 3.7 `seed.py`
Erstbefüllung bei leerer Datenbank:
- Rollen **Administrator**, **Buchungsverwalter**, **Benutzer** (Systemrollen).
- Admin-Konto `admin` mit `INITIAL_ADMIN_PASSWORD` (Argon2-gehasht).
- Parameter: *Anzahl Bildschirme* (int), *Dockingstation* (bool),
  *Höhenverstellbar* (bool, Desk), *Beamer* (bool, Raum).
- Zwei vorkonfigurierte Gänge **G1/G2** (`_corridor_layout()`): Außenwände, **Flur als
  Polylinie** in der Mitte, **14 Zimmer (7 oben, 7 unten, je 3 m × 4 m)** mit Tür zur
  Flurseite (**ohne Spinde** in der Voreinstellung); die Zimmer enthalten abwechselnd **2 oder
  4 Schreibtische, links und rechts gegenüber** angeordnet (Rotation 90°/270°, 42 Tische
  je Gang). Konstanten: `ZIMMER_W/H`, `GANG_BREITE`, `ZIMMER_JE_REIHE`.

### 3.8 `ldap_auth.py`
- `_server()` / `_service_connection()` – ldap3-Verbindung (LDAPS/StartTLS, Zertifikatsprüfung).
- `test_connection(db, overrides)` – „Verbindung testen" der Admin-UI.
- `authenticate(db, username, password)` – Service-Bind → Benutzersuche
  (Filter mit `{username}`, Injection-sicher via `escape_filter_chars`) → Bind mit
  Nutzer-DN → `upsert_ldap_user()` → `sync_ad_roles()`.
- `_map_roles(db, groups)` – vergleicht Gruppen-DNs **und** CNs (case-insensitiv)
  mit `AdGroupMapping` (ohne Standardrollen-Fallback).
- `sync_ad_roles(db, user, groups, cfg)` – synchronisiert bei der Anmeldung NUR die
  AD-verwalteten Rollen (Merker `users.ad_role_names`): gemappte Rollen werden
  gesetzt/entzogen, **manuell zugewiesene bleiben erhalten**; Standardrolle nur,
  wenn sonst keine Rolle übrig bleibt (zählt als AD-verwaltet).
- `search_users(db, query)` – AD-Suche für „Buchung für andere".
- `fetch_user(db, username)` – Einzelabruf (nach Kerberos-SSO, Fremdbuchung).

### 3.9 `kerberos_auth.py`
- `GSSAPI_AVAILABLE` – Feature-Flag (python-gssapi optional importiert).
- `keytab_present()` / `apply_keytab_env()` – setzt `KRB5_KTNAME` auf die hochgeladene Keytab.
- `accept_negotiate(header, spn)` – SPNEGO-Handshake, liefert `(username, antwort_token)`.

### 3.10 `mailer.py`
- `_ssl_context(cfg)` – lädt optional das Client-Zertifikat (`load_cert_chain`).
- `send_mail(db, to, subject, body)` – SMTP mit `none`/`starttls`/`ssl`,
  Login optional, Client-Zertifikat optional.
- `send_test_mail(db, to)`.

### 3.11 `scheduler.py`
- `start()` / `shutdown()` – APScheduler (Europe/Berlin), Jobs im 60-s-Intervall bzw. per Cron.
- `process_reminders()` – wenn `reminder.enabled` und `mail.enabled`: aktive Buchungen
  mit `start_at` im Vorlauffenster, `reminder_sent = false` → deutsche Erinnerungsmail
  an die E-Mail des Buchungsempfängers, danach `reminder_sent = true` (max. 1 Mail je Buchung).
- `process_auto_presence()` / `cleanup_presence()` – automatische Anwesenheit bzw.
  tägliche Leerung der Anwesenheitsliste (23:59, kein Verlauf).
- `cleanup_old_bookings()` – löscht Buchungen endgültig, deren Ende länger als
  `config.BOOKING_RETENTION_DAYS` (30 Tage) zurückliegt; läuft nachts (02:30) und
  einmal beim Start.

### 3.12 `roomio.py` (JSON-Export/-Import & Geometrie)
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
  Formatkennung `shared-desk-buchung/rooms`, **Version 2**
  (`SUPPORTED_VERSIONS = (1, 2)`).
- `export_rooms(db)` – vollständiger Export (Bereiche, Layouts, Tische, Parameterwerte).
- `import_rooms(db, data)` – validiert, **upsertet** Bereiche per Raumnummer und Tische
  per Name; nicht mehr enthaltene Tische werden deaktiviert; unbekannte Parameter werden
  angelegt. **V1-Kompatibilität:** Layouts ohne Zimmer-Elemente erhalten automatisch ein
  Zimmer um alle Schreibtische. Liefert Statistik-Dict.
- **Geometrie-Validierung** (auch vom Admin-Router genutzt):
  `room_rects(layout)`, `center_in_any_room(layout, x, y, w, h)`,
  `validate_furniture(layout, desks)` – prüft „aktive Tische nur in Zimmern" und
  „keine Überlappung von Einrichtung" (achsenparallele Hüllrechtecke rotierter Objekte,
  `_rotated_aabb`/`_overlaps`).

### 3.13 `main.py`
- `lifespan` – `create_all`, `seed()`, Keytab-Umgebung, Scheduler-Start/-Stop.
- `security_middleware` – ① CSRF: mutierende Methoden benötigen Header `X-CSRF-Token`
  passend zur Session (ausgenommen `/auth/*`); ② Security-Header auf jeder Antwort
  (nosniff, X-Frame-Options, Referrer-Policy, `Cache-Control: no-store`, API-CSP).
- OpenAPI/Swagger deaktiviert (`docs_url=None`, …).
- `GET /api/health` – Statusendpunkt.

---

## 4. API-Referenz (Backend)

Alle Endpunkte liefern JSON; Authentifizierung über Session-Cookie; mutierende Aufrufe
erfordern den Header `X-CSRF-Token`.

### 4.1 Authentifizierung (`routers/auth.py`)

| Methode & Pfad | Berechtigung | Beschreibung |
|---|---|---|
| `GET /auth/methods` | öffentlich | verfügbare Loginverfahren (LDAP/Kerberos) für die Login-Seite |
| `POST /auth/login` | öffentlich | Login lokal, sonst LDAP; 429 bei Brute-Force-Sperre; setzt Session-Cookie (HttpOnly, SameSite=Lax, optional Secure), rotiert Session |
| `POST /auth/logout` | Session | Session serverseitig löschen, Cookie entfernen |
| `GET /auth/sso` | öffentlich | Kerberos-SSO: 401 + `WWW-Authenticate: Negotiate`, nach Handshake Redirect `/` mit Session |
| `GET /api/me` | Session | Benutzer, Berechtigungen, CSRF-Token, UI-relevante Einstellungen |
| `POST /api/me/password` | Session | eigenes Passwort ändern (nur lokale Konten, aktuelles Passwort nötig, min. 10 Zeichen) |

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
| `POST /api/bookings` | `booking.create` | Tages- oder Stundenbuchung; validiert Modus-Erlaubnis, Zeitfenster, Horizont, Vergangenheit, **Tageslimits** (`booking.limit_self_per_day` je Ziel-Person, `booking.limit_others_per_day` je buchender Person für interne+externe Fremdbuchungen; 0 = unbegrenzt → 422); `for_username`/`external_name` nur mit `booking.others`; Konfliktprüfung mit `SELECT … FOR UPDATE` (409) |
| `GET /api/bookings/mine?include_past=` | Session | eigene + von mir angelegte Buchungen; Vergangenheit nur bei aktivierter Historie |
| `DELETE /api/bookings/{id}` | Session | stornieren (Empfänger, Bucher oder Admin) |
| `GET /api/users/search?q=` | `booking.others` | Suche lokale + AD-Benutzer für Fremdbuchung |

### 4.4 Hilfe (`routers/help.py`)

| Methode & Pfad | Beschreibung |
|---|---|
| `GET /api/help/docs` | verfügbare Dokumente, **dreistufig rollenbasiert** (Whitelist verhindert Path Traversal): Stufe `user` = `benutzerhandbuch` (alle); Stufe `admin` = `adminhandbuch`, `features`, `changelog` (jede admin.*-Berechtigung, auch Fachadmins); Stufe `fulladmin` = `anforderungen`, `userstories`, `quellcode` (nur Volladministratoren mit allen admin.*-Rechten, `User.has_all_admin_perms()`) |
| `GET /api/help/docs/{key}` | Markdown → HTML gerendert (Extensions: tables, fenced_code, toc); nicht sichtbare Dokumente liefern 404 |

Die technische Betriebsdokumentation (`docs/BETRIEB.md`, u. a. Docker und initiales
Adminpasswort) ist bewusst **nicht** über die Anwendung abrufbar.

### 4.5 Administration (`routers/admin.py`, Präfix `/api/admin`)

| Bereich | Endpunkte | Berechtigung |
|---|---|---|
| Statistik | `GET /stats` | beliebige `admin.*` |
| Benutzer | `GET/POST /users`, `PUT/DELETE /users/{id}` (Anzeigename, E-Mail, Passwort-Reset, Rollen, aktiv; Selbst-Löschung/-Deaktivierung blockiert) | `admin.users` |
| Rollen | `GET/POST /roles`, `PUT/DELETE /roles/{id}` (Berechtigungen validiert; Systemrollen unlöschbar) | `admin.users` |
| AD-Mapping | `GET/POST /ad-mappings`, `DELETE /ad-mappings/{id}` | `admin.users` |
| Räume | `GET/POST /rooms`, `GET/PUT/DELETE /rooms/{id}` (Löschen blockiert bei zukünftigen Buchungen), `PUT /rooms/{id}/layout` (**Veröffentlichen**: Layoutelemente, Tische anlegen/ändern/entfernen – mit Buchungen nur deaktivieren bzw. nach Rückfrage `BESTAETIGUNG_ERFORDERLICH` löschen, Parameterwerte, Raumparameter; **Platzierungsvalidierung** über `roomio.validate_furniture` → 422 bei Tischen außerhalb von Zimmern oder Überlappungen; löscht einen gespeicherten Entwurf), `PUT/DELETE /rooms/{id}/draft` (**Entwurf** speichern/verwerfen – unveröffentlicht, unter „Buchen" nicht sichtbar), `POST /rooms/{id}/apply-room-text-styles` (Standard-Schriftbild `editor.room_text_styles` auf alle Zimmer des Bereichs anwenden, inkl. Entwurf) | `admin.rooms` |
| Parameter | `GET/POST /parameters`, `DELETE /parameters/{id}` | `admin.settings` |
| Einstellungen | `GET /settings` (Geheimnisse maskiert + `.is_set`-Flags, Keytab-/Zertifikatsstatus), `PUT /settings` (partiell; leeres Passwort = unverändert) | `admin.settings` |
| LDAP | `POST /ldap/test` (mit ungespeicherten Formularwerten testbar) | `admin.settings` |
| Kerberos | `POST/DELETE /kerberos/keytab` (Upload nach `/data`, chmod 600) | `admin.settings` |
| Mail | `POST/DELETE /mail/cert` (PEM-Zertifikat+Key), `POST /mail/test` | `admin.settings` |
| Export/Import | `GET /export` (Download `raumkonfiguration.json`), `POST /import` (Datei-Upload, max. 10 MB) | `admin.rooms` |

---

## 5. Frontend: nginx (`frontend/nginx.conf`)

- `location /api/`, `/auth/` → `proxy_pass http://backend:8000` (inkl. `X-Forwarded-For`,
  Negotiate-Header werden durchgereicht).
- Security-Header + strikte CSP (`default-src 'self'`, kein Inline-Script/Style,
  `frame-ancestors 'none'`).
- `client_max_body_size 12m` (Import/Uploads).

## 6. Frontend: JavaScript-Module (`frontend/public/js/`)

| Modul | Zweck / wichtigste Funktionen |
|---|---|
| `api.js` | `api(path, opts)` – fetch-Wrapper: JSON, automatischer `X-CSRF-Token`, `ApiError`; `fetchMe()`, `requireSession()` (Redirect zur Login-Seite mit `next`-Parameter, nur relative Ziele), `clearMe()` |
| `common.js` | `initShell(activeKey)` – Kopfzeile/Navigation/Logout aus `/api/me`; `escapeHtml()`, `showStatus()`/`clearStatus()` (aria-live), Datums-Helfer `fmtDate`, `fmtDateTime`, `todayIso`, `addDaysIso`; `readUploadFile()` liest Upload-Dateien vor dem Absenden ein und übersetzt Sandbox-Lesefehler (Snap/Flatpak-Browser) in eine verständliche Meldung (genutzt vom Mail-Zertifikat- und Keytab-Upload) |
| `login.js` | Login-Formular, neutrale Fehleranzeige, SSO-Button falls Kerberos aktiv, Open-Redirect-Schutz |
| `booking.js` | Buchungsseite: Bereichs-Tabs, **Datumswahl** (nur Datum; Zeitraum erst im Dialog), **zoombarer** SVG-Raumplan (`renderPlan` auf Basis von `plan-render.js`: Zimmer, Flure, Monitore, ↕-Icon; anwählbare Tische fokussierbar mit aria-Label inkl. Ausstattung (feste Plätze und **deaktivierte** nie anwählbar – deaktivierte Tische werden grau mit Status „nicht buchbar" angezeigt –, ganztägig belegte nur bei eigener Buchung – `mine`-Flag), tagesbasierte Zustandsfarben grün/gelb/rot/lila via `deskState` **und** Textstatus; Hover-**Tooltip** mit Buchungen des Tages; **Objekt-Mouseover** mit Typnamen via `elementHoverEnabled`/`attachElementTooltip`, Standard aus `settings.object_hover`), dynamische **Symbol-Legende** (`updateSymbolLegend` – zeigt nur im Plan vorkommende Symbole), Plan-Name als `aria-label` statt SVG-`<title>` (kein nativer Tooltip, der eigene Tooltips überblendet), **Liste alle Schreibtische** (nach Raum gruppiert, aufsteigend nach Raumnummer, Gruppe ohne Zimmernummer zuletzt; Suche nur Schreibtisch/Raum plus Ausstattungsfilter „mind. zwei Bildschirme“/„Dockingstation“/„höhenverstellbar“/„Einzelbüro“/„Beamer im Raum“/„Webcam“, `applyDeskSearch`), Buchungsdialog (`openDialog`) mit **Zeitraum-Wahl** (Ganzer Tag/Zeitspanne, `dialogInterval`), Ausstattung, Tagesbuchungen, Storno, „Buchen für“ (selbst/AD-Suche/extern; Auto-Anwesenheit nur bei „Mich selbst“, Fehlermeldung erlischt nach Benutzerwahl) |
| `mybookings.js` | „Meine Buchungen": Tabelle, Storno mit Bestätigung, Vergangenheits-Toggle (nur bei aktivierter Historie) |
| `help.js` | Markdown-Viewer: Dokument-Tabs, gerendertes HTML vom Backend |
| `profil.js` | Kontodaten, Passwortänderung (nur lokale Konten) |
| `admin-common.js` | `initAdmin(activeKey, requiredPerm)` – Admin-Unternavigation + Zugriffsschutz |
| `admin-dashboard.js` | Kennzahlen-Kacheln (`/api/admin/stats`) |
| `admin-users.js` | Benutzer-CRUD, Rollen-Checkboxen, Passwort-Reset, Edit-Dialog |
| `admin-roles.js` | Rollen-CRUD mit Berechtigungskatalog; AD-Gruppen-Mappings |
| `admin-rooms.js` | Raum-CRUD, Link zum Editor, JSON-Export (Download) und -Import (Upload) |

| `settings-form.js` | generischer Mechanismus: Felder mit `data-key` ↔ `/api/admin/settings` (`fillSettings`, `collectSettings`, `bindSettingsForm`) |
| `admin-settings.js` | Buchungs-/Anzeige-/Sicherheitseinstellungen + **Default-Maße** neuer Editor-Objekte |
| `admin-ldap.js` | LDAP-Formular, „Verbindung testen" (mit ungespeicherten Werten), Keytab-Upload/-Löschung |
| `admin-mail.js` | SMTP-Formular, Client-Zertifikat-Upload, Erinnerungen, Testmail |
| `plan-render.js` | **Gemeinsames SVG-Rendering** für Buchungsplan und Editor: `elementShape()` (Zimmer mit Wänden und frei platzier-/rotierbarem Beschriftungsblock via `roomLabelAnchor()`/`label_x`/`label_y`/`label_rotation`, Gangabschnitt-Vierecke (`corners`) bzw. Altformat-Flur-Polylinie via `corridorPoints()`, Wand, Tür, Fenster, Schrank, **Treppenhaus** mit Stufen und **mittigem Richtungspfeil** (`direction`: hinauf/hinab), **WC-Schilder** (WC Damen/Herren/barrierefrei – vektorisierte Piktogramme in `RESCUE_SIGNS`), **Dusche** (`showerIcon`), **Rettungs-/Brandschutzzeichen** (`rescueSignIcon`/`RESCUE_SIGNS`: eingebettete Vektorgrafiken für Fluchtweg links/rechts – rechts als Vorlage, links gespiegelt –, Erste-Hilfe, Defibrillator und Feuerlöscher F001; Presentation-Attribute statt style wegen strikter CSP), **Aktenvernichter**, **Küchenzeile/Kaffeemaschine/Kühlschrank/Spülmaschine/Wasserspender**, Beschriftung, Zone), `deskVisual()` (Tischplatte, Stuhl, **Monitore** je „Anzahl Bildschirme", **↕-Icon** für Höhenverstellbar ja/nein, **Webcam-Linse** bei Parameter Webcam), `deskFeatureText()` (aria-Texte), `setupZoom()` (+/−/Reset + Strg+Mausrad, 25–400 %) |
| `editor.js` | **Grafischer Raumeditor**: Maßstab 1 m = 100 px (`toM`/`toPx`), Verschieben auf **globalem 1-cm-Raster** (`snap`), Pfeiltasten 10 cm / Shift 1 cm (Delta um den Ansichtswinkel gedreht); **freie Grundfläche** – Kamera-`view` (viewBox) getrennt von der automatisch mit dem Inhalt wachsenden/schrumpfenden Fläche (`contentBBox`/`baseSurface`), **Mausrad-Zoom um den Zeiger** (`zoomAt`, Anzeige-Raum via `displayPoint`/`displaySurface`), **Pan mit mittlerer Maustaste**, „Einpassen" (`fitView`); **drehbare Ansicht** (`worldTransform`-DOMMatrix, `rotateView`, ↺/↻/Zurücksetzen, Gradzahl-Feld; neue Objekte werden passend zum Winkel eingefügt); Objektpalette (Zimmer, Schreibtisch, Gangabschnitt, Wand, Tür, Fenster, Schrank, Spind, Büromittelschrank, Kopierer, Server, Treppenhaus, Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank, Spülmaschine, WC Damen/Herren/barrierefrei, Dusche, Fluchtweg links/rechts, Viko-System, Tischkicker, Aktenvernichter, Sicherheits-Icons, Beschriftung, Zone) mit **Default-Maßen aus der Administration** (`typeDefaults`), Einfügen auch per **Kontextmenü an der Klickposition**; **Drag & Drop** (`enableMoveDrag` – ungültige Position rot markiert und beim Loslassen zurückgesetzt); **Bündig-Magnet** für Wände und Gangabschnitte (`flushSnapTargets`/`flushSnapDelta`: Ecke-an-Ecke bevorzugt, T-Stöße; Ziele: Wände, Gangkanten, Zimmerwände; Fangradius zoom-abhängig via `snapToleranceWorld`; Gänge und Wände docken aneinander an der **Wand-Außenkante** an – `flushSnapTargets(…, "outline")`/`wallOutlineCorners`, in `wallSnapDelta` getrennte Kandidaten Mittellinie/Umriss –, Wände untereinander an der Mittellinie; Zimmer im „outline"-Modus über den **sichtbaren Außenrand des Wandstrichs** (`roomOuterCorners`: Umriss + `ROOM_WALL_STROKE`/2, Ecken gemitert); **Zimmer-Magnet** `roomSnapDelta` (an Zimmer/Wände über den Umriss – Wandstriche überlagern sich –, an Gangkanten über den eigenen Außenrand `outerOutline`); je Ziel-Segment schlägt eine nahe Ecke den eigenen Linien-Treffer, segmentübergreifend gilt `snapRank` (sehr nahe Ecken gewinnen immer, sonst Distanz); **Umkehr-Regel** legt Ziel-Ecken auf die eigene Fläche), Gang-**Kantengriffe** legen die Kante exakt durch nahe Ecken bzw. an Ziellinien (bewegungsparallele Linien ausgenommen); **Umschalt-Taste = Magnet aus** (alle Magnet-Pfade – Verschieben, Gang-/Zimmer-Ecken und -Kanten, Tür-/Fenster-Andocken – prüfen `evt.shiftKey`/`magnetOff`; nur das 1-cm-Raster bleibt; Umschalt+Klick ohne Bewegung toggelt die Mehrfachauswahl erst beim Loslassen – `shiftClick`/`shiftMoved` in `enableMoveDrag`); Browser-Testfälle unter `tests/browser/snap_tests.py`; **Live-Grad-Anzeige** beim Drehen (`showRotateIndicator`/`hideRotateIndicator`, `#rotate-indicator`); **Türen/Fenster docken an Wände** (`nearestWallSegment`/`snapOpeningToWall`: Wanddicke, parallel, deckend); **Rotationsgriff** (15°-Schritte; Shift/Strg = gradgenau) und **Größen-Ziehgriff** (an der echten rotierten Objektecke; mit **Shift** bleibt das Seitenverhältnis erhalten – die stärker gezogene Achse führt; Wände stattdessen mit **getrennten Griffen für Länge und Breite** am Wandende bzw. an der Langseite) an der Auswahl (`renderHandles`), SVG-Auswahlrahmen `.sel-outline` in der Weltebene; **Zimmer-Wandgriffe** für alle Formen (Kante senkrecht verschieben, `dragRoomEdge`), Klick auf Wand öffnet **Inline-Längenfeld** (`showWallEditor`/`applyWallLength` – letzte Wand schließt und ergibt sich), **Eckwinkel-Fensterchen** am Eckgriff-Hover (`showCornerEditor`/`#corner-editor`; `cornerInteriorAngle`/`polygonWinding` messen den Innenwinkel, `applyCornerAngle` dreht die auslaufende Wand samt Folge-Ecken starr um die Ecke – Wandlängen bleiben, die schließende Wand gleicht aus; feste Winkel in `corner_angles` je Ecken-Index, nach Ecken-/Wand-Zügen via `applyFixedCornerAngles` wiederhergestellt, Indizes wandern beim Einfügen/Entfernen von Ecken mit (`shiftCornerAngles`), feste Ecken violett markiert `.fixed-angle`, „Automatisch" löst die Vorgabe), **Eckpunkte** per Rechtsklick hinzufügen/entfernen (min. 3, immer geschlossen); **Zimmer-Beschriftung** frei verschiebbar (gelber Griff, `label_x/y`, wandert via `shiftRoomLabel` mit); **Objekt-Beschriftungen** von Büromittelschrank/Spind (`FREE_LABEL_TYPES`) nur bei eingegebenem Text, frei verschieb- und drehbar (`elementLabelAnchor`, Griffe im Handle-Layer, Objekt-Rotation wird beim Rendern neutralisiert); **Flur-Eckpunktgriffe** (`dragCorridorCorner` – magnetisch auf Ecken anderer Gangabschnitte, dann bündig via `flushSnapDelta` an Wand-Enden/-Linien und Zimmerwänden, sonst achsweise; + Eckpunkt hinzufügen/entfernen); **Platzierungsregeln** clientseitig gespiegelt (`centerInAnyRoom`, `overlapsOther` mit Ausnahme des Originals – exakte Prüfung gedrehter Rechtecke via `rotatedRectsOverlap`/SAT nach Hüllrechteck-Grobtest, Ungültig-Rahmen als gedrehtes Polygon –, `placementValid`); **Mehrfachauswahl** per Strg+Klick (`multiSelection`/`toggleMultiSelect`; gemeinsames Verschieben via `positionSnapshot`/`applySnapshotDelta`/`applyMultiDelta` mit Ganz-oder-gar-nicht-Validierung, Panel ausgegraut, Umrisse via `drawSelOutline`); **Entf-Taste** (`deleteSelected`, löscht die gesamte Mehrfachauswahl) und **Undo** (Snapshot-Stack `pushUndo`/`undo`, Strg+Z, max. 60 Schritte); Eigenschaften-Panel in Metern inkl. Farbe und Ausstattungsparametern (Textfelder mit **Live-Übernahme** je Tastendruck – ein Undo-Schritt je Bearbeitung; `flushPendingPropEdit` wendet offene Eingaben beim Objektwechsel an); **Entwurfs-Workflow**: „Entwurf speichern" → `PUT /rooms/{id}/draft`, „Entwurf veröffentlichen" → `PUT /rooms/{id}/layout` (`normalizeForSave` in positive Koordinaten), „Letzten Entwurf wiederherstellen", „Verwerfen und zurück zur Bereichsliste" |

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
  zone | server | copier | supply_cabinet | fire_extinguisher | defibrillator | first_aid`.
  Einrichtung mit Überlappungsprüfung: `cabinet, locker, server, copier, supply_cabinet`
  (`FURNITURE_ELEMENT_TYPES`); die Sicherheits-Icons (Feuerlöscher, Defi, Erste-Hilfe)
  sind wandmontiert und ausgenommen.
- Zimmer-Elemente können über `points` (≥ 3 Eckpunkte) eine **freie Form (z. B. Trapez)**
  haben; `x/y/w/h` führen dann das Hüllrechteck. Backend: `_point_in_polygon`
  (Ray-Casting) in `center_in_any_room`; Frontend: `roomPolygon()`/`roomArea()`
  (Shoelace) in `plan-render.js`, Eckgriffe mit Snapping (`dragRoomCorner`,
  `wallSnapCandidates`: Nachbarecken = 90°-Snap, Wände anderer Zimmer, Gangkanten
  = Mittellinie ± halbe Gangbreite) in `editor.js`.
- Zimmer-Elemente besitzen zusätzlich die Felder `beamer: bool`,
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

## 8. Einstellungsschlüssel (`settings_service.DEFAULTS`)

| Schlüssel | Default | Bedeutung |
|---|---|---|
| `app.name` | „Shared-Desk-Buchung" | Anzeigename der Anwendung |
| `booking.horizon_days` | 28 | Buchungshorizont in Tagen |
| `booking.allow_hourly` / `allow_daily` | true / true | erlaubte Buchungsarten |
| `booking.day_start` / `day_end` | 6 / 20 | Buchungszeitfenster (Stunden) |
| `booking.show_booker` | true | Buchernamen anzeigen |
| `booking.limit_self_per_day` | 1 | Tageslimit eigene Buchungen je Person (0 = unbegrenzt) |
| `booking.limit_others_per_day` | 6 | Tageslimit Buchungen für andere (intern+extern) je buchender Person (0 = unbegrenzt) |
| `booking.history_enabled` | false | Vergangenheitsansicht |
| `security.cookie_secure` | false | Secure-Flag des Session-Cookies (HTTPS) |
| `ldap.enabled`, `ldap.host`, `ldap.port`, `ldap.use_ssl`, `ldap.use_starttls`, `ldap.verify_cert`, `ldap.bind_dn`, `ldap.bind_password`*, `ldap.base_dn`, `ldap.user_filter`, `ldap.attr_uuid`, `ldap.attr_upn`, `ldap.attr_display_name`, `ldap.attr_first_name`, `ldap.attr_last_name`, `ldap.attr_email`, `ldap.attr_groups`, `ldap.default_role` | – | AD-Anbindung (* = maskiert); `user_filter`-Default akzeptiert **UPN oder sAMAccountName** |
| `kerberos.enabled`, `kerberos.service_principal` | false, "" | SSO (Keytab als Datei-Upload) |
| `mail.enabled`, `mail.host`, `mail.port`, `mail.security`, `mail.username`, `mail.password`*, `mail.from`, `mail.use_client_cert` | – | SMTP (* = maskiert) |
| `reminder.enabled`, `reminder.lead_hours` | false, 24 | Erinnerungsmails |
| `editor.object_sizes` | je Objekttyp `{w, h}` in cm | Default-Maße neuer Editor-Objekte (Administration „Objekte") |
| `editor.object_hover` | je Objekttyp bool | Mouseover-Standard je Objekttyp im Buchungsplan |
| `editor.label_style` | Größe 14, schwarz | Standard-Schriftbild des Objekts „Beschriftung" |
| `editor.room_text_styles` | name/number/area | Standard-Schriftbild der Zimmer-Textausgaben |

## 9. Sicherheitsmechanismen (Implementierungsorte)

| Maßnahme | Ort |
|---|---|
| SQL-Injection-Schutz | durchgängig SQLAlchemy-ORM/parametrisierte Queries (`models.py`, alle Router) |
| LDAP-Injection-Schutz | `ldap3.utils.conv.escape_filter_chars` (`ldap_auth.py`) |
| XSS-Schutz | Frontend: `escapeHtml()`/`textContent`; strikte CSP ohne Inline-Skripte (`nginx.conf`, `main.py`) |
| CSRF | sessiongebundener Token, Pflicht-Header für Mutationen (`main.py::security_middleware`, `api.js`) |
| Cookie-Sicherheit | HttpOnly, SameSite=Lax, optional Secure; nur Token-Hash in DB (`security.py`, `auth.py`) |
| Session-Fixation | neues Token bei jedem Login (`create_session`) |
| Brute-Force | Sperrlogik je Benutzer/IP (`security.py`), neutrale Fehlermeldungen |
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
`auto_presence_done`). Bestands-DBs werden per `main.run_migrations()`
(`ADD COLUMN IF NOT EXISTS`) nachgezogen.

**Neue Module/Jobs**: `holidays.py` (Gauß-Osterformel; bundesweite + bayerische
Feiertage inkl. Mariä Himmelfahrt und Augsburger Friedensfest); Scheduler-Jobs
`process_auto_presence` (minütlich, setzt Anwesenheit ab konfigurierter Uhrzeit des
Buchungstags, max. 1× je Buchung) und `cleanup_presence` (täglich 23:59 – leert die
Liste vollständig, kein Verlauf).

**Neue Endpunkte** (`routers/extras.py`, Session): `GET /api/holidays`,
`GET|POST /api/presence` (POST validiert eine angegebene Raumnummer gegen die
vergebenen Zimmer-Raumnummern → 422 mit Fehlermeldung bei unbekannter Nummer;
leer = ohne Raumangabe), `GET /api/room-numbers` (sortierte Liste der vergebenen
Zimmer-Raumnummern, speist das Autocomplete-`datalist` der Anwesenheitsbuchung;
UI zeigt zustandsabhängig nur die passende Schaltfläche an), `GET|POST /api/features`,
`POST|DELETE /api/features/{id}/vote`, `POST /api/bugreports` (multipart, max.
5 Bilder à 5 MB), `GET /api/bugreports/mine` (inkl. `description`/`steps`/`comments`
für die aufklappbaren Meldungszeilen der Feedback-Seite; Kommentare stammen von
`POST /api/admin/bugreports/{id}/comments`). — `routers/auth.py`: `POST /auth/password-reset/request`
(immer generische Antwort) und `/confirm`; Login/Me liefern `must_change_password`;
`deps.get_current_user` blockiert bei gesetztem Flag alle Pfade außer
`/api/me` + `/api/me/password` (403 `PASSWORT_AENDERN`, Frontend leitet zur Profilseite).
— `routers/admin.py`: CRUD `locations`/`floors` (inkl. Sortierung), Räume mit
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
`booking.js`; Auto-Anwesenheits-Option im Buchungsdialog; `feedback.html/js`
(Wünsche mit 👍-Toggle, Fehlermeldung mit Screenshots), `passwort-reset.html/js`,
`admin/standorte.html` (+`admin-standorte.js`), `admin/fehlermeldungen.html`
(+`admin-bugs.js`); Editor: neue Objektpalette (Besprechungstisch, Büromittelschrank,
Kopierer, Server, Feuerlöscher, Defi, Erste-Hilfe), Zimmer-Beamer-Checkbox, Feld
„Fest zugewiesen an" mit Suchvorschlägen, Lösch-Warn-Dialog; `api.js` behandelt
403 `PASSWORT_AENDERN`.

**Version 0.3** (`migrations.py`-Eintrag `0.3`): entfernt den Bereichsparameter
`Beamer` (`DELETE FROM parameter_definitions WHERE name='Beamer' AND applies_to='room'`).
Weitere Änderungen: **Buchungsplan** nutzt eine viewBox-Kamera mit Pan (Ziehen auf der
`pan-surface`, Hand-Cursor) und Zoom (`booking.js`: `planView`, `startPlanPan`,
`zoomPlanAt`, `centerPlanOnZimmer`); „Zum Raumplan" zentriert über `zimmerContaining`
(Punkt-in-Polygon). Anwesenheit ohne Zeitstempel; eigene Autocomplete-Liste
(`setupRoomAutocomplete`, Quelle `GET /api/room-numbers`); Buttons zustandsabhängig
(globaler CSS-Fix `[hidden]{display:none!important}`, da `button{display:inline-flex}`
das `hidden`-Attribut überschrieb). Filter: `FILTER_LABELS`
(„Schreibtisch höhenverstellbar"), „Anzahl Bildschirme" als Checkbox (`=2`). Editor:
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
zurücksetzen"); `editor.js::typeDefaults` liest daraus. **Editor-Pan**: `startPan()`
für mittlere Maustaste (überall) und linke Maustaste auf freier Fläche
(`.pan-surface`, Cursor `grab`/`grabbing`); Flur-Ecken `stroke-linejoin="miter"` (Winkel
statt Bogen). Seed ohne Spinde.

**Versionierung** (`config.APP_VERSION`, `migrations.py`): Schema-Version in
Tabelle `schema_info`; `run_upgrades()` führt beim Start alle Migrationen aus, deren
Version neuer als die gespeicherte ist (idempotente Statements, Bestands-DBs ohne
Eintrag = Version „0" → kompletter Upgradepfad). Version sichtbar in Fußzeile
(`/api/me → app_version`) und `/api/health`; Changelog: `docs/CHANGELOG.md`
(im Hilfe-Viewer für Admins).

**Build-Aktualität**: Backend-Dockerfile führt `apt-get upgrade` aus und installiert
Python-Pakete mit `~=`-Bereichen (`pip install --upgrade`); Frontend nutzt den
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
- `test_rooms.py` – Bereichs-CRUD, vorkonfigurierte Gänge (14 Zimmer, Flur-Polylinie,
  Türen, 28 Tische, gegenüberliegende Platzierung), Editor-Speichern (Farben, Drehung,
  neue Tische, Parameterwerte, doppelte Namen), **Platzierungsregeln** (Tisch außerhalb
  eines Zimmers und Überlappungen → 422), Deaktivieren statt Löschen bei Buchungen,
  Löschblockade, Export/Import-Roundtrip (v2 inkl. Flur-`points`), **V1-Import-
  Kompatibilität**, Import-Validierung.
- `test_free_rooms.py` – Liste freier Zimmer: Grundfunktion, Stundenfenster,
  Bool-/Zahlen-Filter, unbekannter Filter → 422.
- `test_misc.py` – Markdown-Viewer (**rollenbasiert**: Benutzerhandbuch für alle,
  Adminhandbuch nur für Admins), statische Seiten, Security-Header,
  SQL-Injection-/XSS-Versuche, deaktivierte OpenAPI-Doku.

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
  Hintergrundjob für Erinnerungsmails.
- **db**: PostgreSQL 16 (Volume `dbdata`); Datei-Uploads (Keytab, Mail-Zertifikat) im
  Volume `appdata` (`/data`).

## 2. Verzeichnisstruktur

```
raumbuchungssystem/
├── docker-compose.yml        # Orchestrierung der drei Container
├── .env / .env.example       # Secrets (DB-Passwort, Secret-Key, Admin-Startpasswort)
├── README.md
├── docs/                     # Anforderungen, User Stories, Anleitung, diese Referenz
├── backend/
│   ├── Dockerfile            # python:3.12-slim + krb5 (für Kerberos-SSO)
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
│       ├── scheduler.py      # APScheduler-Job für Erinnerungsmails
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
│       ├── admin/                # Admin-Seiten (index, benutzer, rollen, raeume,
│       │                         #  editor, parameter, einstellungen, ldap, mail)
│       ├── css/app.css           # zentrales Stylesheet (responsive, barrierefrei)
│       └── js/                   # ES-Module (siehe Abschnitt 6)
└── tests/                    # pytest-E2E-Suite (50 Tests), siehe tests/README.md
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
| `rooms` | `Room` | `name`, `room_number` (unique), `description`, `layout` (JSONB, s. Abschnitt 7), `is_active` |
| `desks` | `Desk` | `room_id`, `name` (unique je Raum), Geometrie `x,y,w,h,rotation`, `color`, `is_active` |
| `parameter_definitions` | `ParameterDefinition` | Katalog: `name`, `applies_to` (`desk`/`room`/`both`), `value_type` (`int`/`bool`/`text`) |
| `parameter_values` | `ParameterValue` | Wert je Definition und Desk **oder** Raum |
| `bookings` | `Booking` | `desk_id`, `user_id` (für wen; NULL bei Externen), `external_name`, `booked_by_id` (wer buchte), `start_at`/`end_at`, `is_full_day`, `status` (`active`/`cancelled`), `reminder_sent`; `booked_for_label()` |
| `settings` | `Setting` | Key-Value (JSON-kodiert) |
| `sessions` | `SessionRecord` | `token_hash` (SHA-256 des Cookies), `csrf_token`, `expires_at` |
| `login_failures` | `LoginFailure` | Fehlversuche je `u:<name>` und `ip:<addr>` |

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
- Zwei vorkonfigurierte Gänge **G1/G2** (`_corridor_layout()`): Außenwände, Gang-Zone,
  Tür, 2 Fenster, 2 Schränke, je 8 Schreibtische mit Parameterwerten.

### 3.8 `ldap_auth.py`
- `_server()` / `_service_connection()` – ldap3-Verbindung (LDAPS/StartTLS, Zertifikatsprüfung).
- `test_connection(db, overrides)` – „Verbindung testen" der Admin-UI.
- `authenticate(db, username, password)` – Service-Bind → Benutzersuche
  (Filter mit `{username}`, Injection-sicher via `escape_filter_chars`) → Bind mit
  Nutzer-DN → Gruppen lesen → `_map_roles()` → `upsert_ldap_user()`.
- `_map_roles(db, groups, cfg)` – vergleicht Gruppen-DNs **und** CNs (case-insensitiv)
  mit `AdGroupMapping`; Fallback: konfigurierte Standardrolle.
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
- `start()` / `shutdown()` – APScheduler (Europe/Berlin), Job im 60-s-Intervall.
- `process_reminders()` – wenn `reminder.enabled` und `mail.enabled`: aktive Buchungen
  mit `start_at` im Vorlauffenster, `reminder_sent = false` → deutsche Erinnerungsmail
  an die E-Mail des Buchungsempfängers, danach `reminder_sent = true` (max. 1 Mail je Buchung).

### 3.12 `roomio.py` (JSON-Export/-Import)
- Pydantic-Schemata: `ExportFile` → `ExportRoom` → `ExportLayout`/`ExportElement`/`ExportDesk`,
  `ExportParameter`. Formatkennung `shared-desk-buchung/rooms`, Version `1`.
- `export_rooms(db)` – vollständiger Export (Räume, Layouts, Tische, Parameterwerte).
- `import_rooms(db, data)` – validiert, **upsertet** Räume per Raumnummer und Tische per
  Name; nicht mehr enthaltene Tische werden deaktiviert (Buchungshistorie bleibt);
  unbekannte Parameter werden angelegt. Liefert Statistik-Dict.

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
| `GET /api/rooms` | Session | aktive Räume inkl. Layout, aktiver Tische und Parameter |
| `GET /api/availability?date=&room_id=` | Session | Buchungen je Tisch für einen Tag; respektiert Horizont, `history_enabled` (Vergangenheit) und `show_booker` (Namen); markiert `mine`/`can_cancel` |

### 4.3 Buchungen (`routers/bookings.py`)

| Methode & Pfad | Berechtigung | Beschreibung |
|---|---|---|
| `POST /api/bookings` | `booking.create` | Tages- oder Stundenbuchung; validiert Modus-Erlaubnis, Zeitfenster, Horizont, Vergangenheit; `for_username`/`external_name` nur mit `booking.others`; Konfliktprüfung mit `SELECT … FOR UPDATE` (409) |
| `GET /api/bookings/mine?include_past=` | Session | eigene + von mir angelegte Buchungen; Vergangenheit nur bei aktivierter Historie |
| `DELETE /api/bookings/{id}` | Session | stornieren (Empfänger, Bucher oder Admin) |
| `GET /api/users/search?q=` | `booking.others` | Suche lokale + AD-Benutzer für Fremdbuchung |

### 4.4 Hilfe (`routers/help.py`)

| Methode & Pfad | Beschreibung |
|---|---|
| `GET /api/help/docs` | verfügbare Dokumente (Whitelist: anleitung, anforderungen, userstories, quellcode) |
| `GET /api/help/docs/{key}` | Markdown → HTML gerendert (Extensions: tables, fenced_code, toc) |

### 4.5 Administration (`routers/admin.py`, Präfix `/api/admin`)

| Bereich | Endpunkte | Berechtigung |
|---|---|---|
| Statistik | `GET /stats` | beliebige `admin.*` |
| Benutzer | `GET/POST /users`, `PUT/DELETE /users/{id}` (Anzeigename, E-Mail, Passwort-Reset, Rollen, aktiv; Selbst-Löschung/-Deaktivierung blockiert) | `admin.users` |
| Rollen | `GET/POST /roles`, `PUT/DELETE /roles/{id}` (Berechtigungen validiert; Systemrollen unlöschbar) | `admin.users` |
| AD-Mapping | `GET/POST /ad-mappings`, `DELETE /ad-mappings/{id}` | `admin.users` |
| Räume | `GET/POST /rooms`, `GET/PUT/DELETE /rooms/{id}` (Löschen blockiert bei zukünftigen Buchungen), `PUT /rooms/{id}/layout` (Editor-Speichern: Layoutelemente, Tische anlegen/ändern/entfernen – mit Buchungen nur deaktivieren, Parameterwerte, Raumparameter) | `admin.rooms` |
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
| `common.js` | `initShell(activeKey)` – Kopfzeile/Navigation/Logout aus `/api/me`; `escapeHtml()`, `showStatus()`/`clearStatus()` (aria-live), Datums-Helfer `fmtDate`, `fmtDateTime`, `todayIso`, `addDaysIso` |
| `login.js` | Login-Formular, neutrale Fehleranzeige, SSO-Button falls Kerberos aktiv, Open-Redirect-Schutz |
| `booking.js` | Buchungsseite: Raum-Tabs, Datums-/Moduswahl (Tag/Stunden), SVG-Raumplan (`renderPlan`, fokussierbare Tische mit `role="button"`/aria-label, Zustandsfarben **und** Textstatus), Listenansicht, Buchungsdialog (`openDialog`) mit Ausstattung, Tagesbuchungen, Storno, „Buchen für" (selbst/AD-Suche/extern) |
| `mybookings.js` | „Meine Buchungen": Tabelle, Storno mit Bestätigung, Vergangenheits-Toggle (nur bei aktivierter Historie) |
| `help.js` | Markdown-Viewer: Dokument-Tabs, gerendertes HTML vom Backend |
| `profil.js` | Kontodaten, Passwortänderung (nur lokale Konten) |
| `admin-common.js` | `initAdmin(activeKey, requiredPerm)` – Admin-Unternavigation + Zugriffsschutz |
| `admin-dashboard.js` | Kennzahlen-Kacheln (`/api/admin/stats`) |
| `admin-users.js` | Benutzer-CRUD, Rollen-Checkboxen, Passwort-Reset, Edit-Dialog |
| `admin-roles.js` | Rollen-CRUD mit Berechtigungskatalog; AD-Gruppen-Mappings |
| `admin-rooms.js` | Raum-CRUD, Link zum Editor, JSON-Export (Download) und -Import (Upload) |
| `admin-params.js` | Parameterkatalog (anlegen/löschen) |
| `settings-form.js` | generischer Mechanismus: Felder mit `data-key` ↔ `/api/admin/settings` (`fillSettings`, `collectSettings`, `bindSettingsForm`) |
| `admin-settings.js` | Buchungs-/Anzeige-/Sicherheitseinstellungen |
| `admin-ldap.js` | LDAP-Formular, „Verbindung testen" (mit ungespeicherten Werten), Keytab-Upload/-Löschung |
| `admin-mail.js` | SMTP-Formular, Client-Zertifikat-Upload, Erinnerungen, Testmail |
| `editor.js` | **Grafischer Raumeditor**: Maßstab 1 m = 100 px (`toM`/`toPx`, Raster 10 cm); Objektpalette (Schreibtisch, Wand, Gang, Tür, Fenster, Schrank, Beschriftung) mit Typ-Defaults `TYPE_DEFAULTS`; Drag & Drop (`enableDrag`, Pointer-Events, Begrenzung auf Raumfläche), Tastatursteuerung (Pfeiltasten, Shift = 50 cm); Eigenschaften-Panel (`renderProps`): Position/Größe in Metern, Drehung, **Farbe**, Tischname, Buchbarkeit, Ausstattungsparameter; Raummaße (Länge/Breite in m); Raumparameter; `save()` → `PUT /rooms/{id}/layout`; Warnung bei ungespeicherten Änderungen |

## 7. Layout-JSON (Raumdarstellung)

In `rooms.layout` (und im Export) gespeichert:

```json
{
  "width": 1000,
  "height": 600,
  "elements": [
    { "id": "g1-gang", "type": "corridor", "x": 12, "y": 250, "w": 976, "h": 100,
      "rotation": 0, "text": "Gang", "color": "#e5e7eb" }
  ]
}
```

- Einheiten: Pixel; 100 px ≙ 1 m.
- `type` ∈ `wall | corridor | door | window | label | cabinet | zone`.
- Schreibtische liegen **nicht** im Layout, sondern als eigene Datensätze (`desks`),
  da Buchungen auf sie verweisen.

## 8. Einstellungsschlüssel (`settings_service.DEFAULTS`)

| Schlüssel | Default | Bedeutung |
|---|---|---|
| `booking.horizon_days` | 30 | Buchungshorizont in Tagen |
| `booking.allow_hourly` / `allow_daily` | true / true | erlaubte Buchungsarten |
| `booking.day_start` / `day_end` | 6 / 20 | Buchungszeitfenster (Stunden) |
| `booking.show_booker` | true | Buchernamen anzeigen |
| `booking.history_enabled` | false | Vergangenheitsansicht |
| `security.cookie_secure` | false | Secure-Flag des Session-Cookies (HTTPS) |
| `ldap.enabled`, `ldap.host`, `ldap.port`, `ldap.use_ssl`, `ldap.use_starttls`, `ldap.verify_cert`, `ldap.bind_dn`, `ldap.bind_password`*, `ldap.base_dn`, `ldap.user_filter`, `ldap.attr_username`, `ldap.attr_display_name`, `ldap.attr_email`, `ldap.attr_groups`, `ldap.default_role` | – | AD-Anbindung (* = maskiert) |
| `kerberos.enabled`, `kerberos.service_principal` | false, "" | SSO (Keytab als Datei-Upload) |
| `mail.enabled`, `mail.host`, `mail.port`, `mail.security`, `mail.username`, `mail.password`*, `mail.from`, `mail.use_client_cert` | – | SMTP (* = maskiert) |
| `reminder.enabled`, `reminder.lead_hours` | false, 24 | Erinnerungsmails |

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

## 10. Testsuite (`tests/`)

50 End-to-End-Tests (pytest + requests) gegen das laufende System – Details in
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
  Verfügbarkeitsanzeige, Wirkung der Einstellungen (`history`, `show_booker`, `allow_daily`).
- `test_admin.py` – Zugriffsschutz aller Admin-Endpunkte, Benutzer-/Rollen-/Mapping-/
  Parameter-CRUD inkl. Fehlerfällen, Wirksamkeit von Rollenänderungen,
  Einstellungs-Roundtrip, Maskierung von Geheimnissen, LDAP-/Mail-Testendpunkte, Statistik.
- `test_rooms.py` – Raum-CRUD, vorkonfigurierte Gänge (Zonen/Schränke/Türen),
  Editor-Speichern (Farben, Drehung, neue Tische, Parameterwerte, doppelte Namen),
  Deaktivieren statt Löschen bei Buchungen, Löschblockade, Export/Import-Roundtrip,
  Import-Validierung.
- `test_misc.py` – Markdown-Viewer, statische Seiten, Security-Header,
  SQL-Injection-/XSS-Versuche, deaktivierte OpenAPI-Doku.

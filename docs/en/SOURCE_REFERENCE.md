# Source code reference – Shared Desk Booking

Complete reference of the source code: architecture, all modules with their functions,
API endpoints, data model, settings keys and exchange formats.

---

## 1. Architecture overview

```
┌──────────────┐   HTTP :8080   ┌───────────────────┐   :8000    ┌──────────────┐
│   Browser    │ ─────────────▶ │ frontend (nginx)  │ ─────────▶ │   backend    │
│ Desktop/iOS  │                │ static web app    │  /api,     │  (FastAPI)   │
└──────────────┘                │ + reverse proxy   │  /auth     └──────┬───────┘
                                └───────────────────┘                   │ SQL (ORM)
                                                                ┌──────▼───────┐
                                                                │ db (Postgres │
                                                                │     16)      │
                                                                └──────────────┘
```

- **frontend**: purely static files (HTML/CSS/JS as ES modules, no build step);
  nginx forwards `/api/` and `/auth/` to the backend and sets security headers/CSP.
- **backend**: REST API (JSON), session cookie authentication, business logic,
  background jobs (reminder emails, automatic presence, retention periods).
- **db**: PostgreSQL 16 (`./data/db`); file uploads (keytab, mail certificate) are stored in
  `./data/app` (`/data` in the container).

## 2. Directory structure

```
raumbuchungssystem/
├── docker-compose.yml        # orchestration of the three containers
├── .env / .env.example       # secrets (DB password, secret key, initial admin password)
├── README.md               # project page (English); README.de|fr|es|it|pt-BR.md: other languages
├── docs/                     # requirements, user stories, manuals, this reference; translations in docs/en/, fr/, es/, it/, pt/
├── .github/
│   ├── workflows/tests.yml        # CI: API, browser, upgrade and LDAP/Kerberos tests
│   ├── workflows/supply-chain.yml # CI: pip-audit (OSV) + Trivy image scans, weekly + on every push
│   └── dependabot.yml        # update PRs (pip/Docker/Actions) with a 7-day cooldown
├── backend/
│   ├── Dockerfile            # python:3.12-slim + krb5 (for Kerberos SSO); installs ONLY requirements.lock (--require-hashes)
│   ├── requirements.lock     # fully pinned + SHA256 hashes (pip-compile --generate-hashes)
│   ├── entrypoint.sh         # starts as root: chown /data (UID 1000), then switches to appuser
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # app entry point, middleware, router registration
│       ├── config.py         # constants & environment variables
│       ├── db.py             # SQLAlchemy engine, session, get_db()
│       ├── models.py         # ORM data model
│       ├── security.py       # hashing, sessions, CSRF tokens, brute-force protection
│       ├── fields.py         # input types (single-line names, sort order), check for characters that cannot be stored
│       ├── locks.py          # transaction-wide advisory locks (accounts, settings, room import, presence audience, object types)
│       ├── branding.py       # name, logo, legal notice/privacy policy (public details)
│       ├── object_types.py   # custom object types: limits, image, use in plans
│       ├── images.py         # rebuild uploaded images from their pixels (Pillow)
│       ├── virus_scan.py     # optional virus scan using ClamAV (CLAMAV_HOST)
│       ├── markdown_view.py  # Markdown → HTML (help, legal notice/privacy policy)
│       ├── i18n.py, lang/    # server texts in several languages
│       ├── clock.py          # local time per site
│       ├── holidays.py       # public holidays per country and region, custom days off
│       ├── deps.py           # FastAPI dependencies (auth, permissions)
│       ├── settings_service.py # key-value system settings including defaults
│       ├── seed.py           # initial data (roles, admin, parameters, 2 corridors)
│       ├── ldap_auth.py      # AD/LDAP: sign-in, search, group→role mapping
│       ├── kerberos_auth.py  # SPNEGO/Negotiate (Kerberos SSO)
│       ├── mailer.py         # SMTP including client certificate
│       ├── scheduler.py      # background jobs (emails, automatic presence, retention periods)
│       ├── migrations.py     # versioned upgrade path (schema_info)
│       ├── notzugang.py      # emergency commands on the server (admin password, HTTP access)
│       ├── geometry.py       # layout geometry: rooms, point in room, placement rules
│       ├── roomio.py         # JSON exchange format: export/import of the room configuration
│       ├── services/         # business logic (used by the routers, no HTTP routes)
│       │   ├── assignments.py # assigned desks
│       │   ├── authz.py      # protection against privilege escalation (comparison of admin.* permissions)
│       │   ├── booking_rules.py # status constants, date window, cancellation, desk locks
│       │   ├── series.py     # series bookings: list the dates, preview, cancel from a given date
│       │   ├── calendar.py   # bookings as iCalendar
│       │   ├── occupancy.py  # occupancy per area (counts only)
│       │   ├── bookings.py   # create a booking (time window, target person, limits, conflicts)
│       │   ├── layout.py     # editor: publish layout, draft, room text style
│       │   ├── parameters.py # read (in bulk) and write parameter values
│       │   ├── rooms.py      # default layout, site/floor, sort order
│       │   └── users.py      # resolve users (local/AD), SSO account
│       └── routers/          # HTTP layer only; routers do not import from each other
│           ├── auth.py       # sign-in/sign-out/SSO, /api/me, password change, forgotten password
│           ├── rooms.py      # areas & availability (booking view)
│           ├── bookings.py   # bookings, My bookings, user search
│           ├── calendar.py   # calendar file, subscription link, public retrieval
│           ├── extras.py     # public holidays, presence, feature requests, bug reports
│           ├── help.py       # Markdown viewer API
│           ├── site.py       # logo, legal notice, privacy policy (without signing in)
│           ├── object_types.py # custom object types: list and images
│           └── admin/        # administration API (prefix /api/admin)
│               ├── __init__.py  # collective router, includes the submodules
│               ├── dashboard.py # key figures, booking overview
│               ├── users.py     # users, roles, AD group mapping
│               ├── rooms.py     # areas, editor (layout/draft/text styles), export/import
│               ├── locations.py # sites and floors
│               ├── object_types.py # create, change and delete custom object types
│               ├── config.py    # parameter catalogue, settings (+export/import), LDAP test, keytab, mail
│               ├── feedback.py  # bug reports and feature requests
│               └── common.py    # shared constants (import size)
├── frontend/
│   ├── Dockerfile            # nginx:alpine
│   ├── nginx.conf            # proxy, static files
│   ├── security-headers.conf # CSP & security headers (included by nginx.conf)
│   └── public/
│       ├── index.html            # booking page (floor plan + list)
│       ├── login.html / meine-buchungen.html / hilfe.html / profil.html / feedback.html / passwort-reset.html / rechtliches.html
│       ├── admin/                # admin pages (index, benutzer, rollen, standorte,
│       │                         #  raeume, buchungen, editor, objektmasse,
│       │                         #  einstellungen, ldap, mail, fehlermeldungen)
│       ├── css/app.css           # central stylesheet (responsive, accessible)
│       └── js/                   # ES modules (see section 6)
└── tests/                    # pytest suite (API, browser, LDAP/Kerberos; more than 400 test functions), see tests/README.md
```

---

## 3. Backend modules

### 3.1 `config.py`
Constants: `APP_NAME`, `APP_VERSION`, `DATABASE_URL`, `DATABASE_PASSWORD`, `INITIAL_ADMIN_PASSWORD`
(required if the database is empty, no default value), `PUBLIC_BASE_URL` (fallback for
`app.base_url`), `DATA_DIR`, `DOCS_DIR`, `SESSION_COOKIE` (= `sdb_session`), `SESSION_LIFETIME_HOURS` (12),
`LOGIN_MAX_FAILURES` (10) / `LOGIN_WINDOW_MINUTES` (15), the paths `KEYTAB_PATH`,
`LDAP_CA_PATH`, `MAIL_CERT_PATH`, `MAIL_KEY_PATH`, `LOGO_PATH`, `CLAMAV_HOST`, `APP_LANGUAGE`, `TIMEZONE` (environment variable `TZ`),
`BOOKING_RETENTION_DAYS` (30).

### 3.2 `db.py`
- `engine`, `SessionLocal`, declarative `Base`.
- `get_db()` – FastAPI dependency: returns the request-bound session from
  `request.state.db`; commit/rollback is handled by the middleware in `main.py`
  (before the response is sent).

### 3.3 `models.py` (data model)

| Table | Class | Key fields / purpose |
|---------|--------|--------------------------|
| `users` | `User` | `username` (unique), `display_name`, `email`, `password_hash` (Argon2, local accounts only), `auth_source` (`local`/`ldap`), `is_active`; properties `permissions`, `has_perm()`, `has_any_admin_perm()` |
| `roles` | `Role` | `name`, `description`, `is_system` (built-in roles cannot be deleted), `language` (prescribed language, empty = none; takes effect via `User.forced_language`/`preferred_language`) |
| `role_permissions` | `RolePermission` | permission strings per role |
| `user_roles` | – | m:n users↔roles |
| `ad_group_mappings` | `AdGroupMapping` | `group_dn` (DN or CN) → `role_id` |
| `rooms` | `Room` | an *area* in the interface: `name`, `room_number` (unique), `description`, `layout` (JSONB, see section 7), `draft` (JSONB: unpublished editor draft `{layout, desks, room_params}`), `revision` (counts changes to plan and draft), `is_active` |
| `desks` | `Desk` | `room_id`, `name` (unique per area), geometry `x,y,w,h,rotation`, `color`, `is_active` |
| `parameter_definitions` | `ParameterDefinition` | catalogue: `name`, `applies_to` (`desk`/`room`/`both`), `value_type` (`int`/`bool`/`text`) |
| `parameter_values` | `ParameterValue` | value per definition and desk **or** area |
| `object_types` | `ObjectType` | custom object types: `key` (`custom:` + 12 hex digits, also the `type` in the layout), `name`, `w`/`h`, `hover`, `furniture`, `color`, `image` (PNG), `image_hash` |
| `bookings` | `Booking` | `desk_id`, `user_id` (for whom; NULL for external people), `external_name`, `booked_by_id` (who made the booking), `start_at`/`end_at`, `is_full_day`, `status` (`active`/`cancelled`), `reminder_sent`; `booked_for_label()` |
| `settings` | `Setting` | key-value (JSON-encoded) |
| `sessions` | `SessionRecord` | `token_hash` (SHA-256 of the cookie), `csrf_token`, `expires_at` |
| `login_failures` | `LoginFailure` | failed attempts and throttling per key: `ui:` (name and address), `u:<name>`, `ip:<addr>`, `pw:<user_id>`, `reset-u:`/`reset-ip:` |
| `bug_report_comments` | `BugReportComment` | admin comments per bug report (history; `report_id` CASCADE, `user_id` SET NULL) |

### 3.4 `security.py`
- `PERMISSIONS` – permission catalogue:
  `booking.create`, `booking.others`, `booking.series`, `presence.view`, `admin.rooms`, `admin.users`, `admin.settings`,
  `feedback.features`. `REVOCABLE_PERMS`: can also be removed from system roles (`booking.series`, `feedback.features`);
  `OPT_IN_PERMS`: not preset in any role, not even Administrator (`feedback.features`).
- `hash_password()` / `verify_password()` – Argon2id, at most 4 at the same time
  (semaphore to prevent memory spikes); for unknown or non-local accounts, `burn_verify()`
  checks against a throwaway hash (same run time).
- `create_session()` → `(session_token, csrf_token)`; only the SHA-256 hash of the token
  is stored. `get_session()`, `destroy_session()`, `cleanup_expired_sessions()`,
  `token_hash()`. `cleanup_expired()` additionally clears expired reset links and failed attempts (nightly run).
- `revoke_credentials(db, user, keep_token=None)` – after a password change/reset:
  ends all of the user's other sessions and invalidates open reset links.
- Brute-force protection: `is_login_blocked()` (≥10 failed attempts per username+IP,
  ≥30 per IP, ≥100 per username overall within 15 min), `record_failure(db, *keys)` /
  `record_login_failure(db, username, ip)` (discards the request session by rollback
  and commits only the failed attempts – never two pool connections per request),
  `clear_login_failures(db, username, ip=None)`; password change:
  `password_change_blocked()` / `record_password_change_failure()` (10 per account).
- `reset_request_allowed(db, account, ip)` – throttling of "Forgot password?"
  (5 per input, 20 per IP within 15 min) using separate keys `reset-u:`/`reset-ip:`,
  which do not block sign-in.

### 3.5 `deps.py`
- `get_current_session()` – reads the cookie, validates the session (401 otherwise).
- `get_current_user()` – returns the user.
- `require_perms(*perms)` – dependency factory, checks permissions (403 otherwise).
- `require_any_admin_perm` – at least one `admin.*` permission (dashboard).

### 3.6 `settings_service.py`
- `DEFAULTS` – all settings keys with their default values (see section 8).
- `SECRET_KEYS` – masked keys (`ldap.bind_password`, `mail.password`).
- `get(db, key)` / `get_all(db)` – read through the shared decoding function `_decode()`
  (dict settings are merged with the default).
- `normalize(key, value)` – type check based on the default (`parse_bool()` explicitly parses
  strings such as "false"), value ranges (`_RANGES`), choices
  (`mail.security`), URL check (`app.base_url`); `ValueError` for invalid values.
- `set_many(db, updates)` / `set_value(db, key, value)` – checks everything, then runs
  `check_consistency()` (e.g. `day_start < day_end`), and only then saves
  (an advisory lock serialises concurrent changes, `ON CONFLICT DO UPDATE`).
- `sanitize_text_style()` – shared sanitising of text styles
  (size 6–80, colour only as `#rrggbb`).

### 3.7 `seed.py`
Initial data for an empty database:
- Roles **Administrator**, **Buchungsverwalter** (Booking manager), **Benutzer** (User) – built-in roles.
- Admin account `admin` with `INITIAL_ADMIN_PASSWORD` (hashed with Argon2) and
  `must_change_password = true`; startup is aborted if `INITIAL_ADMIN_PASSWORD` is missing or is a known placeholder value.
- Parameters (get-or-create): *Anzahl Bildschirme* (Number of monitors; int), *Dockingstation* (Docking station),
  *Höhenverstellbar* (Height-adjustable), *Webcam* (bool, desk).
- Two preconfigured corridors **G1/G2** (`_corridor_layout()`): outer walls, the **corridor as a
  polyline** in the middle, **14 rooms (7 at the top, 7 at the bottom, 3 m × 4 m each)** with a door on the
  corridor side (**no lockers** by default); the rooms alternately contain **2 or
  4 desks, facing each other on the left and right** (rotation 90°/270°, 42 desks
  per corridor). Constants: `ZIMMER_W/H`, `GANG_BREITE`, `ZIMMER_JE_REIHE`.

### 3.8 `ldap_auth.py`
- `_directory(cfg)` / `_server()` / `_bound()` – ldap3 connection (LDAPS/StartTLS,
  certificate check, own CA from `/data/ldap-ca.pem`) as a context manager with an
  overall deadline (`_Deadline`) and at most 8 concurrent operations; `unbind` is always
  performed. Directory unreachable → `DirectoryUnavailable` (503, does not count as a
  failed attempt), bind rejected → `BindRejected`.
- `test_connection(db, overrides)` – "Test connection" in the admin interface.
- `fetch_user(db, username)` – service bind → user search (filter with `{username}`,
  injection-safe through `escape_filter_chars`); ambiguous matches, accounts disabled in AD
  and computer accounts are rejected. Also used for Kerberos SSO and booking for others.
- `verify_password(db, dn, password)` – bind with the user's DN. Sign-in then takes over the
  account through `services/users.login_directory_user()`.
- `_map_roles(db, groups)` – compares group DNs **and** CNs (case-insensitively)
  with `AdGroupMapping` (without a default role fallback).
- `sync_ad_roles(db, user, groups, cfg)` – at sign-in, synchronises ONLY the
  AD-managed roles (tracked in `users.ad_role_names`): mapped roles are
  granted/withdrawn, **manually assigned ones are kept**; the default role applies as long as
  no group provides a role, even alongside manual roles (it counts as AD-managed;
  if withdrawn by hand, it stays away as long as another role exists).
- `upsert_ldap_user(...)` – creates or updates AD accounts (matched by
  UUID, otherwise by username). Takes over **only** accounts with `auth_source = "ldap"`;
  a collision with a local account → `AccountConflict` (sign-in rejected).
- `search_users(db, query)` – AD search for booking on behalf of others.

### 3.9 `kerberos_auth.py`
- `GSSAPI_AVAILABLE` – feature flag (python-gssapi is imported optionally).
- `keytab_present()` / `apply_keytab_env()` – sets `KRB5_KTNAME` to the uploaded keytab.
- `reset_keytab_env()` – removes `KRB5_KTNAME` after the keytab has been deleted.
- `check_keytab(path, spn)` – checks an uploaded keytab before it replaces the existing one.
- `service_principal(cfg)` – service principal, with the realm added if it is missing.
- `accept_negotiate(header, spn)` – SPNEGO handshake, returns `(principal, response_token)`
  with the full principal `name@REALM`.
- `split_principal()` / `expected_realm(cfg)` – short name and realm; the permitted realm is taken
  from `kerberos.realm`, otherwise from the service principal.

### 3.10 `mailer.py`
- `_ssl_context(cfg)` – optionally loads the client certificate (`load_cert_chain`).
- `check_client_cert()` – checks that certificate and key match before replacing them (422 otherwise).
- `send_mail(db, to, subject, body)` – SMTP with `none`/`starttls`/`ssl`,
  optional login, optional client certificate.
- `send_test_mail(db, to)`.

### 3.11 `scheduler.py`
- `start()` / `shutdown()` – APScheduler (`config.TIMEZONE`), jobs at 60 s intervals or by cron.
- `process_reminders()` – (emails that are permanently rejected are not retried; if the mail server is failing, there is a 5-minute pause) if `reminder.enabled` and `mail.enabled`: active bookings
  with `start_at` within the lead time and `reminder_sent = false` → reminder email in the person's language
  to the email address of the person the booking is for, then `reminder_sent = true` – committed
  immediately for each booking (at most 1 email per booking, even if a later email fails).
- `process_auto_presence()` – automatic presence; first deletes entries from past days (for each site
  right after its midnight, no history) and resets the `auto_presence*` fields of bookings that have ended.
- `reminder_text(booking, app_name)` – subject and text of the reminder email.
- `cleanup_old_bookings()` – permanently deletes bookings that ended more than
  `config.BOOKING_RETENTION_DAYS` (30 days) ago; runs at night (02:30) and
  once at startup.

### 3.12 `roomio.py` (JSON exchange format)
- Pydantic schemas: `ExportFile` → `ExportRoom` → `ExportLayout`/`ExportElement`
  (including `points` for corridor polylines in the old format and for polygonal rooms, `corners`
  for the quadrilateral corridor sections that are independent since 0.6, `hover` for the
  tooltip override per object, `direction` for the stair direction,
  `label_x`/`label_y`/`label_rotation` for the freely positioned
  room label block, `font_size`/`bold`/`italic` for the
  text style of the "Label" object, `text_styles`
  (`TextStyle`/`RoomTextStyles`) for the text style of the three
  room texts, and `corner_angles` for fixed interior
  room angles per corner index)/`ExportDesk`, `ExportParameter`, `Point`.
  Format identifier `FORMAT_ID`, **version 2**
  (`SUPPORTED_VERSIONS = (1, 2)`).
- `export_rooms(db)` – complete export (areas, layouts, desks, parameter values).
- `import_rooms(db, data)` – validates and **upserts** areas by room number and desks
  by name; desks that are no longer included are deactivated; unknown parameters are
  created. **V1 compatibility:** layouts without room elements automatically receive a
  room around all desks. Returns `{"stats": …, "warnings": […]}`; `warnings` lists
  violations of the placement rules (at most `MAX_WARNINGS`). Unknown or
  deactivated people in `assigned_username` → 422.
- Geometry: types `Coord` (±50,000), `Size`/`PositiveSize` (up to 50,000), `Angle`
  (±36,000), `FontSize` (0–1000), all without NaN/infinity; maximum counts
  `MAX_ELEMENTS` 5000, `MAX_POINTS` 100, `MAX_DESKS` 2000, `MAX_ROOMS` 1000,
  `MAX_PARAMS` 200 (they also apply to the editor, `services/layout.py`). When reading,
  `geometry.desk_box()` sanitises non-finite legacy values.
- Colour fields are checked (`COLOR_PATTERN` for desks, `OPTIONAL_COLOR_PATTERN`
  for layout elements/text styles); duplicate desk names within an area → 422.
  On import, bookings of deactivated desks are cancelled. The
  placement rules are deliberately **not** enforced on import (older
  exports can still be imported).

### 3.12a `geometry.py` (layout geometry)
- `room_rects(layout)`, `point_in_polygon()`, `point_in_zimmer(zimmer, x, y)`,
  `zimmer_at(layout, x, y)`,
  `zimmer_label_for_desk(desk)`, `zimmer_number_for_desk(desk)` (room number only).
- `validate_furniture(layout, desks, own_furniture)` – checks "active desks only inside rooms" and
  "no overlapping furniture" (coarse test using bounding boxes, then an exact test using
  separating axes: `rotated_corners`/`rects_overlap`, 1.6 px tolerance (constant in both functions) – the same calculation as in
  `frontend/public/js/geometry.js`; always change both places).

### 3.12b `services/` (business logic)
- `booking_rules.py` – `STATUS_ACTIVE`/`STATUS_CANCELLED`,
  `validate_date_in_range(db, day, for_booking=, cfg=None)` (settings that are already
  loaded are reused), `cancel_future_bookings()` (when a
  user is deleted/deactivated, a desk is deactivated or a desk is assigned),
  `cancel_booking()`, `clear_auto_presence()`, `purge_stale_presence()`,
  `reset_auto_presence()`,
  `lock_desks_of_rooms()` (locks desks in ID order with `FOR NO KEY UPDATE` –
  editor and import, so that a cancellation and a simultaneous booking cannot overtake each other).
- `authz.py` – `ensure_can_grant()`, `ensure_can_manage()`, `role_perms()`:
  only `admin.*` permissions are compared. `lock_accounts()` before and
  `ensure_full_admin_remains()` after every change to users, roles and mappings:
  advisory lock, repeated permission check, 409 if the last full administrator would be lost
  (roles from `ad_role_names` do not count as safe).
- `bookings.py` – `BookingPayload`, `create_booking(db, payload, actor)` including
  daily limits (`_lock_people()` locks the person booking and the target person in ID order with
  `FOR NO KEY UPDATE` – this also serialises deletion/deactivation of the person, is compatible with
  foreign key locks, and avoids deadlocks when two people book for each other) and
  protection against double bookings (desk locked with `FOR NO KEY UPDATE`, current state read with
  `populate_existing`).
- `assignments.py` – assigned desks for editor and import: `find_assignee()`,
  `assign_desk()`.
- `layout.py` – `DeskPayload`/`LayoutPayload` (`base_revision`: the state that was edited; if it differs → 409
  `BEREICH_GEAENDERT` ("area changed"), `null` = overwrite), `advance_revision()`, `save_layout()`, `save_draft()`,
  `apply_room_text_styles()`.
- `parameters.py` – `params_for_desks(db, ids)` / `params_for_rooms(db, ids)`
  (ONE query instead of N+1), `desk_params()`, `room_params()`,
  `apply_param_values(..., delete_empty=True)` (import: `delete_empty=False`).
- `rooms.py` – `default_layout()`, `layout_or_default()`, `location_floor_names()`,
  `room_sort_key()`.
- `users.py` – `get_or_fetch_user()` (local, otherwise taken over from AD; 404/409),
  `sso_user()` (account matching after Kerberos SSO, default role for new accounts).

### 3.13 `main.py`
- `lifespan` – detects an empty database, `create_all`, `migrations.run_upgrades(fresh=…)`,
  `seed()`, keytab environment, scheduler start/stop.
- `request_middleware` – all database work (open session, CSRF, commit/rollback,
  close) through `run_in_threadpool`; after the CSRF check, the connection is released until
  the handler runs. ONE database session per request: ① CSRF: mutating methods
  require the header `X-CSRF-Token` matching the session (except sign-in/sign-out/SSO/
  password reset); ② commit before the response is sent (status < 400), otherwise rollback;
  ③ security headers on **every** response, including 403 (nosniff, X-Frame-Options,
  Referrer-Policy, `Cache-Control: no-store`, API CSP).
- `reject_unsafe_json` (`fields.py`, dependency of all routes) – 422 for NUL or lone
  surrogates in the JSON body, including in key names.
- `german_message()` (`fields.py`) – translates Pydantic input errors for the interface.
- `EXPECTED_ERRORS`/`error_response()` – database errors from the handler OR the commit as 409
  (conflict), 422 (invalid value) or 503 (database unreachable).
- OpenAPI/Swagger disabled (`docs_url=None`, …).
- `GET /api/health` – status endpoint.

---

## 4. API reference (backend)

All endpoints return JSON; authentication is by session cookie; mutating calls
require the `X-CSRF-Token` header.

### 4.1 Authentication (`routers/auth.py`)

| Method & path | Permission | Description |
|---|---|---|
| `GET /auth/methods` | public | sign-in methods (LDAP/Kerberos), name, logo and legal links for pages without sign-in |
| `POST /auth/login` | public | local sign-in, otherwise LDAP; 429 if blocked by brute-force protection; sets the session cookie (HttpOnly, SameSite=Lax, optionally Secure), rotates the session |
| `POST /auth/logout` | session | delete the session on the server, remove the cookie |
| `GET /auth/sso` | public | Kerberos SSO: 401 + `WWW-Authenticate: Negotiate`, after the handshake a redirect to `next` (`/`) with a session |
| `PUT /api/me/language` | session | own language; 403 if a role prescribes it |
| `GET /api/me` | session | user, permissions, CSRF token, settings relevant to the interface |
| `POST /api/me/password` | session | change own password (local accounts only, current password required, at least 10 characters); ends all other sessions |
| `POST /auth/password-reset/request` | public | reset link by email; link only from `app.base_url`/`PUBLIC_BASE_URL` (never from request headers); always the same response; throttled; lookup/token/email run as a background task after the response |
| `POST /auth/password-reset/confirm` | public | new password using the token; ends all sessions of the account |

### 4.2 Booking view (`routers/rooms.py`)

| Method & path | Permission | Description |
|---|---|---|
| `GET /api/rooms` | session | active areas including layout, active desks and parameters |
| `GET /api/availability?date=&room_id=` | session | bookings per desk for one day; respects the horizon, `history_enabled` (past) and `show_booker` (names); marks `mine`/`can_cancel` |
| `GET /api/parameters` | session | parameter catalogue (for the filter interface of the list of free rooms) |
| `GET /api/free-rooms?date=[&start_hour=&end_hour=][&filter=Name%3DWert]*` | session | **list of free rooms** on a day (optionally within an hour window; `Wert` = value): for each room the area, total/free counts and free desks. Filters depend on the type: `int` = minimum value, `bool` = feature yes/no, `text` = exact value; area parameters filter the whole area (`_parse_filters`, `_matches`) |

### 4.3 Bookings (`routers/bookings.py`)

| Method & path | Permission | Description |
|---|---|---|
| `POST /api/bookings` | `booking.create` | full-day or hourly booking; validates permitted mode, time window, horizon, past dates, **daily limits** (`booking.limit_self_per_day` per target person, `booking.limit_others_per_day` per person booking, for internal+external bookings for others; 0 = unlimited → 422); `for_username`/`external_name` only with `booking.others`; conflict check with `SELECT … FOR NO KEY UPDATE` (409) |
| `GET /api/bookings/mine?include_past=` | session | own bookings + those created by me; past ones only if the history is enabled |
| `DELETE /api/bookings/{id}` | session | cancel (the person the booking is for, the person who made it, or an admin) |
| `POST /api/bookings/series` | `booking.create` + `booking.series` | series: additionally `until`, `weekdays` (0 = Monday), `every_weeks` (1–4), `skip_holidays`; `preview: true` books nothing. Response per day with `ok`/`reason`. Every date is an ordinary booking with a shared `series_id` |
| `DELETE /api/bookings/{id}?following=true` | session | cancel this and all later dates of the series |
| `GET /api/bookings/{id}/calendar` | session | own booking as `.ics` |
| `GET/POST/DELETE /api/me/calendar` | session | calendar subscription: status, new link (only the hash in `users.calendar_token`), delete |
| `GET /api/calendar/{token}.ics` | public (secret link) | own bookings; 404 if the link is invalid or the subscription is switched off; the token does not appear in any log |
| `GET /api/users/search?q=` | `booking.others` or `admin.rooms` | search local + AD users for bookings for others and assigned desks (without email address) |

### 4.4 Help (`routers/help.py`)

| Method & path | Description |
|---|---|
| `GET /api/help/docs` | available documents, **role-based in three levels** (a whitelist prevents path traversal): level `user` = `benutzerhandbuch` (user guide; everyone); level `admin` = `adminhandbuch` (administrator guide), `features` (any admin.* permission, including partial administrators); level `fulladmin` = `anforderungen` (requirements), `userstories`, `quellcode` (this reference), `changelog` (only full administrators with all admin.* permissions, `User.has_all_admin_perms()`) |
| `GET /api/help/docs/{key}` | Markdown → rendered HTML (`markdown_view.render_markdown`, extensions: tables, fenced_code, toc); raw HTML in the documents is escaped; documents that are not visible return 404; version in the language of the request, otherwise English with a note |

The technical operations documentation (`docs/BETRIEB.md`, English: `docs/en/OPERATIONS.md`; covers Docker and
the initial admin password, among other things) is deliberately **not** available through the application.

### 4.5 Administration (`routers/admin/`, prefix `/api/admin`)

| Section | Endpoints | Permission |
|---|---|---|
| Statistics | `GET /stats` | any `admin.*` |
| Occupancy | `GET /occupancy?start=&end=` (at most 400 days; counts only) | `admin.rooms` |
| Users | `GET/POST /users`, `PUT/DELETE /users/{id}` (display name, email, password reset, roles – all at once or individually through `add_role_ids`/`remove_role_ids` –, active; deleting/deactivating yourself is blocked; accounts with permissions the acting user does not have are off limits; a password reset ends the account's sessions; deletion cancels the person's future bookings) | `admin.users` |
| Roles | `GET/POST /roles`, `PUT/DELETE /roles/{id}` (permissions validated; only permissions you hold yourself can be granted/withdrawn; built-in roles cannot be deleted or renamed, and no permissions except `REVOCABLE_PERMS` can be withdrawn from them; `language`: prescribed language; with `PUT`, missing fields stay unchanged, and `grant`/`revoke` change individual permissions) | `admin.users` |
| AD mapping | `GET/POST /ad-mappings`, `DELETE /ad-mappings/{id}` (only to roles with permissions you hold yourself) | `admin.users` |
| Areas | `GET/POST /rooms`, `GET/PUT/DELETE /rooms/{id}` (deletion blocked if there are future bookings; deactivation with such bookings → 409 `BESTAETIGUNG_ERFORDERLICH` ("confirmation required") with `future_bookings`; with `cancel_bookings: true` they are cancelled), `PUT /rooms/{id}/layout` (**publish**: layout elements, create/change/remove desks – those with bookings are only deactivated, or deleted after the `BESTAETIGUNG_ERFORDERLICH` prompt –, parameter values, area parameters; **placement validation** through `geometry.validate_furniture` → 422 for desks outside rooms or overlaps; deletes a saved draft), `PUT/DELETE /rooms/{id}/draft` (save/discard **draft** – unpublished, not visible under "Book"), `POST /rooms/{id}/apply-room-text-styles` (apply the default text style `editor.room_text_styles` to all rooms in the area, including the draft) | `admin.rooms` |
| Editor data | `GET /editor-config` (`{parameters, settings}` – parameter catalogue and only the `editor.*` settings) | `admin.rooms` |
| Parameters | `GET/POST /parameters`, `DELETE /parameters/{id}` | `admin.settings` |
| Settings | `GET /settings` (secrets masked + `.is_set` flags, keytab/certificate status), `PUT /settings` (partial, all-or-nothing; types/value ranges checked → 422; empty password = unchanged; with a saved password, a new LDAP/mail target requires it to be entered again, otherwise 422; `ldap.default_role` only with admin permissions you hold yourself, otherwise 403), `GET /settings/export`, `POST /settings/import` | `admin.settings` |
| LDAP | `POST /ldap/test` (can be tested with unsaved form values, model `LdapTestPayload`; if host/port/SSL/StartTLS/certificate check differ from the saved values, the bind password must be entered again → otherwise 422) | `admin.settings` |
| Kerberos | `POST/DELETE /kerberos/keytab` (upload to `/data`, chmod 600) | `admin.settings` |
| Mail | `POST/DELETE /mail/cert` (PEM certificate+key), `POST /mail/test` | `admin.settings` |
| Export/import | `GET /export` (download `raumkonfiguration.json`), `POST /import` (file upload, max. 25 MB) | `admin.rooms` |
| Custom object types | `POST /object-types`, `PUT/DELETE /object-types/{key}`, `PUT/DELETE /object-types/{key}/image` (deleting a type in use → 409); list and images for everyone signed in: `GET /api/object-types`, `GET /api/object-types/{key}/image` | `admin.settings` |
| Logo | `POST/DELETE /logo`; public: `GET /api/logo`, `GET /api/legal/{impressum\|datenschutz}` | `admin.settings` |

---

## 5. Frontend: nginx (`frontend/nginx.conf`)

- `location /api/`, `/auth/` → `proxy_pass http://$be` (`backend:8000`, continuously re-resolved; including `X-Forwarded-For`;
  Negotiate headers are passed through).
- Security headers + strict CSP from `frontend/security-headers.conf` (`default-src 'self'`, no inline scripts/styles,
  `frame-ancestors 'none'`).
- `client_max_body_size` 1m, for `/api/bugreports` and `/api/admin/` 27m (import/uploads/room plans). Without a session
  the backend rejects anything over 64 KB (`main.py`, `MAX_ANONYMOUS_BODY`).

## 6. Frontend: JavaScript modules (`frontend/public/js/`)

| Module | Purpose / main functions |
|---|---|
| `api.js` | `api(path, opts)` – fetch wrapper: JSON, automatic `X-CSRF-Token`, `ApiError`; identical write requests that are still in progress are merged (double click); `fetchMe()`, `requireSession()` (redirect to the sign-in page with a `next` parameter, relative targets only), `clearMe()` |
| `session.js` | `watchSession(me)` – notice ten minutes before the session ends (`session_seconds` from `/api/me`); detects that the same account has signed in again in another tab |
| `common.js` | `initShell(activeKey)` – header/navigation/sign-out from `/api/me`; `escapeHtml()`, `showStatus()`/`clearStatus()` (aria-live), date helpers `fmtDate`, `fmtDateTime`, `todayIso`, `addDaysIso`; `readUploadFile()` reads upload files before they are sent and translates sandbox read errors (Snap/Flatpak browsers) into an understandable message (used by the mail certificate and keytab uploads) |
| `login.js` | sign-in form, neutral error display, SSO button if Kerberos is active, open redirect protection |
| `booking/` (entry point `main.js`; `state`, `plan`, `list`, `dialog`, `series`, `presence`) | Booking page: area tabs, **date selection** (date only; the time period is chosen in the dialog), **zoomable** SVG floor plan (`renderPlan` based on `plan-render.js`: rooms, corridors, monitors, ↕ icon; selectable desks are focusable with an aria-label including equipment (assigned desks and **deactivated** desks can never be selected – deactivated desks are shown in grey with the status "not bookable" –, desks booked all day only if it is your own booking – `mine` flag), day-based status colours green/yellow/red/purple through `deskState` **and** a text status; hover **tooltip** with the day's bookings; **object tooltip** with type names through `elementHoverEnabled`/`attachElementTooltip`, default from `settings.object_hover`), dynamic **symbol legend** (`updateSymbolLegend` – shows only symbols that occur in the plan), plan name as `aria-label` instead of SVG `<title>` (no native tooltip covering the custom tooltips), **List of all desks** (grouped by room, ascending by room number, the group without a room number last; search only covers desk/room, plus the equipment filters "At least two monitors"/"Docking station"/"Height-adjustable desk"/"Single office"/"Projector in the room"/"Webcam", `applyDeskSearch`), booking dialog (`openDialog`) with **time period selection** (All day/Time range, `dialogInterval`), equipment, bookings of the day, cancellation, "Book for" (myself/AD search/external; automatic presence only for "Myself", the error message disappears once a user is selected) |
| `mybookings.js` | "My bookings": table, cancellation with confirmation, toggle for past bookings (only if the history is enabled) |
| `branding.js`, `legal.js` | name, logo and footer from `/api/me` or `/auth/methods`; page for the legal notice and privacy policy |
| `object-types.js`, `custom-types.js`, `pictograms.js` | catalogue of object types, loading of custom types, embedded pictograms |
| `image-upload.js`, `admin-eigene-objekte.js` | prepare images for upload (SVG is turned into PNG in the browser); management of custom object types |
| `help.js` | Markdown viewer: document tabs, rendered HTML from the backend |
| `profil.js` | account data, password change (local accounts only) |
| `admin-common.js` | `initAdmin(activeKey, requiredPerm)` – admin sub-navigation + access protection |
| `admin-dashboard.js` | key figure tiles (`/api/admin/stats`) |
| `admin-users.js` | user CRUD, role checkboxes, password reset, edit dialog |
| `admin-roles.js` | role CRUD with permission catalogue; AD group mappings |
| `admin-rooms.js` | area CRUD, link to the editor, JSON export (download) and import (upload) |
| `settings-form.js` | generic mechanism: fields with `data-key` (checkboxes with `data-option` form an object) ↔ `/api/admin/settings` (`fillSettings`, `collectSettings`, `bindSettingsForm`) |
| `admin-settings.js` | booking/display/security settings + **default dimensions** of new editor objects |
| `admin-ldap.js` | LDAP form, "Test connection" (with unsaved values), keytab upload/deletion |
| `admin-mail.js` | SMTP form, client certificate upload, reminders, test email |
| `plan-render.js` | **Shared SVG rendering** for booking plan and editor: `keepTextReadable()` (text is not upside down in a rotated view), `elementShape()` (rooms with walls and a freely movable/rotatable label block through `roomLabelAnchor()`/`label_x`/`label_y`/`label_rotation`, corridor section quadrilaterals (`corners`) or the old-format corridor polyline through `corridorPoints()`, wall, door, window, cabinet, **staircase** with steps and a **centred direction arrow** (`direction`: up/down), **toilet signs** (Women’s/Men’s/Accessible toilet – vectorised pictograms in `RESCUE_SIGNS`), **shower** (`showerIcon`), **rescue/fire safety signs** (`rescueSignIcon`/`RESCUE_SIGNS`: embedded vector graphics for escape route left/right – right as the template, left mirrored –, first aid, defibrillator and fire extinguisher F001; presentation attributes instead of style because of the strict CSP), **shredder**, **kitchenette/coffee machine/fridge/dishwasher/water dispenser**, label, zone), `deskVisual()` (desktop, chair, **monitors** according to "Number of monitors", **↕ icon** for height-adjustable yes/no, **webcam lens** if the Webcam parameter is set), `deskFeatureText()` (aria texts); zoom of the booking plan: `zoomPlanAt()` in `booking/plan.js` (+/−/100 % and Ctrl+mouse wheel, 25–800 %) |
| `editor/` (entry point `main.js`; `state`, `undo`, `placement`, `camera`, `snapping`, `corridors`, `rooms`, `popups`, `render`, `handles`, `drag`, `selection`, `group` (duplicate, copy/paste, rotate the selection including room contents), `align` (guides, align, distribute, match rotation, selection frame; calculated in the axis system of the reference object), `props-panel`, `objects`, `palette`, `persistence`) | **Graphical room editor**: scale 1 m = 100 px (`toM`/`toPx`), moving on a **global 1 cm grid** (`snap`), arrow keys 10 cm / Shift 1 cm (delta rotated by the view angle); **free base area** – camera `view` (viewBox) separate from the surface, which grows/shrinks automatically with the content (`contentBBox`/`baseSurface`), **mouse wheel zoom around the pointer** (`zoomAt`, display space through `displayPoint`/`displaySurface`), **panning with the middle mouse button**, "Fit to view" (`fitView`); scale of the visible section through `viewScale` (the tighter direction – zoom display, panning and snap radius); **rotatable view** (`worldTransform` DOMMatrix, `rotateView`, ↺/↻/Reset around the centre of the view, degree field; new objects are inserted to match the angle and checked for free space in this orientation; saving/publishing keep the view); object palette (Room, Desk, Corridor section, Wall, Door, Window, Cabinet, Locker unit, Stationery cabinet, Copier, Server, Staircase, Water dispenser, Kitchenette, Coffee machine, Fridge, Dishwasher, Women’s/Men’s/Accessible toilet, Shower, Escape route left/right, Video conferencing system, Table football, Shredder, safety icons, Label, Zone) with **default dimensions from the administration** (`typeDefaults`), insertion also through the **context menu at the click position**; **drag & drop** (`enableMoveDrag` – an invalid position is marked in red and reverted on release); **flush magnet** for walls and corridor sections (`flushSnapTargets`/`flushSnapDelta`: corner to corner preferred, T-junctions; targets: walls, corridor edges, room walls; snap radius depends on the zoom through `snapToleranceWorld`; corridors and walls attach to each other at the **outer edge of the wall** – `flushSnapTargets(…, "outline")`/`wallOutlineCorners`, with separate centre line/outline candidates in `wallSnapDelta` –, walls attach to each other at the centre line; rooms in "outline" mode use the **visible outer edge of the wall stroke** (`roomOuterCorners`: outline + `ROOM_WALL_STROKE`/2, mitred corners); **room magnet** `roomSnapDelta` (to rooms/walls using the outline – wall strokes overlap –, to corridor edges using its own outer edge `outerOutline`); within a target segment, a nearby corner beats that segment's own line hit, and across segments `snapRank` applies (very close corners always win, otherwise distance); a **reverse rule** places target corners on the object's own edge), corridor **edge handles** place the edge exactly through nearby corners or on target lines (except lines parallel to the movement); **Shift key = magnet off** (all magnet paths – moving, corridor/room corners and edges, door/window docking – check `evt.shiftKey`/`magnetOff`; only the 1 cm grid remains; Shift+click without movement toggles the multiple selection only on release – `shiftClick`/`dragMoved` in `enableMoveDrag`); browser test cases in `tests/browser/snap_tests.py`; **live degree display** while rotating (`showRotateIndicator`/`hideRotateIndicator`, `#rotate-indicator`); **doors/windows dock to walls** (`nearestWallSegment`/`snapOpeningToWall`: wall thickness, parallel, covering); **rotation handle** (15° steps; Shift/Ctrl = 1° steps) and **resize handle** (at the actual rotated corner of the object; with **Shift** the aspect ratio is kept – the axis dragged further leads; walls instead have **separate handles for length and width** at the end of the wall and on its long side) on the selection (`renderHandles`), SVG selection frame `.sel-outline` in the world layer; **room wall handles** for all shapes (move an edge perpendicularly, `renderHandles` with `edgeSnap`), clicking a wall opens an **inline length field** (`showWallEditor`/`applyWallLength` – the last wall closes the shape and results from the others), **corner angle pop-up** when hovering over a corner handle (`showCornerEditor`/`#corner-editor`; `cornerInteriorAngle`/`polygonWinding` measure the interior angle, `applyCornerAngle` rotates the outgoing wall together with the following corners rigidly around the corner – wall lengths are kept, the closing wall compensates; fixed angles in `corner_angles` per corner index, restored after corner/wall drags through `applyFixedCornerAngles`, indices move along when corners are inserted/removed (`shiftCornerAngles`), fixed corners marked in purple `.fixed-angle`, "Automatic" removes the constraint), **corner points** can be added/removed by right-click (min. 3, always closed); **room label** freely movable (yellow handle, `label_x/y`, moves along through `shiftRoomLabel`); **object labels** of stationery cabinet/locker unit (`FREE_LABEL_TYPES`) only if text has been entered, freely movable and rotatable (`elementLabelAnchor`, handles in the handle layer, the object rotation is neutralised when rendering); **corridor corner handles** (`dragCorridorCorner` – magnetic to corners of other corridor sections, then flush through `flushSnapDelta` to wall ends/lines and room walls, otherwise per axis; + add/remove corner points); **placement rules** mirrored on the client (`centerInAnyRoom`, `overlapsOther` excluding the original – exact check of rotated rectangles through `rotatedRectsOverlap`/SAT after a coarse bounding box test, invalid frame as a rotated polygon –, `placementValid`); **multiple selection** with Ctrl+click (`multiSelection`/`toggleMultiSelect`; moving together through `positionSnapshot`/`applySnapshotDelta`/`applyMultiDelta` with all-or-nothing validation, panel greyed out, outlines through `drawSelOutline`); **Delete key** (`deleteSelected`, deletes the whole multiple selection) and **undo** (snapshot stack `pushUndo`/`undo`, Ctrl+Z, max. 60 steps); properties panel in metres including colour and equipment parameters (text fields with **live application** on every keystroke – one undo step per edit; `flushPendingPropEdit` applies open input when the object changes); **draft workflow**: "Save draft" → `PUT /rooms/{id}/draft`, "Publish draft" → `PUT /rooms/{id}/layout` (`normalizeForSave` to positive coordinates), "Restore last published version", "Discard and return to the list of areas" |

## 7. Layout JSON (plan representation)

Stored in `rooms.layout` (and in the export, format version 2):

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

- Units: pixels; 100 px ≙ 1 m.
- `type` ∈ `room | wall | corridor | door | window | label | cabinet | locker | stairs |
  zone | server | copier | supply_cabinet | fire_extinguisher | defibrillator | first_aid |
  elevator | water_dispenser | kitchen | coffee_machine | fridge | dishwasher | wc_women | wc_men |
  wc_accessible | shower | shredder | escape_route_left | escape_route_right | viko_system | kicker`.
  Furniture with an overlap check: `cabinet, locker, server, copier, supply_cabinet, shredder,
  viko_system, kicker` (`FURNITURE_ELEMENT_TYPES`); the safety icons (fire extinguisher, defibrillator, first aid)
  are wall-mounted and exempt.
- Room elements can have a **free shape (e.g. a trapezium)** through `points` (≥ 3 corner points);
  `x/y/w/h` then hold the bounding box. Backend: `point_in_polygon`
  (ray casting) in `point_in_polygon`; frontend: `roomPolygon()`/`roomArea()`
  (shoelace) in `plan-render.js`, corner handles with snapping (`dragRoomCorner`,
  `snapPointToAxes`/`wallSnapCandidates` in `editor/snapping.js`: neighbouring corners = 90° snap,
  corners of other rooms and corridor sections; axes of the world or – for an element
  drawn in a rotated view – of the screen).
- Room elements additionally have the fields `beamer: bool` (projector), `viko: bool` (video conferencing),
  `show_area: bool` (default true – shows the floor area in m² calculated from `w`×`h` on the plan)
  and `room_number: str` (**room number per room** – corridors/areas only have the
  technical ID `Room.room_number`).
- Desks have `desk_type` (`desk`/`meeting` = meeting table) and optionally
  `assigned_username` (assigned desk).
- **`room`** = room (walls as a frame; wall lengths = `w`/`h`). The centre of every desk must
  lie inside a room.
- **`corridor`** (since 0.6) = **independent corridor section** as a free quadrilateral
  (`corners` = 4 corner points: start left, end left, end right, start right;
  trapezoidal shapes are possible too). Sections are attached through **shared corner coordinates**
  and drawn without borders → seamless transitions. **Old format**: polyline (`points`,
  thickness = `h`) – still rendered on the booking plan; the editor splits it when
  opening through `upgradeCorridors()`/`corridorQuadsFromPolyline()` (mitre) and saves
  it in the new format. Old rectangular corridors (without `points`) are still converted.
- Desks are **not** part of the layout but separate records (`desks`),
  because bookings refer to them.

## 7b. Multilingual support

The German text in the code is also the key; the translations are in
`frontend/public/lang/<sprache>.json` and `backend/app/lang/<sprache>.json` (`<sprache>` = language: en, fr, es, it, pt); without an entry, German is shown.

- **Interface** (`js/i18n.js`): `t("Text {name}", { name })`; escape values for `innerHTML`
  beforehand. `translateTree()` translates the texts of the HTML pages on loading. If a sentence
  contains markup, the entire content of the element may serve as the key. `tName()` translates only
  built-in names from the database (built-in roles, equipment features; keys `name:…`);
  they remain stored in German. If a word needs a different inflection depending on what it refers to, a prefix
  separates the keys: `t("Buchung::aktiv")` shows "aktiv" in German and "active" in French.
- **Server** (`i18n.py`): `tr("Text {name}", name=…)`, never at module level. The middleware sets the
  language per request (cookie `sdb_lang`, otherwise `Accept-Language`); background emails use
  `use_language(mail_language(db, user.preferred_language))`.
- The first parameter is always **one** text in double quotes, because
  `tests/i18n_check.py` reads it from the source code and reports missing and unused entries.
- **Adding a language:** both `lang/<code>.json` files, `LANGUAGES` in `i18n.js` and `i18n.py`, the
  format of dates and numbers (`locale`, `fmt_date`), `LanguageChoice` in `i18n.py`
  and the selection field in `einstellungen.html`, as well as the name of new rooms when copying (`editor/group.js`).
- **Documents:** the user and administrator guides exist in every language (`docs/<code>/`), the others in German and
  English; `TRANSLATIONS` in `routers/help.py` maps them. If a language has no version of its own, the English one is shown with a note.
  `tests/test_sprache.py` checks that all versions have the same structure.

## 7c. Local time and public holidays per site

- `bookings.start_at`/`end_at` are clock times **without a time zone, in the local time of the site**. They are never
  converted; neither daylight saving time nor a new time zone therefore changes a booking.
- Only "now" and "today" need the time zone (`locations.timezone`, empty = `config.TIMEZONE`): `clock.room_now(room)`
  in Python, `clock.booking_now(db, …)` in queries. Never use `datetime.now()` for bookings; that is the
  system time for sessions, locks and creation timestamps.
- Presence remembers which midnight deletes it (`presence.timezone`).
- Interface: `parseServerDate()` and the `fmt…` functions show clock times unchanged, `todayIso(zone)` returns the
  day at the site, `zoneNote(zone)` the note if the clock differs. `timezone` and `can_cancel` are provided by the server.
- `holidays.py`: Germany from the application's own catalogue, other countries from the `holidays` package; choices for the
  forms: `GET /api/admin/places` and `/places/{land}` (`land` = country; `js/places.js`).

## 8. Settings keys (`settings_service.DEFAULTS`)

| Key | Default | Meaning |
|---|---|---|
| `app.name` | "" | display name of the application; empty = built-in name in the person's language |
| `app.logo_position` / `app.logo_alt` | "left" / "" | logo on the left or right (`right`), text alternative; file `/data/logo.png` |
| `legal.imprint_*` / `legal.privacy_*` | "off", "", "" per language | legal notice and privacy policy: `mode` (`off`, `link`, `text`), `url`, `text` |
| `app.base_url` | "" | public base URL for links in emails (password reset); empty = environment variable `PUBLIC_BASE_URL` |
| `booking.horizon_days` | 28 | booking horizon in days |
| `booking.allow_hourly` / `allow_daily` | true / true | permitted booking types |
| `booking.day_start` / `day_end` | 6 / 20 | booking time window (hours) |
| `booking.show_booker` | true | show who has booked |
| `booking.limit_self_per_day` | 1 | daily limit of own bookings per person (0 = unlimited) |
| `booking.limit_others_per_day` | 6 | daily limit of bookings for others (internal+external) per person booking (0 = unlimited) |
| `booking.history_enabled` | false | view of the past |
| `holidays.country` / `holidays.region` | "DE" / "" | country and region for sites without their own setting |
| `holidays.active` | nationwide ones | Germany only: public holidays shown (`{schlüssel: bool}`, `schlüssel` = key); catalogue to choose from: `GET /api/admin/holidays` |
| `holidays.custom` | [] | custom holidays and periods: `[{name, start, end, yearly}]`, at most 200 |
| `app.language` | "auto" | language if the user has not chosen one (`auto`, `de`, `en`, `fr`, `es`, `it`, `pt`); these take precedence: `roles.language`, then `users.language` |
| `calendar.feed_enabled` | true | allow calendar subscriptions through a secret link |
| `presence.visibility` | "all" | presence list: `all`, `permission` (permission `presence.view`) or `off`; switching it off or widening it clears the list (`clear_all_presence()`) |
| `security.cookie_secure` | false | Secure flag of the session cookie (HTTPS) |
| `ldap.enabled`, `ldap.host`, `ldap.port`, `ldap.use_ssl`, `ldap.use_starttls`, `ldap.verify_cert`, `ldap.bind_dn`, `ldap.bind_password`*, `ldap.base_dn`, `ldap.user_filter`, `ldap.attr_uuid`, `ldap.attr_upn`, `ldap.attr_display_name`, `ldap.attr_first_name`, `ldap.attr_last_name`, `ldap.attr_email`, `ldap.attr_groups`, `ldap.default_role` | – | AD connection (* = masked); the `user_filter` default accepts **UPN or sAMAccountName** |
| `kerberos.enabled`, `kerberos.service_principal`, `kerberos.realm` | false, "", "" | SSO (keytab as a file upload); `realm` = permitted realm (empty = realm of the service principal) |
| `mail.enabled`, `mail.host`, `mail.port`, `mail.security`, `mail.username`, `mail.password`*, `mail.from`, `mail.use_client_cert` | – | SMTP (* = masked) |
| `reminder.enabled`, `reminder.lead_hours` | false, 24 | reminder emails |
| `editor.object_sizes` | per object type `{w, h}` in cm | default dimensions of new editor objects ("Objects" in the administration) |
| `editor.object_hover` | per object type bool | default tooltip behaviour per object type on the booking plan |
| `editor.label_style` | size 14, `#334155` | default text style of the "Label" object |
| `editor.room_text_styles` | name/number/area | default text style of the room texts |

## 9. Security mechanisms (where they are implemented)

| Measure | Location |
|---|---|
| SQL injection protection | SQLAlchemy ORM/parameterised queries throughout (`models.py`, all routers) |
| LDAP injection protection | `ldap3.utils.conv.escape_filter_chars` (`ldap_auth.py`) |
| XSS protection | frontend: `escapeHtml()`/`textContent`; strict CSP without inline scripts (`security-headers.conf`, `main.py`) |
| CSRF | session-bound token, mandatory header for mutations (`main.py::request_middleware`, `api.js`) |
| Cookie security | HttpOnly, SameSite=Lax, optionally Secure; only the token hash in the database (`security.py`, `auth.py`) |
| Session fixation | new token at every sign-in (`create_session`) |
| Brute force | blocking logic per user/IP (`security.py`), neutral error messages; client IP from `X-Real-IP` or the last `X-Forwarded-For` entry (`auth._client_ip`) |
| Sessions after a password change | other sessions ended, reset links invalidated (`security.revoke_credentials`) |
| AD/SSO account takeover | only `auth_source = "ldap"` can be taken over, realm check (`ldap_auth.upsert_ldap_user`, `services/users.sso_user`, `kerberos_auth.expected_realm`) |
| Privilege escalation | only permissions you hold yourself can be granted/withdrawn (`services/authz.py::ensure_can_grant`); security-critical settings only for full administrators (`settings_service.is_security_critical`, `authz.ensure_can_change_settings`, `deps.require_full_admin`) |
| Password storage | Argon2id (`security.py`) |
| Permissions | on the server for each endpoint (`deps.require_perms`) |
| Path traversal | document whitelist in the help router (`help.py`) |
| Clickjacking | `X-Frame-Options: DENY`, `frame-ancestors 'none'` |

## 9a. Expansion stage 3 (quick reference)

**New tables** (`models.py`): `locations` (sites, `sort_order`), `floors`
(floors per site, freely named, sortable; `rooms.floor_id`/`rooms.sort_order`),
`presence` (presence – current state only, PK = user_id), `password_resets`
(token hash, 2 h), `bug_reports` + `bug_report_images` (files under `DATA_DIR`),
`feature_requests` + `feature_votes` (unique per user). Extensions: `users`
(`first_name`, `last_name`, `must_change_password`), `desks` (`desk_type`,
`assigned_user_id`), `bookings` (`auto_presence`, `auto_presence_hour`,
`auto_presence_done`). Existing databases are brought up to date by `migrations.run_upgrades()`
(`ADD COLUMN IF NOT EXISTS`).

**New modules/jobs**: `holidays.py` (Gauss's Easter algorithm; catalogue
`HOLIDAYS` of all statutory public holidays with their federal states, selection through `holidays.active`); scheduler job
`process_auto_presence` (every minute; sets presence from the configured time on the
day of the booking, at most once per booking, and clears the list after midnight local time).

**New endpoints** (`routers/extras.py`, session): `GET /api/holidays`,
`GET|POST /api/presence` (POST validates a given room number against the
room numbers in use → 422 with an error message if the number is unknown;
empty = without a room), `GET /api/room-numbers` (sorted list of the room numbers
in use, feeds the autocomplete `datalist` when marking yourself as present;
depending on the state, the interface shows only the appropriate button), `GET|POST /api/features`,
`POST|DELETE /api/features/{id}/vote` (permission `feedback.features`), `POST /api/bugreports` (multipart, max.
5 images of 5 MB each), `GET /api/bugreports/mine` (including `description`/`steps`/`comments`
for the expandable report rows on the feedback page; comments come from
`POST /api/admin/bugreports/{id}/comments`). — `routers/auth.py`: `POST /auth/password-reset/request`
(always a generic response) and `/confirm`; login/me return `must_change_password`;
if the flag is set, `deps.get_current_user` blocks all paths except
`/api/me` + `/api/me/password` (403 `PASSWORT_AENDERN` ("change password"), the frontend redirects to the profile page).
— `routers/admin/locations.py`: CRUD `locations`/`floors` (including sort order), areas with
`floor_id`/`sort_order`, `GET /settings/export` + `POST /settings/import` (without
secrets), `bugreports` (list, status, images, delete), `features` (done/delete);
layout PUT: `confirm_desk_deletion` flag – removed desks with bookings today or in the future
trigger 409 `BESTAETIGUNG_ERFORDERLICH`, confirmed deletion removes the desk
together with its bookings (CASCADE); desk assignment through `assigned_username` (AD lookup if needed).
— Booking: `auto_presence`/`auto_presence_hour` (default 8, OFF), assigned desks → 409.
— `GET /api/rooms` sorts by site → floor → order and returns
`location`/`floor`; `free-rooms` skips assigned desks and returns `beamer`.

**New settings**: `app.name` (configurable application name, default
"Shared-Desk-Buchung"), `booking.horizon_days` default **28**, `ldap.attr_first_name`
(`givenName`), `ldap.attr_last_name` (`sn`).

**New in the frontend**: start page with "My reservations today" (+ Release) and a
presence card; public holiday notice + preselection of the next working day (Mon–Fri) in
`booking/`; automatic presence option in the booking dialog; `feedback.html/js`
(requests with 👍 toggle, bug report with screenshots), `passwort-reset.html/js`,
`admin/standorte.html` (+`admin-standorte.js`), `admin/fehlermeldungen.html`
(+`admin-bugs.js`); editor: new object palette (Meeting table, Stationery cabinet,
Copier, Server, Fire extinguisher, Defibrillator, First aid kit), projector checkbox for rooms, field
"Assigned to" with search suggestions, deletion warning dialog; `api.js` handles
403 `PASSWORT_AENDERN`.

**Version 0.3** (`migrations.py` entry `0.3`): removes the area parameter
`Beamer` (projector; `DELETE FROM parameter_definitions WHERE name='Beamer' AND applies_to='room'`).
Further changes: the **booking plan** uses a viewBox camera with panning (dragging on the
`pan-surface`, hand cursor) and zoom (`booking/plan.js`: `planView`, `startPlanPan` (one finger pans, two fingers zoom),
`zoomPlanAt`, `centerPlanOnDesk`); "Show on floor plan" centres using `zimmerContaining`
(point in polygon). Presence without a timestamp; custom autocomplete list
(`setupRoomAutocomplete`, source `GET /api/room-numbers`); buttons depend on the state
(global CSS fix `[hidden]{display:none!important}`, because `button{display:inline-flex}`
overrode the `hidden` attribute). Filters: checkboxes
(`applyDeskSearch`), "At least two monitors" based on "Anzahl Bildschirme" (Number of monitors) ≥ 2. Editor:
corridor sections at both ends (`addCorridorSegment`), branches (`branchCorridorAt`,
flush from `selectedCorridorVertex`), attaching/detaching
(`coupleCorridor`/`decoupleCorridor`), corner/edge handles (`dragCorridorCorner`,
an edge handle moves one side individually), width per section
(`corridorWidth`/`setCorridorWidth`); corridor label
"Corridor section". Email validation `field_validator` (`_check_email`, only for
non-empty input). nginx: `Cache-Control: no-cache` for static files.

**Version 0.2** (`migrations.py` entry `0.2`): `users.ldap_uuid` (unique) and
`users.upn` through `ADD COLUMN IF NOT EXISTS`. **AD/LDAP** (`ldap_auth.py`): matching
primarily by `ldap_uuid` (from `ldap.attr_uuid`/objectGUID, `_uuid()` normalises
binary values to hex), fallback to `username` (= UPN from `ldap.attr_upn`, `_login_name()`);
`upsert_ldap_user(..., ldap_uuid=, upn=)`. **Room numbers for rooms**: `ExportElement.room_number`
(only `type="room"`), shown on the plan (`plan-render.js`) and in `free-rooms` (`room_number`), and
editable per room in the editor; the corridor interface shows "ID" instead of "Room number". **Default dimensions
of all objects**: dict setting `editor.object_sizes` (`{typ: {w, h}}`, `typ` = type; `_sanitize_object_sizes`
merges missing types), setting `editor.object_hover` (tooltip defaults
per object type, same merge logic), separate admin menu item **Objects**
(`admin/objektmasse.html` + `admin-objektmasse.js`: dimensions, tooltip, default text styles (label/room, in the object row), applying the room text style to an area, and the parameter catalogue with the Desk object, including "Reset to
defaults"); `typeDefaults` (`editor/objects.js`) reads from it. **Editor panning**: `startPan()`
for the middle mouse button (everywhere) and the left mouse button on free space
(`.pan-surface`, cursor `grab`/`grabbing`); corridor corners `stroke-linejoin="miter"` (an angle
instead of a curve). Initial data without lockers.

**Versioning** (`config.APP_VERSION`, `migrations.py`): schema version in
the table `schema_info`; at startup, `run_upgrades()` runs all migrations whose
version is newer than the stored one (idempotent statements; existing databases without
an entry = version "0" → complete upgrade path). The version is visible in the footer
(`/api/me → app_version`) and at `/api/health`; changelog: `docs/CHANGELOG.md`, English: `docs/en/CHANGELOG.md`
(in the help viewer only for full administrators).

**Keeping builds up to date**: the backend Dockerfile runs `apt-get upgrade` and installs
Python packages exclusively from the hashed `requirements.lock` (`--require-hashes`); the frontend uses the
floating tag `nginx:alpine` + `apk upgrade` and deliberately no external
JS libraries (no npm).

## 10. Test suite (`tests/`)

End-to-end tests (pytest + requests) against the running system – details in
`tests/README.md` (German):

- `conftest.py` – `Client` (session + automatic CSRF), fixtures `admin`, `normal_user`
  (throwaway user), `test_room` (throwaway area with 2 desks, cleans up after itself),
  clearing of failed sign-in attempts.
- `test_auth.py` – health, sign-in methods, wrong credentials/neutral errors, sign-out &
  session invalidation, cookie flags, mandatory CSRF, password change (own/admin,
  minimum length), brute-force block (429).
- `test_bookings.py` – full-day/hourly booking, conflicts (409), adjacent times,
  time window/horizon/past (422), booking for others/external people including the
  permission check, My bookings + cancellation, cancelling other people's bookings forbidden,
  availability display, effect of the settings (`history`, `show_booker`, `allow_daily`),
  admin booking overview (`/api/admin/bookings`: date range, access protection, cancellation).
- `test_admin.py` – access protection of all admin endpoints, user/role/mapping/
  parameter CRUD including error cases, effect of role changes,
  settings round trip, masking of secrets, LDAP/mail test endpoints, statistics.
- `test_security.py` – security fixes 0.16: session revocation after a
  password change, privilege escalation through roles/AD mappings, built-in roles,
  LDAP test with a changed target, settings validation, password reset without a base URL. Second round: new LDAP/mail target only with password,
  default role, user managers and normal accounts, reset throttling without
  a sign-in block, 25 parallel failed sign-ins (runs last).
- `test_fixes.py` – bug fixes 0.16: cancellations when a user is deleted,
  a desk is deactivated or a desk is assigned, import validation (duplicate names,
  colours), feedback upload without partial records, voting, security headers on 403. Second
  round: adding a role permission, swapping desk names, **parallel requests**
  (100 simultaneous calls, cross-bookings A↔B, deactivation while
  booking), import with desk assignment/draft, `editor-config`.
- `test_hardening.py` – hardening after the security review: security-critical
  settings/tests/certificates only for full administrators (including import), no raw
  network errors, password change (same password, throttling), block per
  name+IP, renaming roles/default role, NaN/infinity/limits in editor and
  import, name length/NUL, booking rights only with `admin.rooms`, bug reports per day.
- `test_rooms.py` – area CRUD, preconfigured corridors (14 rooms, corridor polyline,
  doors, 42 desks, facing placement), saving in the editor (colours, rotation,
  new desks, parameter values, duplicate names), **placement rules** (desk outside
  a room and overlaps → 422), deactivation instead of deletion if there are bookings,
  blocked deletion, export/import round trip (v2 including corridor `points`), **V1 import
  compatibility**, import validation.
- `test_regression_0161.py` – fixes 0.16.1 and access limits of individual admin permissions.
- `test_regression_0170.py` – fixes 0.17.0 and gaps found by a mutation test.
- `test_regression_0180.py` – fixes 0.18.0 (bug reports, mail certificate).
- `test_anwesenheit.py` – visibility of the presence list per level.
- `test_regression_0200.py` – booking overview, check for crossing room walls, lift.
- `test_runden_0210.py` – fixes 0.21.0 (import, outdated forms, presence).
- `browser/test_runden_0210.py` – the same version in the interface.
- `browser/test_editor_zufall.py` – random editor sequences (`ZUFALL=von-bis`, i.e. from-to; default 1–6).
- `test_buchungsserien.py` – series (permission, preview, public holidays, cancellation), calendar file and subscription, occupancy.
- `test_standorte.py` – country, region and time zone per site; `test_sprache.py` – language files and language selection;
  `test_directory_config.py` – settings of the directory connection.
- `test_modell.py` – random booking sequences against a reference model (`MODELL_SEED`, `MODELL_SCHRITTE`).
- `test_zz_client_ip.py` – forged IP headers do not bypass the sign-in block (runs last).
- `jobs_check.py` – background jobs with an adjusted clock, runs in the backend container.
- `upgrade.sh`/`upgrade_check.py` – upgrade of a 0.15.2 installation with data.
- `auth_race_check.py` – race conditions in sign-in and passwords, runs in the backend container.
- `i18n_check.py` – language files against the code, without a running application.
- `test_extras.py` – sites and floors, presence, public holidays, assigned desks, meeting tables,
  settings export/import, feedback; `test_regression_fuzz.py` – characters that cannot be stored, race conditions, edge values.
- `browser/` – the interface in Chromium (Playwright): booking, series, sites, account, mobile, all pages,
  translations, accessibility (axe-core) and the room editor (`test_editor*.py`, `test_ausrichten.py`, `test_einrasten.py`).
- `integration/` – LDAP against OpenLDAP, sign-in against Samba AD, Kerberos SSO with real tickets.
- `test_free_rooms.py` – list of free rooms: basic function, hour window,
  bool/number filters, unknown filter → 422.
- `test_misc.py` – Markdown viewer (**role-based**: user guide for everyone,
  administrator guide only for administrators), static pages, security headers,
  SQL injection/XSS attempts, disabled OpenAPI documentation.

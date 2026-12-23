# Operations manual (technical) – Shared Desk Booking

This document is intended for **technical operations** (installation, server, backups). It is
deliberately **not** shown in the application's built-in help viewer.

Log messages, code comments and some command names are in German; where they matter, this manual
explains them (see also [Troubleshooting](#35-troubleshooting)).

---

## 1. Installation and start

Requirements: Docker with the Compose plugin; for production use, also an HTTPS reverse proxy
(see [3.2](#32-https--production)).

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # adjust the values (see below)!
docker compose up -d --build
```

The application is then available at **http://localhost:8080**.

### 1.1 Environment variables (.env)

| Variable | Meaning |
|----------|---------|
| `POSTGRES_PASSWORD` | PostgreSQL database password (e.g. `openssl rand -hex 24`) – **required**. The database only picks it up on its very first start; to change it later, see below |
| `SECRET_KEY` | Secret application key (e.g. `openssl rand -hex 32`); expected by `docker-compose.yml`, but not currently used by the backend (reserved) |
| `INITIAL_ADMIN_PASSWORD` | Initial password of the `admin` account – **required on first start** (empty database); without it, the backend does not start. Has no effect afterwards |
| `APP_LANGUAGE` | Optional: `de`, `en`, `fr`, `es`, `it` or `pt` – language of the sample data and default language for a new installation; empty = German sample data, interface language according to the browser |
| `TIMEZONE` | Optional: time zone of the installation, e.g. `Europe/Paris`; empty = `Europe/Berlin` |
| `PUBLIC_BASE_URL` | Optional: public address of the application, e.g. `https://booking.example.com` – fallback if no **Base URL** (`app.base_url`) is set under *Administration*. Needed for links in emails (forgotten password) |
| `TRUSTED_PROXY` | Optional: address of an upstream HTTPS proxy (see [3.2](#32-https--production)); empty = none |
| `COMPOSE_PROFILES`, `CLAMAV_HOST` | Optional: virus scanner for uploaded images (see [3.6](#36-virus-scanner-for-uploaded-images)); empty = none |
| `HTTP_BIND` | Optional: port, or address and port, on the server, e.g. `127.0.0.1:8080`; empty = `8080` |

Put values containing `$` or `#` in single quotes (`'a$b#c'`), otherwise Docker Compose alters
them.

**Time zone:** `TIMEZONE` applies to all sites without a time zone of their own, and to logs and technical
timestamps. The backend does not start if the name is unknown. After changing it later, run
`docker compose up -d`; existing bookings keep their clock times.

**Changing the database password later:** enter the new value in `.env`, then run

```bash
docker compose up -d --wait db
docker compose exec db passwort-uebernehmen      # apply the value from .env to the database
docker compose up -d
```

Without the middle step, the database still has the old password and the backend does not start
("password authentication failed" in the log).

### 1.2 First sign-in

On first start, the account **`admin`** is created with the password from
`INITIAL_ADMIN_PASSWORD`. Empty values and publicly known placeholders (such as `bitte-aendern`,
"please change") are rejected for new installations, and the container does not start. Existing
installations are not affected.

> **Important:** at the first sign-in, the application **forces** a password change (all other
> functions stay locked until then). Passwords are stored exclusively as Argon2 hashes.

Two sample corridors (G1, G2) are also created, each with 14 rooms and 42 desks. You can change
them in the room editor under *Administration*.

## 2. Architecture / containers

| Container | Purpose | Persistence (bind mounts to the host) |
|-----------|---------|---------------------------------------|
| `frontend` | nginx: static web app + reverse proxy `/api`, `/auth` → backend | – |
| `backend` | FastAPI (Python 3.12): REST API, authentication, background jobs | `./data/app` (`/data`: keytab, mail certificate, logo, screenshots) including **logs** in `./data/app/logs/backend.log` (rotated) |
| `db` | PostgreSQL 16 | `./data/db` (the complete database files) |
| `clamav` | virus scanner, only if switched on ([3.6](#36-virus-scanner-for-uploaded-images)) | `./data/clamav` (signatures, no backup needed) |

Only the frontend port (8080) is exposed. The **database is persistent**: all data is stored
outside the containers in the project directory under `./data/` and survives
`docker compose down` and image updates. Container logs (stdout) are also available through
`docker compose logs` and are rotated by the json-file driver (10 MB × 5).

**Access logs:** only nginx logs requests. The backend runs with `--no-access-log`, so that
nobody can tell when and from which address someone marked themselves as present (requirement
V3-01). An upstream proxy should not log `/api/presence` or `/api/calendar/`
either: the address of a calendar subscription contains the person's secret link.

## 3. Operation

```bash
docker compose logs -f backend      # logs
docker compose exec db psql -U deskbooking deskbooking   # database shell
docker compose up -d --build backend                     # update the backend
```

### 3.1 Backup

Back up **three** things: the database, `./data/app` (keytab, certificates, logo, screenshots, logs)
and `.env`. While the system is running:

```bash
docker compose exec -T db pg_dump -U deskbooking deskbooking > backup.sql
sudo tar czf backup-app.tar.gz data/app .env
```

`-T` matters for calls from scripts and cron. Check that `backup.sql` ends with
`PostgreSQL database dump complete`. The backups contain credentials, so keep them somewhere
safe.

**Do not copy `./data/db` while the system is running:** the files will not be consistent with
each other, and the copy may not start. To back up the whole `./data/` directory, stop everything
first (`docker compose down`) and start it again afterwards.

**Restoring** (replaces all current data). The database must be empty and the backend stopped;
restoring into a running application mixes old and new data:

```bash
docker compose down
sudo mv data/app data/app.old                  # otherwise files added later would stay in effect (logo, certificates)
sudo tar xzf backup-app.tar.gz                 # data/app and .env
docker compose up -d --wait db
docker compose stop backend
docker compose exec -T db dropdb -U deskbooking --force deskbooking
docker compose exec -T db createdb -U deskbooking deskbooking
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U deskbooking -d deskbooking < backup.sql
docker compose exec -T db passwort-uebernehmen  # apply the database password from the restored .env
docker compose up -d
```

You can delete `data/app.old` afterwards.

The backup may come from an older version: the backend upgrades it on start. Do not restore a
backup from a **newer** version into an older application.

### 3.2 HTTPS / production

For production use, put an HTTPS reverse proxy (e.g. nginx or Traefik with TLS) in front of the
frontend container, then enable the **Secure flag** for session cookies under *Administration* →
*Booking & system*. Only do this once HTTPS works: over plain `http://`, the browser discards
every sign-in (see [3.3a](#33a-locked-out-of-administration)).

**Large uploads and long imports:** the bundled nginx accepts 27 MB per request and waits up to
5 minutes for imports. The upstream proxy must do the same; by default, nginx allows only 1 MB and
60 seconds. In its `server` block:

```nginx
client_max_body_size 27m;
proxy_read_timeout 300s;
```

**Base URL:** links in emails (forgotten password) are built exclusively from the configured base
URL – the `app.base_url` setting under *Administration* or, failing that, the `PUBLIC_BASE_URL`
environment variable. Request headers (`Origin`/`Host`) are deliberately not used for this,
because an attacker could forge them and so redirect reset links to their own server. Without a
base URL, **no** reset email is sent (error entry in the backend log).

**Upstream proxy and client IP:** the brute-force protection also counts failed attempts per IP
address. For this, the backend uses `X-Real-IP`, otherwise the **last** entry of
`X-Forwarded-For` (the one added by the proxy directly in front of it); the first entry comes from
the client and could be forged.
If there is another HTTPS proxy in front of the bundled nginx, its address must be set as
**`TRUSTED_PROXY`** in `.env` (e.g. `TRUSTED_PROXY=172.18.0.5`): nginx only accepts the client IP
from `X-Forwarded-For` if it comes from this address. Without this entry, the backend and the
lockout logic only see the proxy's address – all users then share a single counter; forged
`X-Forwarded-For`/`X-Real-IP` headers still have no effect.

- **Enter only the address of the proxy itself**, not a whole network. Separate several addresses
  with commas. Only narrow networks are allowed (IPv4 from `/16`, IPv6 from `/48`); the frontend
  container rejects any `/0` and wider networks at start with an error message (as well as invalid
  values) – it then does not start.
- **Bind port 8080 locally only** if the proxy runs on the same machine
  (`HTTP_BIND=127.0.0.1:8080` in `.env`). Otherwise clients can bypass the proxy and talk to the
  container directly.
- **Proxy directly on the same machine (not in a container):** the frontend container then sees it
  not as `127.0.0.1` but under the gateway address of the Docker network. Enter that address:

  ```bash
  docker inspect "$(docker compose ps -q frontend)" \
    -f '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}'
  ```

  The address may change after `docker compose down`. To fix it, create a
  `docker-compose.override.yml` file (choose an unused network):

  ```yaml
  networks:
    default:
      ipam:
        config:
          - subnet: 172.30.50.0/24
            gateway: 172.30.50.1
  ```
- **Check:** `docker compose logs frontend` must show the clients' addresses. If the same address
  appears everywhere, the entry is not working, and 30 failed attempts will lock everyone out.
- Implementation: at start, `frontend/docker-entrypoint.d/15-trusted-proxy.sh` writes
  `set_real_ip_from`/`real_ip_header X-Forwarded-For`/`real_ip_recursive on` to
  `/etc/nginx/conf.d/00-trusted-proxy.conf`. The corresponding message appears in the container
  log.

**Sign-in lockout:** sign-in is blocked after 10 failed attempts within 15 minutes for the
combination of **username + client IP** (so nobody can lock other people's accounts, e.g. `admin`,
from their own address). In addition, limits of 30 failed attempts per IP address and 100 in total
per username apply – this restricts guessing distributed over many addresses. The UPN and
sAMAccountName of the same AD account share the lockout per client IP. If AD cannot be reached,
the sign-in does not count as a failed attempt (except for a wrong password for a local account).
Failed attempts when changing one's own password are counted per account (10 within 15 minutes).

**Kerberos SSO:** only identities from the expected realm are accepted (`kerberos.realm`,
otherwise the realm of the service principal). If no realm can be determined, every SSO sign-in is
rejected (403, error entry in the backend log).

**AD timeouts:** at most 5 seconds for connecting and for each response, 10 in total per
operation. At most 8 operations run at the same time; further ones wait briefly and otherwise get
"unavailable" (503) – so an unresponsive AD does not block the application.

**Database connections:** the backend uses at most 40 connections (pool of 10 + 30 overflow, to
match the 40 worker threads) – below the PostgreSQL default of `max_connections = 100`.

**Database upgrades:** if a migration step fails at start, the backend stops with a message in the
log ("Datenbank-Upgrade auf Version … fehlgeschlagen", meaning "database upgrade to version …
failed"); the database remains unchanged at its previous version.

**Only one worker process:** the backend deliberately runs with a single uvicorn process. The
background jobs (reminder emails, automatic presence, clean-up) run inside the application
process; several workers would execute them more than once.

### 3.3 Kerberos SSO (server side)

- Register a service principal in AD, e.g. `HTTP/booking.example.com` (`setspn`/`ktpass`), and
  export the keytab.
- Enter the service principal under *Administration* → *LDAP & SSO*, then upload the keytab. The
  realm belongs in the service principal (`HTTP/booking.example.com@EXAMPLE.COM`) or in the
  *Allowed realm* field.
- Clients need Integrated Windows Authentication for the site (intranet zone or browser policy).
  Without a ticket, the browser shows a page with a link to password sign-in.
- **Large tickets:** an AD ticket contains all of a person's groups and can be up to 64 KB in
  size. The frontend container accepts this (`large_client_header_buffers`); an **upstream HTTPS
  proxy** must do so too – for nginx, with `large_client_header_buffers 4 64k;` in the `server`
  block. Otherwise people in many groups get "400 Bad Request".

The settings in the application are described in the [administrator guide](ADMIN_GUIDE.md).

### 3.3a Locked out of administration

Set a new password for a local account (asks for the new password, lifts any sign-in lockout and
deactivation, and ends old sessions):

```bash
docker compose exec -u appuser backend python -m app.notzugang passwort admin
```

The command prompts in German: "Neues Passwort für 'admin':" ("new password for 'admin'") and
"Wiederholen:" ("repeat"). The password needs at least 10 characters and must be changed at the
next sign-in.

If the **Secure flag** was enabled although the application is only available over `http://`, the
browser discards every sign-in. To turn it off again:

```bash
docker compose exec -u appuser backend python -m app.notzugang http
```

For "Forgot password?" to work as well, the `admin` account should have an email address. This also
requires a mail server and the base URL to be configured.

**Before switching off LDAP** while Kerberos stays enabled: AD accounts are only matched if the
domain of their sign-in name (`name@example.com`) corresponds to the Kerberos realm. Otherwise,
SSO sign-in is rejected (403, entry in the backend log).

### 3.4 Internal certificate authority for LDAPS/StartTLS

If the domain controller's certificate was issued by your own CA, place the CA certificate (PEM,
several in one file if necessary) on the Docker host:

```bash
cp firmen-ca.pem ./data/app/ldap-ca.pem
```

Replace `firmen-ca.pem` with the name of your file. No restart is needed. If the file exists, the
LDAP connection trusts **only** these certificates, otherwise the container's public CAs. Enter
the server by the host name in the certificate, not by IP address.

### 3.5 Troubleshooting

The backend log is available through `docker compose logs backend` and in
`./data/app/logs/backend.log`.

| Symptom | Cause and solution |
|---------|--------------------|
| Compose stops with "bitte in der Datei .env setzen" ("please set in the .env file") | `POSTGRES_PASSWORD` is missing from `.env` |
| "INITIAL_ADMIN_PASSWORD ist nicht gesetzt" ("is not set") or "… ist ein öffentlich bekannter Vorlagenwert" ("is a publicly known placeholder") in the backend log | New installation without an initial password of its own: set `INITIAL_ADMIN_PASSWORD` ([1.2](#12-first-sign-in)) |
| "password authentication failed" in the backend log | The password in `.env` differs from the one in the database: apply it ([1.1](#11-environment-variables-env)) |
| "Datenbank-Upgrade auf Version … fehlgeschlagen" ("database upgrade to version … failed") in the backend log | A migration step failed. The database is unchanged and still at its previous version; see the log for the cause |
| Frontend container does not start; its log shows "FEHLER: TRUSTED_PROXY …" ("ERROR: …") with "ungültigen Wert" ("invalid value") or "ein zu weites Netz" ("too wide a network") | Correct `TRUSTED_PROXY` ([3.2](#32-https--production)) |
| Sign-in appears to work, but you are signed out immediately | Secure flag enabled without HTTPS: turn it off ([3.3a](#33a-locked-out-of-administration)) |
| Sign-in blocked | Too many failed attempts ([3.2](#32-https--production)): wait or use emergency access ([3.3a](#33a-locked-out-of-administration)) |
| Everyone is locked out at once | `TRUSTED_PROXY` is missing or wrong, so all users share one address ([3.2](#32-https--production)) |
| No password reset emails; "Passwort-Reset für … nicht versendet: Basis-URL fehlt" ("password reset for … not sent: base URL missing") in the backend log | Set the base URL ([3.2](#32-https--production)). Without this log entry, check whether the mail server is configured |
| SSO returns 403; "SSO abgelehnt: …" ("SSO rejected") in the backend log | Realm unknown or not allowed ([3.3](#33-kerberos-sso-server-side)) |
| SSO returns "400 Bad Request" for some people | Large Kerberos ticket: increase the upstream proxy's header buffers ([3.3](#33-kerberos-sso-server-side)) |
| Uploads are reported as too large although the file is small enough, or a long import ends with "server unavailable" | Raise the limits of the upstream proxy ([3.2](#32-https--production)) |
| AD "unavailable" (503) | The AD server did not respond in time ([3.2](#32-https--production)) |
| "Das Datenverzeichnis /data ist NICHT beschreibbar" ("the data directory /data is NOT writable") or "WARNUNG: /data konnte nicht angepasst werden" ("WARNING: /data could not be adjusted") in the backend log | Fix the file permissions ([5a](#5a-file-permissions-of-the-data-directory)) |
| Uploading an image reports "The virus scanner cannot be reached" | The scanner is still downloading signatures after its first start, is not running, or `CLAMAV_HOST` is wrong ([3.6](#36-virus-scanner-for-uploaded-images)) |

### 3.6 Virus scanner for uploaded images

The server always rebuilds the logo and the images of custom objects from their pixels, so malicious code in the file is
not carried over. In addition, the virus scanner **ClamAV** can be switched on as a separate container. It is off
because it permanently needs around 1.5 GB of memory, and up to 3 GB while updating its signatures. In `.env`:

```
COMPOSE_PROFILES=virenscan
CLAMAV_HOST=clamav:3310
```

```bash
docker compose up -d
docker compose logs -f clamav      # on first start it downloads the signatures, which takes a few minutes
```

When you update the application (section 5b), `docker compose pull --ignore-buildable` also renews the scanner. To switch it
off, run `docker compose rm -sf clamav`, then remove both lines from `.env` and run `docker compose up -d`.

The container updates the signatures itself and needs internet access for this (`database.clamav.net`). An existing
`clamd` in your own network works too: only set `CLAMAV_HOST=name:port`, without the profile. The connection is not
encrypted and belongs in a trusted network.

If `CLAMAV_HOST` is set, the application accepts **no** images without a scan result, not even during a room import.
Detections appear as "Upload abgelehnt" ("upload rejected") in the backend log. The administration shows whether a
scanner is set up under *Booking & system*, next to the logo, and under *Objects*. Screenshots attached to bug reports are scanned as well. SVG files never reach the
server: the browser draws them into a PNG before uploading, and only that PNG is scanned and accepted.

## 3a. Supply chain security (dependencies)

- **Hashed lockfile:** the backend installs Python packages exclusively from
  `backend/requirements.lock` (fully pinned, SHA256 hashes; pip `--require-hashes`). The direct
  dependencies are listed in `backend/requirements.txt`.
- **Updating or adding a dependency:** change the entry in `requirements.txt`, then regenerate the
  lockfile and rebuild the image:

```bash
pip install pip-tools               # once (needs libkrb5-dev for gssapi)
cd backend
pip-compile --generate-hashes --strip-extras -o requirements.lock requirements.txt
docker compose build backend
```

- **Automatic scans:** on every push/PR and once a week, the GitHub Actions workflow
  `.github/workflows/supply-chain.yml` runs checks with **pip-audit** (OSV database:
  vulnerabilities and known malicious packages) and **Trivy** (own images for backend, frontend and database
  including OS layers; CRITICAL/HIGH with a fix ⇒ the run fails).
- **Dependabot** (`.github/dependabot.yml`) proposes weekly updates for Python packages, Docker
  base images and GitHub Actions – with a **7-day cooldown** to guard against freshly compromised
  releases.
- The production server needs no internet access for this – scans run in CI, and the hashes are
  checked when the image is built.

## 4. Automated tests

The tests run in a separate throwaway stack (its own database, its own port; `./data` is not
touched). Details: [`tests/README.md`](../../tests/README.md) (German).

```bash
tests/stack.sh test     # API tests and background jobs
tests/upgrade.sh        # upgrade from 0.15.2 with data
tests/stack.sh down     # remove the stack including the test database
```

## 5. Resetting to a fresh installation

**Warning: this deletes all data.**

```bash
docker compose down && sudo rm -rf ./data && docker compose up -d --build
```

## 5a. File permissions of the data directory

The directory `./data/app` (`/data` in the container) must be writable for the container user
**UID 1000** (appuser) – it holds the keytab, mail certificate, screenshots and application logs.

**Since version 0.13, this repairs itself:** the backend container starts briefly as root, uses
`chown` to give the application user the permissions for `/data`, and then immediately switches to
this unprivileged user (`backend/entrypoint.sh`). No manual intervention is needed.

For older versions (or if the `chown` in the container fails – a warning is then logged at start),
run this on the host:

```bash
sudo chown -R 1000 ./data/app
```

## 5b. Versioning and database upgrades

The application version is defined in `backend/app/config.py` (`APP_VERSION`) and shown in the
footer and at `/api/health`. Changes are documented in the [changelog](CHANGELOG.md) (older versions:
[`docs/CHANGELOG.md`](../CHANGELOG.md), German).

At start, the backend checks the schema version stored in the `schema_info` table and runs all
newer migrations from `backend/app/migrations.py` – **automatically from any older version**. The
only way back to an older version is a backup, so make one before every update
([section 3.1](#31-backup)). Then:

```bash
git pull && docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d
```

Keep your own changes in `.env` or `docker-compose.override.yml`, not in `docker-compose.yml` –
otherwise `git pull` may fail. If you previously entered `127.0.0.1:8080:80` there, **first** add
`HTTP_BIND=127.0.0.1:8080` to `.env`, then undo your change with
`git checkout docker-compose.yml` and update.

For new versions: increase `APP_VERSION`, append a migration entry in `migrations.py` (never
change existing ones), update the changelog and run `tests/upgrade.sh`. Cache busting for the
JS/CSS files is not needed: nginx makes browsers check them for changes on every visit.

## 6. Keeping dependencies up to date

A rebuild with `--pull` updates the base images (`python:3.12-slim`, `nginx:alpine`,
`postgres:16-alpine`) and system packages (`apt-get upgrade` / `apk upgrade`), unless Docker takes
the layer from its cache (use `--no-cache` to be certain).

**A rebuild does NOT update Python packages:** they are pinned in the hashed lockfile
`backend/requirements.lock`. Security updates require a new lockfile
([section 3a](#3a-supply-chain-security-dependencies)) – the CI scans and Dependabot tell you when
one is needed. The frontend deliberately uses no external JavaScript libraries (no npm).

```bash
docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d
```

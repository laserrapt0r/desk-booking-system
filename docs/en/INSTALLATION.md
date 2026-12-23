# Installation and operation – Shared desk booking

This guide covers the essentials of installing and running the system. The more detailed
[operations manual](../BETRIEB.md) is available in German only.

Log messages, code comments and some command names are in German; where they matter, this guide
explains them.

**Contents:** [Requirements](#requirements) · [Installation](#installation) ·
[Configuration](#configuration-env) · [First sign-in](#first-sign-in) ·
[HTTPS and reverse proxy](#https-and-reverse-proxy) · [Backup and restore](#backup-and-restore) ·
[Updating](#updating) · [Changing the database password](#changing-the-database-password) ·
[Emergency access](#emergency-access) · [Active Directory](#active-directory-ldap-and-kerberos) ·
[Troubleshooting](#troubleshooting) · [Reset](#resetting-to-a-fresh-installation)

## Requirements

- Docker with the Compose plugin
- For production use: an HTTPS reverse proxy (e.g. nginx or Traefik)

**Time zone:** currently fixed to `Europe/Berlin`. "Today", booking times and the daily reset of
the presence list all follow this time zone.

## Installation

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # adjust the values first, see below
docker compose up -d --build
```

The application is then available at **http://localhost:8080**.

| Container | Purpose | Persistent data |
|-----------|---------|-----------------|
| `frontend` | nginx: static web app and reverse proxy to the backend | – |
| `backend` | FastAPI: REST API, authentication, background jobs | `./data/app` (keytab, certificates, screenshots, logs) |
| `db` | PostgreSQL 16 | `./data/db` |

Only the frontend port is exposed. All data is stored in `./data/` and survives
`docker compose down` and image updates.

## Configuration (.env)

| Variable | Meaning |
|----------|---------|
| `POSTGRES_PASSWORD` | **Required.** PostgreSQL password (e.g. `openssl rand -hex 24`). The database only picks it up on its very first start; to change it later, see [below](#changing-the-database-password) |
| `SECRET_KEY` | Secret application key (e.g. `openssl rand -hex 32`). Expected by `docker-compose.yml`, but not currently used by the backend (reserved) |
| `INITIAL_ADMIN_PASSWORD` | Initial password of the `admin` account – **required on first start** (empty database); without it, the backend does not start. Has no effect afterwards |
| `APP_LANGUAGE` | Optional: `de` or `en`. Language of the sample data and default language for a new installation; empty = according to the browser |
| `PUBLIC_BASE_URL` | Optional: public address of the application, e.g. `https://booking.example.com`. Used if no base URL (`app.base_url`) is set under *Administration*. Needed for links in emails (forgotten password) |
| `TRUSTED_PROXY` | Optional: address of an upstream HTTPS proxy, see [below](#https-and-reverse-proxy); empty = none |
| `HTTP_BIND` | Optional: port, or address and port, on the server, e.g. `127.0.0.1:8080`; empty = `8080` |

Put values containing `$` or `#` in single quotes (`'a$b#c'`), otherwise Docker Compose alters
them.

Keep your own changes in `.env` or `docker-compose.override.yml`, not in `docker-compose.yml` –
otherwise `git pull` may fail.

## First sign-in

Sign in as **`admin`** with the password from `INITIAL_ADMIN_PASSWORD`. You must change it
straight away; everything else stays locked until you do. Empty values and publicly known
placeholders (such as `bitte-aendern`, "please change") are rejected for new installations, and
the container does not start.

Give the `admin` account an email address, so that "Forgot password?" works for it too. This
also requires a mail server and the base URL to be configured.

A new installation contains two sample corridors with 14 rooms each and 42 desks in total. You
can change them in the floor plan editor under *Administration*.

## HTTPS and reverse proxy

For production use, put an HTTPS reverse proxy (e.g. nginx or Traefik with TLS) in front of the
frontend container. Then:

1. Enable the **Secure flag** for session cookies under *Administration* → *Booking & system*.
   Only do this once HTTPS works: over plain `http://`, the browser would discard every sign-in
   (see [Emergency access](#emergency-access)).
2. Set the **base URL** there or `PUBLIC_BASE_URL` in `.env`. Without it, **no** password reset
   emails are sent. For security reasons, request headers are not used to build these links.
3. Set **`TRUSTED_PROXY`** in `.env` to the proxy's address, e.g. `TRUSTED_PROXY=172.18.0.5`.
   nginx only accepts the client IP from `X-Forwarded-For` if it comes from this address.
   Without it, all users share a single counter for failed sign-ins.
4. If the proxy runs on the same machine, set `HTTP_BIND=127.0.0.1:8080` in `.env`, so that
   clients cannot bypass it.

Notes on `TRUSTED_PROXY`:

- Enter only the address of the proxy itself, not a whole network. Separate several addresses
  with commas. Only narrow networks are allowed (IPv4 from `/16`, IPv6 from `/48`); with wider
  networks or invalid values, the frontend container does not start.
- If the proxy runs directly on the same machine (not in a container), the frontend container
  sees it under the gateway address of the Docker network, not `127.0.0.1`. Find that address
  with:

  ```bash
  docker inspect "$(docker compose ps -q frontend)" \
    -f '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}'
  ```

  It may change after `docker compose down`. To fix it, create a
  `docker-compose.override.yml` (choose an unused network):

  ```yaml
  networks:
    default:
      ipam:
        config:
          - subnet: 172.30.50.0/24
            gateway: 172.30.50.1
  ```

- To check, run `docker compose logs frontend`: it must show the clients' addresses. If the same
  address appears everywhere, the setting is not working, and 30 failed sign-ins will lock
  everyone out.

**Privacy:** the backend does not log requests, so that nobody can tell when and from which
address someone marked themselves as in the office. An upstream proxy should not log
`/api/presence` either.

## Backup and restore

Back up **three** things: the database, `./data/app` and `.env`. This works while the system is
running:

```bash
docker compose exec -T db pg_dump -U deskbooking deskbooking > backup.sql
sudo tar czf backup-app.tar.gz data/app .env
```

`-T` matters for scripts and cron. Check that `backup.sql` ends with
`PostgreSQL database dump complete`. The backups contain credentials, so keep them somewhere
safe.

**Do not copy `./data/db` while the system is running** – the copy may not start. To back up the
whole `./data/` directory, stop everything first (`docker compose down`) and start it again
afterwards.

**Restoring** replaces all current data. The database must be empty and the backend stopped:

```bash
sudo tar xzf backup-app.tar.gz                 # data/app and .env
docker compose up -d --wait db
docker compose stop backend
docker compose exec -T db dropdb -U deskbooking --force deskbooking
docker compose exec -T db createdb -U deskbooking deskbooking
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U deskbooking -d deskbooking < backup.sql
docker compose exec -T db passwort-uebernehmen  # apply the database password from the restored .env
docker compose up -d
```

The backup may come from an older version: the backend upgrades it on start. Do not restore a
backup from a **newer** version into an older application.

## Updating

Make a [backup](#backup-and-restore) first – it is the only way back to an older version. Then:

```bash
git pull && docker compose build --pull && docker compose up -d
```

The backend upgrades the database automatically on start, from any older version. The current
version is shown in the footer and at `/api/health`; changes are listed in the
[changelog](../CHANGELOG.md) (German).

If you previously entered `127.0.0.1:8080:80` in `docker-compose.yml`, **first** add
`HTTP_BIND=127.0.0.1:8080` to `.env`, then undo your change with
`git checkout docker-compose.yml` and update.

## Changing the database password

Enter the new value in `.env`, then run:

```bash
docker compose up -d --wait db
docker compose exec db passwort-uebernehmen      # apply the value from .env to the database
docker compose up -d
```

Without the middle step, the database still has the old password and the backend does not start
("password authentication failed" in the log).

## Emergency access

Set a new password for a local account. The command asks for the new password, lifts any sign-in
lock or deactivation and ends existing sessions:

```bash
docker compose exec -u appuser backend python -m app.notzugang passwort admin
```

If the **Secure flag** was enabled although the application is only available over `http://`,
turn it off again:

```bash
docker compose exec -u appuser backend python -m app.notzugang http
```

## Active Directory (LDAP and Kerberos)

Everything is configured in the application under *Administration* → *LDAP & SSO*; no changes to
the containers are needed. The [administrator guide](../ADMINHANDBUCH.md) (German) describes the
settings in detail.

**Internal certificate authority for LDAPS/StartTLS:** if the domain controller's certificate was
issued by your own CA, place the CA certificate (PEM, several in one file if necessary) on the
Docker host:

```bash
cp firmen-ca.pem ./data/app/ldap-ca.pem
```

Replace `firmen-ca.pem` with the name of your file. No restart is needed. If the file exists,
LDAP connections trust **only** these certificates, otherwise the container's public CAs. Enter
the server by the host name in the certificate, not by IP address.

**Kerberos SSO:**

1. Register a service principal in AD, e.g. `HTTP/booking.example.com` (`setspn`/`ktpass`), and
   export the keytab.
2. Enter the service principal under *LDAP & SSO*, then upload the keytab. Include the realm in
   the principal (`HTTP/booking.example.com@EXAMPLE.COM`) or enter it in the field for the
   permitted realm. Only accounts from this realm are accepted.
3. Clients need Integrated Windows Authentication for the site (intranet zone or browser
   policy). Without a ticket, the browser shows a page with a link to password sign-in.
4. AD tickets can be up to 64 KB in size. The frontend container accepts this; an **upstream
   proxy** must do so too – for nginx, add `large_client_header_buffers 4 64k;` to the `server`
   block.

**Before switching off LDAP** while Kerberos stays enabled: AD accounts are only matched if the
domain of their sign-in name (`name@example.com`) corresponds to the Kerberos realm. Otherwise,
SSO sign-in is rejected.

## Troubleshooting

```bash
docker compose logs -f backend      # logs
docker compose exec db psql -U deskbooking deskbooking   # database shell
```

The backend log is also stored in `./data/app/logs/backend.log`.

| Symptom | Cause and solution |
|---------|--------------------|
| Compose stops with "bitte in der Datei .env setzen" ("please set in the .env file") | `POSTGRES_PASSWORD` is missing from `.env` |
| Backend does not start on a new installation | `INITIAL_ADMIN_PASSWORD` is empty or still a placeholder |
| "password authentication failed" in the backend log | The password in `.env` differs from the one in the database: [apply it](#changing-the-database-password) |
| "Datenbank-Upgrade auf Version … fehlgeschlagen" ("database upgrade to version … failed") in the log | A migration step failed. The database is unchanged and still on its previous version; see the log for the cause |
| Frontend container does not start | `TRUSTED_PROXY` is invalid or the network is too wide |
| Sign-in appears to work, but you are signed out immediately | Secure flag enabled without HTTPS: [turn it off](#emergency-access) |
| Sign-in blocked | 10 failed attempts within 15 minutes per username and IP address, 30 per IP address or 100 per username. Wait or use [emergency access](#emergency-access) |
| Everyone is locked out at once | `TRUSTED_PROXY` is missing or wrong, so all users share one address |
| No password reset emails | Base URL missing (see the error in the backend log) or mail server not configured |
| SSO returns 403 | Realm unknown or not permitted; see the backend log |
| SSO returns "400 Bad Request" for some people | Large Kerberos ticket: increase the upstream proxy's header buffers |
| AD "not reachable" (503) | The AD server did not respond in time (5 seconds per response, 10 in total) |
| Warning about file permissions on `/data` | The data directory must be writable for UID 1000: `sudo chown -R 1000 ./data/app` |

## Resetting to a fresh installation

**Warning: this deletes all data.**

```bash
docker compose down && sudo rm -rf ./data && docker compose up -d --build
```

# Shared Desk Booking – self-hosted desk booking for hot desking

**English** · [Deutsch](README.de.md) · [Português (Brasil)](README.pt-BR.md)

**An open-source booking system for desks in shared offices** (desk sharing, hot desking):
staff book their desk on an interactive floor plan, and administrators draw the floor plans in a
graphical editor. It runs on your own server with Docker Compose and offers sign-in via Active
Directory (LDAP, Kerberos SSO) or local accounts, roles and permissions, a voluntary presence
list and reminder emails. The user interface is available in German, English, French, Spanish, Italian and Portuguese (Brazil). Management
summary: [feature overview](docs/en/FEATURES.md).

![Floor plan with desks that are available, partly booked and booked all day](docs/bilder/floor-plan.png)

![Graphical floor plan editor with a selected room and its properties](docs/bilder/floor-plan-editor.png)

## Architecture

| Container | Technology | Purpose |
|-----------|------------|---------|
| `frontend` | nginx + static web app (HTML/CSS/JS, ES modules) | User interface, reverse proxy to the API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | REST API, authentication, business logic |
| `db` | PostgreSQL 16 (open source) | Data storage |

## Quick start

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # set all three passwords/keys in this file!
docker compose up -d --build
```

Application: **http://localhost:8080** – for the first sign-in and day-to-day operation, see
[docs/en/OPERATIONS.md](docs/en/OPERATIONS.md) (initial password, backup, HTTPS, Kerberos).

Set `APP_LANGUAGE=en` in `.env` before the first start to get English sample data and English as
the default language; without it, the sample data is in German. `TIMEZONE` sets the time zone
(default `Europe/Berlin`); each site can have its own.

On first start, two sample corridors are created – each with 14 rooms along the corridor
(7 facing 7) and 2 or 4 desks per room facing each other on the left and right (without lockers
by default). You can change them in the graphical editor under *Administration*.

## Documentation

- [User guide](docs/en/USER_GUIDE.md) – everyday use (in the application under "Help", for everyone)
- [Administrator guide](docs/en/ADMIN_GUIDE.md) – administration within the application (visible there to administrators only)
- [Operations manual](docs/en/OPERATIONS.md) – installing and running the system (deliberately **not** available in the application)
- [Requirements](docs/en/REQUIREMENTS.md) · [User stories](docs/en/USER_STORIES.md) · [Source code reference](docs/en/SOURCE_REFERENCE.md)
- User and administrator guides in other languages: [German](docs/), [French](docs/fr/), [Spanish](docs/es/), [Italian](docs/it/), [Portuguese](docs/pt/)
- [Changelog](docs/en/CHANGELOG.md) · [Third-party licences](docs/en/LICENCES.md)
- [Tests](tests/README.md) (German) – more than 300 automated tests (API, LDAP/Kerberos sign-in, browser)

## Key features

- Book by the day or by the hour on an interactive, **zoomable** floor plan (SVG), in an
  accessible list view or via a **filterable list of free rooms** (e.g. height-adjustable, at
  least 2 monitors)
- The floor plan shows the rooms along the corridor, the **monitors on the desks** and a
  **↕ icon** for height-adjustable desks
- "My bookings" with cancellation; booking for others (AD users or external people)
- **Series bookings** with a preview (permission per role); bookings as a **calendar file or subscription**;
  **occupancy** by area without personal data
- Graphical floor plan editor: **canvas that extends in all directions** (adapts
  automatically), **mouse wheel zoom and panning with the middle mouse button**, rooms with
  **wall lengths in metres** (typed in or set by **dragging the walls, with snapping**),
  corridors that **go round corners** (polyline), drag and drop, **rotation and resize
  handles**, **Delete key and undo (Ctrl+Z)**, stairwells/doors/windows/cupboards/**lockers** in
  any colour, **configurable default dimensions**, placement rules (desks only in rooms, no
  overlaps), **aligning with guide lines** and even spacing, also in slanted rooms; JSON export/import
- Administration of every feature: users, roles/permissions, AD group mapping, LDAP/Kerberos,
  equipment catalogue, booking rules, mail server (including client certificates), reminder
  emails
- **Home page**: today's reservations with a release option; **presence list** for marking
  yourself as in the office or not (optionally with room number); optional automatic presence
  per booking (off by default, time selectable, reset at the end of the day – no history)
- **Calendar**: today is preselected (Monday at weekends); public holidays for more than
  200 countries and their regions, set per site; for Germany also selectable individually; you can
  add your own days off; booking horizon of 4 weeks by default
- **Several sites in different countries**: each site has its own country, region and time zone;
  bookings always use the site's local time
- **Building structure**: sites (with address) → sortable floors → sortable corridors; meeting
  tables (bookable or not), projectors per room, **assigned desks** (permanently allocated to
  local/AD users), servers/copiers/stationery cupboards and fire extinguisher/defibrillator/
  first-aid icons in the editor
- **Accounts**: password reset by email, enforced password change at next sign-in, configurable
  LDAP attributes (UUID, UPN, first/last name, display name, email)
- **Feedback**: feature requests with 👍 voting; bug reports with screenshots and a status
  workflow for administrators; settings can be exported and imported as JSON
- Security: Argon2 password hashes, server-side sessions (HttpOnly/SameSite), CSRF tokens, ORM
  parameterisation against SQL injection, strict CSP, brute-force protection; **privacy and
  security by default**
- Designed for accessibility according to BITV 2.0 (the German accessibility regulation) and
  WCAG 2.1 AA; responsive (desktop and iOS smartphones)

## Development

```bash
# Follow the logs
docker compose logs -f backend

# Database shell
docker compose exec db psql -U deskbooking deskbooking
```

The `.env` file contains the database password, the secret key and the initial admin password.

## Note on AI

This software was developed with the help of **artificial intelligence**: large parts of the
source code, tests and documentation were written and checked by Claude (Anthropic) to the
project owner's specifications; its involvement is recorded in the Git history. Automated tests
and security checks run on every change. AI-generated code can still contain errors – please
carry out your own checks before using it with real data.

The **application itself contains no AI features** and sends no data to AI services.

## Licence

This project is released under the [MIT License](LICENSE): you are free to use, modify and
redistribute it, including commercially, as long as the licence text is retained. There is no
warranty.

Emergency and fire safety signs according to ISO 7010: Wikimedia Commons, by MaxxL, AnonMoos,
M!dgard and Clemenspool (public domain or CC0), see
[pictograms](docs/en/LICENCES.md#pictograms).

The third-party components used are subject to their own, mostly permissive licences (MIT, BSD,
Apache-2.0, ISC, PostgreSQL License); `ldap3` and `psycopg` are under the **LGPL-3.0**. For the
full list and what to consider when redistributing, see [docs/en/LICENCES.md](docs/en/LICENCES.md).

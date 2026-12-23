# Shared Desk Booking – self-hosted desk booking for hot desking

**English** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Português (Brasil)](README.pt-BR.md)

**An open-source booking system for desks in shared offices** (desk sharing, hot desking):
staff book their desk on an interactive floor plan, and administrators draw the floor plans in a
graphical editor. It runs on your own server with Docker Compose and offers sign-in via Active
Directory (LDAP, Kerberos SSO) or local accounts, roles and permissions, a voluntary presence
list and reminder emails. The user interface is available in German, English, French, Spanish, Italian and Portuguese (Brazil). Management
summary: [feature overview](docs/en/FEATURES.md).

![Booking page with today’s reservations, presence, date selection and the floor plan of a corridor](docs/bilder/en-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/en-editor.png" alt="Graphical floor plan editor with a selected room and its properties"></td>
<td width="37%" valign="top"><img src="docs/bilder/en-meine-buchungen.png" alt="My bookings: list with the options to cancel or add to the calendar"><br><img src="docs/bilder/en-einstellungen.png" alt="Administration: booking and system settings"></td>
<td width="23%" valign="top"><img src="docs/bilder/en-handy.png" alt="Booking page on a phone"></td>
</tr>
<tr><td align="center">Floor plan editor</td><td align="center">My bookings and settings</td><td align="center">On a phone</td></tr>
</table>

## Features

### Booking

- **Interactive floor plan** with zoom; every desk shows its status as colour and text
- **List view** with search and filters: two monitors, docking station, height-adjustable, webcam, projector, single office
- Book by the day or by the hour – for yourself, for colleagues or for external guests
- **Series bookings** on selected weekdays, every one to four weeks, with a preview
- “My bookings” with cancellation, **calendar file or calendar subscription**, reminder emails
- Voluntary **presence list** with room number, cleared every night

### Floor plan editor

- Draw offices **to scale**: rooms with any number of corners, corridors, walls, doors, windows, furniture – more than 50 object types, plus your own with an image
- Drag and drop with **snapping, guide lines, alignment and even spacing**, also in slanted rooms
- Exact values in metres and degrees, multiple selection, copy and paste, undo
- Checks the layout: desks only inside rooms, no overlapping furniture
- **Drafts** that only go live when published; import and export as JSON

### Sites and calendar

- Sites, floors and areas; each site has its own **country, region and time zone**
- **Public holidays** for more than 200 countries, plus your own days off
- Bookable hours, booking horizon and daily limits are configurable

### Administration

- Users, **roles with individual permissions** and mapping of Active Directory groups
- **Assigned desks** for individual people, equipment catalogue, meeting tables
- **Occupancy** by area and weekday without personal data
- Optional feature requests with voting (enabled per role), bug reports with screenshots
- Mail server including client certificates; settings can be exported and imported
- Your own **logo**, legal notice and privacy policy; optional **virus scan** (ClamAV) for uploaded images

### Sign-in

- Local accounts with password reset by email
- **Active Directory** via LDAP/LDAPS and **Windows single sign-on** (Kerberos)

### Security, privacy and accessibility

- Argon2 password hashes, server-side sessions, CSRF protection, strict content security policy, lockout after failed attempts
- Privacy by default: names can be hidden, bookings are deleted 30 days after they end, nothing is loaded from third-party servers
- Designed for **WCAG 2.1 AA** and BITV 2.0 (German accessibility regulation); works on desktop and smartphone
- **Six languages**: English, German, French, Spanish, Italian, Portuguese (Brazil) – selectable per person, role or installation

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

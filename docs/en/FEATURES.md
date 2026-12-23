# Feature overview – Shared Desk Booking

*Management overview of the range of functions. As of version 0.29.1 (December 2026).*

## What is the application?

Shared Desk Booking is a web-based solution for booking desks in offices where desks are shared
(desk sharing). Staff book desks on an interactive building plan – on a PC or smartphone. It is
managed entirely through an integrated administration interface, without specialist technical
knowledge.

## Benefits at a glance

- **Less space, more flexibility**: desks are booked as needed instead of being permanently
  reserved; the filterable list of desks finds suitable desks by equipment.
- **Transparency**: the presence list and daily overview show who is in the building and which
  reservations are coming up – in strict compliance with data protection.
- **Easy to get started**: sign-in with the Windows account (Active Directory, optionally with
  single sign-on) or with local accounts; designed for accessibility in line with BITV 2.0
  (the German accessibility regulation).
- **Full control**: all rules (booking horizon, visibility, emails, permissions) can be
  configured by your own administrators.

## Functions for staff

| Area | Functions |
|---|---|
| **Booking** | Interactive, zoomable building plan with the status of each desk for the day (available / partly booked / booked all day / assigned desk / not bookable – grey, shown but cannot be selected) and a booking tooltip on hover (objects such as fire extinguishers, AEDs, first aid kits, copiers, servers or lockers show their name in a configurable tooltip); choice of period (all day or time range) in the booking dialog after selecting a desk; list of desks **grouped by room** (in ascending order of room number) with search (desk/room) and equipment filters (at least two monitors, docking station, height-adjustable, single office, projector in the room, webcam); booking for colleagues or external guests (with permission); **series bookings** with a preview, can be switched off per role |
| **Calendar** | Next working day preselected; public holidays for more than 200 countries and their regions (per site; for Germany also selectable individually), your own days off can be added, booking remains possible on every day; default booking horizon 4 weeks (configurable) |
| **Languages** | German, English, French, Spanish, Italian and Portuguese (Brazil), including the user and administrator guides; selectable by each person or enforced per role, default set in the administration |
| **Time zones** | Set per site; bookings, reminders and the presence list follow the site's local time |
| **Home page** | Today's reservations with the option to release them; mark yourself as in or not in the office, with an optional room number; presence list of everyone who has marked themselves as in the office |
| **Visible equipment** | Monitors are shown on the desks; symbols for height-adjustable desks and webcams; meeting tables, projector marking for each room; dynamic legend (shows only what occurs on the plan) |
| **Self-service** | "My bookings" with cancellation; bookings as a calendar file or calendar subscription; profile with password change; forgotten password function by email |
| **Having a say** | Feature requests with voting (👍, one vote per person, can be withdrawn), enabled per role; bug reports with screenshots directly from the application |

## Functions for administrators

| Area | Functions |
|---|---|
| **Building structure** | Several **sites** (optionally with an address) → freely named, sortable **floors** → **corridors** with rooms; the order can be chosen freely |
| **Graphical editor** | Draw floor plans to scale: rooms with any number of corners (including L-shaped) and adjustable wall section lengths, corridor sections that can be trapezoidal, desks, meeting tables, cabinets, lockers, copiers, stationery cabinets, servers, staircases (with direction arrow), doors, windows, kitchenette with appliances (coffee machine, fridge, dishwasher, water dispenser), women's/men's/accessible toilets (vector pictograms), shower, escape route signs (left/right), video conferencing system, table football, shredder and safety icons (fire extinguisher, defibrillator, first aid kit, fire alarm, assembly point and more), pictograms (reception, coat rack, phone booth, canteen, car park and more) and **custom objects** with an image; drag & drop with a fine 1 cm grid, **multiple selection** (Ctrl/Shift+click, moving together), **flush docking** (walls/corridor sections/rooms magnetically, doors/windows adopt the wall thickness; the **Shift key switches the magnet off**), **fixed angle can be set for each room corner** (small angle window opens automatically at the corner handle, "Automatic" removes the fixed angle), rotation in 15° steps (Shift/Ctrl for 1° steps) with live angle display, separate wall handles for length and width, **rotatable view** for angled parts of the building, resizing by dragging (with **Shift: keeps the aspect ratio**), zoom, undo, Del key, inserting via the context menu; colours, default dimensions and **text styles** (room text, labels) configurable; official **emergency/fire safety signs** as vector graphics; parameter catalogue directly at the desk object; **draft workflow** (save draft, publish, restore – changes only visible after publishing); **aligning with guide lines**, even spacing and matching rotation (also in slanted rooms) |
| **Assigned desks** | Permanently assign desks to individual people (local or AD) – these desks are excluded from general booking and cannot be selected on the floor plan |
| **Users & permissions** | Roles with granular permissions; permissions granted automatically through AD groups; local accounts with password rules ("change at next sign-in") |
| **Integration** | Active Directory (LDAP) fully configurable in the user interface, including attribute mapping (UUID, UPN, first/last name, display name, email) and connection test; Windows SSO (Kerberos); mail server with client certificate |
| **Booking overview** | All bookings by everyone with an adjustable date range (going back up to 30 days); administrators can cancel any booking; **occupancy** by area and weekday without personal data; bookings are permanently deleted automatically 30 days after they end |
| **Operations** | Booking rules including **daily limits** (own bookings / bookings for others, 0 = unlimited), reminder emails, application name, **logo**, **legal notice and privacy policy** in the footer, parameter catalogue; room configuration and settings can be exported/imported as JSON; bug reports with a status workflow (new → in progress → fixed) and admin comments that the person who reported the bug can see |

## Data protection & security (privacy & security by default)

- **Presence without history**: only the current state is stored; the list is cleared
  automatically at the end of the day. Automatically showing presence for bookings is
  **off by default** and must be actively selected.
- The display of the names of people who have booked and the view of past bookings can be
  switched off or are disabled by default.
- Passwords stored only as modern hashes (Argon2); brute-force lockout; server-side sessions with
  secure cookies; CSRF protection; protection against SQL injection and XSS; strict Content
  Security Policy; permission check on every access.
- **Uploaded images:** the logo and the images of custom objects are rebuilt; if switched on, a virus scanner (ClamAV) checks them and the screenshots attached to bug reports.
- **Supply chain security**: back-end packages only from a hashed lockfile
  (`--require-hashes`), automatic CI scans (pip-audit/OSV, Trivy) and
  Dependabot updates with a waiting period.
- Runs entirely **on premises** in Docker containers (PostgreSQL as the database; the back-end
  container repairs the file permissions of the data directory itself at start-up) – no
  dependency on the cloud; system packages are updated during the image build, Python packages
  selectively through the lockfile.

## Accessibility

Designed for BITV 2.0 / WCAG 2.1 AA: full keyboard operation including the room editor, screen reader support, list views
as an alternative to the graphical plan, status never conveyed by colour alone.

## Quality assurance

Over 300 automated end-to-end tests cover booking logic, permission checks, security mechanisms
and administration; complete technical documentation (requirements, user stories, source code
reference, operations manual) is available in the repository.

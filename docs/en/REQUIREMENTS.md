# Requirements specification – "Shared Desk Booking"

**As of** version 0.29.1 (December 2026) · first issued on 3 July 2026 and updated with each version since

## 1. Objective

Web-based booking system for shared desk offices: staff book desks in rooms on an interactive,
graphical floor plan – on the desktop and on a smartphone. Administrators manage rooms, desks,
users, roles and all system settings through an administration interface.

Research into common desk booking systems on the market identified the following core functions:
interactive floor plans, booking by the hour/day, equipment attributes for each desk, a "My
bookings" overview, a role/permission concept, booking for colleagues/guests, reminder
notifications and mobile use. These match the requirements below.

## 2. Constraints (technical)

| No. | Requirement |
|-----|-------------|
| R-01 | Free choice of programming language (chosen: **Python 3.12 / FastAPI**, front end HTML/CSS/JS) |
| R-02 | The application runs in a **Docker container** |
| R-03 | **Open-source DBMS** (chosen: **PostgreSQL 16**), also in a Docker container |
| R-04 | Orchestration with `docker-compose` |

## 3. Authentication & authorisation

| No. | Requirement |
|-----|-------------|
| A-01 | Sign-in with **local accounts** (username + password, secure password hashes) |
| A-02 | Sign-in against **Active Directory via LDAP(S)**; the LDAP connection is fully **configurable in the administration interface** (server, port, TLS, bind DN, base DN, filter, attribute mapping) |
| A-03 | **SSO on Windows via Kerberos** (HTTP Negotiate/SPNEGO), can be enabled/configured in the administration (service principal, keytab) |
| A-04 | **Permission and role concept** in the administration interface: roles with granular permissions; assigned directly to local users and to AD users through **AD group memberships** (group → role mapping) |
| A-05 | Signed-in users see their **display name** in the system |

## 4. Rooms & desks

| No. | Requirement |
|-----|-------------|
| RM-01 | Create/edit/delete **corridors/areas**; they have a **name and a room number** |
| RM-02 | Areas contain **rooms** with **desks** that can be booked |
| RM-03 | **Graphical room editor** in the administration: a corridor area shows a **hallway** in the middle, with **rooms** along the sides (there do not have to be rooms everywhere); all objects can be freely placed, rotated and scaled |
| RM-04 | Room configuration can be **exported and imported**; exchange format **JSON** (format version 2; version 1 is migrated automatically on import) |
| RM-05 | **Parameters/equipment attributes** for rooms and desks (e.g. number of monitors, docking station, height-adjustable); the parameter catalogue can be **managed (add, delete)** in the administration |
| RM-06 | **Default configuration:** two preconfigured corridors ("Corridor 1", "Corridor 2"), each with **14 rooms (7 facing 7)** along the hallway; the rooms contain **2 or 4 desks**, arranged **on the left and right facing each other**; **no lockers by default**; everything can be edited in the graphical editor |
| RM-15 | For each room, it can be set whether the **room size (in square metres)** is shown on the plan (**default: yes**) |
| RM-07 | In the editor, **objects can be created and placed** (rooms, desks, cabinets, **locker units**, walls, hallways/corridors, doors, windows, **staircases**, labels); **colours can be set** for objects |
| RM-08 | **Design to scale:** the floor area and the **wall lengths (length/width)** of rooms can be set in metres – numerically and **by dragging the wall lines** with **snapping** (10 cm grid and edges of neighbouring rooms) |
| RM-09 | **Hallways (corridors) can go round corners** (polyline with movable vertices, adjustable corridor width) |
| RM-10 | **Mouse operation in the editor:** move by **drag & drop**, **rotation handle** on every rotatable object (15° grid), **resize handle** at the corner of the object; **zoom with the mouse wheel** (and buttons; the booking plan can also be zoomed); **pan the view with the middle mouse button**; the **Del key** deletes the selected object; **undo function** (Ctrl+Z and button) |
| RM-14 | The editor offers a **free canvas**: objects can be placed **in all directions** (including upwards/downwards); the displayed area **grows and shrinks automatically** with its contents |
| RM-11 | **Placement rules:** desks (and cabinets) may **only be placed/moved within rooms** and must **not overlap**; checked on both client and server |
| RM-12 | The **monitors are shown** on the desks; an **icon (↕)** shows whether or not the desk is **height-adjustable** |
| RM-13 | **Default dimensions (length/width)** of new objects (desk, cabinet, room) are configurable in the administration |
| RM-16 | Furniture can be **aligned** in the editor: snapping with guide lines, matching edges/centres, even spacing, matching rotation – in the axes of the reference object, so also in slanted rooms and rotated views |

## 5. Booking

| No. | Requirement |
|-----|-------------|
| B-01 | Desks can be booked **by the hour or by the day** |
| B-02 | Configurable (admin): **how far in advance** bookings may be made (booking horizon) |
| B-03 | Configurable (admin): whether it is **shown who** has booked a desk/room |
| B-04 | Configurable (admin): whether there is a **view of past bookings** (who had booked when) |
| B-05 | **"My bookings"**: overview of your own bookings including **cancellation** |
| B-06 | **Booking for others**: for AD users (search in AD) and for **external people whose name can be entered freely** (subject to permission) |
| B-07 | No double bookings: conflict check for overlaps (on the server) |
| B-08 | **List of free rooms** for a given day (optionally a time window in hours), **which can be filtered by attributes** of the rooms or desks (e.g. height-adjustable, at least two monitors) |
| B-09 | **Series bookings** by weekday and interval with a preview; days that cannot be booked are left out. Separate permission, can be switched off per role (default: on) |
| B-10 | Own bookings as a **calendar file** and as a **calendar subscription** via a secret, revocable link; the subscription can be switched off |
| B-11 | **Occupancy** by area without personal data |

## 6. Notifications / email

| No. | Requirement |
|-----|-------------|
| M-01 | **Reminder emails** configurable: whether and **when** (lead time) they are sent |
| M-02 | **Mail server configurable in the administration** (host, port, TLS/STARTTLS, sender, user/password) |
| M-03 | Authentication at the mail server also possible with a **client certificate** (certificate + key can be stored) |

## 7. Security

| No. | Requirement |
|-----|-------------|
| S-01 | Protection against **SQL injection** (parameterised queries/ORM throughout) |
| S-02 | Protection against **XSS** (context-sensitive escaping, Content Security Policy) |
| S-03 | Protection against **CSRF** (token mechanism for all state-changing requests by signed-in users; sign-in/sign-out and password reset without a token, protected by `SameSite=Lax`) |
| S-04 | **Cookie security**: `HttpOnly`, `Secure` (configurable for HTTPS operation), `SameSite=Lax/Strict`, session rotation after sign-in |
| S-05 | Secure password storage (Argon2/bcrypt), protection against brute force (rate limiting/lockout logic) |
| S-06 | Security headers (CSP, X-Content-Type-Options, Referrer-Policy, X-Frame-Options) |
| S-07 | Authorisation check on the server for every action (no trust in the client) |

## 8. User interface & accessibility

| No. | Requirement |
|-----|-------------|
| U-01 | **Modern, intuitive** design; system name **"Shared Desk Booking"** |
| U-02 | **Responsive** booking interface (desktop browser and smartphone/iOS); administration without special mobile optimisation |
| U-03 | **Accessibility in line with German requirements** (BITV 2.0 / EN 301 549, WCAG 2.1 AA): semantic HTML, keyboard operation, sufficient contrast, ARIA, visible focus, `lang` matching the language, alternatives to purely graphical booking (list view); the room editor can also be operated entirely by keyboard, and every dragging gesture has an alternative without dragging (since 0.28.0) |
| U-04 | **Instructions in Markdown format**, available **in the system through an integrated Markdown viewer**; **role-based**: non-administrators see only the user guide (normal use), administrators also see the administrator guide (only functions within the application). **Technical operations content** (Docker, initial admin password) does not appear in the application, only in the operations documentation in the repository |

## 9. Administration (complete overview)

All functions can be managed in the administration, in particular:

- User management (local), roles & permissions, AD group mapping
- LDAP/Kerberos configuration, test function for the LDAP connection
- Room & desk management including graphical editor, JSON export/import
- Parameter catalogue (equipment attributes)
- Booking settings (horizon, hourly/daily mode, visibility of the person who booked, view of past bookings)
- Mail server & reminder emails
- System settings (e.g. cookie `Secure` flag, display options)

## 10. Extensions, stage 3

### 10.1 Building structure

| No. | Requirement |
|-----|-------------|
| ST-01 | **Several sites** can be created, optionally with an **address**; the default name is "Site" |
| ST-02 | A site has **several floors**; names can be **chosen freely** (they do not have to start at 0/1), default name "Floor"; the **order can be changed** |
| ST-03 | A floor has **several corridors**; their **order can also be changed** |

### 10.2 Editor & objects

| No. | Requirement |
|-----|-------------|
| ST-04 | New placeable objects with icons: **fire extinguisher, defibrillator (AED), first aid kit** |
| ST-05 | **"Server"** object, can be placed in rooms (shown as a rack) |
| ST-06 | **Copier** and **stationery cabinet** objects for rooms |
| ST-07 | **Meeting tables** for each room; it can be configured whether they are **bookable** |
| ST-08 | It can be defined for each room whether a **projector** is available (shown on the plan and in "Free rooms") |
| ST-09 | **Assigned desks**: administrators can **permanently assign** a desk to a local user or AD user; assigned desks are excluded from general booking and marked on the plan |
| ST-10 | **Deleting a desk removes all associated bookings**; if there are bookings for today or the future, a **warning** appears which the admin must confirm |

### 10.3 Presence (privacy by default)

| No. | Requirement |
|-----|-------------|
| AW-01 | **Presence list on the home page**: shows everyone who has marked themselves as in the office; buttons to **mark yourself as in / not in the office**, optionally with a **room number** |
| AW-02 | Optional when booking: **automatically show as in the office** on the day of the booking, with an **adjustable time (default 8:00)**; the option is **OFF by default** (privacy by default) |
| AW-03 | **No presence history**: only the current state is stored; presence that was set automatically is reset **at the end of the day at the latest** (the list is cleared every night) |
| AW-04 | People with **fixed offices/assigned desks** can also mark themselves as in or not in the office |
| AW-05 | **Privacy & security by default** are basic principles of the application |
| AW-06 | The room number field for presence offers **autocomplete** with the existing room numbers; **room numbers that do not exist are rejected** (checked on the server, with a clear **error message**); an empty field is still allowed |
| AW-07 | The buttons **depend on the current state**: "Mark me as in the office" is only visible if you are not in the office; "Mark me as not in the office" only if you are (the other button is hidden in each case) |

### 10.4 Accounts & sign-in

| No. | Requirement |
|-----|-------------|
| KO-01 | Local accounts have an **email address** |
| KO-02 | **Forgotten password function** for local accounts (reset link by email, valid for 2 h, token stored only as a hash, no user enumeration) |
| KO-03 | When an admin sets a password, a checkbox is available: **"Password must be changed at next sign-in"**; the application then enforces the change before any further use |
| KO-04 | The **LDAP attribute names** for **first name, last name, display name, UID and email address** are configurable in the administration |

### 10.5 Calendar & booking

| No. | Requirement |
|-----|-------------|
| KA-01 | Default booking horizon: **a maximum of 4 weeks** in advance; configurable |
| KA-02 | **Public holidays** of all German federal states are shown in the booking calendar; which ones can be chosen in the administration **by federal state and individually** (default: nationwide holidays); sites in other countries show the holidays of **their country and region**; your own days off and periods can be added; **booking remains possible on every day** |
| KA-03 | By default, the **next working day (Mon–Fri)** is preselected in the calendar (even if it is a public holiday) |
| KA-04 | The home page shows **today's reservations** (none, or room number and from–to) with the option to **release** them |
| KA-05 | The user interface, messages and emails are available in **German, English, French, Spanish, Italian and Portuguese (Brazil)**, as are the user and administrator guides (other documents: German and English); each person can choose unless the language is **enforced by a role**, with the default set in the administration |
| KA-06 | Each site can have its **own time zone**. Bookings use the site's local time and are not converted; "today", the booking horizon, cancellation, reminders and the clearing of the presence list follow it |

### 10.6 Feedback & operations

| No. | Requirement |
|-----|-------------|
| FB-01 | **Bug reports** by users: text fields for a description and the steps to reproduce; **image files (screenshots)** can be attached; admins can view them and change their **status (new, in progress, fixed)** |
| FB-02 | **Feature requests** with **voting**: one vote per user and request (👍 can be selected/deselected, votes can be withdrawn); sorted by votes; admins mark requests as **done** (green, at the very bottom) and can **delete** requests. Off by default; enabled per role through the `feedback.features` permission (since 0.28.0) |
| BE-01 | The **settings** in the administration can be **exported and imported as JSON** (without passwords) |
| BE-02 | **Dependencies are kept up to date during the image build** (system packages; Python packages since 0.15 through the hashed lockfile, see V15-01; front end deliberately without external JS libraries/NPM) |
| BE-03 | The **application name** is configurable (default: "Shared Desk Booking") |
| BE-04 | **Feature overview** as a Markdown document, suitable for management |
| BE-05 | **Persistence**: the database, uploads and application logs are stored outside the containers (bind mounts under `./data/`) and survive container restarts and image updates |
| BE-06 | **Versioning**: initial version **0.1**; a **changelog** is kept for each version; an **automatic upgrade path** adapts the database from **any older version** at start-up, so that no functions break |
| BE-07 | **Document visibility** in the Markdown viewer in three levels: user guide for everyone; administrator guide and feature overview **for admins only** (including admins with limited permissions); changelog (since 0.16.1), requirements, user stories and source code reference **for full administrators only** – not for normal users or admins with limited permissions |

## 12. Extensions in version 0.2

| No. | Requirement |
|-----|-------------|
| V2-01 | **AD/LDAP:** Instead of "UID/username", there are the attributes **UUID/GUID** and **User Principal Name (UPN)**; a user is **uniquely identified** by the **UUID/GUID** |
| V2-02 | **Room numbers** are assigned **to each room** in the graphical editor and shown on the plan; corridors/areas only have an **ID** (short code), not a room number |
| V2-03 | **Default dimensions (length × width)** are configurable in the administration for **all** object types that can be inserted; they are applied initially when an object is inserted in the editor |
| V2-04 | The editor view can also be **dragged with the left mouse button** (pan) on an empty area; the cursor shows a **hand icon** over empty areas |
| V2-05 | Corridors form an **angle** at corners (not rounded), so they extend into the corner right up to the wall |
| V2-06 | By default, there are **no lockers** in the corridors |
| V2-07 | Rooms can also be **trapezoidal** (free quadrilaterals): the **corners can be dragged**; they **snap to 90° angles** (relative to the neighbouring corners) and to the **walls of other rooms and to corridor edges**; the m² display calculates the area of the polygon |

## 13. Extensions in version 0.3

| No. | Requirement |
|-----|-------------|
| V3-01 | **Presence:** The time of presence is **neither shown nor recorded** |
| V3-02 | **Presence:** "Mark me as in the office" is only visible if you are not in the office; "Mark me as not in the office" only if you are |
| V3-03 | **Presence:** When clicked (empty), the room number field shows the **complete list of rooms** as a dropdown and **filters as you type**; the field is compact (the buttons fit next to it) |
| V3-04 | **Booking:** The floor plan can be **moved with the mouse** (hand cursor over the area); desks remain clickable |
| V3-05 | **Booking:** "Show on floor plan" (from "Free rooms" and "List of all rooms") **centres the relevant room** on the plan |
| V3-06 | **Booking:** "List" is now called "List of all rooms"; both lists offer the buttons **"Details / Book"** and **"Show on floor plan"** |
| V3-07 | **Filter:** "Height-adjustable" → "Height-adjustable desk"; "Number of monitors" as a **checkbox "At least two monitors"** |
| V3-08 | **My reservations** (home page) show **for whom** the booking was made |
| V3-09 | Admin overview: key figure **"Active areas"** (instead of "Active rooms") |
| V3-10 | **Room editor:** The "Corridor" object is now called **"Corridor section"**; it can be attached at **both ends**; **junctions** by means of branches (several corridor sections at one point); length/shape by dragging |
| V3-11 | **Room editor:** The area parameter "Projector" is dropped – a projector is purely a **room property** |
| V3-12 | **Creating users:** email field without additional text; **format check** only if the input is not empty; password hint "(at least 10 characters)" |

## 14. Extensions in version 0.5

| No. | Requirement |
|-----|-------------|
| V5-01 | **Administration → Bookings:** overview of **all bookings by everyone** with an **adjustable date range**; administrators can **cancel any booking** |
| V5-02 | The overview goes back **no more than 30 days** into the past; bookings are **permanently deleted automatically 30 days after they end** (background job) |
| V5-03 | **Booking:** The floor plan can be moved with the mouse from **anywhere in the drawing** (hand cursor over the whole view); desks remain clickable |
| V5-04 | **Legend:** The colour boxes show the status colours of the desks; inline styles have been replaced by CSS classes (compatible with a strict CSP) |
| V5-05 | **Room editor:** The **corridor width** can be changed with the mouse (handle on the corridor edge of each segment), and also in the properties |
| V5-06 | **Room editor:** Changing the size **does not move rotated objects** (anchor: the top left corner stays in place) |
| V5-07 | **Room editor:** "Branch from selected corner" starts **at the selected corner** and branches off **at right angles** to the corridor; if no corner is selected, a hint appears |
| V5-08 | **Room editor:** "Undo", "Save" and **"Discard and return to the list of areas"** are in a separate bar **directly above the drawing area** (below the explanatory text); "Discard" discards unsaved changes after a confirmation prompt |

## 15. Extensions in version 0.6

| No. | Requirement |
|-----|-------------|
| V6-01 | **Corridor sections are independent elements** (free quadrilaterals) that can be **removed, attached and detached individually** |
| V6-02 | The **width of each corridor section can be set individually** (with the mouse and precisely in metres); connected sections are **not** changed together |
| V6-03 | Changing width/shape **as with rooms**: **edge handles** move each side **individually** (not symmetrically in both directions); **corner handles** also allow **trapezoidal** sections |
| V6-04 | **Connected corridor sections** merge **seamlessly** – without a visible overlap and without a notch/gap (shared corner coordinates, borderless display); corners snap magnetically to the corners of other sections |
| V6-05 | **Compatibility:** Corridors in the old format (polyline) are still shown on the booking plan; the editor automatically splits them into individual sections when opened (mitred corners remain shared) |
| V6-06 | Corridor sections can be **rotated with a rotation handle** (around the centre, 15° grid) |

## 16. Extensions in version 0.7

| No. | Requirement |
|-----|-------------|
| V7-01 | **Legend:** additional row explaining the plan symbols **height-adjustable, projector, first aid kit, fire extinguisher, defibrillator** (mini icons as on the plan) |
| V7-02 | **"List of all rooms" → "List of all desks"**; the list contains the **room numbers** ("Room" column) |
| V7-03 | The list of desks has a **search field** that filters live by desk, room, equipment and status |
| V7-04 | **Floor plan:** When you **hover over a desk**, a tooltip shows **who** has booked it on the selected day and **for what period** (name only if the setting to show who has booked is enabled; assigned desks show the person they are assigned to) |

## 17. Extensions in version 0.8

| No. | Requirement |
|-----|-------------|
| V8-01 | **Booking overview:** Only the **date** is selected (no time); desks show the status for the day in **green/yellow/red/purple** (available / partly booked / booked all day / assigned desk) |
| V8-02 | The **period** (*All day* or *Time range* with from/to) is only set in the booking dialog **after clicking a desk**; the dialog shows the existing bookings for the day |
| V8-03 | **Feedback:** Under "My reports", every row is **clickable**; an expanding view shows the submitted description including the steps |
| V8-04 | **Legend:** Under "Symbols", only symbols that occur in the displayed area appear; the characters fill their icons well |

## 18. Extensions in version 0.9

| No. | Requirement |
|-----|-------------|
| V9-01 | The note "(Privacy by default: off by default)" in the booking dialog **is dropped** (the option remains off by default) |
| V9-02 | The **"Free rooms" view is dropped**; instead, the **"List of all desks"** offers the equipment filters **"At least two monitors"**, **"Docking station"** and **"Height-adjustable desk"** |
| V9-03 | The **search field** of the list of desks only filters by **desk and room** (no longer by equipment/status) |
| V9-04 | The list of desks is **grouped by room** (one group row per room); the groups are sorted **by room number in ascending order**, and the desks within a group in ascending order by name |
| V9-05 | The **first aid symbol** shows a clearly recognisable white cross that fills the circle (plan and legend) |
| V9-06 | **Room editor:** After a new object is inserted, the **page scrolls to the drawing area** and the view **centres** on the object (the zoom level is kept) |
| V9-07 | **Room editor:** All objects can also be added through a **context menu (right-click)**; the object is created **at the position of the right-click** (placement rules are checked) |
| V9-08 | **Room editor:** In the room properties, the **room number is at the very top** (above the label) |
| V9-09 | The list of desks has a **"Single office"** filter: it shows only desks that are **alone in a room** |

## 19. Extensions in version 0.10

| No. | Requirement |
|-----|-------------|
| V10-01 | **Booking plan:** When you hover over layout objects, a **tooltip with the object name** appears; active by default for **fire extinguisher, defibrillator, first aid kit, copier, server and locker unit** |
| V10-02 | The **default behaviour for each object type** is configurable in the administration; the menu item **"Object dimensions" is now called "Objects"** and combines dimensions and tooltip defaults |
| V10-03 | In the **room editor**, it can be set for each object whether the tooltip is shown (**Default / Show / Do not show**) |
| V10-04 | For the **fire extinguisher, defibrillator and first aid kit**, **no colour** can be chosen in the editor (fixed, standardised symbols) |
| V10-05 | **Booking:** Assigned desks **cannot be selected** on the floor plan |
| V10-06 | **Booking:** Desks that are booked all day can only be selected on the floor plan if you **booked them yourself** or they were booked **for you** |
| V10-07 | **Booking dialog:** The message "Please select a user first" disappears once a user has been selected; the **automatic presence option is not available** for bookings for other people |

## 20. Extensions in version 0.11

| No. | Requirement |
|-----|-------------|
| V11-01 | **Administration → Sites:** Floors show **"n areas"** (instead of "n corridors"); the heading/explanation only says **"Areas"** |
| V11-02 | New editor objects: **water dispenser, kitchenette, coffee machine, fridge, dishwasher** (own appearance, default dimensions, tooltip on by default; can be placed freely) |
| V11-03 | The list of desks has a **"Projector in the room"** filter (based on the room property "Projector available" from the editor) |
| V11-04 | **Bug reports:** In addition to changing the status, administrators can **add comments** (history); the person who reported the bug sees the replies under "My reports" |

## 21. Extensions in version 0.12

| No. | Requirement |
|-----|-------------|
| V12-01 | **Room editor:** The **"Save draft"** button saves the current state as a draft – **not visible** to users under "Book" |
| V12-02 | The **"Publish draft"** button puts the current state live (visible to users); the previous "Save" button **is dropped** |
| V12-03 | The **"Restore last published version"** button restores the most recently published state and **discards** the draft and the current edits |
| V12-04 | When the editor is opened, an existing **draft is loaded automatically** (with a note); the booking page always shows only the published state |
| V12-05 | If desks/meeting tables with **existing bookings** (today/future) are missing when **publishing**, a **confirmation prompt** appears; only after confirmation are the desks and tables **deleted together with their bookings**. "Save draft" never deletes desks, tables or bookings |
| V12-06 | The **water dispenser, kitchenette, coffee machine, fridge and dishwasher** can also be **rotated** in the editor (rotation handle, 15° grid) |

## 22. Extensions in version 0.13

| No. | Requirement |
|-----|-------------|
| V13-01 | It can be set for each desk whether a **webcam** is available; there is also a **filter** in the list of desks and an **icon on the desk**, which is explained in the **legend** |
| V13-02 | **Keyboard in the editor:** Arrow keys move objects by **0.1 m**, or by **0.01 m with Shift** |
| V13-03 | New editor objects: **women's toilet and men's toilet** (pictograms) and **shower** (pictogram in the same sign style) |
| V13-04 | New editor object **shredder** |
| V13-05 | The **editor view can be rotated freely with buttons** (15° steps, angle display, reset) |
| V13-06 | **Rooms** can be given additional **corners** by **right-clicking a wall**, and these can be removed again by right-clicking the corner handle (at least 3 corners); rooms are **always closed** (no missing walls) – shapes that go "round the corner" are also possible; the **area calculation** remains correct |
| V13-07 | Instead of length/width, the **lengths of the individual wall sections** are configured for rooms (the last wall closes the room) |
| V13-08 | **Corridor sections** are always displayed **below all other objects** |
| V13-09 | When the **view is rotated**, new objects (corridor sections, rooms, desks etc.) are inserted **rotated by the angle of the view** (true-to-life placement) |
| V13-10 | Rooms can be resized **at the edges** (move the whole wall perpendicularly) **and** at the corners – for all room shapes |
| V13-11 | Objects rotate in **15° steps** by default; with **Shift or Ctrl**, rotation is **accurate to one degree**; the angle of the view can be entered numerically |
| V13-12 | The **room label** (name, room number, m²) **rotates with the room** and can be **moved freely** with a handle |
| V13-13 | **Clicking a wall** opens a **small input field on the wall** for the length in metres; it disappears when the wall is deselected |
| V13-14 | When the **view is rotated**, **zoom (at the mouse pointer)**, **moving with the keyboard (in screen direction)** and the **selection frame** work correctly (rotating with the view) |
| V13-15 | The **staircase** does not show the label "Staircase" but a **centred direction arrow**; the **direction (up/down)** can be set |
| V13-16 | The **wall** object has the same **default colour and default thickness** as the walls of rooms |
| V13-17 | A **manually placed room label** **moves along automatically** when the room is moved |
| V13-18 | A **door or window** placed over a wall (free-standing or room wall) automatically adopts the **wall thickness** and lies **exactly on top of** the wall; the **left/right orientation remains unchanged** |
| V13-19 | **Walls, corridor sections and rooms snap flush to each other** when moved close together (magnetic, corner to corner preferred, T-junctions possible; also among themselves and with rotated elements); **room to room**, they snap so that the **wall lines overlap to form a shared wall**; likewise, the **corner and edge handles of corridor sections** snap flush to room corners, wall ends and wall lines when dragged, so that **corridor lengths end exactly at rooms and walls**; corridors and walls dock to each other at the **outer edge of the wall**, and to rooms at the **visible outer edge of the wall line** (outline + half the wall thickness, outer corners mitred; offset depends on the actual wall thickness) – wall to wall still at the centre line; if there are several targets, **very close corners always win**, otherwise the **nearest target**; the **snap radius depends on the zoom level** (constant feel on screen); covered by **browser test cases** (tests/browser) |
| V13-20 | The editor uses a **global 1 cm grid** when moving objects (instead of 10 cm), so that **rotated elements** also fit together flush; arrow keys still 10 cm (Shift: 1 cm) |
| V13-21 | The area name of the floor plan ("Floor plan …") is **not shown as a native browser tooltip** and therefore does **not cover the application's own tooltips** (desk bookings, object tooltip); the name is still available to screen readers |
| V13-22 | The **stationery cabinet** shows text **only if a label has been entered** (no fixed "Stationery" text); the labels of the **stationery cabinet and locker unit** can be **freely moved and rotated** and move along when the object is moved |
| V13-23 | During rotation (objects, corridor sections, object labels), a **small overlay shows the current angle in degrees**; it disappears when the mouse button is released |
| V13-24 | Input in the properties panel is **never lost when switching objects**: labels (name, text, room number) are applied **immediately while typing**; pending input in other fields is **applied automatically** when another object is clicked |
| V13-25 | For the **label** object, **font size, bold, italic and font colour** can be set; the **default values** are maintained in the administration under **"Objects"**; labels that have been placed are **clickable and editable** |
| V13-26 | The **list of objects** in the administration ("Objects") and the **context menu** "Add here" in the editor are **sorted alphabetically** |
| V13-27 | For the three **text items of a room** (label, room number, area), **font size, font colour, bold and italic are configurable for each room**; the **default values** are in the administration under "Objects" **in the row of the object** (room or label) |
| V13-28 | The saved default text style can be applied to **all rooms of a selectable area** (list of areas + **confirmation prompt**; affects the published layout and the saved draft) |
| V13-29 | The **parameter catalogue** is maintained in the administration under **"Objects" at the desk object** (expandable); there is **no longer a separate "Parameters" page** |
| V13-30 | The **overlap check** for desks, tables and furnishings takes the **actual rotation** of the objects into account (exact check, no bounding box approximation); the **red frame for invalid positions** follows the rotated shape of the object |
| V13-31 | **Disabled (not bookable) desks/meeting tables** are **shown** on the booking plan (grey, "not bookable", cannot be selected), included in the list of desks (without a book button) and **shown in grey in the editor**; the server rejects bookings for them |
| V13-32 | New editor objects **"Escape route left" and "Escape route right"**: official escape route sign as a **vector graphic** (door, running figure, direction arrow; mirrored for "left"); the **tooltip is active by default** |
| V13-33 | The pictograms for the **first aid kit**, **defibrillator** and **fire extinguisher** use **vector graphics** of the signs according to ISO 7010 (green cross, heart with lightning bolt, and red fire safety sign F001 respectively); sign colours are fixed; the signs can be **rotated and resized** (resize/rotation handle as with other objects) |
| V13-34 | Rooms have the attribute **"Video conferencing system available"** (default: **not set**); on the plan, a **camera symbol** at the top right of the room shows this equipment, and the symbol legend explains it |
| V13-35 | New editor objects **"Video conferencing system"** (video conferencing bar) and **"Table football"**; both can be rotated, with overlap check and the tooltip active by default |
| V13-36 | The **copier** shows text **only if a label has been entered** (no fixed "Copier" text) |
| V13-38 | Walls have **separate drag handles for length** (at the end of the wall) **and width/thickness** (on the long side) instead of the combined resize handle; each handle changes only its own dimension |
| V13-37 | **Multiple selection** in the editor with **Ctrl+click** (macOS: Cmd; alternatively **Shift+click**) to select/deselect; the selected objects are **moved together** (mouse and arrow keys) and deleted together with Del; the **properties are greyed out** meanwhile (not editable) |
| V13-39 | While the **Shift key** is held down, **magnetic snapping is switched off when dragging** (walls, corridor sections, rooms, corridor/room corners and edges, door/window docking; the 1 cm grid remains); after the key is **released**, the magnet is **automatically active again** the next time you drag; **Shift+click without moving** still selects/deselects for multiple selection |
| V13-40 | When the mouse pointer approaches the **corner handle of a room**, a **small angle window** opens automatically with the current **interior angle**; a **fixed angle** (1–359°) can be entered there (the outgoing wall rotates rigidly around the corner, wall lengths are kept, the closing wall compensates); fixed angles **are kept when dragging** corners/walls, are **saved** and are **marked in purple**; **"Automatic"** removes the fixed angle again |
| V13-41 | The back-end container **repairs the permissions of the data directory itself**: brief start as root, `chown` to UID 1000 for `/data`, then switch to the unprivileged application user (no manual `chown` needed on the host) |
| V13-42 | With the **corner drag handle** (which changes length and width at the same time), holding down the **Shift key keeps the aspect ratio** of the object (the axis that is dragged further leads); this also applies to rotated objects |
| V13-43 | The toilet objects are called **Women's toilet**, **Men's toilet** and **Accessible toilet** (new, wheelchair pictogram) and use **vector graphics** (black on a white background, rounded frame); all three can be rotated and resized, with no choice of colour (standardised signs) |

## 23. Extensions in version 0.14

| No. | Requirement |
|-----|-------------|
| V14-01 | In the administration under **Booking & system**, **daily limits** are configurable: **own bookings per person and day** (default **1**) and **bookings for other people** (internal and external combined, per booking person and day, default **6**); **0 = unlimited**; the server rejects bookings above the limit with a clear message; cancelled bookings do not count |

## 24. Extensions in version 0.15

| No. | Requirement |
|-----|-------------|
| V15-01 | The libraries used are **automatically checked for supply chain attacks**: back-end packages only from a **hashed lockfile** (`--require-hashes`), CI scans with **pip-audit** (OSV: vulnerabilities + known malicious packages) and **Trivy** (container images including OS layers) on every push and weekly, **Dependabot** updates with a 7-day waiting period |

## 25. Extensions in version 0.16

| No. | Requirement |
|-----|-------------|
| V16-01 | **Granting permissions without escalation**: anyone managing users and roles can only grant or remove administration permissions they hold themselves. System roles cannot be renamed |
| V16-02 | **Security-critical settings** (LDAP, Kerberos, mail server, base URL, cookie protection) can be changed by **full administrators only**. If the connection target changes, the stored password must be entered again |
| V16-03 | The **last active full administrator** cannot be deleted, deactivated or demoted |
| V16-04 | **Password reset links** are built only from the configured **base URL**. Password changes end all other sessions and invalidate open links |
| V16-05 | **Deactivating** an account ends its sessions and cancels its future bookings; deactivating an area with future bookings requires confirmation |
| V16-06 | A **private certificate authority** can be provided for LDAPS/StartTLS |

## 26. Extensions in version 0.19 and 0.20

| No. | Requirement |
|-----|-------------|
| V19-01 | In the editor, rooms (including their contents), groups and single objects can be **duplicated, copied and pasted**, and **rotated** by any angle. Desks receive new names; room numbers and permanent assignments are not copied |
| V19-02 | **Entering a wall length** keeps all angles of the room |
| V20-01 | New object **lift**; **desk names** are shown on the desks in the editor |
| V20-02 | A desk that extends through a wall is **highlighted**; saving remains possible as long as its centre is inside the room |
| V20-03 | **Moving a room** also moves its desks, furnishings, doors and windows |

## 27. Extensions in version 0.21

| No. | Requirement |
|-----|-------------|
| V21-01 | The **presence list** is configurable: for everyone signed in, only for roles with the permission to view it, or switched off. The home page states who can see your entry |
| V21-02 | **Emergency access** on the server in case no administrator can sign in any more |
| V21-03 | The **pictograms** used are in the public domain, CC0-licensed or original drawings; the project is under the **MIT licence** |

## 28. Extensions in version 0.27 and 0.28

| No. | Requirement |
|-----|-------------|
| V27-01 | **Large requests** are rejected before they are processed: above 64 KB without a session, above 1 MB with one. Screenshots for bug reports and the administration area are exempt |
| V28-01 | **Optional functions** such as feature requests are **switched off** after installation and updates and are enabled per role (see FB-02) |
| V28-02 | A notice appears ten minutes before the **session ends** (12 h); after signing in again in another tab, work continues without any loss |

## 29. Extensions in version 0.29

| No. | Requirement |
|-----|-------------|
| V29-01 | **Custom object types** for the floor plan: name, dimensions, tooltip, overlap rule, colour or image. Types in use cannot be deleted; export and import include them |
| V29-02 | **Uploaded images** (logo, custom objects) are rebuilt from their pixels. If a **virus scanner** is set up, nothing is accepted without its approval, screenshots included |
| V29-03 | **Logo** on the left or right of the header; the built-in **application name** follows the person's language |
| V29-04 | **Legal notice and privacy policy** in the footer, even without signing in: as an external link or as text per language |
| V29-05 | More **safety signs and pictograms** (public domain or CC0); the legend only shows what the area contains |

## 11. Out of scope (not required)

- No check-in by QR/NFC, no direct integration with Microsoft 365/Google
  (only calendar file and calendar subscription, see B-10) – common on the market, but not part of the project scope.
- No native mobile app; mobile use through the responsive browser client.

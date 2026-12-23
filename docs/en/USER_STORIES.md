# User stories – "Shared Desk Booking"

**As of** version 0.29.0 (December 2026)

Roles: **visitor** (not signed in), **user** (signed in, local or AD),
**booking manager** (may book for others), **administrator**.

Every story has acceptance criteria (AC). Priority: M = must, S = should.

---

## Epic 1: Authentication & accounts

**US-101 (M)** – As a *visitor*, I want to sign in with my **local account** (username/password), so that I can use the system.
- AC1: Incorrect credentials produce a neutral error message (no hint that would allow user enumeration).
- AC2: Passwords are stored only as a secure hash (Argon2).
- AC3: The session ID is renewed after sign-in (protection against session fixation).

**US-102 (M)** – As a *visitor* with an AD account, I want to sign in with my **Windows credentials (LDAP)**, so that I do not need a separate account.
- AC1: Authentication is performed by a bind against the configured LDAP server.
- AC2: The display name and email address are taken from AD.
- AC3: AD group memberships are read at sign-in and mapped to roles.

**US-103 (S)** – As a *Windows user*, I want to be signed in via **SSO (Kerberos)**, so that I do not have to enter a password.
- AC1: When SSO is enabled, "Windows sign-in" performs the SPNEGO handshake.
- AC2: If SSO fails, the normal sign-in remains available.

**US-104 (M)** – As a *user*, I want to see my **name displayed in the system**, so that I know who I am signed in as.

**US-105 (M)** – As a *user*, I want to be able to **sign out**, so that my session is invalidated on the server.

---

## Epic 2: Roles & permissions (administration)

**US-201 (M)** – As an *administrator*, I want to create, edit and delete **roles with granular permissions** (e.g. "book", "book for others", "manage rooms", "administration").
- AC1: Permissions are checked on the server for every action.

**US-202 (M)** – As an *administrator*, I want to **assign roles to local users**.

**US-203 (M)** – As an *administrator*, I want to **map AD groups to roles**, so that AD users receive their permissions automatically through group memberships.
- AC1: The mapping is re-evaluated at every LDAP sign-in.

**US-204 (M)** – As an *administrator*, I want to **create and deactivate local users and reset their passwords**.

---

## Epic 3: LDAP/SSO configuration (administration)

**US-301 (M)** – As an *administrator*, I want to **configure the LDAP connection in the administration interface** (server, port, LDAPS/StartTLS, bind DN + password, base DN, user filter, attribute mapping), so that I do not have to restart the application.
- AC1: A **"Test connection"** function checks the configuration and reports the result.

**US-302 (S)** – As an *administrator*, I want to **configure Kerberos SSO** (enable it, service principal, keytab upload).

---

## Epic 4: Rooms & graphical editor (administration)

**US-401 (M)** – As an *administrator*, I want to create, edit and delete **corridors/areas with a name and room number**.

**US-402 (M)** – As an *administrator*, I want to design the **appearance of a corridor in the graphical editor**: place, move, rotate and delete rooms, desks, walls, hallways, doors, windows, staircases and labels.
- AC1: Changes only take effect on "Save".
- AC2: The editor can be operated with the mouse; positions/sizes can also be edited numerically (accessibility).
- AC3: A corridor has a hallway in the middle, with rooms along the sides (there do not have to be rooms everywhere).

**US-407 (M)** – As an *administrator*, I want to **design rooms by their dimensions** (wall lengths in metres) and adjust **walls by dragging the line**.
- AC1: While being dragged, walls snap to the grid (10 cm) and to the edges of neighbouring rooms.
- AC2: The dimensions can also be set exactly as numbers (in metres).

**US-408 (M)** – As an *administrator*, I want to be able to **take hallways (corridors) round corners** and **draw in staircases and doors**.
- AC1: The hallway is a polyline with corner points that can be moved with the mouse and an adjustable width.
- AC2: Corner points can be added and removed.

**US-409 (M)** – As an *administrator*, I want to **move objects by drag and drop**, **rotate them with the mouse** using a **rotation handle** (every rotatable element, not just via the properties menu), **resize them** using a **drag handle** (including cabinets etc.), **zoom the view with the mouse wheel** and **pan it with the middle mouse button**.
- AC1: Rotation snaps in 15° steps; movement snaps to the 10 cm grid.
- AC2: Zoom is also available via buttons (+/−/fit).

**US-412 (M)** – As an *administrator*, I want to **delete** the selected object with the **Delete key** and **reverse** changes with an **undo function** (Ctrl+Z or button).

**US-413 (M)** – As an *administrator*, I want to draw on an **open canvas in all directions** (including upwards and downwards); the displayed area **grows and shrinks automatically** with its content.

**US-410 (M)** – As an *administrator*, I want **desks to be placeable only inside rooms** and **furnishings not to overlap**, so that the plans remain consistent.
- AC1: Invalid positions are marked in red in the editor and reset when the mouse button is released.
- AC2: The server rejects invalid layouts on saving with a clear error message.

**US-411 (S)** – As an *administrator*, I want to set **default dimensions (length/width)** for new objects (desk, cabinet, room) in the administration section.

**US-403 (M)** – As an *administrator*, I want to **export and import the room configuration as JSON**, so that I can back up or transfer layouts.
- AC1: The export contains rooms, elements, desks and their parameters.
- AC2: The import validates the JSON and reports errors clearly.

**US-404 (M)** – As an *administrator*, I want **two corridors ("Corridor 1", "Corridor 2") to be preconfigured when the system is first started**, so that I can develop them further in the graphical editor.
- AC1: By default, each corridor contains **14 rooms** (7 on each side, facing each other along the hallway).
- AC2: There are rooms with **two and with four desks**; the desks are arranged **on the left and right, facing each other**.
- AC3: Locker units stand along the hallway.

**US-406 (M)** – As an *administrator*, I want to **create and place objects such as cabinets and desks** in the editor and **set colours** for objects, so that the floor plan reflects the real furnishings.

**US-405 (M)** – As an *administrator*, I want to maintain a **parameter catalogue** (e.g. "Number of monitors", "Docking station") by adding and deleting entries, and set values for each room/desk.

---

## Epic 5: Booking (users)

**US-501 (M)** – As a *user*, I want to see available and booked desks for a chosen period on an **interactive floor plan** and **book** a desk – either **all day or by the hour**.
- AC1: Booked desks can be distinguished both visually and by text (screen reader).
- AC2: Double bookings are prevented on the server.
- AC3: Bookings can be made no further ahead than the configured booking horizon.

**US-502 (M)** – As a *user*, I want to be able to view and book desks in a **list view** (with equipment parameters) as an alternative (accessibility, mobile use).

**US-503 (M)** – As a *user*, I want to see my upcoming (and optionally past) bookings under **"My bookings"** and be able to **cancel** them.

**US-504 (M)** – As a *user*, I want to **see who** has booked a desk – if the administrator has allowed this – so that I can find colleagues.

**US-505 (S)** – As a *user*, I want to **look into the past** – if allowed – so that I can see who had booked when.

**US-506 (M)** – As a *booking manager*, I want to **book for other people**: for AD users (via search) and for **external people with a freely entered name**.
- AC1: The booking shows both the person it is for and the person who made it.

**US-507 (M)** – As a *user*, I want to be able to use the booking interface equally well **on a smartphone (iOS Safari) and on a desktop computer**.

**US-508 (M)** – As a *user*, I want to see a **list of available rooms for a particular day** and **filter it by features** (e.g. height-adjustable, at least two monitors), so that I can quickly find a suitable place.
- AC1: Filters are built dynamically from the parameter catalogue (number = minimum value, yes/no = feature present, text = exact value).
- AC2: It is possible to go directly from the list to the area's floor plan.

**US-509 (M)** – As a *user*, I want to **see the monitors on the desks** on the floor plan and **tell from the ↕ icon whether a desk is height-adjustable**, so that I can take in the equipment at a glance.
- AC1: The information is also available as text (list view, aria labels).

**US-510 (M)** – As a *user*, I want to be able to **zoom** the floor plan (buttons and Ctrl + mouse wheel), so that I can view even large layouts comfortably.

---

## Epic 6: Booking settings (administration)

**US-601 (M)** – As an *administrator*, I want to set the **booking horizon** (days in advance).

**US-602 (M)** – As an *administrator*, I want to specify whether the **names of people who have booked are displayed**.

**US-603 (M)** – As an *administrator*, I want to **enable/disable the history view**.

**US-604 (M)** – As an *administrator*, I want to specify whether desks can be booked **by the hour, by the day or both**, including the daily booking window (e.g. 06:00–20:00).

---

## Epic 7: Email & reminders (administration)

**US-701 (M)** – As an *administrator*, I want to **configure a mail server** (host, port, encryption, sender, login), including an optional **client certificate** for authentication.
- AC1: A test email function checks the configuration.

**US-702 (M)** – As an *administrator*, I want to **enable reminder emails and configure the lead time** (e.g. 24 h before the booking starts).
- AC1: Reminders are sent only once per booking.

**US-703 (S)** – As a *user*, I want to receive a **reminder email** when a booking is coming up (if enabled and an email address is known).

---

## Epic 8: Help & accessibility

**US-801 (M)** – As a *user*, I want to be able to read a **guide** directly in the system using a **Markdown viewer**.
- AC1: **Role-based:** non-administrators see only the **user guide** (normal use); administrators also see the **administrator guide**, which explains only functions within the application.
- AC2: Technical operating content (e.g. Docker commands, initial admin password) does **not** appear in the application, but only in the repository's operations documentation (`docs/en/OPERATIONS.md`).

**US-802 (M)** – As a *user with disabilities*, I want to be able to operate the system **by keyboard and screen reader** (BITV 2.0/WCAG 2.1 AA: contrast, focus, ARIA, semantic HTML, form labels).

---

## Epic 10: Building structure (sites & floors)

**US-1001 (M)** – As an *administrator*, I want to create and sort **multiple sites** (optionally with an address, default name "Site").

**US-1002 (M)** – As an *administrator*, I want to create and rename **floors with freely chosen names** (default name "Floor") for each site and **sort them into order**.

**US-1003 (M)** – As an *administrator*, I want to **assign corridors to floors** and set their **order**; the booking view groups the areas accordingly.

## Epic 11: Presence (privacy by default)

**US-1101 (M)** – As a *user*, I want to **mark myself as in or not in the office** with one click on the home page (optionally with a room number) and see the **presence list** of everyone who is checked in.
- AC1: Only the **current state** is stored – no history.
- AC2: People with assigned desks can check in and out too.
- AC3: The room number field offers **autocomplete** with the existing room numbers; a **room number that does not exist is rejected with an error message** (the field may still be left empty).
- AC4: Only the **button that applies** is shown: "Mark me as in the office" only when not in the office, "Mark me as not in the office" only when in the office.

**US-1102 (M)** – As a *user*, I want to be able to choose **optionally** when booking that I am **automatically shown as in the office** on the day of the booking, from a configurable **time (default 8:00)**.
- AC1: The option is **off by default** (privacy by default).
- AC2: Presence that was set automatically is reset **at the end of the day at the latest**.

**US-1103 (M)** – As a *user*, I want to see my **reservations for today** on the home page (room number, from–to) and **release** them if necessary.

## Epic 12: Accounts, passwords & attributes

**US-1201 (M)** – As a *local user*, I want to use **"Forgot password?"** to receive a reset link at the email address on file, so that I can set a new password.
- AC1: The response does not reveal whether an account exists; the link is valid for 2 hours and can be used once.

**US-1202 (M)** – As an *administrator*, I want to be able to tick a box when setting a password to specify that it **must be changed at the next sign-in**; the user is then directed to the change password page until it has been changed.

**US-1203 (M)** – As an *administrator*, I want to configure the **LDAP attribute names for first name, last name, display name, UID and email** in the interface.

## Epic 13: Equipment, assigned desks & calendar

**US-1301 (M)** – As an *administrator*, I want to add **meeting tables** and specify whether they are **bookable**, and indicate for each room whether a **projector** is available.

**US-1302 (M)** – As an *administrator*, I want to place **copiers, stationery cabinets, servers** as well as **fire extinguishers, defibrillators and first aid kits** (with icons) on the plan.

**US-1303 (M)** – As an *administrator*, I want to **permanently assign** a desk to a **local or AD user** (assigned desk).
- AC1: Assigned desks are excluded from general booking and marked on the plan.

**US-1304 (M)** – As an *administrator*, I want to be warned when **deleting a desk** if there are bookings for today or the future, and have to **give my consent**; **all associated bookings are deleted** together with the desk.

**US-1305 (M)** – As a *user*, I want the booking calendar to show the **public holidays** selected by the administrators, but still be able to book on any day; the **next working day (Mon–Fri)** is preselected.

**US-1306 (M)** – As an *operator*, I want bookings to be possible **no more than 4 weeks** in advance by default (configurable).

**US-1307 (M)** – As an *administrator*, I want to set the **country, region and time zone** for each site so that public holidays, "today" and times are right on site.
- AC1: Bookings use the site's local time; a note shows it if the browser's clock differs.
- AC2: When the time zone changes, existing bookings keep their clock times.

## Epic 14: Feedback & operation

**US-1401 (M)** – As a *user*, I want to **report bugs** (description, steps to reproduce, **screenshots as attachments**) and see the status of my reports.

**US-1402 (M)** – As an *administrator*, I want to view bug reports and **change their status** (new, in progress, fixed).

**US-1403 (M)** – As a *user*, I want to submit **feature requests** and **vote with 👍** (one vote per request, can be withdrawn); the list is sorted by votes. The function is off by default and is enabled per role (since 0.28.0).

**US-1404 (M)** – As an *administrator*, I want to **mark requests as done** (green, sorted to the very bottom) or **delete** them.

**US-1405 (M)** – As an *administrator*, I want to **export and import the settings as JSON** and configure the **application name**.

**US-1406 (S)** – As an *operator*, I want the dependencies to be updated during the **image build**.

**US-1407 (M)** – As an *operator*, I want a **versioned application** (initial version 0.1) with a **changelog**; at startup, an **automatic upgrade path** adapts the database from any older version, so that no functions break.

**US-1408 (M)** – As an *administrator*, I want to set for each room whether the **room size in m²** is shown on the plan (default: yes).

**US-1409 (M)** – As an *operator*, I want **development documents** (requirements, user stories, source code reference) to be visible in the Markdown viewer **only to full administrators** – not to normal users and not to administrators with partial permissions; only admins see the **administrator guide**.

## Epic 15: Version 0.2

**US-1501 (M)** – As an *administrator*, I want to configure the AD connection using **UUID/GUID** (unique mapping) and **UPN**, so that a user is uniquely recognised by UUID even after being renamed.

**US-1502 (M)** – As an *administrator*, I want to assign **room numbers to each room** in the graphical editor (not to the corridor); the room number appears on the plan and in the "Available rooms" list.

**US-1503 (M)** – As an *administrator*, I want to set **default dimensions for all object types** (length × width), which are applied on insertion.

**US-1504 (M)** – As an *administrator*, I want to be able to pan the editor by **dragging empty space with the left mouse button** too (indicated by a hand cursor), and I want **corridors to form an angle at corners**.

**US-1505 (M)** – As an *administrator*, I want to be able to make rooms **trapezoidal** too: I drag the **corners** of a room with the mouse; the corners **snap to 90° angles** and the walls **snap to other walls and to the corridor**.
- AC1: The first time a corner is dragged, a rectangular room automatically becomes a free-form shape; "Convert to rectangle" restores the rectangle.
- AC2: The placement rule ("desks only inside rooms") and the m² display take the polygon shape into account.

## Epic 16: Version 0.3 (fixes & refinements)

**US-1601 (M)** – As a *user*, I want to mark myself as in or not in the office without a time being recorded or displayed; only the button that applies is shown in each case.

**US-1602 (M)** – As a *user*, I want to see the **complete list of rooms** when I click the room number field while marking my presence, and a **filtered** list as I type.

**US-1603 (M)** – As a *user*, I want to **move the booking plan with the mouse** (hand cursor); desks remain clickable. "Show on floor plan" **centres the room**.

**US-1604 (M)** – As a *user*, I want **"Details / Book"** and **"Show on floor plan"** in both "List of all rooms" and "Available rooms"; in "My reservations" I can see **who** each booking is for.

**US-1605 (M)** – As a *user*, I want to filter by **"Height-adjustable desk"** and **"At least two monitors"** (checkbox).

**US-1606 (M)** – As an *administrator*, I want to add **corridor sections** at both ends and **branch** them; "projector" is only a room property; when a user is created, the email address is checked for a valid format as it is entered.

## Epic 17: Version 0.5 (admin booking overview & editor refinements)

**US-1701 (M)** – As an *administrator*, I want to see **all bookings for all people** under "Administration → Bookings", **set the date range** and be able to **cancel any booking**.
- AC1: The view goes back no more than 30 days.
- AC2: Cancelled bookings are marked as "cancelled".

**US-1702 (M)** – As an *operator*, I want bookings to be **permanently deleted automatically 30 days after they end** (data minimisation).

**US-1703 (M)** – As a *user*, I want to move the booking plan with the mouse **from anywhere in the drawing** (hand cursor); desks remain clickable. The **legend** shows the status colours of the desks.

**US-1704 (M)** – As an *administrator*, I want to change the **corridor width with the mouse** in the editor (handle on the corridor edge), and I want resizing **not to move rotated objects**.

**US-1705 (M)** – As an *administrator*, I want a **branch to start at the selected corner point** and lead off at right angles, and I want the "Undo", "Save" and **"Discard and return to the list of areas"** buttons directly above the drawing area.

## Epic 18: Version 0.6 (corridor sections as separate elements)

**US-1801 (M)** – As an *administrator*, I want every **corridor section to be a separate element** that I can **delete, attach and detach individually**.
- AC1: "Add corridor section (start/end)" creates a new, separable section at the shared end edge.
- AC2: "Attach to nearest corridor section" places the facing edge flush; "Detach" offsets the section so that it can be moved freely.

**US-1802 (M)** – As an *administrator*, I want to change the **width of each corridor section individually** – using **edge handles that move each side separately** (as with rooms, not symmetrically in both directions) and also exactly in metres.

**US-1803 (M)** – As an *administrator*, I want to use **corner handles** to make corridor sections **trapezoidal** too, and rotate them with the **rotation handle** (15° steps); the corners snap **magnetically** to the corners of other corridor sections.

**US-1804 (M)** – As a *user*, I want **connected corridor sections to merge seamlessly** – with no visible overlap and no notch leaving a gap.

## Epic 19: Version 0.7 (legend, desk list, plan tooltip)

**US-1901 (M)** – As a *user*, I want the **legend** to explain the plan symbols too: height-adjustable (↕), projector, first aid kit, fire extinguisher and defibrillator.

**US-1902 (M)** – As a *user*, I want to see all desks with their **room number** under **"List of all desks"** and filter the list using a **search box** (desk, room, equipment, status).

**US-1903 (M)** – As a *user*, I want to see, when **moving the mouse over a desk** on the floor plan, **who** has booked it on the chosen day and **for what period**.
- AC1: If "Show who has booked" is disabled, only "booked" appears instead of the name.
- AC2: Assigned desks show the person they are assigned to.

## Epic 20: Version 0.8 (booking process & feedback details)

**US-2001 (M)** – As a *user*, I want to choose **only the date** in the booking overview and see the desks in **green/yellow/red/purple** (available / partly booked / booked all day / assigned desk).

**US-2002 (M)** – As a *user*, I want to choose the period in the dialog **after clicking a desk**: **all day or a time range** (from/to); the day's bookings are shown there for guidance.

**US-2003 (M)** – As a *user*, I want to **click a row** under "My reports" and read the report I submitted (description, steps) in a **view that slides open**.

**US-2004 (S)** – As a *user*, I want the legend to show only **symbols that occur in the displayed area**.

## Epic 21: Version 0.9 (desk list with equipment filters)

**US-2101 (M)** – As a *user*, I want to filter by equipment in the **"List of all desks"** using the checkboxes **"At least two monitors"**, **"Docking station"** and **"Height-adjustable desk"**; the separate "Available rooms" view is dropped in return.

**US-2102 (M)** – As a *user*, I want the list's **search box** to filter only by **desk and room**, and the booking dialog to do without the addition "(Privacy by default: off by default)".

**US-2103 (M)** – As a *user*, I want to see the desk list **grouped by room** (one group row per room, rooms sorted in ascending order of room number), so that desks that belong together are listed together.

**US-2104 (S)** – As a *user*, I want to recognise the **first aid symbol** clearly: a white cross that fills the green circle (on the plan and in the legend).

**US-2105 (M)** – As an *administrator*, I want to be able to add new objects in the editor via a **context menu (right-click)** at the point clicked as well; when inserting via the toolbar, the **page scrolls automatically to the drawing area** and centres on the object (the zoom level is retained).

**US-2106 (M)** – As an *administrator*, I want to enter the **room number** at the **very top** of the room properties; as a *user*, I want to use the **"Single office"** filter to see only desks that are **the only one in a room**.

## Epic 22: Version 0.10 (tooltips for plan objects)

**US-2201 (M)** – As a *user*, I want to see a small tooltip with the object name on the booking plan when **hovering over a fire extinguisher, defibrillator, first aid kit, copier, server or locker unit**.

**US-2202 (M)** – As an *administrator*, I want to set the **default tooltip behaviour** for each object type under **Administration → Objects** (previously "Object dimensions").

**US-2203 (M)** – As an *administrator*, I want to specify **for each object in the editor** whether a tooltip appears (default as set under "Objects", show or do not show).

**US-2204 (M)** – As a *user*, I want **not to be able to select assigned desks** on the floor plan, and to be able to select desks that are **booked all day** only if I booked them myself or they were booked for me (in order to cancel them).

**US-2205 (M)** – As a *booking manager*, I want the error message to **disappear once a user has been selected** when I book for others, and the **automatic presence option** (which applies only to myself) to be **hidden**.

## Epic 23: Version 0.11 (kitchen objects, projector filter, bug report comments)

**US-2301 (M)** – As an *administrator*, I want to be able to place **water dispensers, kitchenettes, coffee machines, fridges and dishwashers** in the editor too; they show a tooltip on the booking plan by default.
- AC1: Like other furnishings, the kitchen objects are **rotatable** (rotation handle, 15° steps) and resizable.

**US-2302 (M)** – As a *user*, I want to filter by **"Projector in the room"** in the desk list.

**US-2303 (M)** – As an *administrator*, I want to add **comments to a bug report** (history with timestamps); as the *person who reported it*, I see these replies under "My reports".

**US-2304 (S)** – As an *administrator*, I want to see the number of **areas** per floor under "Sites" (consistent naming instead of "corridors").

## Epic 24: Version 0.12 (editor drafts)

**US-2401 (M)** – As an *administrator*, I want to save a **draft** in the editor that is **not visible** under "Book", so that I can prepare alterations.

**US-2402 (M)** – As an *administrator*, I want to **publish** a draft; only then do users see the new version. The previous "Save" button is removed.
- AC1: If desks with bookings for today or the future are missing from the published version, a **confirmation prompt** appears; once confirmed, the desks are deleted **including all bookings**.
- AC2: "Save draft" never deletes desks or bookings.

**US-2403 (M)** – As an *administrator*, I want to use **"Restore last published version"** to bring back the most recently published version; the draft and current edits are discarded.
- AC1: When the editor is opened, an existing draft is loaded automatically (with a notice).

## Epic 25: Version 0.13 (webcam, rotation, free-form rooms)

**US-2501 (M)** – As a *user*, I want to see and filter by whether a desk has a **webcam** (icon on the desk, entry in the legend, filter in the list).

**US-2502 (M)** – As an *administrator*, I want to move objects **by 0.1 m with the arrow keys**, and **by 0.01 m with Shift** (fine adjustment).

**US-2503 (M)** – As an *administrator*, I want to place **toilet pictograms (women/men)**, a **shower pictogram** and a **shredder** in the editor.

**US-2504 (M)** – As an *administrator*, I want to **rotate the view freely** (buttons, 15° steps) and have **new objects inserted to match the rotation angle**, so that I can represent angled parts of the building realistically.

**US-2505 (M)** – As an *administrator*, I want to add new **corner points** to rooms by **right-clicking a wall** and remove them again at the corner handle; rooms **always remain closed** and the **m² display** is still correct (even for L-shapes).

**US-2506 (M)** – As an *administrator*, I want to set the **length of each wall section** of a room individually in metres; the last wall closes the room.

**US-2507 (S)** – As a *user*, I want **corridor sections always to lie beneath all other objects**.

**US-2508 (M)** – As an *administrator*, I want to resize rooms **at the edges and corners**, **rotate objects to the exact degree** (Shift = 15° steps), **move the room label freely** (it rotates with the room) and **click a wall** to enter its length in a small field directly on the plan.

**US-2509 (M)** – As an *administrator*, I want zoom (at the mouse pointer), moving by keyboard (in screen direction) and the selection frame to work correctly when the **view is rotated**.

**US-2510 (M)** – As an *administrator*, I want to see a **direction arrow** instead of the label on a **staircase** and set the direction (**up/down**).

**US-2511 (M)** – As an *administrator*, I want a **door or window** that I drag onto a wall to adopt the **wall thickness** automatically and lie **exactly over** the wall (without protruding at the front or back); its position **along the wall** is retained. New **walls** look like room walls (colour/thickness).

**US-2512 (M)** – As an *administrator*, I want a **manually positioned room label** to **move with the room** when the room is moved.

**US-2513 (M)** – As an *administrator*, I want **walls and corridor sections to snap flush together** when I move them close to each other – including to their own kind, when rotated and at room walls – so that there are no visible offsets or gaps; when **dragging the corridor corner points** (length/width), the corners also snap flush to wall ends and other corridor sections. To make this possible in the first place, objects snap to a **fine 1 cm grid** instead of 10 cm.

**US-2514 (M)** – As a *user*, I want the **tooltips on the floor plan** (desk bookings, object names) **not to be covered by the area name tooltip** ("Floor plan …").

**US-2515 (M)** – As an *administrator*, I want the **stationery cabinet** to show text only if I have entered a **label**, and I want to be able to **move and rotate the labels of stationery cabinets and lockers freely**.

**US-2516 (M)** – As an *administrator*, I want to see the **current angle in degrees** in small text next to the mouse pointer when **rotating** an object, corridor section or label; the display disappears as soon as I release the mouse button. In addition, **corridor lengths** should **snap flush to room corners and walls** via the corner and edge handles – with a snap radius that adapts to the zoom.

**US-2517 (M)** – As an *administrator*, I want corridors and walls to snap flush with the **outer edge of the wall** (the side facing the corridor) – not the centre of the wall – and the **nearest** target to be chosen when several are within range, so that the magnet predictably snaps to where I am aiming. The snapping scenarios are covered by **automated browser tests**.

**US-2518 (M)** – As an *administrator*, I want **rooms to snap magnetically** too: to **other rooms** so that the **walls overlap** (one shared wall instead of double lines), to **corridor sections** with the visible **outer edge** of the wall line, and to free-standing walls.

**US-2519 (M)** – As an *administrator*, I want a **label to be applied immediately as I type**, so that my input is **not lost** if I click another object straight afterwards.

**US-2520 (M)** – As an *administrator*, I want to be able to set the **font size**, **bold/italic** and **font colour** for the **label** object – with **default values** that I maintain centrally under **"Objects"** in the administration section. I must be able to **click and edit placed labels again at any time**.

**US-2521 (S)** – As an *administrator*, I want the **object list** in the administration section and the **context menu** in the editor to be **sorted alphabetically**, so that I can find objects quickly.

**US-2522 (M)** – As an *administrator*, I want to be able to set the **font size, font colour, bold and italic** separately for a room's **label, room number and floor area** – with default values that I maintain in the administration section under "Objects", **directly in the "Room" row**.

**US-2523 (M)** – As an *administrator*, I want to be able to apply the default text style **to all rooms in an area**: choose the area from a **list**, confirm the **safety prompt** – done.

**US-2524 (S)** – As an *administrator*, I want to maintain the **parameter catalogue** directly with the **desk** object under "Objects" instead of on a separate page.

**US-2525 (M)** – As an *administrator*, I want to be able to place **rotated desks** (e.g. inserted in a rotated view) just as **close together** as unrotated ones – the collision check and the red frame for invalid positions must follow the **actual rotation**.

**US-2526 (M)** – As a *user*, I want to **see desks that are not bookable** on the floor plan (marked in grey, "not bookable"), so that the plan shows the room in full – naturally, I cannot book them.

**US-2527 (M)** – As an *administrator*, I want to place **escape route signs (left/right)** as pictograms in the editor; on the booking plan they show a **tooltip with the object name by default**.

**US-2528 (M)** – As an *administrator*, I want to be able to mark rooms with the attribute **"Video conferencing system available"** (default: not set) and place the objects **Video conferencing system** and **Table football** in the editor.

**US-2529 (S)** – As an *administrator*, I want the **copier** to show text only if I have entered a **label**.

**US-2530 (M)** – As an *administrator*, I want to **select several objects at once with Ctrl+click** and **move them together** (with mouse and keyboard); the properties are **greyed out** in the meantime, so that no ambiguous changes are made.

**US-2531 (M)** – As an *administrator*, I want to be able to change the **length and width of walls separately** using drag handles (one handle at the end of the wall, one on the long side) – the combined handle always changed both at once.

**US-2532 (M)** – As an *administrator*, I want objects to rotate in **15-degree steps** by default and **to the exact degree** only while the **Shift or Ctrl key** is held down, so that layouts can be aligned neatly without fiddling.

**US-2533 (M)** – As an *administrator*, I want magnetic elements to **stop being magnetic for as long as I hold down the Shift key** – the magnet only takes effect again once I release the key and move the object again – so that I can also deliberately place objects just beside a snap position.

**US-2534 (M)** – As an *administrator*, I want a **small window to open automatically near a room corner**, in which I can see the **angle of the corner** and **set it to a fixed value**; **"Automatic"** releases the angle again. Fixed angles should also be retained when I continue editing the room.

**US-2535 (M)** – As an *operator*, I want the backend container to **repair the file permissions of the data directory itself at startup**, so that uploads and logs work even if Docker created the directory as root – without my having to run `chown` manually on the host.

**US-2536 (M)** – As an *administrator*, I want to **keep the proportions** when **resizing with the corner handle** while holding down the **Shift key**, so that symbols are not distorted when enlarged.

**US-2537 (M)** – As an *administrator*, I want to see the toilet objects as **pictograms** (black on a white background, rounded frame) – as **clean vector graphics** –, they should be called **Men’s toilet** and **Women’s toilet**, and I also want to be able to place an **"Accessible toilet"** object (wheelchair pictogram).

**US-2538 (M)** – As an *administrator*, I want to set **daily limits** under **Booking & system**: at most **1 own booking** per person and day (default) and at most **6 bookings for other people** (internal and external combined) per booking person and day – so that desks remain fairly distributed and nobody "books out" the plan. 0 means unlimited.

**US-2539 (M)** – As an *operator*, I want the **libraries used to be checked automatically for supply chain attacks**: builds accept only hash-verified packages, CI scans (pip-audit, Trivy) run on every push and weekly, and dependency updates arrive as reviewed pull requests after a waiting period.

**US-2540 (M)** – As a *user*, I want to book a desk as a **series** for several days and see beforehand which dates will be left out. As an *administrator*, I want to be able to **switch this off per role**.

**US-2541 (S)** – As a *user*, I want to see my bookings in my **calendar application** without typing them in.

**US-2542 (S)** – As an *administrator*, I want to see the **occupancy** of the areas without analysing people.

**US-2543 (M)** – As an *administrator*, I want to bring desks in the editor **level with each other** easily, space them evenly and match their rotation, even in slanted rooms.

**US-2544 (M)** – As an *administrator*, I want to **enforce the language through the role**. Otherwise the browser's language applies and users choose for themselves.

**US-2545 (M)** – As an *administrator*, I want to **duplicate, copy and rotate** rooms including their contents so that I do not have to draw similar rooms several times.

**US-2546 (M)** – As an *administrator*, I want to decide **who can see the presence list** (everyone, authorised roles only, nobody). As a *user*, I want to know who can see my entry before I add it.

**US-2547 (M)** – As an *operator*, I want **emergency access** on the server in case no administrator can sign in any more.

**US-2548 (M)** – As an *administrator*, I want to operate the **room editor entirely by keyboard** and move plans without dragging.

**US-2549 (M)** – As an *administrator*, I want to **enable feature requests per role**; they are hidden unless enabled.

**US-2550 (M)** – As an *administrator*, I want to create **custom object types** with an image, dimensions and tooltip and use them in the editor like the built-in ones.

**US-2551 (M)** – As an *administrator*, I want to show our **logo** at the top left or right and provide a **legal notice and privacy policy** in the footer, either as links or as text.

**US-2552 (S)** – As an *operator*, I want uploaded images to be checked by a **virus scanner**.

## Epic 9: Security (cross-cutting)

**US-901 (M)** – As an *operator*, I want the system to prevent **SQL injection, XSS and CSRF** effectively and to set **secure cookies** (HttpOnly, SameSite, Secure) and security headers.

**US-902 (M)** – As an *operator*, I want **failed sign-ins to be rate-limited** (brute-force protection).

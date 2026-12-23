# Administrator guide – Shared Desk Booking

This guide describes **administration within the application**. It is intended for users with
administration permissions and is available in the system under **Help**.
(The technical operations documentation – installation, server, backups – is not part of the
application and is held by your technical operations team.)

You can reach all sections via the **Administration** menu item.

---

## 1. Overview

The dashboard shows key figures (users, active areas, desks, today's bookings) and links to all
administration sections.

## 2. User management

- **Creating local users**: username, display name, email (optional, format is checked),
  password (at least 10 characters; stored only as a hash) and roles.
- **Editing**: change the display name and email (both for local accounts only; otherwise they
  come from AD), roles and active status; for local accounts you can set a **new password**
  (password reset). This ends all of the account's current sessions.
- **AD users** appear automatically after they first sign in. Their passwords and
  personal details are managed by Active Directory; they receive roles through the
  AD group mapping (see below).
- You cannot delete or deactivate your own account.
- There must always be at least one active **full administrator** (all three administration
  permissions) whose permissions do not depend on AD: a local account, or an AD account with a
  manually assigned role. Changes to users or roles that would remove the last one are
  rejected.
- **Deleting** or **deactivating** a user cancels their current and future bookings (the desks
  become available again). Deactivating also ends all sessions immediately and invalidates any
  open password reset links; after reactivation, the user has to sign in again. Assigned desks
  remain assigned.

## 3. Roles, permissions & AD groups

Permissions are granted through **roles**:

| Permission | Meaning |
|------------|---------|
| Book desks | Create bookings for yourself |
| Book for other people (AD users and external guests) | Create bookings for AD users and external people (only effective together with "Book desks") |
| Create series bookings (in addition to booking) | Book several dates at once (only effective together with "Book desks"). Initially included in all roles |
| View the presence list (only needed if it is restricted to authorised roles) | Only relevant if the list is restricted to authorised roles (section 6) |
| View, submit and vote on feature requests | Shows the "Feature requests" section on the feedback page. **Initially not included in any role** |
| Manage rooms, desks and the room editor; view and cancel all bookings | Maintain corridors/areas, rooms and desks; **also view all bookings with names** (even if "Show who has booked a desk" is switched off) **and cancel them** |
| Manage users, roles and AD group mappings | User and permission management |
| Manage system settings (booking, LDAP, email, parameters) | Booking rules, LDAP, email, parameters; also bug reports and feature requests |

The built-in roles are **Administrator**, **Booking manager** and **User** (system roles: they
cannot be deleted or renamed, and permissions other than "Create series bookings" and the one for feature requests can only be added, not removed – they are
referenced by name, for example as the default role for AD users). You can define your own roles
freely. A role can only be renamed by someone who has all of its administration permissions
themselves; the role currently set as the default role for AD users can be neither deleted nor
renamed (choose a different default role first).

**Switching off series bookings:** untick "Create series bookings" in the roles concerned; this also
works for system roles. Permissions from several roles add up: anyone who has the
permission through any of their roles can book series. Dates already booked are kept.

**Enabling feature requests:** feature requests are switched off initially, including after an update from an older
version. Tick "View, submit and vote on feature requests" in the roles that should use them. The Administrator role
needs it too in order to manage requests. Without the permission, the feedback page only shows the bug report section.
Existing requests and votes are kept.

**Enforcing a language:** the role form lets you set a language for all users with the role. It applies to the
interface, emails and the calendar subscription, and the choice in the profile is locked. People who are
signed in switch the next time they open a page. With *Do not enforce*, the person's own choice in the profile applies,
otherwise the default from section 6 (as delivered, the browser's language). If a person's roles enforce different
languages, the alphabetically first role takes precedence. The setting cannot take effect before sign-in.

**Security-critical settings for full administrators only:** all LDAP and Kerberos settings
(including the keytab), the mail server, port, encryption, credentials and client certificate,
the base URL and cookie security can only be **changed** by someone who has **all**
administration permissions – this also applies to importing settings. Otherwise, anyone
controlling these settings could gain access to any account by using their own sign-in or mail
server. The LDAP connection test and the test email are likewise available to full
administrators only; their error messages state only the type of error, while details are in
the backend log.

**Protection against privilege escalation:** you can only grant or remove administration
permissions that you have yourself – this applies to roles, role assignments to users, AD group
mappings and the default role. You cannot edit or delete accounts with administration
permissions that you do not have yourself (e.g. a full administrator), nor reset their
passwords. User managers can still freely manage ordinary users and the booking permissions
("Book desks", "Book for other people"). This means that someone who only has "Manage users,
roles and AD group mappings" cannot make themselves a full administrator.

**AD groups → roles:** enter an AD group (full DN or just the group name/CN) and choose the
role. AD users receive the **mapped** roles automatically each time they sign in, based on
their group memberships – and lose them if a group no longer applies. Roles assigned
**manually** (under *Users*) are not affected by this synchronisation and are kept when the
user signs in – even if the same role later also comes from a group. Only **direct**
memberships (`memberOf`) are taken into account, not nested groups and not the primary group
(usually "Domain Users"). If there is no matching group mapping, the configured **default role**
applies (see LDAP settings). It is also kept if you manually give the user additional roles. If
you do not want this, remove it from the user: as long as they have another role, it will not
come back when they sign in.

## 3a. Sites & floors

Under *Sites* you set up the building structure: **sites** (with an optional address; default
name "Site") contain **floors** (named as you like; default name "Floor", unique within a site). Use the arrow
buttons to change the order. You assign a corridor to a floor, and set its position in the
order, under *Areas*; the booking page sorts the areas accordingly (site · floor – corridor).

Each site also has these settings:
- **Country** and **region**: they determine which public holidays are shown when booking. If left empty,
  the selection under *Booking & system* applies. Municipal holidays and those that only apply in parts of
  a region may be missing; add them as custom holidays if you need them.
- **Time zone**: a suitable one is suggested for the country; please check the suggestion for countries with
  several time zones. If left empty, the time zone of the installation applies (`TIMEZONE`, see the operations manual).

Bookings always use the **local time of the site** and are not converted for anyone. "Today", the booking
horizon, reminder emails and the daily clearing of the presence list follow it as well. If you change the time
zone or assign an area to a different site, existing bookings keep their clock times: 8:00 stays 8:00. The
bookable hours (e.g. 6:00 to 20:00) are the same for all sites.

## 4. Corridors/areas & graphical editor

Under **Areas** you manage the bookable areas (typically a **corridor** with rooms):
name, ID (short code), description, site/floor assignment, active/inactive.
"Graphical editor" opens the floor plan.

### 4.1 Basic principles

- **Deactivating** an area with current or future bookings has to be confirmed; the bookings
  are cancelled in the process.
- An area has a **corridor** in the middle, with **rooms** along the sides. The corridor can
  **turn corners**, and there do not have to be rooms everywhere.
- **Scale:** 1 m = 100 px. The editor provides an **open canvas**: you can draw in **all
  directions**; the area shown grows and shrinks automatically with its contents.
- **Desks** may only be placed **inside rooms**; desks, tables, cabinets and lockers must **not
  overlap** – invalid positions are marked in red and reset when you release the mouse button;
  this is also checked when saving. What counts is the **centre** of the desk; if the desk
  extends through a wall, it is **marked in orange** (for information only). If a room is
  reshaped or made smaller, its desks stay where they are; if a desk is then no longer inside
  any room, it is **marked in red** until you move it or adjust the room.
- **Size:** including its margin, a plan may be at most **200 m × 200 m**; the editor tells you
  when saving if objects are further apart than that.

### 4.2 Objects

Use the toolbar to add: **Room, Desk, Meeting table, Corridor section, Wall, Door, Window,
Cabinet, Locker unit, Stationery cabinet, Copier, Server, Staircase, Lift, Fire extinguisher,
Defibrillator, First aid kit, Water dispenser, Kitchenette, Coffee machine, Fridge, Dishwasher,
Women’s toilet, Men’s toilet, Accessible toilet, Shower, Escape route left/right (green escape
route signs, tooltip on by default), Video conferencing system, Table football, Shredder,
Label** (the "Add here" context menu in the editor lists the same objects alphabetically).
Kitchen objects can be placed freely (e.g. the coffee machine on the kitchenette); like
cabinets, the shredder is subject to the overlap check. Corridor sections are always drawn
beneath all other objects. You can set a **colour** for every object – except the standardised
signs (Fire extinguisher, Defibrillator, First aid kit, Escape route left/right,
Women’s/Men’s/Accessible toilet); you maintain the default dimensions of new objects under the
*Objects* menu item.

The palette is divided into groups that you can expand and collapse; the browser remembers this. It also contains more
**safety signs** (Fire alarm, Fire hose reel, Assembly point, Emergency telephone, Eye wash, Emergency shower) and
**pictograms** (Reception, Coat rack, Phone booth, Quiet room, Canteen, Library, Mail room, Notice board, Snack machine,
Drinks machine, Plant, Waste bin, Recycling, All-gender toilet, Bicycle parking, Car park, EV charging point). They have
no adjustable colour, can be placed freely and appear in the legend of the booking plan as soon as the area contains them.
If something is missing, create **custom objects** ([section 4a](#4a-objects-dimensions--tooltip)).

- **Meeting tables**: use "Bookable (active)" to control whether they can be booked.
- **Rooms**: enter a **room number** for each room (shown on the plan and in the desk list on
  the booking page). Room numbers belong to rooms – corridors/areas are only given an **ID**
  (short code) under *Areas*. The **"Projector available"** property is shown on the plan
  (projector symbol). Use **"Show room size (m²)"** to control for each room whether the floor
  area calculated from the wall dimensions appears on the plan (default: on).
- **Assigned desks**: in the desk properties, enter a username (local or AD, with search
  suggestions) under **"Assigned to"**. The desk is then permanently allocated and excluded
  from general booking; an empty field = shared desk.
- **Deleting a desk**: when you save, removed desks are **deleted along with all their
  bookings**. If there are bookings for today or later, a **warning** appears first, which you
  must explicitly confirm.

### 4.3 How to use the editor

- **Inserting:** add new objects using the **toolbar** or by **right-clicking the canvas**
  (context menu) – with a right-click, the object is created **where you clicked** (placement
  rules are checked). When you insert from the toolbar, the page automatically scrolls to the
  canvas and the view centres on the new object (the zoom level is kept).
- **Selecting several objects:** **Ctrl+click** (macOS: Cmd; alternatively **Shift+click**)
  selects several objects (click again to deselect).
  The selection is moved together (drag any object in the selection or use the arrow keys) and
  deleted together with **Del** (after confirmation); the properties are greyed out while
  several objects are selected. The **selection frame** is quicker: **Shift + drag** on empty space adds all
  objects inside the frame to the selection – furniture if its centre is inside, rooms, corridors and walls only
  if they are completely inside.
- **Aligning while dragging:** furniture snaps to the edges and centres of neighbouring furniture and to the walls
  and the centre of its room; coloured **guide lines** show what it is aligned with. This follows the rotation of
  the object you are dragging: in a slanted room, "the same height" means parallel to its walls. With
  neighbours at a different rotation, only the centres snap. **Shift** turns snapping off.
- **Aligning a selection:** select two or more pieces of furniture and click an edge or centre under **Align**. The
  piece with the **solid outline** is the reference and stays where it is – initially the one selected last; click
  another one in the selection to make it the reference. Rooms, corridors, walls, doors and windows in the selection are not moved. Left, right, top and bottom are as you see them on the screen, even in a rotated view.
  **Spacing ↔/↕** evens out the gaps between three or more objects. **Match rotation** applies the rotation
  of the reference, or that of the nearest wall for a single object, by the shortest turn – so desks facing each
  other keep facing each other. If objects would overlap or desks would be outside a room, nothing is changed.
- **Duplicating and copying:** **"Duplicate"** (Ctrl+D) places a copy of the selection in the
  nearest free space, to the right of it if possible; **"Copy"** (Ctrl+C) and **"Paste"**
  (Ctrl+V) do the same in two steps. With **right-click → "Paste copy here"** you choose the
  position yourself. A **room** is copied with its desks, furniture, doors and windows, and
  shares a wall with the original. Afterwards the whole copy is selected and can be moved
  together. Desks are given new names; please set **room numbers and desk assignments** again.
- **Rotating the selection:** enter an angle in degrees and click **↺/↻** next to it. Rooms
  rotate with their contents; a selection of several objects rotates as a whole around its
  centre. If this would put desks outside a room or make them overlap, the rotation is
  rejected.
- **Moving:** click and drag an object; a room takes its desks, furniture, doors and windows
  with it (global 1 cm grid – so even rotated elements fit together flush). **Walls, corridor
  sections and rooms** snap flush to each other magnetically when moved (corner to corner
  preferred, T-junctions possible): rooms snap to rooms so that the **wall lines overlap to
  form a shared wall**; corridors and rooms line up with the **visible outer edge** of walls.
  **Doors and windows** dock to the nearest wall when released: they take on the **wall
  thickness**, align parallel to the wall and lie exactly on top of it; their position along
  the wall is kept. **Shift key = magnet off:** as long as you hold Shift while dragging,
  nothing snaps magnetically (only the 1 cm grid remains) – so you can deliberately place
  elements just next to a snap position. Once you release the key, the magnet is active again
  the next time you drag; Shift+click without moving still adds objects to or removes them from
  the selection.
- **Editing properties:** labels (name, text, room number) are applied **immediately as you
  type**; all other fields are applied at the latest when you leave the field or click another
  object – your input is not lost.
- **Label object:** free text on the plan with adjustable **font size**, **bold**, **italic**
  and **text colour** (properties panel). You maintain the defaults under
  **Administration → Objects**, directly in the "Label" row.
- **Video conferencing system:** use the **"Video conferencing system available"** checkbox to
  mark rooms accordingly (default: not ticked); a camera symbol appears on the plan at the top
  right of the room.
- **Room text style:** for the three texts shown for a room (**Label, Room number, Floor
  area**), you can set the font size, text colour, bold and italic for each room ("Text style"
  section in the room properties). Defaults: **Administration → Objects**, "Room" row. There
  you can also apply the saved default text style to **all rooms in an area** (choose the area
  and confirm the prompt; affects the published layout and any saved draft).
- **Object labels:** stationery cabinets and lockers only show their label if one has been
  entered. The label has a **yellow handle** for moving it freely and a **rotation handle**
  next to it (15° steps; hold Shift/Ctrl for 1° steps);
  when you move the object, the label moves with it.
- **Wall size:** walls have **two separate drag handles** – at the **end of the wall** for the
  **length** (drags along the wall) and on the **long side** for the **width/thickness** (drags
  at right angles to it). As usual, exact values are in the properties (length/depth in
  metres).
- **Rotating:** while you rotate, a small overlay next to the mouse pointer shows the **current
  angle in degrees** (it disappears when you release the mouse button).
  Every rotatable object has a **rotation handle** (circle above it);
  dragging rotates in **15° steps**; hold **Shift or Ctrl** to rotate in **1° steps**.
- **Resizing:** drag handle at the corner of the object (also for cabinets, lockers etc.).
  Hold the **Shift key** to keep the **aspect ratio** – the axis you drag further leads and the
  other follows.
- **Room walls:** when a room is selected, **edge handles appear on all walls** (including
  polygonal rooms): dragging moves the whole wall at right angles (resizing the room at that
  edge) and snaps to neighbouring rooms, walls and corridors (Shift = magnet off). A **click
  without dragging** selects the wall (highlighted) and opens a **small field right next to the
  wall** where you enter the length in metres – it disappears when you deselect the wall. All
  wall lengths are also listed in the properties. When you change a length, only the
  **neighbouring wall moves, staying parallel**; all angles are kept (a rectangle stays a
  rectangle, an L-shaped room stays right-angled). If the shape does not work with that length,
  the editor tells you and changes nothing.
- **Room label:** the name, room number and m² figure rotate with the room and can be **moved
  freely** using the yellow handle. Unless you have positioned it yourself, the block sits at
  the top centre of a rectangular room, and otherwise centrally **inside** the room – including
  L, U and T shapes. In narrow rooms the block is shown vertically or smaller. The symbols for
  projector and video conferencing system sit in the top right corner of the room or, for
  free-form rooms, in the nearest corner where they fit.
- **Handles:** when you are zoomed far out on large plans, the handles keep a minimum size that
  you can still grab; zoom in for detailed work on small objects.
- **Room corners (trapezium):** every room also has **corner handles** (green). Dragging a
  corner reshapes the room freely – including into a **trapezium**. Walls must not cross each
  other: such a shape is marked in red and reset when you release the mouse button. The corners
  snap to **90° angles** (relative to the neighbouring corners), to the walls of other rooms
  and to corridor edges. The first time you drag a corner, a rectangle automatically becomes a
  free-form shape; use **"Convert to rectangle"** (properties) to return to a rectangle. The m²
  figure and the "desks only inside rooms" rule take the actual shape into account.
- **Setting fixed corner angles:** when the mouse pointer comes **close to a corner handle**, a
  **small angle window** opens automatically showing the corner's current **interior angle**.
  Enter a **fixed angle** (1–359°) there:
  the outgoing wall rotates rigidly around the corner together with all subsequent corners (all
  their wall lengths are kept), and the closing wall adjusts to fit. Fixed angles are also kept
  when you **drag other corners or walls**, are **saved with the layout** and are marked in
  **purple** on the corner handle. If several fixed angles cannot be kept at the same time, the change is
  rejected; removing a corner also removes the fixed angles of its neighbours. Use **"Automatic"** to remove the fixed angle – the corner
  can then be dragged freely as usual.
- **Corridor sections:** a corridor consists of **independent corridor sections** (free-form
  quadrilaterals). Each section can be **deleted (Del), attached and detached individually** and
  has its **own width**. **Corner handles** reshape the section freely – including into a
  **trapezium**; the corners snap **magnetically and exactly** to the corners of other corridor
  sections (seamless attachment) and **flush to wall ends, wall lines and room walls** – so
  corridor lengths line up with walls without any offset.
  As with rooms, **edge handles** move **each side individually**, so you can change the width
  on one side instead of symmetrically. The edge you move also snaps into place: it runs
  **exactly through nearby room and wall corners** or lies **flush with the outer edge of
  walls** (the snap radius adapts to the zoom).
  The **rotation handle** (circle inside the section, or above it for narrow sections)
  **rotates** the whole section around its centre (15° steps; hold Shift/Ctrl for 1° steps).
  Enter exact widths in metres in the properties.
  **"Add corridor section (start)"** and **"Add corridor section (end)"** create a new,
  separable section at the shared end edge; **"Branch from selected corner"** (click a corner
  first) creates a perpendicular branch that lies flush. **"Attach to nearest corridor
  section"** places the facing edge flush against the nearest section, and **"Detach"** offsets
  the section so that you can move it freely.
  Attached sections share an edge and run into each other **without a notch or overlap**.
  Existing corridors from earlier versions are automatically split into individual sections when
  you open the editor (the joins remain seamless).
- **Navigation:** **mouse wheel** = zoom (around the mouse pointer); pan the view with the
  **middle mouse button** or – on empty space – by **holding down the left mouse button** (the
  pointer turns into a hand there); buttons +/−/"Fit to view".
- **Corridors** form an **angle** at their corner points and run right into the corner up to
  the wall (no curve).
- **Tooltip for each object:** in the object properties, under **"Tooltip on the booking
  plan"**, choose between *Default* (as set under the "Objects" menu item), *Show* and *Do not
  show*.
- **Deleting:** remove the selected object with the **Del key** or the button.
- **Undo:** **Ctrl+Z** or the "↶ Undo" button (up to 60 steps).
- **Keyboard:** you can move selected objects with the arrow keys by **0.1 m**, or with
  **Shift by 0.01 m** (fine adjustment); all values can also be edited as numbers.
  **Tab** moves through the objects on the plan, **Enter** selects one (with **Ctrl**, several), Enter again
  goes to the properties and **Esc** back to the object; Esc on the plan clears the selection. The arrow buttons on
  the plan also move the visible section.
- **Without a mouse:** under **Corners** in a room's properties you set the position and angle of each corner
  ("Automatic" releases a fixed angle), insert corners and remove them. The **label position** and the **corner for
  the branch** of a corridor section are fields there too.
- **Rotating the view** (display only; labels remain readable): the **↺/↻** buttons rotate the
  view in 15° steps; you can also **enter any angle as a number** ("Reset" returns to 0°). When
  the view is rotated, **new objects are inserted to match the rotation angle**, **zooming
  stays correctly centred on the mouse pointer**, and **moving with the arrow keys follows the
  screen direction** – so you can faithfully draw parts of a building that really do stand at
  an angle. The **corner handles** of a room or corridor section drawn in the rotated view snap
  to the **screen horizontal/vertical** of the neighbouring corners (right angles, just as at
  0°).
  "Reset" rotates back around the centre of the view – the part you are working on stays in
  view; **saving and publishing** leave the rotation, zoom and visible section unchanged.
- **Staircase:** the object shows a **centred direction arrow** (no "Staircase" label). Use the
  **Stair direction** property to choose **Up ↑** or **Down ↓**.
- **Adding and removing room corners:** **right-clicking a room wall** inserts a new **corner
  point** there (L-shaped rooms that go around a corner are possible too); **right-clicking a
  corner handle** removes the corner (at least three corners). Rooms are always closed – there
  are never any open wall sections; the m² figure follows the actual shape.
- **Wall sections:** in the room properties, the **length of each wall section** is set
  individually in metres (instead of length/width); the last wall closes the room and results
  from the others.
- **Size & position:** resizing does **not move objects, even rotated ones** – the top left
  corner (relative to the object's orientation) stays in place as an anchor.
- **Actions (draft & publishing):** directly above the canvas you will find
  **"↶ Undo"**, **"Save draft"** (saves the current state as a draft – not yet visible under
  "Book"), **"Publish draft"** (makes the current state live for all users; the warning still
  appears if you delete desks with bookings), **"Restore last published version"** (discards
  the draft and your current edits and restores the last published version) and **"Discard and
  return to the list of areas"**. If someone else has saved the same area in the meantime, the
  editor asks before overwriting it. A saved draft is loaded automatically the next time you
  open the editor (with a message).

### 4.4 Desks

For each desk you maintain its name, whether it can be booked, its colour, an assigned person
if applicable, and the **equipment parameters** (e.g. number of monitors, height-adjustable).
Monitors and the ↕ symbol (height-adjustable) are shown directly on the desk. For deleting desks
with bookings, see "Deleting a desk" above (warning with confirmation).

If a desk is set to **not bookable**, its future bookings are cancelled when you publish; if it
is **assigned** to a person, **other** people's future bookings for this desk are cancelled. The
editor shows the number of cancelled bookings after publishing.

### 4.5 Export / import

Under *Areas* you can export the entire room configuration (areas, floor plans, desks,
parameters) as **JSON**, including the address, country, region and time zone of the sites, and import it
again. The import creates missing sites with these details, including sites without areas; existing sites are left unchanged; if the country or time zone of an existing
site differs, a note is shown. The import updates areas by their ID and desks by
their name; older export files (version 1) are converted automatically. Duplicate desk names
within an area and invalid colour values are rejected with an error message; desks that are
deactivated by the import lose their future bookings. If a whole area is deactivated in the
file, its future bookings are cancelled and counted in the notes.

- **Equipment:** parameters that the file lists without a value for a desk or area are removed during the import, so a
  backup restores the state at that time.
- **Assigned desks:** if the system does not know an assigned person (not even in AD) or their
  account is deactivated, the entire import is rejected and the name is stated. Create the
  account or remove `assigned_username` from the file.
- **Placement:** desks outside a room and overlaps are imported but reported as notes. The
  editor will not save the area again until they have been fixed.
- **Custom objects:** the file contains your custom object types including their images. The import creates missing ones;
  existing ones stay unchanged, and a note appears if they differ. The permission for rooms is sufficient for this.

## 4a. Objects (dimensions & tooltip)

Under the **Objects** menu item (previously "Object dimensions") you set two defaults for each
object type: the **default tooltip behaviour** on the booking plan ("Tooltip on the booking
plan" checkbox; on by default for Lift, Fire extinguisher, Defibrillator, First aid kit, Copier,
Server, Locker unit, Water dispenser, Kitchenette, Coffee machine, Fridge, Dishwasher,
Women’s/Men’s/Accessible toilet, Shower, Escape route left/right, Video conferencing system,
Table football, Shredder and all other safety signs and pictograms – desks always show their bookings instead) and the default
dimensions (length × width/depth in centimetres) for **all** objects that can be inserted in the
editor – from rooms, desks and cabinets to the safety icons. These dimensions are applied
initially when you insert an object in the graphical editor; existing objects stay unchanged.
Use "Reset to defaults" to restore the original values (then save).

### Custom objects

On the same page, under **Custom objects**, you can create additional object types, such as a table tennis table or your
company mascot. This requires the permission for settings. For each object type you specify:

- **Name:** shown in the editor, in the tooltip and in the legend (there only for types with an image). It is not translated and must be unique.
- **Dimensions** and **tooltip on the booking plan**, as for the built-in objects.
- **Furniture:** if ticked, the object must not overlap desks or other furniture (like a cabinet).
- **Image** (optional): PNG, JPEG, GIF, WebP or SVG up to 5 MB and 16 megapixels. Top views and simple pictograms on a transparent
  background work well. Without an image, an area in the chosen **colour** with the name is shown.

In the editor, these types are listed under "Custom objects" and can be moved, rotated and resized like all others. Name,
image, tooltip and "Furniture" take effect in all plans immediately, dimensions and colour only for newly inserted objects.
If something already overlaps after you switch on "Furniture", it is shown in red in the editor, and the area can only be
saved again once this has been fixed. A type can
only be deleted once no plan and no draft contains it; the message names the areas concerned.
There can be at most 200 types, and their converted images may take up at most 8 MB in total.

The server rebuilds uploaded images from their pixels; everything else in the file is discarded. If a virus scanner is
set up (operations manual), it checks every file first. Only use images for which you hold the necessary rights.

## 4b. Bookings (all people)

Under **Bookings** you can see **all bookings for all people** within an adjustable **date
range** – with desk, room, area, "Booked for"/"Booked by" and status.
You can **cancel** current and future bookings there (after confirmation; they are then marked
as "cancelled"); bookings that have ended can no longer be changed.

**Retention:** bookings are **automatically and permanently deleted 30 days after they end**
(nightly background job, and also when the backend starts). The same job removes expired sessions, expired
password reset links and old entries of the login lockout. The overview can therefore go back
no more than 30 days.

**Occupancy:** below the list you can see, for each area, what share of the freely bookable desks is booked: on
average, by weekday and on the busiest day. Monday to Friday are counted, without the site's public holidays;
assigned desks and deactivated desks are left out. A desk counts as booked even if it is only taken for a few
hours. The figures are based on the desks that exist today. They contain no information about people; in areas with
only one or two desks, however, conclusions may still be possible.

### Note on file uploads (PEM, keytab)

If your browser runs in a sandbox (Snap/Flatpak, e.g. Firefox on Ubuntu), it is not allowed to
read files from some folders. An error message to this effect then appears when you upload –
copy the file to your **home folder** and select it again.

## 5. Parameter catalogue

You maintain the parameter catalogue under **Objects**, directly in the row for the **Desk**
object (the "Parameters…" button expands the catalogue):
equipment features with a name, scope (desk/room/both) and data type (number, yes/no, text).
Parameters can be added and deleted; their values are set in the editor. The **desk list** on
the booking page can also be filtered by the features "Number of monitors", "Docking station"
and "Height-adjustable".

## 6. Booking & system settings

- **Application name:** leave empty for the built-in name in each person's language ("Shared Desk Booking", in German
  "Shared-Desk-Buchung" and so on). A name of your own applies in all languages.
- **Logo:** upload an image file (PNG, JPEG, GIF, WebP or SVG up to 5 MB and 16 megapixels) and show it on the left before the name or at
  the top right. It also appears on the sign-in page. Uploading takes effect immediately, position and text alternative
  when you select "Save settings". Uploaded images are handled as described in [section 4a](#4a-objects-dimensions--tooltip).
- **Legal notice and privacy policy:** for each, *Do not show*, *Link to another website* or *Text entered here* (per
  language). Both appear in the footer of every page, even before signing in. Blank lines separate paragraphs;
  `## Heading`, `- item` and `[text](https://…)` add formatting. If a language is missing, the text in the default
  language is shown, otherwise the German one or another that exists. The application does not check the content.
- **Booking horizon** (days in advance; default 28 days = 4 weeks, maximum 365),
  **full-day/hourly bookings** (at least one must be enabled) and the bookable time window
  (from/until hour).
- **Daily limits** (each **0 = unlimited**, maximum 100): **own bookings** per person and day
  (default **1**) and **bookings for other people** – internal and external combined – per
  booking person and day (default **6**). Above the limit, the system rejects the booking with a
  message; cancelled bookings do not count.
- **Show who has booked a desk** (on/off) and **history view** (on/off).
- **Presence list:** *Visible to all signed-in users* (default), *Visible to authorised roles
  only* or *Switched off*. With the middle option, only roles with the "View the presence list"
  permission can see the list; everyone can add themselves, and the home page tells them which
  roles are authorised. Switching the list off or opening it up to everyone deletes existing
  entries and the setting to appear automatically when booking. If only managers can see the
  list, it can easily come across as monitoring – if in doubt, consult your data protection
  officer and staff representatives first.
- **Calendar subscriptions to one's own bookings** (default: on): in their profile, everyone can create a secret link
  that lets calendar applications fetch their bookings without signing in. Only a hash of the link is stored. Switching
  this off blocks all links immediately; they work again once it is switched back on. A link ends when the person
  replaces or deletes it, when their password is changed or when the account is deactivated here. **If an account
  is only disabled in AD, the link remains valid** – deactivate the account in the user management as well.
- **Public holidays:** the **country** here applies to all sites without one of their own. For Germany, you
  can choose from all statutory public holidays, with the nationwide ones preselected; for other countries you
  only choose the region. Choosing a **German state** ticks the matching boxes, after which you can change
  each holiday individually. The page lists
  holidays that only apply in parts of a state, for you to tick yourself. Holidays appear as a
  note when booking and do not block any bookings. Under **Custom holidays and days off** you
  can enter further days or periods with a name of your own, recurring every year if you wish –
  for example company holidays. They apply to all sites; mention the place in the name if only one is
  meant.
- **Language** ("General" card): *Use browser language*, *Deutsch*, *English*, *Français*,
  *Español*, *Italiano* or *Português (Brasil)*. Applies to
  everyone who has not chosen a language in their profile and whose role does not enforce one (section 3), and to emails sent to them (with
  *Use browser language*, emails are in German). Browsers that other people already have open
  pick up a change after they sign out or the next time the browser is started. Built-in roles
  and features are shown translated; names you have assigned yourself, rooms and custom holidays
  stay as they were entered.
- **Cookie security** (Secure flag) for operation behind HTTPS.
- **Exporting/importing settings**: save all settings as a JSON file and load them again
  (without the logo and, for security reasons, without passwords).

## 6a. User accounts: passwords

- When creating or editing local accounts, you can enter an **email address** (for reminders
  and the forgotten password function).
- When setting a password, you can tick that it **must be changed at next sign-in** (preselected
  when creating an account) – the user is then taken to their profile page until they change it.
- **Forgotten password:** the reset link in the email is built from the application's **base
  URL** (setting `app.base_url`, e.g. `https://booking.example.com`; alternatively set by your
  technical operations team as `PUBLIC_BASE_URL`). If no base URL is configured, **no** reset
  email is sent. For each entry (username or email address), at most 5 requests are processed in
  15 minutes (20 per IP address); signing in to the account is not affected. After a reset or a
  password change, all other sessions of the account are ended and any reset links still open
  become invalid.

## 6b. Bug reports

Under *Bug reports* you can see all reports from users with a description, steps to reproduce
and attached screenshots. You can also **add comments** to each report (history with timestamp
and author) – the person who reported it sees these replies under Feedback → "My reports". You
change the **status** of each report: **new → in progress → fixed**. You manage feature requests
directly on the *Feedback* page (mark as done or delete), provided your role includes the feature request permission.

## 7. LDAP / Active Directory & SSO

Under *LDAP & SSO* you configure the AD connection entirely in the interface:

- Server, port, LDAPS/StartTLS, certificate verification, bind DN and bind password (service
  account), base DN and user filter. The **default user filter** accepts a **UPN or
  sAMAccountName** as the sign-in name:
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))` –
  this also makes it possible to resolve the Kerberos principal (short name) after SSO.
  If a name matches **more than one** account, the sign-in is rejected.
- **Disabled accounts and computer accounts** are rejected regardless of the filter and do not
  appear in the people search. However, a **session that is already open** continues for up to
  **12 hours** after the account is disabled in AD. If access should end immediately, also
  deactivate the account under *Users*.
- **Attribute mapping**: the attribute names for **UUID/GUID, UPN, display name, first name,
  last name and email address** are freely configurable (default: objectGUID,
  userPrincipalName, displayName, givenName, sn, mail). A user is **uniquely identified** by
  their **UUID/GUID** – so an account is recognised correctly even after it has been renamed;
  the **UPN** is used as the sign-in name.
  The name and email address are taken from AD each time the user signs in; an address that has
  been **deleted** there is also removed here (as is one that was added manually).
- **"Test connection"** immediately checks the current entries (including unsaved ones).
- **AD unavailable:** the sign-in page states this explicitly and does not count it as a failed
  attempt. **Local accounts** (e.g. `admin`) can still sign in.
- **Switching LDAP off** is only possible if there is an active full administrator with a
  **local** account; otherwise nobody would be able to access the administration any more.
- **Internal certificate authority:** see the operations manual, section 3.4. You should not
  switch off certificate verification for this.
- Default role for AD users without a group mapping (must exist; enter built-in roles by their
  German name, e.g. `Benutzer` for User or `Buchungsverwalter` for Booking manager).
- **Kerberos SSO:** enable it, enter the service principal and upload the **keytab file**. An
  unreadable file is rejected (the previous one stays active); if the keytab does not match the
  configured service principal, a warning appears. "Windows sign-in (SSO)" then appears on the
  sign-in page.
  Only Kerberos identities from the **allowed realm** are accepted (setting `kerberos.realm`;
  blank = the realm of the service principal, e.g. `EXAMPLE.COM` from
  `HTTP/booking.example.com@EXAMPLE.COM`). If **no** realm can be determined, SSO is rejected.
  If LDAP is enabled, the identity must be found in AD – otherwise the SSO sign-in is rejected.
- **Local accounts are protected from AD/SSO:** an AD or SSO sign-in never takes over a
  **local** account of the same name (e.g. `admin`); such a conflict is rejected and recorded in
  the backend log.
- **Stored bind password and new target:** if you change the server, port, LDAPS/StartTLS or
  certificate verification, saving and "Test connection" require you to **enter the bind
  password again** – so the stored password cannot be sent to a different server or
  unencrypted. Importing settings with a different target **deletes** the stored password and
  tells you so.
  The same applies to the mail server password (server, port, encryption).
- **Default role:** you can only choose roles as the default role for AD users if you have all
  of their administration permissions yourself.

## 7a. Version, changelog & help visibility

- The installed **version** is shown in the footer of every page; full administrators can open
  the **changelog** under *Help*. Database upgrades run automatically on startup – from any
  older version.
- The user and administrator guides are available in all six languages, the other documents in German and English.
- Visibility of the help documents: **User guide** for everyone;
  **Administrator guide, Feature overview** for all administrators (including those with only
  some of the administration permissions);
  **Changelog, Requirements, User stories, Source code reference** for **full administrators**
  only (all three administration permissions).

## 8. Mail server & reminders

Under *Email* you configure:

- **SMTP server** (host, port, STARTTLS/SSL/no encryption, username/password, sender address).
- Optionally, a **client certificate** (PEM certificate + private key) for authenticating with
  the mail server.
- **Reminder emails**: enable them and set the lead time in hours. At most one reminder is sent
  per booking; the recipient is the person the booking is for.
- **Test email** to check the configuration (save first).

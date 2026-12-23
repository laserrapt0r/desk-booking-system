# Changelog – Shared Desk Booking

Notable changes since the application became available in English. Earlier versions are listed
in the [German changelog](../CHANGELOG.md). The database schema is upgraded automatically at
startup from any older version.

## Version 0.29.1 (23 December 2026)

### Security and privacy
- **Image processing (Pillow 13):** closes several newly reported vulnerabilities, including some in reading GIF and PNG
  files.
- **After signing out**, the browser's "Back" button no longer shows the previous person's pages.
- **Logs** no longer contain email addresses when the mail server rejects a message or a new password is requested too
  often.

### Fixed
- **Floor plan:** long desk names, people's names and states shrink instead of running onto the next desk, and long room names avoid desks. "Show on
  floor plan" always brings the desk into view. The legend is printed in colour again.
- **Object sizes** were cut off on narrow screens ("14" instead of "140").
- **The browser's "Back" button** shows the current state on the home page and in the booking lists instead of bookings
  cancelled in the meantime.
- **Room import** reports where a faulty file is wrong and which rule applies, in your own language; an overlong site name
  no longer causes a server error.
- **People search** no longer offers AD accounts that are deactivated in the application.
- **Features:** overlong texts are limited on entry instead of being rejected only on publishing.
- **Descriptions of the built-in roles** always appear in each person's language on new installations.
- **Room import with many new AD people** no longer holds up sign-ins at the same time.
- **Sites with the same name:** the room import brings back areas that were moved and no longer creates an extra site
  after an address was changed.
- **Floor plan editor:** desks standing flush can be rotated by 45° and saved afterwards. The wall length field closes
  when corners are added or removed. The angle field stays open while you type.
  Both fields stay at their wall when the page scrolls. Ctrl+Z and Delete also work after clicking a checkbox.
- **History view:** the booking dialog no longer offers booking for past days.
- **Windows sign-in (SSO)** leads to the page that was originally opened.
- **Logo on the right** is also on the right on phones.
- **Logo:** a selected logo is no longer lost if the language is changed in the same save.
- **Floors** of a site now need different names, because export and import identify them by name. Existing identical names
  are kept; the import points them out.
- **Home page:** two reservations released in quick succession no longer reappear in the list.
- **Legal notice and privacy policy:** email addresses written as `<name@example.com>` become links.
- **Access log** of the frontend container follows the configured time zone.
- **Operations manual:** settings for large uploads behind your own proxy (3.2) and complete restoration of `data/app`
  (3.1).

## Version 0.29.0 (23 December 2026)

### New
- **Custom objects:** under "Objects" you can create your own object types for the floor plan, with a name, dimensions,
  tooltip, overlap rule and an image of your own (PNG, JPEG, GIF, WebP or SVG). Export and import include them with
  their images.
- **23 more signs for the floor plan:** six ISO 7010 safety signs (such as fire alarm and assembly point) and 17
  pictograms (such as reception, coat rack, phone booth, canteen, EV charging point), all public domain or CC0. The legend
  on the booking plan lists them as soon as they occur, and now also toilet and escape route signs; the palette in the editor is now divided into groups.
- **Logo** on the left before the name or at the top right, also on the sign-in page.
- **Legal notice and privacy policy** in the footer, as a link or as your own text per language.
- **Virus check for uploaded images:** ClamAV can be switched on as an additional container (operations manual, section
  3.6). Regardless of this, the server rebuilds the logo and the images of custom objects from their pixels.

### Changed
- **The application name** follows each person's language unless a name of your own is set. Until now, it was the same in
  every language. If you never changed the built-in name, the update takes care of this automatically.
- **The room import** accepts files up to 25 MB.

### Fixed
Five independent reviews of the source code found these errors:

- **Many simultaneous requests** caused server errors when they used up all database connections. They now wait briefly.
- **Automatic presence** moves to the new room when someone changes between two bookings on the same day.
- **Presence list:** anyone who signs in at the very moment the list is opened to more people no longer appears in the
  new list without having agreed.
- **Reminders:** if the mail server refuses an address only because of its relay rules, the application tries again later
  instead of discarding the reminder.
- **Sites with the same name** are kept apart during export and import.
- **A person's roles:** if two administrators change them at the same time, no change is lost.
- **The forms for areas and roles** are no longer cleared after saving if another entry has been opened in the meantime.
- **Assigned desk in the editor:** the previous person's name disappears as soon as someone else is entered.

### Security
- The **people search** is only available to those who may book for others or manage rooms, and it no longer returns email
  addresses.

## Version 0.28.0 (23 December 2026)

### Changed
- **Feature requests** are switched off by default, including after the update. The new permission "View, submit and
  vote on feature requests" enables them per role, administrators included. Existing requests and votes are kept.
- **Language in the profile:** it only changes when you select "Apply language", no longer as soon as you pick an option.
- **My reservations today** is easier to read: desk and room on top, time and person below, with the "Release" buttons
  aligned on the right.
- **README** in English as the main version with a list of features, plus versions in German, French, Spanish, Italian
  and Portuguese.

### New
- **Notice before the session ends:** a message appears ten minutes before the 12 hours are up. Sign in again in a new
  tab to keep working in the original one without interruption.

### Accessibility
All pages were checked against WCAG 2.1 AA (BITV 2.0) and the new criteria in WCAG 2.2 AA, automatically with axe-core
and by reviewing the code. Testing with screen reader users has not been done yet.

- **Room editor by keyboard:** reach, select and edit objects. Corners, angles, label positions and branches have
  fields in the properties and no longer need a mouse.
- **Moving plans without dragging:** arrow buttons on the booking plan and in the editor. The focused desk is moved into
  view, and its details also appear when using the keyboard.
- **Forms:** if an entry is invalid, the focus moves to the field concerned, which also announces the error to screen
  readers. Required fields are marked.
- **Screen readers:** buttons in lists state what they refer to, for example "Cancel" with the desk and day. Result
  counts and status changes are announced; headings and tabs are marked up correctly.
- **Display:** stronger borders and focus indicators, no sideways scrolling at high zoom, support for the operating
  system's contrast mode. Wide tables can be scrolled by keyboard.

### Fixed
- **Room import:** it restores the equipment as stored in the file; parameters set afterwards used to remain. Newly
  created sites keep the order of their floors, and floors without areas are included.
- **Sites:** a floor name you have started typing is no longer lost when other floors are moved or renamed.
- **Edit dialogs** for users and sites: a late response no longer closes a different dialog opened in the meantime.
- **Help and "My bookings":** an error message disappears once loading succeeds again.
- **Deleted areas:** booking a desk or saving a draft there at the same moment now gives a clear message instead of a
  server error.

### Security
- The server also rejects large requests from signed-in users before processing them. Imports in the administration area
  and screenshots attached to bug reports are exempt.
- At most 20 feature requests per person and day, as with bug reports.

## Version 0.27.0 (23 December 2026)

### New
- **Portuguese (Brazil):** interface, messages, emails, user guide, administrator guide and README. Browsers set to
  Portuguese get it automatically. Translated and checked with AI, not by native speakers; please report any wording
  that seems wrong.

### Fixed
- **Assigned desk:** with names hidden, the booking dialog said "Assigned desk of assigned". It now only says
  "Assigned desk – not available for booking".
- **Room editor:** rotated walls and furniture drifted when resized slowly. A triangular corridor section collapsed to
  a point when its width was changed. The wall length and angle fields now close while publishing, and closing the tab
  with an unfinished entry asks for confirmation.
- **Expired session:** in Italian and Portuguese, saving again after signing back in failed.
- **Signing out:** if it fails, for example while the server restarts, a message appears instead of the sign-in page.
- **Booking:** after deselecting a series with an invalid end date, "Book" did not respond. A new person search clears
  the previous selection; pressing Enter used to book for the person selected before.
- **Forms:** entries are no longer lost if a page has not loaded completely. The status of a bug report shows the stored
  value again after a failed save.
- **Password reset:** if several accounts share an email address, each receives its own link, and the email states the
  username.
- **Slow Active Directory:** looking up a person no longer holds up other bookings.

### Security
- Large requests without a session are rejected before the server processes them; they could slow it down for everyone.
  More than 1 MB is only accepted for bug reports and in the administration area.
- Changing an email address invalidates open password reset links.
- The lockout after failed attempts counts IPv6 addresses per network (/64) instead of individually.
- Plans and imports with very many overlapping desks no longer overload the server.

## Version 0.26.0 (23 December 2026)

### New
- **User guide and administrator guide** in French, Spanish and Italian. The help page shows them in the user's language.
- **Source code reference** in English. All documents are now available in German and English.

### Changed
- **French, Spanish and Italian** are no longer beta versions: every text in the interface, the messages and the
  emails was checked against the German original and revised. This review was done with AI, not by native
  speakers; please report any wording that seems wrong.

### Fixed
- The status of bookings and areas had the wrong grammatical gender in French, Spanish and Italian.
- German message about the daily limit: grammar corrected.
- **Help:** nested lists and lists directly after a paragraph were shown as running text, for example the acceptance
  criteria of the user stories.

## Version 0.25.0 (23 December 2026)

### New
- **Series bookings:** book the same desk on several days – weekdays, interval (every week to every four weeks)
  and last day. A preview lists the days that will be left out, for example because the desk is taken or
  there is a public holiday. "My bookings" cancels single dates or the series from a given date.
- New permission **"Create series bookings"**, initially included in all roles and removable from each of them,
  including the system roles.
- **Calendar:** download single bookings as a calendar file or subscribe to them with a personal secret link
  (profile). The subscription can be switched off in the settings.
- **Occupancy** by area and weekday under Administration → Bookings, without any information about people.
- **Enforce a language per role:** users with such a role cannot change their language. Without it,
  everything stays as before.
- **Italian** as a beta version, not yet checked by native speakers.
- **Room editor, aligning:** while you drag, furniture snaps to the edges and centres of its neighbours and to
  room walls, and guide lines show the alignment. A selection can be aligned by edges or centres, spaced
  evenly and given the same rotation. Everything follows the rotation of the reference object, so it also
  works in slanted rooms.
- **Room editor, selection frame:** Shift + drag on empty space selects several objects.

### Changed
- **Room editor:** a mouse movement of less than three pixels counts as a click, so a shaky hand no longer moves
  anything. Ctrl+click on the only selected object deselects it.
- **Fixed corner angles:** if several fixed angles cannot be kept at the same time, the editor rejects the change.
  Removing a corner also removes the fixed angles of its neighbours.
- **Room import:** sites without areas are created as well.
- **Data minimisation:** the nightly job also deletes expired sessions, password reset links and failed logins.

### Fixed
- **Room editor, keyboard:** after you entered a number, Del, the arrow keys and Ctrl+Z only worked again once you had
  left the field. A click in the plan is now enough. Shortcuts pressed while dragging no longer cause confusion.
- **Room editor, saving:** undoing and pasting after saving no longer shift the view or the copy. After a rejected
  save, the properties show the correct position.
- **Room editor, rooms:** neighbouring fixed angles changed each other, a new corner could end up on top of an
  existing one, and after a corner was inserted the length field changed a different wall.
- **Room editor, other:** labels without text remain visible, new corridor sections use the default length from the
  settings, the context menu closes when you click in the plan, and the properties show the values actually applied.
- **Administration:** the role and site forms overwrote changes saved by others in the meantime and could therefore
  restore a permission that had been removed. Only what you changed is now sent.
- **AD roles:** a role that is deleted and later created again with the same name is no longer lost at login.
  Renaming a role during a login no longer leaves a role behind.
- **Kerberos without AD lookup:** computer and service accounts no longer get a user account.
- **Presence:** if a desk is deleted in the editor, the automatically entered presence ends as well.
- **Room import:** with two sites of the same name, areas moved to the other site.
- **Password reset:** the link from the email also works if the page is already open in the same tab.
- **Bookings:** bookings cancelled elsewhere disappear from the list when you click them. Long error reports can be
  read in full on the feedback page.
- **Keyboard use:** the focus stays in a sensible place after cancelling, entering your presence and deleting.

## Version 0.24.0 (23 December 2026)

### New
- **Time zone per site:** bookings use the site's local time and are never converted. "Today", the booking
  horizon, cancellation, reminders and the clearing of the presence list follow the clock on site. If it
  differs from the browser's, the booking page shows a note.
- **Country and region per site** with the public holidays that apply there (more than 200 countries). Sites
  without these settings behave as before; for Germany you can still select individual holidays.
- **French and Spanish** for the interface, messages and emails as beta versions, not yet checked by native
  speakers. The help page shows the English guides there.
- `TIMEZONE` in `.env` sets the time zone of the installation (previously fixed to `Europe/Berlin`).
- The room export contains the address, country, region and time zone of the sites; the import applies them to
  newly created sites.

### Changed
- Sites are edited in a form instead of two consecutive prompts.
- The presence list is cleared at midnight instead of 23:59.
- The room import tells you when an existing site has a different country or time zone from the one in the file.
  Existing sites are left unchanged.

## Version 0.23.2 (23 December 2026)

### New
- **English documentation**: administrator guide, operations manual, feature overview,
  requirements, user stories and third-party licences are now available in English. With the
  English interface, the help page shows the English versions. The source code reference and the
  test instructions remain in German.
- This changelog, maintained in English from version 0.23.0.

## Version 0.23.1 (23 December 2026)

### Fixed
- **Sign-in page with a very slow server:** it waited indefinitely for the language setting.
  Submitting the form before that put the username and password in the address bar (0.23.0
  only). The wait is now limited, and the form never sends data in the address.
- **Language after switching accounts:** signing out now clears the language; the next person
  using the same browser gets their own language or the default.
- A changed default language takes effect in your own browser as soon as you save it.
- The public holiday note when booking and the Windows sign-in page, when opened directly,
  appear in the correct language.
- **Yearly periods off** keep their start and end around 29 February.
- Importing areas without a site or floor name no longer creates duplicate sites and floors
  after the language has been changed.

### Changed
- The README is now in English with English screenshots; the German version is `README.de.md`.

## Version 0.23.0 (23 December 2026)

### New
- **English**: the interface, messages and emails are available in German and English. Everyone
  chooses their language in their profile or on the sign-in page; administrators set the default
  (Booking & system → Language). Existing installations stay in German. New ones follow the
  browser or `APP_LANGUAGE` in `.env`.
- **English documentation**: README, installation instructions and user guide.
- **Custom holidays and days off** (Booking & system → Public holidays): with a name and a date
  or period, optionally recurring every year, for example for company holidays or public holidays
  in other countries. They appear in the calendar like public holidays; booking remains possible.

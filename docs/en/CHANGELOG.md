# Changelog – Shared Desk Booking

Notable changes since the application became available in English. Earlier versions are listed
in the [German changelog](../CHANGELOG.md). The database schema is upgraded automatically at
startup from any older version.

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

"""Versionierter Datenbank-Upgradepfad.

Die installierte Schema-Version wird in der Tabelle `schema_info` gespeichert.
Beim Start werden alle Migrationen ausgeführt, deren Version neuer ist als die
gespeicherte – dadurch funktioniert das Upgrade von JEDER älteren Version
automatisch, ohne dass Funktionen kaputt gehen. Datenbanken ohne Versionseintrag
(Bestandsinstallationen vor Einführung der Versionierung) gelten als Version "0"
und durchlaufen sämtliche Migrationen; alle Statements sind idempotent
(IF NOT EXISTS), sodass auch frisch per create_all() erzeugte Schemata
gefahrlos migriert werden.

Regeln für neue Versionen:
1. config.APP_VERSION erhöhen.
2. Hier einen Eintrag (version, [statements]) ANHÄNGEN – niemals bestehende
   Einträge ändern.
3. docs/CHANGELOG.md ergänzen.
"""
import json
import logging
import re

from sqlalchemy import inspect, text

from . import config
from .db import engine

log = logging.getLogger(__name__)


def _backfill_seed_room_numbers(conn) -> None:
    """Daten-Migration: Seed-Zimmer aus Versionen vor 0.2 haben keine Raumnummer.
    Aus der Beschriftung 'Zimmer G1.01' wird die Raumnummer 'G1.01' abgeleitet
    (nur wenn noch keine gesetzt ist – von Hand gepflegte Zimmer bleiben unberührt)."""
    rows = conn.execute(text("SELECT id, layout FROM rooms")).fetchall()
    for room_id, layout in rows:
        if isinstance(layout, str):
            layout = json.loads(layout)
        changed = False
        for element in (layout or {}).get("elements", []):
            if element.get("type") != "room" or (element.get("room_number") or "").strip():
                continue
            match = re.match(r"^Zimmer\s+([A-Za-z0-9_-]+\.[0-9]{1,4})$",
                             (element.get("text") or "").strip())
            if match:
                element["room_number"] = match.group(1)
                changed = True
        if changed:
            conn.execute(
                text("UPDATE rooms SET layout = CAST(:layout AS jsonb) WHERE id = :id"),
                {"layout": json.dumps(layout), "id": room_id},
            )
            log.info("Raumnummern für Bereich %s nachgetragen.", room_id)


def _add_missing_foreign_keys(conn) -> None:
    """Die Migration 0.1 ergänzte zwei Verweise ohne Fremdschlüssel: Nach dem Löschen
    eines Benutzers blieb sein fester Arbeitsplatz für immer „vergeben“."""
    for table, column, target in (("desks", "assigned_user_id", "users"), ("rooms", "floor_id", "floors")):
        if any(fk["constrained_columns"] == [column] for fk in inspect(conn).get_foreign_keys(table)):
            continue
        conn.execute(text(f"UPDATE {table} SET {column} = NULL WHERE {column} IS NOT NULL "
                          f"AND {column} NOT IN (SELECT id FROM {target})"))
        conn.execute(text(f"ALTER TABLE {table} ADD FOREIGN KEY ({column}) REFERENCES {target}(id) ON DELETE SET NULL"))
        log.info("Fremdschlüssel %s.%s ergänzt.", table, column)


# Chronologisch aufsteigende Migrationen: (Zielversion, idempotente SQL-Statements)
MIGRATIONS: list[tuple[str, list[str]]] = [
    (
        "0.1",
        [
            # Nachrüstungen für unversionierte Vorgänger-Datenbanken
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS first_name VARCHAR(255) DEFAULT ''",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_name VARCHAR(255) DEFAULT ''",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN DEFAULT FALSE",
            "ALTER TABLE rooms ADD COLUMN IF NOT EXISTS floor_id INTEGER",
            "ALTER TABLE rooms ADD COLUMN IF NOT EXISTS sort_order INTEGER DEFAULT 0",
            "ALTER TABLE desks ADD COLUMN IF NOT EXISTS desk_type VARCHAR(16) DEFAULT 'desk'",
            "ALTER TABLE desks ADD COLUMN IF NOT EXISTS assigned_user_id INTEGER",
            "ALTER TABLE bookings ADD COLUMN IF NOT EXISTS auto_presence BOOLEAN DEFAULT FALSE",
            "ALTER TABLE bookings ADD COLUMN IF NOT EXISTS auto_presence_hour INTEGER DEFAULT 8",
            "ALTER TABLE bookings ADD COLUMN IF NOT EXISTS auto_presence_done BOOLEAN DEFAULT FALSE",
        ],
    ),
    (
        "0.2",
        [
            # AD/LDAP: eindeutige Zuordnung über UUID/GUID, UPN als Anmeldename
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS ldap_uuid VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS upn VARCHAR(255) DEFAULT ''",
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_ldap_uuid ON users (ldap_uuid)",
        ],
    ),
    (
        "0.3",
        [
            # Beamer ist eine Zimmer-Eigenschaft, kein Bereichsparameter mehr:
            # seedgesetzten Bereichsparameter 'Beamer' entfernen (Werte via CASCADE)
            "DELETE FROM parameter_definitions WHERE name = 'Beamer' AND applies_to = 'room'",
        ],
    ),
    (
        "0.4",
        [
            # Raumnummern für Seed-Zimmer aus Alt-Datenbeständen nachtragen
            # (Datenquelle des Raumnummern-Autocomplete der Anwesenheitsbuchung)
            _backfill_seed_room_numbers,
        ],
    ),
    (
        "0.5",
        [
            # Keine Schemaänderungen. Neu in 0.5: Admin-Buchungsübersicht und
            # automatisches Löschen von Buchungen 30 Tage nach ihrem Ende –
            # beides ohne Datenbankmigration (Hintergrundjob löscht per DELETE).
        ],
    ),
    (
        "0.6",
        [
            # Keine Schemaänderungen. Neu in 0.6: Gangabschnitte als eigenständige
            # Viereck-Elemente ("corners" im Layout-JSON). Bestehende Polylinien-
            # Gänge bleiben gültig: Der Buchungsplan rendert beide Formate, der
            # Editor zerlegt Altformat-Gänge beim Öffnen und speichert neu.
        ],
    ),
    (
        "0.7",
        [
            # Keine Schemaänderungen. Neu in 0.7: Symbol-Legende, Tooltip mit
            # Buchungsinfos im Raumplan, "Liste alle Schreibtische" mit
            # Raum-Spalte und Suchfeld – reine Frontend-Änderungen.
        ],
    ),
    (
        "0.8",
        [
            # Keine Schemaänderungen. Neu in 0.8: Zeitraumwahl erst im
            # Buchungsdialog (tagesbasierte Zustandsfarben), aufklappbare
            # Feedback-Meldungen, dynamische Symbol-Legende.
        ],
    ),
    (
        "0.9",
        [
            # Keine Schemaänderungen. Neu in 0.9: Ausstattungsfilter in der
            # Schreibtisch-Liste (Ansicht "Freie Zimmer" entfällt im Frontend;
            # die API /api/free-rooms bleibt bestehen).
        ],
    ),
    (
        "0.10",
        [
            # Keine Schemaänderungen. Neu in 0.10: Mouseover-Tooltips für
            # Layout-Objekte im Buchungsplan; Standardverhalten je Objekttyp
            # als Einstellung editor.object_hover (Key-Value, kein Schema),
            # Override je Objekt im Layout-JSON (Feld "hover").
        ],
    ),
    (
        "0.11",
        [
            # Kommentare der Administration zu Fehlermeldungen
            """CREATE TABLE IF NOT EXISTS bug_report_comments (
                id SERIAL PRIMARY KEY,
                report_id INTEGER NOT NULL REFERENCES bug_reports(id) ON DELETE CASCADE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                text TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )""",
        ],
    ),
    (
        "0.12",
        [
            # Editor-Entwürfe: unveröffentlichter Stand je Bereich
            "ALTER TABLE rooms ADD COLUMN IF NOT EXISTS draft JSONB",
        ],
    ),
    (
        "0.13",
        [
            # Ausstattungsmerkmal "Webcam" für Bestandsdatenbanken nachrüsten
            "INSERT INTO parameter_definitions (name, applies_to, value_type) "
            "SELECT 'Webcam', 'desk', 'bool' WHERE NOT EXISTS "
            "(SELECT 1 FROM parameter_definitions WHERE name = 'Webcam')",
        ],
    ),
    (
        "0.14",
        [
            # Keine Schema-Änderung: Buchungs-Tageslimits sind reine Einstellungen
            # (settings-Tabelle, Defaults greifen automatisch)
        ],
    ),
    (
        "0.15",
        [
            # Keine Schema-Änderung: Lieferketten-Sicherheit (Lockfile, CI-Scans)
            # betrifft nur Build und Repository
        ],
    ),
    (
        "0.15.1",
        [
            # Merker für AD-verwaltete Rollen (Bugfix: manuell zugewiesene Rollen
            # gingen bei der Anmeldung von AD-Kennungen verloren)
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS ad_role_names TEXT NOT NULL DEFAULT '[]'",
        ],
    ),
    (
        "0.15.2",
        [
            # Keine Schema-Änderung: Sicherheitsupdate der Python-Abhängigkeiten
            # und Härtung des Backend-Images (pip zur Laufzeit entfernt)
        ],
    ),
    (
        "0.16.0",
        [
            # Keine Schema-Änderung: Sicherheitskorrekturen (neue Einstellungen
            # app.base_url und kerberos.realm sind Key-Value mit Defaults) und
            # Umbau der Backend-Struktur
        ],
    ),
    (
        "0.16.1",
        [
            # Sitzungen und offene Reset-Links bereits deaktivierter Konten beenden
            # (geschieht ab jetzt beim Deaktivieren)
            "DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE NOT is_active)",
            "UPDATE password_resets SET used = TRUE WHERE NOT used "
            "AND user_id IN (SELECT id FROM users WHERE NOT is_active)",
        ],
    ),
    (
        "0.17.0",
        [
            # Stand des Raumplans: erkennt gleichzeitige Bearbeitung im Editor
            "ALTER TABLE rooms ADD COLUMN IF NOT EXISTS revision INTEGER NOT NULL DEFAULT 1",
        ],
    ),
    (
        "0.21.0",
        [
            # Neues Recht für die Systemrolle mit allen Administrationsrechten
            "INSERT INTO role_permissions (role_id, permission) "
            "SELECT r.id, 'presence.view' FROM roles r WHERE r.is_system "
            "AND (SELECT count(DISTINCT p.permission) FROM role_permissions p WHERE p.role_id = r.id "
            "     AND p.permission IN ('admin.rooms', 'admin.users', 'admin.settings')) = 3 "
            "AND NOT EXISTS (SELECT 1 FROM role_permissions p WHERE p.role_id = r.id "
            "     AND p.permission = 'presence.view')",
            _add_missing_foreign_keys,
        ],
    ),
    (
        "0.22.0",
        [
            # Feiertage sind jetzt wählbar, voreingestellt nur bundesweite: Bestehende
            # Installationen behalten die bisher fest eingebaute Auswahl
            "INSERT INTO settings (key, value) VALUES ('holidays.active', '{"
            + ", ".join(f'"{key}": true' for key in (
                "heilige_drei_koenige", "ostersonntag", "pfingstsonntag", "fronleichnam",
                "friedensfest", "mariae_himmelfahrt", "allerheiligen"))
            + "}') ON CONFLICT (key) DO NOTHING",
        ],
    ),
    (
        "0.23.0",
        [
            # Mehrsprachigkeit: Bestehende Installationen bleiben für alle deutsch, bis die
            # Administration oder die einzelne Person etwas anderes wählt
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS language VARCHAR(8) NOT NULL DEFAULT ''",
            "INSERT INTO settings (key, value) VALUES ('app.language', '\"de\"') ON CONFLICT (key) DO NOTHING",
        ],
    ),
    (
        "0.24.0",
        [
            # Land, Region und Zeitzone je Standort; leer = wie bisher
            "ALTER TABLE locations ADD COLUMN IF NOT EXISTS country VARCHAR(2) NOT NULL DEFAULT ''",
            "ALTER TABLE locations ADD COLUMN IF NOT EXISTS region VARCHAR(32) NOT NULL DEFAULT ''",
            "ALTER TABLE locations ADD COLUMN IF NOT EXISTS timezone VARCHAR(64) NOT NULL DEFAULT ''",
            "ALTER TABLE presence ADD COLUMN IF NOT EXISTS timezone VARCHAR(64) NOT NULL DEFAULT ''",
        ],
    ),
    (
        "0.25.0",
        [
            "ALTER TABLE bookings ADD COLUMN IF NOT EXISTS series_id INTEGER",
            "CREATE INDEX IF NOT EXISTS ix_bookings_series_id ON bookings (series_id)",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS calendar_token VARCHAR(64)",
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_calendar_token ON users (calendar_token)",
            "ALTER TABLE roles ADD COLUMN IF NOT EXISTS language VARCHAR(8) NOT NULL DEFAULT ''",
            # Neues Recht: zunächst für alle Rollen, abwählbar in der Rollenverwaltung
            "INSERT INTO role_permissions (role_id, permission) SELECT r.id, 'booking.series' FROM roles r "
            "WHERE NOT EXISTS (SELECT 1 FROM role_permissions p WHERE p.role_id = r.id AND p.permission = 'booking.series')",
        ],
    ),
]


def _version_tuple(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return (0,)


def get_schema_version() -> str:
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_info ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), version VARCHAR(32) NOT NULL)"
        ))
        row = conn.execute(text("SELECT version FROM schema_info WHERE id = 1")).fetchone()
        return row[0] if row else "0"


def _write_version(conn, version: str) -> None:
    conn.execute(text(
        "INSERT INTO schema_info (id, version) VALUES (1, :v) "
        "ON CONFLICT (id) DO UPDATE SET version = :v"
    ), {"v": version})


def run_upgrades(fresh: bool = False) -> None:
    """Führt alle ausstehenden Migrationen aus und speichert die aktuelle Version.

    fresh=True: Das Schema wurde soeben vollständig per create_all() angelegt
    (leere Datenbank) – Migrationen sind dann überflüssig, es wird nur die
    aktuelle Version eingetragen.

    Alle Migrationen laufen in EINER Transaktion; die Schritte sind idempotent.
    Scheitert ein Schritt dennoch, bricht der Start mit klarer Meldung ab – alles
    wird zurückgerollt, die Schema-Version bleibt unverändert. Die gespeicherte
    Version wird nie herabgesetzt (Start einer älteren Version gegen eine neuere
    Datenbank)."""
    current = get_schema_version()
    with engine.begin() as conn:
        if fresh and current == "0":
            _write_version(conn, config.APP_VERSION)
            log.info("Neue Datenbank – Schema-Version %s eingetragen.", config.APP_VERSION)
            return
        for version, statements in MIGRATIONS:
            if _version_tuple(version) <= _version_tuple(current):
                continue
            log.info("Datenbank-Upgrade auf Version %s (%d Schritte) …", version, len(statements))
            for index, statement in enumerate(statements, start=1):
                try:
                    # Schritte sind SQL-Strings oder Python-Callables (Daten-Migrationen)
                    if callable(statement):
                        statement(conn)
                    else:
                        conn.execute(text(statement))
                except Exception as exc:
                    # Alle Schritte sind idempotent (IF NOT EXISTS, WHERE NOT EXISTS …) –
                    # ein Fehler ist daher echt: abbrechen, die gesamte Transaktion wird
                    # zurückgerollt und die Schema-Version NICHT hochgesetzt
                    name = getattr(statement, "__name__", None) or " ".join(str(statement).split())[:120]
                    raise RuntimeError(
                        f"Datenbank-Upgrade auf Version {version} fehlgeschlagen "
                        f"(Schritt {index}: {name}): {exc}. Die Datenbank bleibt auf "
                        f"Version {current}; bitte Ursache beheben und neu starten."
                    ) from exc
        if _version_tuple(config.APP_VERSION) > _version_tuple(current):
            _write_version(conn, config.APP_VERSION)
            log.info("Datenbank-Schema: %s → %s", current or "0", config.APP_VERSION)
        elif _version_tuple(config.APP_VERSION) < _version_tuple(current):
            log.warning("Datenbank-Schema (%s) ist neuer als die Anwendung (%s) – "
                        "Version bleibt unverändert.", current, config.APP_VERSION)

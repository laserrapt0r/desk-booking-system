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
4. Den Asset-Cache-Buster in den HTML-Dateien aktualisieren, damit Browser die
   neuen JS/CSS-Dateien laden (Skript siehe docs/BETRIEB.md, Abschnitt 5a).
"""
import logging

from sqlalchemy import text

from . import config
from .db import engine

log = logging.getLogger(__name__)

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


def run_upgrades() -> None:
    """Führt alle ausstehenden Migrationen aus und speichert die aktuelle Version."""
    current = get_schema_version()
    with engine.begin() as conn:
        for version, statements in MIGRATIONS:
            if _version_tuple(version) <= _version_tuple(current):
                continue
            log.info("Datenbank-Upgrade auf Version %s (%d Schritte) …", version, len(statements))
            for statement in statements:
                try:
                    conn.execute(text(statement))
                except Exception as exc:  # noqa: BLE001 - idempotente Schritte tolerieren
                    log.warning("Migrationsschritt übersprungen (%s): %s", statement, exc)
        conn.execute(text(
            "INSERT INTO schema_info (id, version) VALUES (1, :v) "
            "ON CONFLICT (id) DO UPDATE SET version = :v"
        ), {"v": config.APP_VERSION})
    if current != config.APP_VERSION:
        log.info("Datenbank-Schema: %s → %s", current or "0", config.APP_VERSION)

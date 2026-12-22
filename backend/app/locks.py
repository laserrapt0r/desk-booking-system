"""Transaktionsweite Sperren für Abläufe, die sich nicht über eine einzelne
Tabellenzeile ordnen lassen. PostgreSQL gibt sie bei Commit/Rollback frei."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

ACCOUNTS = 1      # Benutzer, Rollen, AD-Zuordnungen (letzter Volladministrator)
SETTINGS = 2      # Einstellungen (feldübergreifende Regeln)
ROOM_IMPORT = 3   # Import der Raumkonfiguration (Standorte/Stockwerke per Name)

_NAMESPACE = 5262  # beliebige feste Zahl dieser Anwendung


def advisory_lock(db: Session, key: int) -> None:
    """Wartet, bis keine andere Transaktion diese Sperre hält. Danach müssen zuvor
    gelesene Daten neu geladen werden."""
    db.execute(select(func.pg_advisory_xact_lock(_NAMESPACE, key)))

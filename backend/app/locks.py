"""Transaktionsweite Sperren für Abläufe, die sich nicht über eine einzelne
Tabellenzeile ordnen lassen. PostgreSQL gibt sie bei Commit/Rollback frei."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

ACCOUNTS = 1      # Benutzer, Rollen, AD-Zuordnungen (letzter Volladministrator)
SETTINGS = 2      # Einstellungen (feldübergreifende Regeln)
ROOM_IMPORT = 3   # Import der Raumkonfiguration (Standorte/Stockwerke per Name)
PRESENCE = 4      # Personenkreis der Anwesenheitsliste (geteilt: Zustimmung, sonst: Leeren)
OBJECT_TYPES = 5  # Eigene Objektarten (geteilt: Pläne speichern, sonst: Löschen)

_NAMESPACE = 5262  # beliebige feste Zahl dieser Anwendung


def advisory_lock(db: Session, key: int, shared: bool = False) -> None:
    """Wartet, bis keine andere Transaktion diese Sperre hält. Danach müssen zuvor
    gelesene Daten neu geladen werden. Geteilte Sperren vertragen sich untereinander."""
    lock = func.pg_advisory_xact_lock_shared if shared else func.pg_advisory_xact_lock
    db.execute(select(lock(_NAMESPACE, key)))

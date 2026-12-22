from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

_url = make_url(config.DATABASE_URL)
if config.DATABASE_PASSWORD:
    _url = _url.set(password=config.DATABASE_PASSWORD)

# Poolgröße passend zum Threadpool (anyio: 40 Worker-Threads): Jeder Request
# belegt höchstens EINE Verbindung, also reichen 40 – deutlich unter dem
# PostgreSQL-Standard max_connections=100 (Rest für Scheduler/Wartung).
engine = create_engine(
    _url, pool_pre_ping=True, pool_size=10, max_overflow=30, pool_timeout=30,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db(request: Request) -> Session:
    """Liefert die request-gebundene Session.

    Die Session wird von der DB-Middleware in main.py erzeugt und dort auch
    committet/geschlossen – und zwar BEVOR die Antwort an den Client geht.
    (FastAPI führt Teardown-Code von yield-Dependencies erst nach dem Senden
    der Response aus; ein Commit dort würde mit dem Folge-Request des Clients
    rennen – "read your own writes" wäre nicht garantiert.)
    """
    return request.state.db

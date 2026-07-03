"""Anwendungs-Einstieg: FastAPI-App, Sicherheits-Middleware, Startablauf."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import config, kerberos_auth, scheduler, security
from .db import Base, SessionLocal, engine
from .routers import admin, auth, bookings, extras, help as help_router, rooms
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

# Anwendungs-Logs zusätzlich persistent nach außen schreiben (./data/app/logs)
try:
    import os
    from logging.handlers import RotatingFileHandler

    _log_dir = os.path.join(config.DATA_DIR, "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _file_handler = RotatingFileHandler(
        os.path.join(_log_dir, "backend.log"), maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    _file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.getLogger().addHandler(_file_handler)
except OSError as exc:  # pragma: no cover - z. B. read-only Mount
    log.warning("Datei-Logging nicht verfügbar: %s", exc)


# Schema-Nachrüstungen für Bestandsdatenbanken (create_all legt nur neue Tabellen an)
MIGRATIONS = [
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
]


def run_migrations() -> None:
    from sqlalchemy import text

    with engine.begin() as conn:
        for statement in MIGRATIONS:
            try:
                conn.execute(text(statement))
            except Exception as exc:  # noqa: BLE001
                log.warning("Migration übersprungen (%s): %s", statement, exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    run_migrations()
    with SessionLocal() as db:
        seed(db)
    kerberos_auth.apply_keytab_env()
    scheduler.start()
    log.info("%s gestartet.", config.APP_NAME)
    yield
    scheduler.shutdown()


app = FastAPI(title=config.APP_NAME, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

# Zustandsändernde Methoden, die einen CSRF-Token benötigen
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_EXEMPT_PATHS = {
    "/auth/login", "/auth/logout", "/auth/sso",
    "/auth/password-reset/request", "/auth/password-reset/confirm",
}


@app.middleware("http")
async def db_session_middleware(request: Request, call_next):
    """Erzeugt die request-gebundene DB-Session und committet VOR dem Senden
    der Antwort (garantiert Read-your-own-writes für Folge-Requests)."""
    request.state.db = SessionLocal()
    try:
        response = await call_next(request)
        if response.status_code < 400:
            request.state.db.commit()
        else:
            request.state.db.rollback()
        return response
    except Exception:
        request.state.db.rollback()
        raise
    finally:
        request.state.db.close()


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # CSRF-Prüfung (Double-Submit über Header; Token ist an die Session gebunden)
    if request.method in MUTATING_METHODS and request.url.path not in CSRF_EXEMPT_PATHS:
        token = request.cookies.get(config.SESSION_COOKIE)
        if token:
            header = request.headers.get("x-csrf-token", "")
            with SessionLocal() as db:
                rec = security.get_session(db, token)
            if rec is not None and (not header or header != rec.csrf_token):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF-Prüfung fehlgeschlagen. Bitte Seite neu laden."},
                )

    response = await call_next(request)

    # Sicherheits-Header für alle API-Antworten
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response


app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(bookings.router)
app.include_router(extras.router)
app.include_router(help_router.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    from .db import SessionLocal as _SessionLocal

    with _SessionLocal() as db:
        from . import settings_service

        app_name = settings_service.get(db, "app.name")
    return {"status": "ok", "app": app_name}

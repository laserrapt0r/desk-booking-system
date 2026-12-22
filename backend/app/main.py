"""Anwendungs-Einstieg: FastAPI-App, Sicherheits-Middleware, Startablauf."""
import logging
import os
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import inspect
from sqlalchemy.exc import DataError

from . import config, kerberos_auth, migrations, scheduler, security, settings_service
from .db import Base, SessionLocal, engine
from .routers import admin, auth, bookings, extras, help as help_router, rooms
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

# Anwendungs-Logs zusätzlich persistent nach außen schreiben (./data/app/logs)
try:
    _log_dir = os.path.join(config.DATA_DIR, "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _file_handler = RotatingFileHandler(
        os.path.join(_log_dir, "backend.log"), maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    _file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.getLogger().addHandler(_file_handler)
except OSError as exc:  # pragma: no cover - z. B. read-only Mount
    log.warning("Datei-Logging nicht verfügbar: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Leere Datenbank? Dann legt create_all() das aktuelle Schema vollständig an
    # und die Migrationen (für Bestandsdatenbanken) entfallen.
    fresh = not inspect(engine).has_table("users")
    Base.metadata.create_all(engine)
    # Versionierter Upgradepfad: passt Bestandsdatenbanken jeder älteren Version
    # automatisch an (siehe migrations.py und docs/CHANGELOG.md)
    migrations.run_upgrades(fresh=fresh)
    with SessionLocal() as db:
        seed(db)
    kerberos_auth.apply_keytab_env()
    # Frueherkennung: /data (Host: ./data/app) muss fuer den Container-Benutzer
    # schreibbar sein, sonst scheitern Uploads (Keytab, Mail-Zertifikat,
    # Screenshots) spaeter mit Permission denied
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
    except OSError:
        pass
    if not os.access(config.DATA_DIR, os.W_OK):
        log.error("Das Datenverzeichnis %s ist NICHT beschreibbar - Uploads "
                  "(Keytab, Mail-Zertifikat, Screenshots) werden fehlschlagen. "
                  "Bitte auf dem Docker-Host die Rechte von ./data/app pruefen "
                  "(muss fuer UID 1000 beschreibbar sein, z. B. "
                  "'sudo chown -R 1000 ./data/app').", config.DATA_DIR)
    scheduler.start()
    log.info("%s gestartet.", config.APP_NAME)
    yield
    scheduler.shutdown()


app = FastAPI(title=config.APP_NAME, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(RequestValidationError)
async def _validation_failed(request: Request, exc: RequestValidationError):
    """Wie FastAPIs Standardantwort, aber ohne Echo der Eingabe: Sie kann
    Passwörter enthalten oder NaN/Unendlich, das sich nicht als JSON ausgeben
    lässt (sonst 500 statt 422)."""
    errors = [{k: v for k, v in err.items() if k not in ("input", "ctx", "url")}
              for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


@app.exception_handler(DataError)
async def _invalid_data(request: Request, exc: DataError):
    """Werte, die PostgreSQL ablehnt (z. B. NUL-Zeichen, zu lange Texte), sind
    Eingabefehler – kein 500 mit Stacktrace im Log."""
    log.warning("Ungültige Eingabe abgelehnt (%s %s): %s", request.method, request.url.path,
                type(exc.orig).__name__ if exc.orig is not None else "DataError")
    return JSONResponse(status_code=422, content={"detail": "Ungültige Eingabe (unzulässige Zeichen oder Werte)."})

# Zustandsändernde Methoden, die einen CSRF-Token benötigen
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_EXEMPT_PATHS = {
    "/auth/login", "/auth/logout", "/auth/sso",
    "/auth/password-reset/request", "/auth/password-reset/confirm",
}


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


def _csrf_failed(request: Request) -> bool:
    """CSRF-Prüfung (Double-Submit über Header; Token ist an die Session gebunden)."""
    if request.method not in MUTATING_METHODS or request.url.path in CSRF_EXEMPT_PATHS:
        return False
    token = request.cookies.get(config.SESSION_COOKIE)
    if not token:
        return False
    rec = security.get_session(request.state.db, token)
    header = request.headers.get("x-csrf-token", "")
    return rec is not None and (not header or header != rec.csrf_token)


def _open_and_check_csrf(request: Request):
    """Erzeugt die Request-Session und prüft CSRF. Danach wird die Verbindung
    sofort wieder freigegeben (rollback), damit sie nicht während des Einlesens
    des Request-Bodys belegt bleibt. Läuft im Threadpool (blockierende DB-Arbeit)."""
    db = SessionLocal()
    request.state.db = db
    try:
        return _csrf_failed(request)
    finally:
        db.rollback()


def _finish(db, success: bool) -> None:
    try:
        if success:
            db.commit()
        else:
            db.rollback()
    finally:
        db.close()


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    """Eine DB-Session je Request (auch für die CSRF-Prüfung). Commit erfolgt VOR
    dem Senden der Antwort (Read-your-own-writes für Folge-Requests), bei
    Fehlerstatus Rollback. Sicherheits-Header kommen auf JEDE Antwort.
    Sämtliche DB-Arbeit läuft im Threadpool, nie im Event-Loop: Ist der
    Verbindungspool ausgelastet, warten nur Worker-Threads, nicht der Server."""
    try:
        csrf_failed = await run_in_threadpool(_open_and_check_csrf, request)
    except Exception:
        db = getattr(request.state, "db", None)
        if db is not None:
            await run_in_threadpool(_finish, db, False)
        raise
    db = request.state.db
    try:
        if csrf_failed:
            response = JSONResponse(
                status_code=403,
                content={"detail": "CSRF-Prüfung fehlgeschlagen. Bitte Seite neu laden."},
            )
        else:
            response = await call_next(request)
    except Exception:
        await run_in_threadpool(_finish, db, False)
        raise
    await run_in_threadpool(_finish, db, not csrf_failed and response.status_code < 400)
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    return response


app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(bookings.router)
app.include_router(extras.router)
app.include_router(help_router.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        app_name = settings_service.get(db, "app.name")
    return {"status": "ok", "app": app_name, "version": config.APP_VERSION}

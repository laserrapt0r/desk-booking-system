"""Anwendungs-Einstieg: FastAPI-App, Sicherheits-Middleware, Startablauf."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import inspect
from sqlalchemy.exc import DataError, IntegrityError, InterfaceError, OperationalError, TimeoutError as PoolTimeout
from sqlalchemy.orm.exc import StaleDataError

from . import config, kerberos_auth, migrations, scheduler, security, settings_service
from .db import Base, SessionLocal, engine
from .fields import UNSAFE_DETAIL, german_message, reject_unsafe_json
from .i18n import request_language, set_language, tr
from .routers import admin, auth, bookings, calendar, extras, help as help_router, object_types, rooms, site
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


app = FastAPI(title=config.APP_NAME, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
              dependencies=[Depends(reject_unsafe_json)])


@app.exception_handler(RequestValidationError)
async def _validation_failed(request: Request, exc: RequestValidationError):
    """Wie FastAPIs Standardantwort, aber ohne Echo der Eingabe: Sie kann
    Passwörter enthalten oder NaN/Unendlich, das sich nicht als JSON ausgeben
    lässt (sonst 500 statt 422)."""
    errors = [{**{k: v for k, v in err.items() if k not in ("input", "ctx", "url")}, "msg": german_message(err)}
              for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


# Fehler, die auf Eingaben, Gleichzeitigkeit oder den Betriebszustand zurückgehen und
# kein Programmfehler sind. Sie treten im Handler auf ODER erst beim Commit in der
# Middleware – beide Wege nutzen error_response().
EXPECTED_ERRORS = (DataError, IntegrityError, StaleDataError, OperationalError, InterfaceError,
                   PoolTimeout, UnicodeEncodeError, RecursionError)
# SQLSTATE: Serialisierungsfehler, Deadlock, Sperre nicht verfügbar
RETRY_STATES = {"40001", "40P01", "55P03"}


def error_response(request: Request, exc: Exception) -> JSONResponse:
    """Übersetzt EXPECTED_ERRORS in 409/422/503; das Log nennt nur die Fehlerart
    (die Meldung der Datenbank enthält die Eingabewerte)."""
    cause = getattr(exc, "orig", None) or exc
    if isinstance(exc, (IntegrityError, StaleDataError)) or getattr(cause, "sqlstate", None) in RETRY_STATES:
        status = 409
        detail = tr("Die Daten wurden gleichzeitig geändert. Bitte neu laden und erneut versuchen.")
    elif isinstance(exc, (OperationalError, InterfaceError, PoolTimeout)):
        status = 503
        detail = tr("Die Datenbank ist derzeit nicht erreichbar. Bitte später erneut versuchen.")
    elif isinstance(exc, UnicodeEncodeError):
        status, detail = 422, tr(UNSAFE_DETAIL)
    elif isinstance(exc, RecursionError):
        status, detail = 422, tr("Die Daten sind zu tief verschachtelt.")
    else:
        status, detail = 422, tr("Ungültige Eingabe (unzulässige Zeichen oder Werte).")
    constraint = getattr(getattr(cause, "diag", None), "constraint_name", None)
    path = request.url.path
    if path.startswith("/api/calendar/"):
        path = "/api/calendar/…"  # der Link ist geheim
    log.warning("%s %s -> %s: %s%s", request.method, path, status,
                type(cause).__name__, f" ({constraint})" if constraint else "")
    return JSONResponse(status_code=status, content={"detail": detail})


async def _expected_error(request: Request, exc: Exception):
    return error_response(request, exc)


for _error in EXPECTED_ERRORS:
    app.add_exception_handler(_error, _expected_error)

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


# Größte Anfrage ohne gültige Sitzung (Anmeldung, Passwort vergessen). Ohne diese Grenze
# könnte jeder unangemeldet große JSON-Daten einlesen lassen, was alle anderen aufhält.
MAX_ANONYMOUS_BODY = 64 * 1024
# Größte Anfrage angemeldeter Personen; Importe (Administration) und Screenshots dürfen größer sein (nginx.conf)
MAX_USER_BODY = 1024 * 1024


def _too_large(request: Request) -> JSONResponse | None:
    """Lehnt große Anfragen ab, bevor sie eingelesen werden: Das Zerlegen von JSON hält alle anderen auf."""
    length = request.headers.get("content-length")
    if request.method not in MUTATING_METHODS or (length is None and "transfer-encoding" not in request.headers):
        return None
    # Ohne Längenangabe (chunked) ist die Größe unbekannt; nginx gibt sie immer an
    size = int(length) if length is not None and length.isdigit() else float("inf")
    if size <= MAX_ANONYMOUS_BODY:
        return None
    rec = security.get_session(request.state.db, request.cookies.get(config.SESSION_COOKIE))
    if rec is None:
        return JSONResponse(status_code=401, content={"detail": tr("Nicht angemeldet")})
    path = request.url.path
    if size <= MAX_USER_BODY or (
            path.startswith("/api/admin/") and rec.user.has_any_admin_perm()) or (
            path == "/api/bugreports"
            and request.headers.get("content-type", "").lower().startswith("multipart/")):
        return None
    return JSONResponse(status_code=413, content={"detail": tr("Die Anfrage ist zu groß.")})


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


def _open_and_check(request: Request) -> JSONResponse | None:
    """Erzeugt die Request-Session und prüft CSRF und Größe; liefert die Ablehnung
    oder None. Danach wird die Verbindung
    sofort wieder freigegeben (rollback), damit sie nicht während des Einlesens
    des Request-Bodys belegt bleibt. Läuft im Threadpool (blockierende DB-Arbeit)."""
    db = SessionLocal()
    request.state.db = db
    try:
        if _csrf_failed(request):
            # code: Die Oberfläche erkennt den Fall daran, nicht am übersetzten Text
            return JSONResponse(status_code=403, content={
                "detail": tr("CSRF-Prüfung fehlgeschlagen. Bitte Seite neu laden."), "code": "csrf"})
        return _too_large(request)
    finally:
        db.rollback()


def _finish(db, success: bool) -> None:
    try:
        if success:
            db.commit()
        else:
            db.rollback()
    except EXPECTED_ERRORS:
        # Beim Verwerfen (z. B. Verbindung bereits weg) gibt es nichts zu melden;
        # ein gescheiterter Commit dagegen muss zur Fehlerantwort werden
        if success:
            raise
    finally:
        db.close()


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    """Eine DB-Session je Request (auch für die CSRF-Prüfung). Commit erfolgt VOR
    dem Senden der Antwort (Read-your-own-writes für Folge-Requests), bei
    Fehlerstatus Rollback. Sicherheits-Header kommen auf JEDE Antwort.
    Sämtliche DB-Arbeit läuft im Threadpool, nie im Event-Loop: Ist der
    Verbindungspool ausgelastet, warten nur Worker-Threads, nicht der Server."""
    set_language(request_language(request))
    try:
        response = await _handle(request, call_next)
    except EXPECTED_ERRORS as exc:
        response = error_response(request, exc)
    path = request.url.path
    own_cache = path == "/api/logo" or (path.startswith("/api/object-types/") and path.endswith("/image"))
    cache = response.headers.get("Cache-Control") if own_cache else None
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    if cache:  # Bilder, deren Adresse ihren Stand enthält: nicht jedes Mal neu laden
        response.headers["Cache-Control"] = cache
    return response


# Weniger als der Threadpool (40) und der Verbindungspool: Belegten wartende Anfragen alle Threads,
# käme keine mehr zum Abschließen und gäbe ihre Verbindung nie zurück – alles stünde still
_slots = asyncio.Semaphore(35)


async def _handle(request: Request, call_next):
    async with _slots:
        return await _handle_in_slot(request, call_next)


async def _handle_in_slot(request: Request, call_next):
    try:
        rejected = await run_in_threadpool(_open_and_check, request)
    except Exception:
        db = getattr(request.state, "db", None)
        if db is not None:
            await run_in_threadpool(_finish, db, False)
        raise
    db = request.state.db
    try:
        response = rejected or await call_next(request)
    except Exception:
        await run_in_threadpool(_finish, db, False)
        raise
    await run_in_threadpool(_finish, db, response.status_code < 400)
    return response


app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(bookings.router)
app.include_router(calendar.router)
app.include_router(extras.router)
app.include_router(help_router.router)
app.include_router(site.router)
app.include_router(object_types.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        app_name = settings_service.app_name(settings_service.get_all(db))
    return {"status": "ok", "app": app_name, "version": config.APP_VERSION}

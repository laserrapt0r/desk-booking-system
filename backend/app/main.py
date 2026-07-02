"""Anwendungs-Einstieg: FastAPI-App, Sicherheits-Middleware, Startablauf."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import config, kerberos_auth, scheduler, security
from .db import Base, SessionLocal, engine
from .routers import admin, auth, bookings, help as help_router, rooms
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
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
CSRF_EXEMPT_PATHS = {"/auth/login", "/auth/logout", "/auth/sso"}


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
app.include_router(help_router.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": config.APP_NAME}

"""Mehrsprachigkeit der Servertexte: Der deutsche Text im Code ist zugleich der Schlüssel,
`lang/<sprache>.json` enthält die Übersetzungen. Fehlt eine, erscheint der deutsche Text.

    raise HTTPException(status_code=404, detail=tr("Bereich nicht gefunden"))
    raise ValueError(tr("Höchstens {limit} Einträge", limit=5))

Die Sprache einer Anfrage setzt die Middleware (main.py), Hintergrundaufgaben nutzen
use_language(). tr() deshalb erst beim Verwenden aufrufen, nie auf Modulebene."""
import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from fastapi import Request
from sqlalchemy.orm import Session

SOURCE = "de"
LANGUAGES = {"de": "Deutsch", "en": "English", "fr": "Français", "es": "Español", "it": "Italiano",
             "pt": "Português (Brasil)"}
LanguageChoice = Literal["", "de", "en", "fr", "es", "it", "pt"]  # leer = nicht festgelegt
COOKIE = "sdb_lang"

_CATALOGS: dict[str, dict[str, str]] = {code: json.loads((Path(__file__).parent / "lang" / f"{code}.json").read_text("utf-8"))
             for code in LANGUAGES if code != SOURCE}
_current: ContextVar[str] = ContextVar("language", default=SOURCE)


def tr(text: str, /, **params: object) -> str:
    text = _CATALOGS.get(_current.get(), {}).get(text, text)
    return text.format(**params) if params else text


def current_language() -> str:
    return _current.get()


def set_language(code: str) -> None:
    _current.set(code if code in LANGUAGES else SOURCE)


@contextmanager
def use_language(code: str) -> Iterator[None]:
    token = _current.set(code if code in LANGUAGES else SOURCE)
    try:
        yield
    finally:
        _current.reset(token)


def browser_language(request: Request) -> str:
    """Erste unterstützte Sprache des Browsers; sonst Englisch, ohne Angabe Deutsch."""
    header = request.headers.get("accept-language", "")
    for part in header.split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in LANGUAGES:
            return code
    return "en" if header.strip(" *") else SOURCE


def request_language(request: Request) -> str:
    code = request.cookies.get(COOKIE)
    return code if code in LANGUAGES else browser_language(request)


def default_language(db: Session) -> str | None:
    """In der Administration festgelegte Sprache; None: nach dem Browser."""
    from . import settings_service  # settings_service nutzt selbst tr()
    code = settings_service.get(db, "app.language")
    return code if code in LANGUAGES else None


def mail_language(db: Session, user_language: str) -> str:
    return user_language if user_language in LANGUAGES else default_language(db) or SOURCE


def fmt_date(value: date) -> str:
    if _current.get() == "de":
        return value.strftime("%d.%m.%Y")
    if _current.get() != "en":
        return value.strftime("%d/%m/%Y")
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"{value.day} {months[value.month - 1]} {value.year}"


def fmt_datetime(value: datetime) -> str:
    return f"{fmt_date(value)} {value.strftime('%H:%M')}"

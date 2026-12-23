"""Erscheinungsbild der Installation: Name, Logo, Impressum und Datenschutzerklärung.

Alles hier ist öffentlich, denn auch die Anmeldeseite zeigt es."""
import os
from functools import lru_cache
from typing import Any

from sqlalchemy.orm import Session

from . import config, settings_service
from .i18n import LANGUAGES, SOURCE, current_language, tr
from .markdown_view import render_markdown

LOGO_SIZE = (800, 200)  # doppelte Anzeigehöhe, für scharfe Darstellung auf hochauflösenden Bildschirmen

LEGAL_KEYS = {"impressum": "legal.imprint", "datenschutz": "legal.privacy"}
LEGAL_TITLES = {
    "impressum": "Impressum",  # tr
    "datenschutz": "Datenschutzerklärung",  # tr
}


def _logo(cfg: dict[str, Any]) -> dict[str, str] | None:
    try:
        stat = os.stat(config.LOGO_PATH)
    except OSError:
        return None
    return {"url": f"/api/logo?v={stat.st_mtime_ns:x}", "position": cfg["app.logo_position"], "alt": cfg["app.logo_alt"]}


def _legal_url(cfg: dict[str, Any], page: str, key: str) -> str:
    mode = cfg[f"{key}_mode"]
    if mode == "link":
        return cfg[f"{key}_url"]
    return f"/rechtliches.html?seite={page}" if mode == "text" else ""


def public_info(cfg: dict[str, Any]) -> dict[str, Any]:
    """Name, Logo und Links der Fußzeile in der Sprache der Anfrage."""
    return {
        "app_name": settings_service.app_name(cfg),
        "logo": _logo(cfg),
        "legal": [{"key": page, "title": tr(LEGAL_TITLES[page]), "url": url}
                  for page, key in LEGAL_KEYS.items() if (url := _legal_url(cfg, page, key))],
    }


@lru_cache(maxsize=32)
def _html(text: str) -> str:
    return render_markdown(text, line_breaks=True)


def legal_text(db: Session, page: str) -> dict[str, str] | None:
    """Hinterlegter Text; fehlt die Sprache der Anfrage, die der Installation, Deutsch, Englisch, irgendeine."""
    if page not in LEGAL_KEYS:
        return None
    key = LEGAL_KEYS[page]
    cfg = settings_service.get_all(db)
    if cfg[f"{key}_mode"] != "text":
        return None
    texts = cfg[f"{key}_text"]
    for code in (current_language(), cfg["app.language"], SOURCE, "en", *LANGUAGES):
        if texts.get(code):
            return {"title": tr(LEGAL_TITLES[page]), "lang": code, "html": _html(texts[code])}
    return None

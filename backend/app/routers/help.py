"""Integrierter Markdown-Viewer: liefert die Dokumentation als gerendertes HTML.

Rollenbasierte Sichtbarkeit in drei Stufen:
- "user":      alle angemeldeten Benutzer (Benutzerhandbuch)
- "admin":     Benutzer mit mindestens einer admin.*-Berechtigung, also auch
               Fachadmins (Adminhandbuch, Featureübersicht)
- "fulladmin": nur Volladministratoren mit allen admin.*-Berechtigungen
               (Changelog – nennt auch Betriebsdetails – und die
               Entwicklungsdokumente: Anforderungen, User Stories, Quellcode-Referenz – nicht für normale Benutzer und Fachadmins)

Technische Betriebsdokumentation (Docker, Startpasswörter) ist bewusst NICHT über
die Anwendung abrufbar – sie liegt nur im Repository (docs/BETRIEB.md).
"""
import os

import markdown
from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/help")

# Whitelist der abrufbaren Dokumente (verhindert Path Traversal):
# key -> (Dateiname, Titel, Sichtbarkeitsstufe)
DOCUMENTS = {
    "benutzerhandbuch": ("BENUTZERHANDBUCH.md", "Benutzerhandbuch", "user"),
    "adminhandbuch": ("ADMINHANDBUCH.md", "Adminhandbuch", "admin"),
    "features": ("FEATUREUEBERSICHT.md", "Featureübersicht", "admin"),
    "changelog": ("CHANGELOG.md", "Changelog", "fulladmin"),
    "anforderungen": ("ANFORDERUNGEN.md", "Anforderungen", "fulladmin"),
    "userstories": ("USER_STORIES.md", "User Stories", "fulladmin"),
    "quellcode": ("QUELLCODE_REFERENZ.md", "Quellcode-Referenz", "fulladmin"),
}


def _allowed(user: User, level: str) -> bool:
    if level == "user":
        return True
    if level == "admin":
        return user.has_any_admin_perm()
    return user.has_all_admin_perms()


@router.get("/docs")
def list_docs(user: User = Depends(get_current_user)):
    available = []
    for key, (filename, title, level) in DOCUMENTS.items():
        if _allowed(user, level) and os.path.isfile(os.path.join(config.DOCS_DIR, filename)):
            available.append({"key": key, "title": title})
    return available


@router.get("/docs/{key}")
def get_doc(key: str, user: User = Depends(get_current_user)):
    if key not in DOCUMENTS:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden.")
    filename, title, level = DOCUMENTS[key]
    if not _allowed(user, level):
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden.")
    path = os.path.join(config.DOCS_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Dokument nicht vorhanden.")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return {"key": key, "title": title, "html": render_markdown(text)}


def render_markdown(text: str) -> str:
    """Markdown → HTML OHNE rohes HTML: Eingebettete HTML-Blöcke und -Tags aus
    den Dokumenten werden als Text ausgegeben (escaped), nicht interpretiert –
    das Ergebnis landet per innerHTML im Hilfe-Viewer."""
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"], output_format="html"
    )
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    return md.convert(text)

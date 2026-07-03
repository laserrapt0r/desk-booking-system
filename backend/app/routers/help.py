"""Integrierter Markdown-Viewer: liefert die Dokumentation als gerendertes HTML.

Rollenbasiert: Alle Benutzer sehen das Benutzerhandbuch; Administratoren zusätzlich
das Adminhandbuch und die Projektdokumente. Technische Betriebsdokumentation
(Docker, Startpasswörter) ist bewusst NICHT über die Anwendung abrufbar –
sie liegt nur im Repository (docs/BETRIEB.md).
"""
import os

import markdown
from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/help")

# Whitelist der abrufbaren Dokumente (verhindert Path Traversal):
# key -> (Dateiname, Titel, nur für Administratoren)
DOCUMENTS = {
    "benutzerhandbuch": ("BENUTZERHANDBUCH.md", "Benutzerhandbuch", False),
    "adminhandbuch": ("ADMINHANDBUCH.md", "Adminhandbuch", True),
    "features": ("FEATUREUEBERSICHT.md", "Featureübersicht", True),
    "anforderungen": ("ANFORDERUNGEN.md", "Anforderungen", True),
    "userstories": ("USER_STORIES.md", "User Stories", True),
    "quellcode": ("QUELLCODE_REFERENZ.md", "Quellcode-Referenz", True),
}


def _allowed(user: User, admin_only: bool) -> bool:
    return not admin_only or user.has_any_admin_perm()


@router.get("/docs")
def list_docs(user: User = Depends(get_current_user)):
    available = []
    for key, (filename, title, admin_only) in DOCUMENTS.items():
        if _allowed(user, admin_only) and os.path.isfile(os.path.join(config.DOCS_DIR, filename)):
            available.append({"key": key, "title": title})
    return available


@router.get("/docs/{key}")
def get_doc(key: str, user: User = Depends(get_current_user)):
    if key not in DOCUMENTS:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden.")
    filename, title, admin_only = DOCUMENTS[key]
    if not _allowed(user, admin_only):
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden.")
    path = os.path.join(config.DOCS_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Dokument nicht vorhanden.")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    html = markdown.markdown(
        text, extensions=["tables", "fenced_code", "toc", "sane_lists"], output_format="html"
    )
    return {"key": key, "title": title, "html": html}

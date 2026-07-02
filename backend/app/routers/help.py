"""Integrierter Markdown-Viewer: liefert die Dokumentation als gerendertes HTML."""
import os

import markdown
from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..deps import get_current_user

router = APIRouter(prefix="/api/help")

# Whitelist der abrufbaren Dokumente (verhindert Path Traversal)
DOCUMENTS = {
    "anleitung": ("ANLEITUNG.md", "Anleitung"),
    "anforderungen": ("ANFORDERUNGEN.md", "Anforderungen"),
    "userstories": ("USER_STORIES.md", "User Stories"),
    "quellcode": ("QUELLCODE_REFERENZ.md", "Quellcode-Referenz"),
}


@router.get("/docs")
def list_docs(user=Depends(get_current_user)):
    available = []
    for key, (filename, title) in DOCUMENTS.items():
        if os.path.isfile(os.path.join(config.DOCS_DIR, filename)):
            available.append({"key": key, "title": title})
    return available


@router.get("/docs/{key}")
def get_doc(key: str, user=Depends(get_current_user)):
    if key not in DOCUMENTS:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden.")
    filename, title = DOCUMENTS[key]
    path = os.path.join(config.DOCS_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Dokument nicht vorhanden.")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    html = markdown.markdown(
        text, extensions=["tables", "fenced_code", "toc", "sane_lists"], output_format="html"
    )
    return {"key": key, "title": title, "html": html}

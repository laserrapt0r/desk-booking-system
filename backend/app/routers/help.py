"""Integrierter Markdown-Viewer: liefert die Dokumentation als gerendertes HTML.

Rollenbasierte Sichtbarkeit in drei Stufen:
- "user":      alle angemeldeten Benutzer (Benutzerhandbuch)
- "admin":     Benutzer mit mindestens einer admin.*-Berechtigung, also auch
               Fachadmins (Adminhandbuch, Featureübersicht)
- "fulladmin": nur Volladministratoren mit allen admin.*-Berechtigungen
               (Changelog – nennt auch Betriebsdetails – und die
               Entwicklungsdokumente: Anforderungen, User Stories, Quellcode-Referenz – nicht für normale Benutzer und Fachadmins)

Technische Betriebsdokumentation (Docker, Startpasswörter) ist bewusst NICHT über
die Anwendung abrufbar – sie liegt nur im Repository (docs/BETRIEB.md, docs/en/OPERATIONS.md).
"""
import os
import re

import markdown
from markdown.preprocessors import Preprocessor
from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..deps import get_current_user
from ..i18n import SOURCE, current_language, tr
from ..models import User

router = APIRouter(prefix="/api/help")

# Whitelist der abrufbaren Dokumente (verhindert Path Traversal):
# key -> (Titel, Dateiname, Sichtbarkeitsstufe)
DOCUMENTS = {
    "benutzerhandbuch": ("Benutzerhandbuch", "BENUTZERHANDBUCH.md", "user"),  # tr
    "adminhandbuch": ("Adminhandbuch", "ADMINHANDBUCH.md", "admin"),  # tr
    "features": ("Featureübersicht", "FEATUREUEBERSICHT.md", "admin"),  # tr
    "changelog": ("Changelog", "CHANGELOG.md", "fulladmin"),  # tr
    "anforderungen": ("Anforderungen", "ANFORDERUNGEN.md", "fulladmin"),  # tr
    "userstories": ("User Stories", "USER_STORIES.md", "fulladmin"),  # tr
    "quellcode": ("Quellcode-Referenz", "QUELLCODE_REFERENZ.md", "fulladmin"),  # tr
}
# Fassungen je Sprache; fehlt eine, erscheint die englische mit Hinweis
TRANSLATIONS = {
    "fr": {"benutzerhandbuch": "fr/GUIDE_UTILISATEUR.md", "adminhandbuch": "fr/GUIDE_ADMINISTRATEUR.md"},
    "es": {"benutzerhandbuch": "es/GUIA_USUARIO.md", "adminhandbuch": "es/GUIA_ADMINISTRADOR.md"},
    "it": {"benutzerhandbuch": "it/GUIDA_UTENTE.md", "adminhandbuch": "it/GUIDA_AMMINISTRATORE.md"},
    "pt": {"benutzerhandbuch": "pt/GUIA_DO_USUARIO.md", "adminhandbuch": "pt/GUIA_DO_ADMINISTRADOR.md"},
    "en": {
        "benutzerhandbuch": "en/USER_GUIDE.md",
        "adminhandbuch": "en/ADMIN_GUIDE.md",
        "features": "en/FEATURES.md",
        "changelog": "en/CHANGELOG.md",
        "anforderungen": "en/REQUIREMENTS.md",
        "userstories": "en/USER_STORIES.md",
        "quellcode": "en/SOURCE_REFERENCE.md",
    },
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
    for key, (title, filename, level) in DOCUMENTS.items():
        if _allowed(user, level) and os.path.isfile(os.path.join(config.DOCS_DIR, filename)):
            available.append({"key": key, "title": tr(title)})
    return available


@router.get("/docs/{key}")
def get_doc(key: str, user: User = Depends(get_current_user)):
    if key not in DOCUMENTS:
        raise HTTPException(status_code=404, detail=tr("Dokument nicht gefunden."))
    title, filename, level = DOCUMENTS[key]
    if not _allowed(user, level):
        raise HTTPException(status_code=404, detail=tr("Dokument nicht gefunden."))
    language = current_language()
    path, hint, doc_language = os.path.join(config.DOCS_DIR, filename), "", language
    if language != SOURCE:
        own = TRANSLATIONS.get(language, {}).get(key)
        path = os.path.join(config.DOCS_DIR, own or TRANSLATIONS["en"][key])
        doc_language = language if own else "en"
        hint = "" if own else tr("Dieses Dokument gibt es nur auf Deutsch und Englisch.")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail=tr("Dokument nicht vorhanden."))
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    note = f'<p lang="{language}"><strong>{hint}</strong></p>\n' if hint else ""
    return {"key": key, "title": tr(title), "lang": doc_language, "html": note + render_markdown(text)}


class _ListAfterParagraph(Preprocessor):
    """Eine Liste direkt nach einer Textzeile beginnt wie auf GitHub eine Liste; das Paket verlangt sonst eine
    Leerzeile davor. Läuft nach fenced_code: Codeblöcke sind dann schon ausgelagert."""

    def run(self, lines: list[str]) -> list[str]:
        result, in_text = [], False
        for line in lines:
            is_item = re.match(r"([-*]|1\.) ", line)  # umbrochenes "24. Dezember" bleibt Text
            if is_item and in_text:
                result.append("")
            if is_item or not line.strip():
                in_text = False
            elif not result or not result[-1].strip():
                in_text = not line[0].isspace()
            result.append(line)
        return result


def render_markdown(text: str) -> str:
    """Markdown → HTML OHNE rohes HTML: Eingebettete HTML-Blöcke und -Tags aus
    den Dokumenten werden als Text ausgegeben (escaped), nicht interpretiert –
    das Ergebnis landet per innerHTML im Hilfe-Viewer."""
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"], output_format="html",
        tab_length=3,  # Unterlisten zu "1. " sind in den Dokumenten drei Zeichen eingerückt
    )
    md.preprocessors.register(_ListAfterParagraph(md), "list_after_paragraph", 20)
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    # Verweise auf andere Dateien des Projekts führen in der Anwendung ins Leere: nur der Text bleibt
    return re.sub(r'<a href="(?!https?:|mailto:|[#/])[^"]*"[^>]*>(.*?)</a>', r"\1", md.convert(text), flags=re.S)

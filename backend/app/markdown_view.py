"""Markdown → HTML für Hilfe, Impressum und Datenschutzerklärung."""
import re

import markdown
from markdown.preprocessors import Preprocessor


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


def render_markdown(text: str, line_breaks: bool = False) -> str:
    """Markdown → HTML OHNE rohes HTML: Eingebettete HTML-Blöcke und -Tags aus
    dem Text werden als Text ausgegeben (escaped), nicht interpretiert –
    das Ergebnis landet per innerHTML auf der Seite. line_breaks: Zeilenumbrüche
    bleiben erhalten (Anschriften im Impressum)."""
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists", *(["nl2br"] if line_breaks else [])], output_format="html",
        tab_length=3,  # Unterlisten zu "1. " sind in den Dokumenten drei Zeichen eingerückt
    )
    md.preprocessors.register(_ListAfterParagraph(md), "list_after_paragraph", 20)
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    # Verweise auf andere Dateien des Projekts führen in der Anwendung ins Leere: nur der Text bleibt
    return re.sub(r'<a href="(?!https?:|mailto:|tel:|[#/])[^"]*"[^>]*>(.*?)</a>', r"\1", md.convert(text), flags=re.S)

"""Gemeinsame Eingabetypen und Textprüfungen.

NUL und einzelne Surrogate (halbe UTF-16-Zeichen, in JSON als \\ud800 schreibbar)
lassen sich weder speichern noch als UTF-8 ausgeben: Ein solcher Wert in den
Einstellungen ließe jede Antwort scheitern, die ihn enthält – auch die Anmeldung."""
import json
import re
from typing import Annotated, Any

from fastapi import HTTPException, Request
from pydantic import AfterValidator, Field, StringConstraints

from .i18n import tr

_UNSAFE = re.compile("[\x00\ud800-\udfff]")
# Steuerzeichen inkl. Zeilenumbrüchen (auch U+2028/2029)
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
UNSAFE_DETAIL = "Ungültige Eingabe: Der Text enthält unzulässige Zeichen."  # tr


def has_unsafe_text(data: Any) -> bool:
    """Durchsucht JSON-Daten samt Schlüsselnamen (ohne Rekursion: Die Tiefe
    bestimmt der Absender)."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _UNSAFE.search(item):
                return True
        elif isinstance(item, dict):
            stack.extend(item)
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return False


def ensure_safe_text(data: Any) -> None:
    if has_unsafe_text(data):
        raise HTTPException(status_code=422, detail=tr(UNSAFE_DETAIL))


async def reject_unsafe_json(request: Request) -> None:
    """Dependency für alle Routen: prüft den JSON-Body, bevor ein Handler ihn sieht."""
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return
    if request.headers.get("content-type", "").lower().startswith(
            ("multipart/", "application/x-www-form-urlencoded")):
        return  # Formulare; hochgeladene JSON-Dateien prüft parse_json_file
    if not await request.body():
        return
    try:
        data = await request.json()
    except (ValueError, RecursionError):
        return  # kein (lesbares) JSON: die Eingabeprüfung der Route lehnt es ab
    ensure_safe_text(data)


def parse_json_file(raw: bytes) -> Any:
    """Liest eine hochgeladene JSON-Datei (422 bei ungültigem Inhalt)."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=tr("Datei ist kein gültiges JSON: {error}", error=exc)) from exc
    except RecursionError as exc:
        raise HTTPException(status_code=422, detail=tr("Datei ist zu tief verschachtelt.")) from exc
    ensure_safe_text(data)
    return data


def replace_unsafe(text: str) -> str:
    return _UNSAFE.sub("\ufffd", text)


def to_single_line(text: str) -> str:
    """Steuerzeichen und Zeilenumbrüche durch Leerzeichen ersetzen."""
    return _CONTROL.sub(" ", replace_unsafe(text))


def check_single_line(text: str) -> str:
    if _CONTROL.search(text):
        raise ValueError(tr("Zeilenumbrüche und Steuerzeichen sind nicht erlaubt"))
    return text


def _check_not_blank(text: str) -> str:
    if not text.strip():
        raise ValueError(tr("Der Text darf nicht nur aus Leerzeichen bestehen"))
    return text


# Einzeiliger Text; Name: zusätzlich ohne Rand-Leerzeichen und nicht leer
SingleLine = Annotated[str, AfterValidator(check_single_line)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
                 AfterValidator(check_single_line)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255),
                  AfterValidator(check_single_line)]
# Import: unverändert übernehmen (Namen sind dort Schlüssel zum Bestand)
ImportName = Annotated[SingleLine, Field(min_length=1, max_length=255), AfterValidator(_check_not_blank)]
# Import: Angabe darf fehlen; nur Leerzeichen zählt als leer
OptionalName = Annotated[SingleLine, Field(max_length=255), AfterValidator(lambda text: text if text.strip() else "")]
# Wert eines Merkmals (Spalte parameter_values.value)
ParamValue = Annotated[str, Field(max_length=255)]
# Spaltentyp INTEGER
SortOrder = Annotated[int, Field(ge=-2**31, le=2**31 - 1)]


# Meldungen der Eingabeprüfung (Pydantic liefert nur Englisch), nach Fehlerart
_MESSAGES = {
    "missing": "Angabe fehlt",  # tr
    "string_too_short": "mindestens {min_length} Zeichen",  # tr
    "string_too_long": "höchstens {max_length} Zeichen",  # tr
    "too_long": "höchstens {max_length} Einträge",  # tr
    "greater_than": "muss größer als {gt} sein",  # tr
    "greater_than_equal": "mindestens {ge}",  # tr
    "less_than": "muss kleiner als {lt} sein",  # tr
    "less_than_equal": "höchstens {le}",  # tr
    "json_invalid": "kein gültiges JSON",  # tr
}
_INVALID = "ungültiger Wert"  # tr


def german_message(error: dict) -> str:
    """Verständliche Meldung zu einem Pydantic-Fehler: eigene Texte (ValueError) ohne
    den Vorsatz "Value error, ", sonst Feldname und Regel."""
    message = error["msg"]
    if message.startswith("value is not a valid email address"):
        return tr("Ungültige E-Mail-Adresse.")
    if error["type"] == "value_error":
        return message.removeprefix("Value error, ")
    field = next((str(part) for part in reversed(error["loc"]) if isinstance(part, str)), "")
    rule = tr(_MESSAGES.get(error["type"], _INVALID)).format_map(error.get("ctx") or {})
    return f"{field}: {rule}" if field and field != "body" else rule[0].upper() + rule[1:]

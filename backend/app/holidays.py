"""Gesetzliche Feiertage in Deutschland. Welche davon gelten, wählt die Administration
aus (Einstellung `holidays.active`). Nur zur Anzeige im Buchungskalender – Buchungen
sind an jedem Tag möglich."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from .fields import check_single_line

STATES = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg",
    "HB": "Bremen", "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen", "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz",
    "SL": "Saarland", "SN": "Sachsen", "ST": "Sachsen-Anhalt", "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}


def easter_sunday(year: int) -> date:
    """Gauß'sche Osterformel."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _fixed(month: int, day: int) -> Callable[[int], date]:
    return lambda year: date(year, month, day)


def _easter(days: int) -> Callable[[int], date]:
    return lambda year: easter_sunday(year) + timedelta(days=days)


def _repentance_day(year: int) -> date:
    """Buß- und Bettag: Mittwoch vor dem 23. November."""
    before = date(year, 11, 22)
    return before - timedelta(days=(before.weekday() - 2) % 7)


@dataclass(frozen=True)
class Holiday:
    name: str
    day: Callable[[int], date]
    states: tuple[str, ...] = ()        # gilt im ganzen Land; leer und kein partial = bundesweit
    partial: dict[str, str] = field(default_factory=dict)  # Land -> wo dort (nur in Teilen)

    @property
    def nationwide(self) -> bool:
        return not self.states and not self.partial


# Reihenfolge = Reihenfolge im Kalenderjahr (Anzeige in der Administration)
HOLIDAYS: dict[str, Holiday] = {
    "neujahr": Holiday("Neujahr", _fixed(1, 1)),
    "heilige_drei_koenige": Holiday("Heilige Drei Könige", _fixed(1, 6), ("BW", "BY", "ST")),
    "frauentag": Holiday("Internationaler Frauentag", _fixed(3, 8), ("BE", "MV")),
    "karfreitag": Holiday("Karfreitag", _easter(-2)),
    "ostersonntag": Holiday("Ostersonntag", _easter(0), ("BB",)),
    "ostermontag": Holiday("Ostermontag", _easter(1)),
    "tag_der_arbeit": Holiday("Tag der Arbeit", _fixed(5, 1)),
    "christi_himmelfahrt": Holiday("Christi Himmelfahrt", _easter(39)),
    "pfingstsonntag": Holiday("Pfingstsonntag", _easter(49), ("BB",)),
    "pfingstmontag": Holiday("Pfingstmontag", _easter(50)),
    "fronleichnam": Holiday("Fronleichnam", _easter(60), ("BW", "BY", "HE", "NW", "RP", "SL"),
                            {"SN": "einzelne Gemeinden", "TH": "einzelne Gemeinden"}),
    "friedensfest": Holiday("Augsburger Friedensfest", _fixed(8, 8), (), {"BY": "nur Stadt Augsburg"}),
    "mariae_himmelfahrt": Holiday("Mariä Himmelfahrt", _fixed(8, 15), ("SL",),
                                  {"BY": "Gemeinden mit überwiegend katholischer Bevölkerung"}),
    "weltkindertag": Holiday("Weltkindertag", _fixed(9, 20), ("TH",)),
    "deutsche_einheit": Holiday("Tag der Deutschen Einheit", _fixed(10, 3)),
    "reformationstag": Holiday("Reformationstag", _fixed(10, 31),
                               ("BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH")),
    "allerheiligen": Holiday("Allerheiligen", _fixed(11, 1), ("BW", "BY", "NW", "RP", "SL")),
    "buss_und_bettag": Holiday("Buß- und Bettag", _repentance_day, ("SN",)),
    "weihnachten_1": Holiday("1. Weihnachtsfeiertag", _fixed(12, 25)),
    "weihnachten_2": Holiday("2. Weihnachtsfeiertag", _fixed(12, 26)),
}

# Voreinstellung neuer Installationen: nur bundesweite Feiertage
DEFAULT_ACTIVE = {key: holiday.nationwide for key, holiday in HOLIDAYS.items()}


def catalog() -> dict:
    """Alle Feiertage mit Geltungsbereich für die Auswahl in der Administration."""
    return {
        "states": [{"key": key, "name": name} for key, name in STATES.items()],
        "holidays": [{"key": key, "name": h.name, "date": h.day(date.today().year).isoformat(),
                      "nationwide": h.nationwide, "states": list(h.states), "partial": h.partial}
                     for key, h in HOLIDAYS.items()],
    }


MAX_CUSTOM = 200
MAX_CUSTOM_DAYS = 100


def check_custom(value: Any) -> list[dict]:
    """Eigene Feiertage und freie Tage (Einstellung holidays.custom) prüfen und
    vereinheitlichen: {"name", "start", "end", "yearly"}; ohne "end" ein einzelner Tag."""
    if not isinstance(value, list) or not all(isinstance(entry, dict) for entry in value):
        raise ValueError("Liste von Feiertagen erwartet")
    if len(value) > MAX_CUSTOM:
        raise ValueError(f"Höchstens {MAX_CUSTOM} eigene Feiertage")
    result = []
    for entry in value:
        name = entry.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("Jeder eigene Feiertag braucht eine Bezeichnung mit höchstens 100 Zeichen")
        name = check_single_line(name.strip())
        try:
            start = date.fromisoformat(entry.get("start"))
            end = date.fromisoformat(entry.get("end") or entry.get("start"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"„{name}“: Das Datum fehlt oder ist ungültig") from exc
        if not (2000 <= start.year <= 2200 and start <= end < start + timedelta(days=MAX_CUSTOM_DAYS)):
            raise ValueError(f"„{name}“: Das Ende muss auf den Beginn folgen, höchstens {MAX_CUSTOM_DAYS} Tage insgesamt")
        result.append({"name": name, "start": start.isoformat(), "end": end.isoformat(),
                       "yearly": entry.get("yearly") is True})
    return sorted(result, key=lambda e: (e["start"], e["name"]))


def _custom_days(entry: dict, start: date, end: date) -> list[date]:
    first, last = date.fromisoformat(entry["start"]), date.fromisoformat(entry["end"])
    # Jährliches gilt ab dem eingetragenen Jahr; ab dem Vorjahr suchen: Zeiträume über Neujahr
    years = range(max(first.year, start.year - 1), end.year + 1) if entry["yearly"] else (first.year,)
    days = []
    for year in years:
        try:
            begin = first.replace(year=year)
        except ValueError:  # 29. Februar gibt es in diesem Jahr nicht
            continue
        days += [begin + timedelta(days=n) for n in range((last - first).days + 1)]
    return days


def holidays_between(start: date, end: date, active: dict[str, bool], custom: list[dict]) -> list[dict]:
    days = [(h.day(year), h.name) for year in range(start.year, end.year + 1)
            for key, h in HOLIDAYS.items() if active.get(key)]
    days += [(day, entry["name"]) for entry in custom for day in _custom_days(entry, start, end)]
    return [{"date": day.isoformat(), "name": name} for day, name in sorted(set(days)) if start <= day <= end]

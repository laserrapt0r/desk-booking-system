"""Gesetzliche Feiertage in Deutschland. Welche davon gelten, wählt die Administration
aus (Einstellung `holidays.active`). Nur zur Anzeige im Buchungskalender – Buchungen
sind an jedem Tag möglich."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from .fields import check_single_line
from .i18n import tr

STATES = {
    "BW": "Baden-Württemberg",  # tr
    "BY": "Bayern",  # tr
    "BE": "Berlin",  # tr
    "BB": "Brandenburg",  # tr
    "HB": "Bremen",  # tr
    "HH": "Hamburg",  # tr
    "HE": "Hessen",  # tr
    "MV": "Mecklenburg-Vorpommern",  # tr
    "NI": "Niedersachsen",  # tr
    "NW": "Nordrhein-Westfalen",  # tr
    "RP": "Rheinland-Pfalz",  # tr
    "SL": "Saarland",  # tr
    "SN": "Sachsen",  # tr
    "ST": "Sachsen-Anhalt",  # tr
    "SH": "Schleswig-Holstein",  # tr
    "TH": "Thüringen",  # tr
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


_SOME = "einzelne Gemeinden"  # tr
_AUGSBURG = "nur Stadt Augsburg"  # tr
_CATHOLIC = "Gemeinden mit überwiegend katholischer Bevölkerung"  # tr

# Reihenfolge = Reihenfolge im Kalenderjahr (Anzeige in der Administration)
HOLIDAYS: dict[str, Holiday] = {
    "neujahr": Holiday("Neujahr", _fixed(1, 1)),  # tr
    "heilige_drei_koenige": Holiday("Heilige Drei Könige", _fixed(1, 6), ("BW", "BY", "ST")),  # tr
    "frauentag": Holiday("Internationaler Frauentag", _fixed(3, 8), ("BE", "MV")),  # tr
    "karfreitag": Holiday("Karfreitag", _easter(-2)),  # tr
    "ostersonntag": Holiday("Ostersonntag", _easter(0), ("BB",)),  # tr
    "ostermontag": Holiday("Ostermontag", _easter(1)),  # tr
    "tag_der_arbeit": Holiday("Tag der Arbeit", _fixed(5, 1)),  # tr
    "christi_himmelfahrt": Holiday("Christi Himmelfahrt", _easter(39)),  # tr
    "pfingstsonntag": Holiday("Pfingstsonntag", _easter(49), ("BB",)),  # tr
    "pfingstmontag": Holiday("Pfingstmontag", _easter(50)),  # tr
    "fronleichnam": Holiday("Fronleichnam", _easter(60), ("BW", "BY", "HE", "NW", "RP", "SL"),  # tr
                            {"SN": _SOME, "TH": _SOME}),
    "friedensfest": Holiday("Augsburger Friedensfest", _fixed(8, 8), (), {"BY": _AUGSBURG}),  # tr
    "mariae_himmelfahrt": Holiday("Mariä Himmelfahrt", _fixed(8, 15), ("SL",),  # tr
                                  {"BY": _CATHOLIC}),
    "weltkindertag": Holiday("Weltkindertag", _fixed(9, 20), ("TH",)),  # tr
    "deutsche_einheit": Holiday("Tag der Deutschen Einheit", _fixed(10, 3)),  # tr
    "reformationstag": Holiday("Reformationstag", _fixed(10, 31),  # tr
                               ("BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH")),
    "allerheiligen": Holiday("Allerheiligen", _fixed(11, 1), ("BW", "BY", "NW", "RP", "SL")),  # tr
    "buss_und_bettag": Holiday("Buß- und Bettag", _repentance_day, ("SN",)),  # tr
    "weihnachten_1": Holiday("1. Weihnachtsfeiertag", _fixed(12, 25)),  # tr
    "weihnachten_2": Holiday("2. Weihnachtsfeiertag", _fixed(12, 26)),  # tr
}

# Voreinstellung neuer Installationen: nur bundesweite Feiertage
DEFAULT_ACTIVE = {key: holiday.nationwide for key, holiday in HOLIDAYS.items()}


def catalog() -> dict:
    """Alle Feiertage mit Geltungsbereich für die Auswahl in der Administration."""
    return {
        "states": sorted(({"key": key, "name": tr(name)} for key, name in STATES.items()), key=lambda s: s["name"]),
        "holidays": [{"key": key, "name": tr(h.name), "date": h.day(date.today().year).isoformat(),
                      "nationwide": h.nationwide, "states": list(h.states),
                      "partial": {state: tr(where) for state, where in h.partial.items()}}
                     for key, h in HOLIDAYS.items()],
    }


MAX_CUSTOM = 200
MAX_CUSTOM_DAYS = 100


def check_custom(value: Any) -> list[dict]:
    """Eigene Feiertage und freie Tage (Einstellung holidays.custom) prüfen und
    vereinheitlichen: {"name", "start", "end", "yearly"}; ohne "end" ein einzelner Tag."""
    if not isinstance(value, list) or not all(isinstance(entry, dict) for entry in value):
        raise ValueError(tr("Liste von Feiertagen erwartet"))
    if len(value) > MAX_CUSTOM:
        raise ValueError(tr("Höchstens {max} eigene Feiertage", max=MAX_CUSTOM))
    result = []
    for entry in value:
        name = entry.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError(tr("Jeder eigene Feiertag braucht eine Bezeichnung mit höchstens 100 Zeichen"))
        name = check_single_line(name.strip())
        try:
            start = date.fromisoformat(entry.get("start"))
            end = date.fromisoformat(entry.get("end") or entry.get("start"))
        except (TypeError, ValueError) as exc:
            raise ValueError(tr("„{name}“: Das Datum fehlt oder ist ungültig", name=name)) from exc
        if not (2000 <= start.year <= 2200 and start <= end < start + timedelta(days=MAX_CUSTOM_DAYS)):
            raise ValueError(tr("„{name}“: Das Ende muss auf den Beginn folgen, höchstens {max} Tage insgesamt", name=name, max=MAX_CUSTOM_DAYS))
        result.append({"name": name, "start": start.isoformat(), "end": end.isoformat(),
                       "yearly": entry.get("yearly") is True})
    return sorted(result, key=lambda e: (e["start"], e["name"]))


def _custom_days(entry: dict, start: date, end: date) -> list[date]:
    first, last = date.fromisoformat(entry["start"]), date.fromisoformat(entry["end"])
    if not entry["yearly"]:
        return [first + timedelta(days=n) for n in range((last - first).days + 1)]
    # Jährliches gilt ab dem eingetragenen Jahr; ab dem Vorjahr suchen: Zeiträume über Neujahr
    days = []
    for year in range(max(first.year, start.year - 1), end.year + 1):
        # Ohne 29. Februar beginnt ein Zeitraum am 1. März bzw. endet am 28. Februar;
        # der einzelne 29. Februar entfällt damit
        begin = _in_year(first, year, date(year, 3, 1))
        final, final_year = end, year + last.year - first.year
        if final_year <= end.year:
            final = min(end, _in_year(last, final_year, date(final_year, 2, 28)))
        days += [begin + timedelta(days=n) for n in range((final - begin).days + 1)]
    return days


def _in_year(day: date, year: int, no_leap_day: date) -> date:
    try:
        return day.replace(year=year)
    except ValueError:
        return no_leap_day


def holidays_between(start: date, end: date, active: dict[str, bool], custom: list[dict]) -> list[dict]:
    days = [(h.day(year), tr(h.name)) for year in range(start.year, end.year + 1)
            for key, h in HOLIDAYS.items() if active.get(key)]
    days += [(day, entry["name"]) for entry in custom for day in _custom_days(entry, start, end)]
    return [{"date": day.isoformat(), "name": name} for day, name in sorted(set(days)) if start <= day <= end]

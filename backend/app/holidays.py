"""Feiertage: bundesweite und bayerische Feiertage inkl. Mariä Himmelfahrt und
Augsburger Friedensfest. Nur zur Anzeige im Buchungskalender – Buchungen sind an
jedem Tag möglich."""
from datetime import date, timedelta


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


def holidays_for_year(year: int) -> list[dict]:
    easter = easter_sunday(year)
    entries = [
        (date(year, 1, 1), "Neujahr"),
        (date(year, 1, 6), "Heilige Drei Könige"),
        (easter - timedelta(days=2), "Karfreitag"),
        (easter, "Ostersonntag"),
        (easter + timedelta(days=1), "Ostermontag"),
        (date(year, 5, 1), "Tag der Arbeit"),
        (easter + timedelta(days=39), "Christi Himmelfahrt"),
        (easter + timedelta(days=49), "Pfingstsonntag"),
        (easter + timedelta(days=50), "Pfingstmontag"),
        (easter + timedelta(days=60), "Fronleichnam"),
        (date(year, 8, 8), "Augsburger Friedensfest"),
        (date(year, 8, 15), "Mariä Himmelfahrt"),
        (date(year, 10, 3), "Tag der Deutschen Einheit"),
        (date(year, 11, 1), "Allerheiligen"),
        (date(year, 12, 25), "1. Weihnachtsfeiertag"),
        (date(year, 12, 26), "2. Weihnachtsfeiertag"),
    ]
    return [{"date": d.isoformat(), "name": name} for d, name in sorted(entries)]


def holidays_between(start: date, end: date) -> list[dict]:
    result = []
    for year in range(start.year, end.year + 1):
        for entry in holidays_for_year(year):
            if start.isoformat() <= entry["date"] <= end.isoformat():
                result.append(entry)
    return result

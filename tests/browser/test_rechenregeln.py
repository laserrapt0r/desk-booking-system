"""Regeln, die es doppelt gibt (Browser und Server), müssen dasselbe Ergebnis liefern;
Datumsrechnung gilt in Berliner Zeit, egal wo der Browser steht."""
import importlib.util
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import ModuleType
from zoneinfo import ZoneInfo

import pytest

# Ohne die Pakete des Servers: Übersetzungen durch den deutschen Text ersetzen
sys.modules["regeln"] = ModuleType("regeln")
sys.modules["regeln.i18n"] = ModuleType("regeln.i18n")
sys.modules["regeln.i18n"].tr = lambda text, **werte: text.format(**werte)
_spec = importlib.util.spec_from_file_location(
    "regeln.geometry", Path(__file__).resolve().parents[2] / "backend/app/geometry.py")
geometry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(geometry)


def test_geometrie_wie_im_server(oeffne):
    zufall = random.Random(7)

    def kasten():
        return {"x": zufall.randint(0, 400) / 2, "y": zufall.randint(0, 400) / 2, "w": zufall.randint(20, 200),
                "h": zufall.randint(20, 120), "rotation": zufall.choice((0, 0, 90, 45, zufall.uniform(-360, 360)))}
    paare, orte = [], []
    for _ in range(4000):
        a, b = kasten(), kasten()
        if zufall.random() < 0.3:  # bündig bzw. knapp überlappend
            b |= {"x": a["x"] + a["w"] + zufall.choice((-2, -1, -0.5, 0, 1)), "y": a["y"], "rotation": 0}
            a["rotation"] = 0
        paare.append([a, b])
        raum = {**kasten(), "points": [{"x": zufall.randint(0, 200), "y": zufall.randint(0, 200)}
                                       for _ in range(zufall.choice((0, 0, 3, 4, 6)))]}
        orte.append([raum, zufall.randint(0, 200), zufall.randint(0, 200)])
    ist = oeffne(pfad="/login.html").evaluate("""async ([paare, orte]) => {
      const g = await import("/js/geometry.js");
      return [paare.map(([a, b]) => g.rotatedRectsOverlap(g.rotatedCorners(a), g.rotatedCorners(b))),
              orte.map(([r, x, y]) => g.pointInRoom(r, x, y)),
              orte.map(([r]) => g.polygonSelfIntersects(r.points))];
    }""", [paare, orte])

    def ecken(k):
        return geometry.rotated_corners(k["x"], k["y"], k["w"], k["h"], k["rotation"])
    soll = [geometry.rects_overlap(ecken(a), ecken(b)) for a, b in paare]
    assert 500 < sum(soll) < 3500
    assert [p for p, x, y in zip(paare, ist[0], soll) if x != y] == []
    assert [o for o, x in zip(orte, ist[1]) if x != geometry.point_in_zimmer(*o)] == []
    kreuzt = [geometry.polygon_self_intersects(r["points"]) for r, _, _ in orte]
    assert ist[2] == kreuzt and 300 < sum(kreuzt) < 3700


@pytest.mark.parametrize("zone", ["Europe/Berlin", "America/Los_Angeles", "Pacific/Auckland"])
def test_berliner_zeit_ueberall(oeffne, zone):
    """Zwei Jahre stündlich, inklusive Zeitumstellung, Schalttag und Jahreswechsel."""
    berlin, utc = ZoneInfo("Europe/Berlin"), ZoneInfo("UTC")
    beginn, zeiten = datetime(2027, 12, 1), []
    for n in range(24 * 730):
        wand = beginn + timedelta(hours=n)
        zeitpunkt = wand.replace(tzinfo=berlin).astimezone(utc)
        if zeitpunkt.astimezone(berlin).replace(tzinfo=None) == wand:  # gibt es die Stunde?
            zeiten.append((wand, zeitpunkt.timestamp()))
    page = oeffne(pfad="/login.html", timezone_id=zone)
    ist = page.evaluate("""async (zeiten) => {
      const c = await import("/js/common.js");
      return zeiten.map((t) => [c.parseServerDate(t).getTime() / 1000, c.fmtDate(t), c.fmtTime(t),
                                c.addDaysIso(t.slice(0, 10), 28), c.weekdayIso(t.slice(0, 10))]);
    }""", [w.isoformat() for w, _ in zeiten])
    doppelt = [w for w, _ in zeiten if w.replace(tzinfo=berlin).utcoffset() != w.replace(tzinfo=berlin, fold=1).utcoffset()]
    assert len(doppelt) == 2
    for (wand, sekunden), (js_sekunden, datum, uhr, spaeter, wochentag) in zip(zeiten, ist):
        assert js_sekunden == sekunden or (wand in doppelt and js_sekunden == sekunden + 3600), wand
        assert (datum, uhr) == (f"{wand:%d.%m.%Y}", f"{wand:%H:%M}")
        assert spaeter == (wand + timedelta(days=28)).date().isoformat()
        assert wochentag == wand.isoweekday() % 7

"""Regeln, die es doppelt gibt (Browser und Server), müssen dasselbe Ergebnis liefern;
Uhrzeiten gelten in Ortszeit des Standorts, egal wo der Browser steht."""
import importlib.util
import random
import sys
from datetime import UTC, datetime, timedelta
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
def test_ortszeit_ueberall(oeffne, zone):
    """Zwei Jahre stündlich, inklusive Zeitumstellung, Schalttag und Jahreswechsel: Uhrzeiten
    erscheinen unverändert, egal wo der Browser steht."""
    beginn = datetime(2027, 12, 1)
    zeiten = [beginn + timedelta(hours=n) for n in range(24 * 730)]
    page = oeffne(pfad="/login.html", timezone_id=zone)
    ist = page.evaluate("""async (zeiten) => {
      const c = await import("/js/common.js");
      return zeiten.map((t) => [c.parseServerDate(t).getTime() / 1000, c.fmtDate(t), c.fmtTime(t), c.fmtDate(t.slice(0, 10)),
                                c.addDaysIso(t.slice(0, 10), 28), c.weekdayIso(t.slice(0, 10))]);
    }""", [w.isoformat() for w in zeiten])
    for wand, (sekunden, datum, uhr, tag, spaeter, wochentag) in zip(zeiten, ist):
        assert sekunden == wand.replace(tzinfo=UTC).timestamp()
        assert (datum, uhr, tag) == (f"{wand:%d.%m.%Y}", f"{wand:%H:%M}", f"{wand:%d.%m.%Y}")
        assert spaeter == (wand + timedelta(days=28)).date().isoformat()
        assert wochentag == wand.isoweekday() % 7


@pytest.mark.parametrize("zone", ["Europe/Berlin", "America/Los_Angeles", "Pacific/Auckland"])
def test_heute_am_standort(oeffne, zone):
    page = oeffne(pfad="/login.html", timezone_id=zone)
    for ort in ("Europe/Berlin", "Pacific/Kiritimati", "Pacific/Pago_Pago", "Asia/Kolkata"):
        vorher = datetime.now(ZoneInfo(ort)).date().isoformat()
        heute, hinweis = page.evaluate("""async (ort) => {
          const c = await import("/js/common.js");
          return [c.todayIso(ort), c.zoneNote(ort, c.todayIso(ort))];
        }""", ort)
        assert heute in (vorher, datetime.now(ZoneInfo(ort)).date().isoformat())
        assert (hinweis == "") == (ort == zone), hinweis
    assert page.evaluate("""async () => (await import("/js/common.js")).zoneNote("Mars/Olympus", "2026-12-24")""") == ""


def test_hinweis_nach_sommerzeit(oeffne):
    """Lagos und Berlin gehen im Winter gleich, im Sommer nicht: Der gewählte Tag entscheidet."""
    page = oeffne(pfad="/login.html", timezone_id="Europe/Berlin")
    assert page.evaluate("""async () => {
      const c = await import("/js/common.js");
      return ["2027-01-15", "2027-07-15"].map((tag) => c.zoneNote("Africa/Lagos", tag));
    }""") == ["", "Uhrzeiten in Ortszeit Lagos"]

"""Browser-Testfälle für das Bündig-Snapping im Raumeditor.

Diese Tests steuern einen echten (headless) Chromium über das
Chrome-DevTools-Protokoll, weil das Snapping reine Editor-Interaktion
(Maus-Drags) ist und von den API-E2E-Tests nicht erreicht wird.

Voraussetzungen:
  - laufendes System (docker compose up) unter TEST_BASE_URL
  - Chromium (Snap: /snap/bin/chromium; überschreibbar via CHROMIUM)
  - Python-Pakete: requests, websocket-client

Aufruf:
  python tests/browser/snap_tests.py

Abgedeckte Fälle (jeweils Messung in Weltkoordinaten, Toleranz < 0,8 px = 1 cm):
  A  Gang verschieben  -> Gangkante rastet an der Wand-AUSSENKANTE ein (nicht Mitte)
  B  Wand verschieben  -> Wand dockt mit ihrer gangzugewandten Kante an der Gangkante an
  C  Wand an Wand      -> Endpunkte stoßen Ecke-an-Ecke (Mittellinie), auch gedreht (33°)
  D  Gang-Kantengriff  -> verschobene Endkante legt sich auf die Wand-Außenkante
  E  Gang-Kantengriff an ZIMMER -> Kante liegt am sichtbaren Außenrand des
     Zimmer-Wandstrichs (Umriss + halbe Strichstärke), nicht in Strichmitte
  F  Gang-ECKGRIFF an Zimmerecke -> Ecke rastet auf der ÄUSSEREN Ecke des
     Wandstrichs ein (bis ans äußere Ende der Ecke)
  G  Zimmer an Zimmer  -> Umriss auf Umriss (die Wandstriche ÜBERLAGERN sich
     zu einer gemeinsamen Wand)
  H  Zimmer an Gang    -> sichtbarer Außenrand des Zimmer-Wandstrichs dockt
     an der Gangkante an
"""
import json
import os
import subprocess
import sys
import time
import math

import requests
import websocket

BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8080")
CHROMIUM = os.environ.get("CHROMIUM", "/snap/bin/chromium")
ADMIN_USER = os.environ.get("TEST_ADMIN_USER", "admin")
# Pflicht: kein Passwort im Quelltext (Startpasswort kommt aus der Testumgebung)
ADMIN_PASSWORD = os.environ.get("TEST_ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    raise SystemExit("TEST_ADMIN_PASSWORD ist nicht gesetzt (Admin-Passwort der Testumgebung).")
PORT = int(os.environ.get("CDP_PORT", "9399"))


class Driver:
    def __init__(self):
        self._id = 0
        s = requests.Session()
        r = s.post(f"{BASE}/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
        r.raise_for_status()
        self.cookie = list(s.cookies.get_dict().items())[0]
        tab = [t for t in requests.get(f"http://localhost:{PORT}/json").json() if t["type"] == "page"][0]
        self.ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=25)
        self.cmd("Runtime.enable"); self.cmd("Page.enable"); self.cmd("Network.enable")
        self.cmd("Emulation.setDeviceMetricsOverride",
                 {"width": 1400, "height": 950, "deviceScaleFactor": 1, "mobile": False})
        cn, cv = self.cookie
        self.cmd("Network.setCookie", {"name": cn, "value": cv, "domain": "localhost",
                                       "path": "/", "httpOnly": True})

    def cmd(self, method, params=None):
        self._id += 1
        want = self._id
        self.ws.send(json.dumps({"id": want, "method": method, "params": params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("method") == "Page.javascriptDialogOpening":
                self._id += 1
                self.ws.send(json.dumps({"id": self._id, "method": "Page.handleJavaScriptDialog",
                                         "params": {"accept": True}}))
                continue
            if r.get("id") == want:
                return r.get("result", {})

    def ev(self, expr):
        r = self.cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "exceptionDetails" in r:
            raise RuntimeError(str(r["exceptionDetails"].get("exception", {}).get("description", "?"))[:300])
        return r["result"].get("value")

    def fresh_editor(self):
        self.cmd("Page.navigate", {"url": f"{BASE}/admin/editor.html?id=1"})
        time.sleep(4)
        self.ev("document.querySelector('#editor-svg').scrollIntoView({block:'center'})")
        time.sleep(0.4)

    def mouse(self, t, x, y, clicks=0):
        self.cmd("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left",
                                              "clickCount": clicks,
                                              "buttons": 1 if t in ("mouseMoved", "mousePressed") else 0})

    def click(self, x, y):
        self.mouse("mousePressed", x, y, 1); time.sleep(0.05)
        self.mouse("mouseReleased", x, y, 1); time.sleep(0.3)

    def drag(self, x1, y1, x2, y2, steps=12):
        self.mouse("mousePressed", x1, y1, 1)
        for i in range(1, steps + 1):
            self.mouse("mouseMoved", x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
            time.sleep(0.03)
        self.mouse("mouseReleased", x2, y2, 1); time.sleep(0.35)

    def add(self, obj_type):
        b = self.ev(f"(() => {{ const el = document.querySelector('[data-add={obj_type}]');"
                    f" el.scrollIntoView({{block:'center'}});"
                    f" const r = el.getBoundingClientRect();"
                    f" return {{x: r.x + r.width/2, y: r.y + r.height/2}}; }})()")
        self.click(b["x"], b["y"])
        self.ev("document.querySelector('#editor-svg').scrollIntoView({block:'center'})")
        time.sleep(0.4)

    def deselect(self):
        b = self.ev("(() => { const r = document.getElementById('editor-svg').getBoundingClientRect();"
                    " return {x: r.x + 15, y: r.y + 15}; })()")
        self.click(b["x"], b["y"])

    def set_prop(self, input_id, value):
        self.ev(f"""(() => {{
          const i = document.getElementById('{input_id}');
          i.value = {json.dumps(str(value))};
          i.dispatchEvent(new Event('input', {{bubbles: true}}));
          i.dispatchEvent(new Event('change', {{bubbles: true}}));
        }})()""")
        time.sleep(0.25)

    # --- Geometrie-Abfragen (Weltkoordinaten + Bildschirm) ---

    def wall(self, index=-1):
        return self.ev(f"""(() => {{
          const svg = document.getElementById('editor-svg');
          const m = svg.querySelector('g').getScreenCTM();
          const walls = [...svg.querySelectorAll('rect')]
            .filter(r => (r.getAttribute('fill')||'') === '#334155' && parseFloat(r.getAttribute('height')) < 20);
          const r = walls.at({index});
          const x = parseFloat(r.getAttribute('x')), y = parseFloat(r.getAttribute('y'));
          const w = parseFloat(r.getAttribute('width')), h = parseFloat(r.getAttribute('height'));
          const toScr = (px,py) => ({{x: m.a*px + m.c*py + m.e, y: m.b*px + m.d*py + m.f}});
          return {{x, y, w, h, scale: Math.hypot(m.a, m.b),
                   gripScr: toScr(x + w*0.25, y + h/2),
                   endLeftScr: toScr(x, y + h/2), endRightScr: toScr(x + w, y + h/2)}};
        }})()""")

    def corridor(self, index=-1):
        return self.ev(f"""(() => {{
          const svg = document.getElementById('editor-svg');
          const m = svg.querySelector('g').getScreenCTM();
          const polys = [...svg.querySelectorAll('polygon:not(.sel-outline)')]
            .filter(p => p.points.numberOfItems === 4);
          const poly = polys.at({index});
          const quad = [];
          for (let k = 0; k < 4; k++) {{ const p = poly.points.getItem(k); quad.push({{x: p.x, y: p.y}}); }}
          const g = quad.reduce((a,p) => ({{x: a.x + p.x/4, y: a.y + p.y/4}}), {{x:0, y:0}});
          const toScr = (px,py) => ({{x: m.a*px + m.c*py + m.e, y: m.b*px + m.d*py + m.f}});
          return {{quad, scale: Math.hypot(m.a, m.b), centroidScr: toScr(g.x, g.y)}};
        }})()""")


def scenario_a(d):
    """Gang verschieben -> Oberkante rastet an der Wand-AUSSENKANTE (Unterkante) ein."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    top = min(p["y"] for p in c["quad"]); cx = sum(p["x"] for p in c["quad"]) / 4
    d.add("wall")
    d.set_prop("prop-rotation", "0")
    d.set_prop("prop-x", round((cx - 300) / 100, 2))
    d.set_prop("prop-y", round((top - 150) / 100, 2))
    d.set_prop("prop-w", "6")
    d.deselect()
    w = d.wall(); c = d.corridor()
    dy = ((w["y"] + w["h"] + 14) - min(p["y"] for p in c["quad"])) * c["scale"]
    d.drag(c["centroidScr"]["x"], c["centroidScr"]["y"],
           c["centroidScr"]["x"], c["centroidScr"]["y"] + dy)
    w = d.wall(); c = d.corridor()
    gap = abs(min(p["y"] for p in c["quad"]) - (w["y"] + w["h"]))
    return gap < 0.8, f"Gangkante <-> Wand-Aussenkante: {gap:.2f} px"


def scenario_b(d):
    """Wand verschieben -> gangzugewandte Wandkante dockt an der Gangkante an."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    top = min(p["y"] for p in c["quad"]); cx = sum(p["x"] for p in c["quad"]) / 4
    d.add("wall")
    d.set_prop("prop-rotation", "0")
    d.set_prop("prop-x", round((cx - 300) / 100, 2))
    d.set_prop("prop-y", round((top - 150) / 100, 2))
    d.set_prop("prop-w", "6")
    d.deselect()
    w = d.wall()
    dy = ((top - 10) - (w["y"] + w["h"])) * w["scale"]
    d.drag(w["gripScr"]["x"], w["gripScr"]["y"], w["gripScr"]["x"], w["gripScr"]["y"] + dy)
    w = d.wall(); c = d.corridor()
    gap = abs((w["y"] + w["h"]) - min(p["y"] for p in c["quad"]))
    return gap < 0.8, f"Wand-Aussenkante <-> Gangkante: {gap:.2f} px"


def scenario_c(d):
    """Wand an Wand: Endpunkte stossen Ecke-an-Ecke (Mittellinie), zweite Wand 33 Grad gedreht."""
    d.fresh_editor()
    d.add("wall")
    d.set_prop("prop-rotation", "0"); d.set_prop("prop-x", "3"); d.set_prop("prop-y", "4")
    d.add("wall")
    d.set_prop("prop-rotation", "33"); d.set_prop("prop-x", "6.5"); d.set_prop("prop-y", "4.8")
    d.deselect()
    w1 = d.wall(0)
    w2 = d.wall(1)
    scale = w2["scale"]

    # Endpunkte beider Waende ueber die jeweilige Element-CTM (beruecksichtigt Rotation)
    pts = d.ev("""(() => {
      const svg = document.getElementById('editor-svg');
      const walls = [...svg.querySelectorAll('rect')]
        .filter(r => (r.getAttribute('fill')||'') === '#334155' && parseFloat(r.getAttribute('height')) < 20);
      const world = svg.querySelector('g').getScreenCTM().inverse();
      const out = [];
      for (const r of walls) {
        const x = parseFloat(r.getAttribute('x')), y = parseFloat(r.getAttribute('y'));
        const w = parseFloat(r.getAttribute('width')), h = parseFloat(r.getAttribute('height'));
        const tp = (px,py) => { const q = new DOMPoint(px,py).matrixTransform(r.getScreenCTM()).matrixTransform(world); return {x: q.x, y: q.y}; };
        out.push([tp(x, y + h/2), tp(x + w, y + h/2)]);
      }
      return out;
    })()""")
    # w2 (gedreht) am Griffpunkt fassen und Endpunkt auf ~6 px an w1-Endpunkt ziehen
    grip = d.ev("""(() => {
      const svg = document.getElementById('editor-svg');
      const walls = [...svg.querySelectorAll('rect')]
        .filter(r => (r.getAttribute('fill')||'') === '#334155' && parseFloat(r.getAttribute('height')) < 20);
      const r = walls.at(-1);
      const m = r.getScreenCTM();
      const x = parseFloat(r.getAttribute('x')) + parseFloat(r.getAttribute('width'))*0.25;
      const y = parseFloat(r.getAttribute('y')) + parseFloat(r.getAttribute('height'))/2;
      return {x: m.a*x + m.c*y + m.e, y: m.b*x + m.d*y + m.f};
    })()""")
    w1_right = pts[-2][1]
    w2_left = pts[-1][0]
    dx = ((w1_right["x"] + 6) - w2_left["x"]) * scale
    dy = ((w1_right["y"] + 5) - w2_left["y"]) * scale
    d.drag(grip["x"], grip["y"], grip["x"] + dx, grip["y"] + dy)
    pts = d.ev("""(() => {
      const svg = document.getElementById('editor-svg');
      const walls = [...svg.querySelectorAll('rect')]
        .filter(r => (r.getAttribute('fill')||'') === '#334155' && parseFloat(r.getAttribute('height')) < 20);
      const world = svg.querySelector('g').getScreenCTM().inverse();
      const out = [];
      for (const r of walls) {
        const x = parseFloat(r.getAttribute('x')), y = parseFloat(r.getAttribute('y'));
        const w = parseFloat(r.getAttribute('width')), h = parseFloat(r.getAttribute('height'));
        const tp = (px,py) => { const q = new DOMPoint(px,py).matrixTransform(r.getScreenCTM()).matrixTransform(world); return {x: q.x, y: q.y}; };
        out.push([tp(x, y + h/2), tp(x + w, y + h/2)]);
      }
      return out;
    })()""")
    dmin = min(math.hypot(p["x"] - q["x"], p["y"] - q["y"])
               for p in pts[-2] for q in pts[-1])
    return dmin < 0.8, f"Wand-Endpunkte Ecke-an-Ecke: {dmin:.2f} px"


def scenario_d(d):
    """Gang-Kantengriff: verschobene Endkante legt sich auf die Wand-Aussenkante."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    top = min(p["y"] for p in c["quad"]); bot = max(p["y"] for p in c["quad"])
    cx = sum(p["x"] for p in c["quad"]) / 4
    d.add("wall")
    d.set_prop("prop-rotation", "0")
    d.set_prop("prop-x", round((cx - 300) / 100, 2))
    d.set_prop("prop-y", round((bot + 152) / 100, 2))
    d.set_prop("prop-w", "6")
    d.deselect()
    c = d.corridor()
    d.click(c["centroidScr"]["x"], c["centroidScr"]["y"])  # Gang selektieren
    time.sleep(0.3)
    edges = d.ev("""[...document.querySelectorAll('#editor-svg .handle.edge')].map(h => {
      const b = h.getBoundingClientRect(); return {x: b.x + b.width/2, y: b.y + b.height/2};
    })""")
    assert len(edges) == 4, f"Kantengriffe fehlen: {edges}"
    bottom_edge = max(edges, key=lambda h: h["y"])
    w = d.wall()
    wall_top_scr = d.ev("""(() => {
      const svg = document.getElementById('editor-svg');
      const m = svg.querySelector('g').getScreenCTM();
      const walls = [...svg.querySelectorAll('rect')]
        .filter(r => (r.getAttribute('fill')||'') === '#334155' && parseFloat(r.getAttribute('height')) < 20);
      const r = walls.at(-1);
      const x = parseFloat(r.getAttribute('x')) + parseFloat(r.getAttribute('width'))/2;
      const y = parseFloat(r.getAttribute('y'));
      return {x: m.a*x + m.c*y + m.e, y: m.b*x + m.d*y + m.f};
    })()""")
    d.drag(bottom_edge["x"], bottom_edge["y"], wall_top_scr["x"], wall_top_scr["y"] - 4)
    w = d.wall(); c = d.corridor()
    gap = abs(max(p["y"] for p in c["quad"]) - w["y"])
    return gap < 0.8, f"Gang-Endkante <-> Wand-Aussenkante: {gap:.2f} px"


def scenario_e(d):
    """Gang-Kantengriff an ein Zimmer: Kante rastet am sichtbaren Aussenrand
    des Wandstrichs ein (Umriss + 4 px), nicht auf dem geometrischen Umriss
    (= Mitte des gezeichneten Strichs)."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    # Unterkante des darüberliegenden Zimmer-Umrisses (G1: Zimmerreihe endet bei y=415)
    room_bottom = d.ev("""(() => {
      const rooms = [...document.querySelectorAll('#editor-svg rect')]
        .filter(r => r.getAttribute('stroke-width') === '8');
      const r = rooms[0];
      return parseFloat(r.getAttribute('y')) + parseFloat(r.getAttribute('height'));
    })()""")
    outer = room_bottom + 4  # sichtbarer Aussenrand des 8 px breiten Wandstrichs
    d.click(c["centroidScr"]["x"], c["centroidScr"]["y"])
    time.sleep(0.3)
    edges = d.ev("""[...document.querySelectorAll('#editor-svg .handle.edge')].map(h => {
      const b = h.getBoundingClientRect(); return {x: b.x + b.width/2, y: b.y + b.height/2};
    })""")
    assert len(edges) == 4, f"Kantengriffe fehlen: {edges}"
    top_edge = min(edges, key=lambda h: h["y"])
    # Zielposition: 4 Welt-px unterhalb des Aussenrands loslassen
    scale = c["scale"]
    top_now = min(p["y"] for p in c["quad"])
    dy = ((outer + 4) - top_now) * scale
    d.drag(top_edge["x"], top_edge["y"], top_edge["x"], top_edge["y"] + dy)
    c = d.corridor()
    top = min(p["y"] for p in c["quad"])
    gap_outer = abs(top - outer)
    gap_center = abs(top - room_bottom)
    return gap_outer < 0.8, (f"Gangkante {top} <-> Zimmerwand-Aussenrand {outer}: "
                             f"{gap_outer:.2f} px (Umriss/Strichmitte waere {gap_center:.2f})")


def scenario_f(d):
    """Gang-Eckgriff an eine Zimmerecke: rastet auf der AEUSSEREN Ecke des
    gezeichneten Wandstrichs ein (Umriss-Ecke + halbe Strichstaerke gemitert)."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    # Zimmerecke unterhalb: Stoss zweier Zimmer der oberen Reihe nahe der Gangmitte
    target = d.ev("""(() => {
      const rooms = [...document.querySelectorAll('#editor-svg rect')]
        .filter(r => r.getAttribute('stroke-width') === '8');
      const r = rooms[1];  // zweites Zimmer: linke untere Umriss-Ecke
      return {x: parseFloat(r.getAttribute('x')),
              y: parseFloat(r.getAttribute('y')) + parseFloat(r.getAttribute('height'))};
    })()""")
    outer = {"x": target["x"] - 4, "y": target["y"] + 4}  # aeussere Strich-Ecke (gemitert)
    d.click(c["centroidScr"]["x"], c["centroidScr"]["y"])
    time.sleep(0.3)
    handles = d.ev("""[...document.querySelectorAll('#editor-svg .handle.vertex')].map(h => {
      const b = h.getBoundingClientRect(); return {x: b.x + b.width/2, y: b.y + b.height/2};
    })""")
    assert len(handles) == 4, f"Eckgriffe fehlen: {handles}"
    scale = c["scale"]
    target_scr = d.ev(f"""(() => {{
      const m = document.querySelector('#editor-svg g').getScreenCTM();
      return {{x: m.a*{outer["x"]} + m.c*{outer["y"]} + m.e,
               y: m.b*{outer["x"]} + m.d*{outer["y"]} + m.f}};
    }})()""")
    grip = min(handles, key=lambda h: math.hypot(h["x"]-target_scr["x"], h["y"]-target_scr["y"]))
    # ~5 Welt-px neben der aeusseren Ecke loslassen
    d.drag(grip["x"], grip["y"], target_scr["x"] + 4*scale, target_scr["y"] + 3*scale)
    c = d.corridor()
    dmin = min(math.hypot(p["x"]-outer["x"], p["y"]-outer["y"]) for p in c["quad"])
    d_inner = min(math.hypot(p["x"]-target["x"], p["y"]-target["y"]) for p in c["quad"])
    return dmin < 0.8, (f"Gang-Ecke <-> aeussere Wandstrich-Ecke: {dmin:.2f} px "
                        f"(Umriss-Ecke waere {d_inner:.2f})")


def room_rect(d, index=-1):
    return d.ev(f"""(() => {{
      const svg = document.getElementById('editor-svg');
      const m = svg.querySelector('g').getScreenCTM();
      const rooms = [...svg.querySelectorAll('rect')]
        .filter(r => r.getAttribute('stroke-width') === '8');
      const r = rooms.at({index});
      const x = parseFloat(r.getAttribute('x')), y = parseFloat(r.getAttribute('y'));
      const w = parseFloat(r.getAttribute('width')), h = parseFloat(r.getAttribute('height'));
      const toScr = (px,py) => ({{x: m.a*px + m.c*py + m.e, y: m.b*px + m.d*py + m.f}});
      return {{x, y, w, h, scale: Math.hypot(m.a, m.b), gripScr: toScr(x + w*0.3, y + h*0.3)}};
    }})()""")


def scenario_g(d):
    """Zimmer an Zimmer: Umriss rastet auf Umriss ein - die mittig gezeichneten
    Wandstriche ueberlagern sich zu einer gemeinsamen Wand."""
    d.fresh_editor()
    d.add("room")
    d.set_prop("prop-x", "1"); d.set_prop("prop-y", "12")
    d.deselect()
    d.add("room")
    d.set_prop("prop-x", "7"); d.set_prop("prop-y", "12.4")
    d.deselect()
    r1 = room_rect(d, -2)
    r2 = room_rect(d, -1)
    scale = r2["scale"]
    # r2 so ziehen, dass seine linke Kante ~8 Welt-px rechts von r1s rechter Kante liegt
    dx = ((r1["x"] + r1["w"] + 8) - r2["x"]) * scale
    dy = ((r1["y"] + 5) - r2["y"]) * scale
    d.drag(r2["gripScr"]["x"], r2["gripScr"]["y"],
           r2["gripScr"]["x"] + dx, r2["gripScr"]["y"] + dy)
    r1 = room_rect(d, -2); r2 = room_rect(d, -1)
    gap = abs(r2["x"] - (r1["x"] + r1["w"]))
    return gap < 0.8, f"Umriss-Abstand (Waende ueberlagert): {gap:.2f} px"


def scenario_h(d):
    """Zimmer an Gang: der sichtbare Aussenrand des Zimmer-Wandstrichs dockt
    an der Gangkante an (Umriss + halbe Wandstaerke)."""
    d.fresh_editor()
    d.add("corridor"); d.deselect()
    c = d.corridor()
    top = min(p["y"] for p in c["quad"]); cx = sum(p["x"] for p in c["quad"]) / 4
    d.add("room")
    d.set_prop("prop-x", round((cx - 200) / 100, 2))
    d.deselect()
    r = room_rect(d, -1)
    # Zimmer mit 1,5 m Abstand ueber dem Gang platzieren (sichtbar im Ausschnitt)
    d.click(r["gripScr"]["x"], r["gripScr"]["y"])
    time.sleep(0.3)
    d.set_prop("prop-y", round((top - 150 - r["h"]) / 100, 2))
    d.deselect()
    r = room_rect(d, -1)
    scale = r["scale"]
    # Zimmer nach unten ziehen: Unterkante des Umrisses ~10 px vor der Gangkante
    dy = ((top - 10) - (r["y"] + r["h"])) * scale
    d.drag(r["gripScr"]["x"], r["gripScr"]["y"], r["gripScr"]["x"], r["gripScr"]["y"] + dy)
    r = room_rect(d, -1); c = d.corridor()
    corr_top = min(p["y"] for p in c["quad"])
    outer = r["y"] + r["h"] + 4  # sichtbarer Aussenrand des Wandstrichs
    gap_outer = abs(outer - corr_top)
    gap_outline = abs((r["y"] + r["h"]) - corr_top)
    return gap_outer < 0.8, (f"Zimmerwand-Aussenrand <-> Gangkante: {gap_outer:.2f} px "
                             f"(Umriss waere {gap_outline:.2f})")


def main():
    profile = f"/tmp/snap-tests-profile-{PORT}"
    subprocess.run(["rm", "-rf", profile])
    browser = subprocess.Popen(
        [CHROMIUM, "--headless=new", "--no-sandbox", f"--remote-debugging-port={PORT}",
         f"--user-data-dir={profile}", "--remote-allow-origins=*", "--window-size=1400,900"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    failed = 0
    try:
        d = Driver()
        for name, fn in [("A Gang->Wand (Verschieben)", scenario_a),
                         ("B Wand->Gang (Verschieben)", scenario_b),
                         ("C Wand->Wand Ecke-an-Ecke (33 Grad)", scenario_c),
                         ("D Gang-Kantengriff->Wand", scenario_d),
                         ("E Gang-Kantengriff->Zimmerwand-Aussenrand", scenario_e),
                         ("F Gang-Eckgriff->aeussere Zimmerecke", scenario_f),
                         ("G Zimmer->Zimmer (Waende ueberlagern)", scenario_g),
                         ("H Zimmer->Gang (Aussenrand)", scenario_h)]:
            try:
                ok, detail = fn(d)
            except Exception as exc:  # Szenario-Fehler klar ausweisen
                ok, detail = False, f"Fehler: {exc}"
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
            if not ok:
                failed += 1
    finally:
        try:
            ver = requests.get(f"http://localhost:{PORT}/json/version", timeout=3).json()
            ws2 = websocket.create_connection(ver["webSocketDebuggerUrl"], timeout=5)
            ws2.send(json.dumps({"id": 1, "method": "Browser.close"}))
            time.sleep(1)
        except Exception:
            browser.terminate()
    print(f"\n{'OK' if failed == 0 else str(failed) + ' Szenario(s) fehlgeschlagen'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

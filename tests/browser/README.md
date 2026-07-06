# Browser-Tests (Editor-Interaktion)

Diese Tests prüfen Funktionen, die reine **Editor-Interaktion** sind (Maus-Drags,
magnetisches Snapping) und deshalb von den API-E2E-Tests in `tests/` nicht
erreicht werden. Sie steuern einen echten headless **Chromium** über das
Chrome-DevTools-Protokoll und messen die Ergebnisse in Weltkoordinaten
(1 px = 1 cm; Bestehensgrenze < 0,8 px).

## Voraussetzungen

- Laufendes System: `docker compose up -d` (Standard: `http://localhost:8080`)
- Chromium (Snap-Installation unter `/snap/bin/chromium`; anderer Pfad über
  die Umgebungsvariable `CHROMIUM`)
- Python-Pakete: `requests`, `websocket-client`

## Aufruf

```bash
python tests/browser/snap_tests.py
```

Umgebungsvariablen: `TEST_BASE_URL`, `CHROMIUM`, `TEST_ADMIN_USER`,
`TEST_ADMIN_PASSWORD`, `CDP_PORT`.

## Abgedeckte Testfälle (`snap_tests.py`)

| Fall | Interaktion | Erwartung |
|---|---|---|
| A | Gangabschnitt **verschieben**, nahe einer Wand loslassen | Gangkante rastet an der **Wand-Außenkante** ein (nicht an der Mittellinie) |
| B | **Wand verschieben**, nahe einem Gangabschnitt loslassen | Wand dockt mit ihrer **gangzugewandten Kante** an der Gangkante an |
| C | Wand nahe an das **Ende einer anderen (um 33° gedrehten) Wand** schieben | Endpunkte stoßen **Ecke-an-Ecke** (Mittellinie, bündiger Wandstoß) |
| D | **Kantengriff** eines Gangabschnitts zur Wand ziehen (Länge ändern) | Verschobene Endkante legt sich exakt auf die **Wand-Außenkante** |
| E | **Kantengriff** eines Gangabschnitts zu einer **Zimmerwand** ziehen | Kante liegt am **sichtbaren Außenrand des Wandstrichs** (Umriss + halbe Wandstärke), nicht in der Strichmitte |
| F | **Eckgriff** eines Gangabschnitts zu einer **Zimmerecke** ziehen | Ecke rastet auf der **äußeren Ecke des Wandstrichs** ein (gemitert, „bis ans äußere Ende der Ecke") |
| G | **Zimmer verschieben**, nahe einem anderen Zimmer loslassen | Umriss rastet auf Umriss ein – die **Wandstriche überlagern sich** zu einer gemeinsamen Wand |
| H | **Zimmer verschieben**, nahe einem Gangabschnitt loslassen | Sichtbarer **Außenrand** des Zimmer-Wandstrichs dockt an der Gangkante an |

Die Tests laufen im Editor von Bereich 1, speichern/veröffentlichen nichts und
hinterlassen daher keine Änderungen (Verlassen-Dialoge werden automatisch
bestätigt und verwerfen den Zwischenstand).

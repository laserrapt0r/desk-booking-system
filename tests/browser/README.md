# Browser-Tests

Prüfen, was die API-Tests in `tests/` nicht sehen: die Oberfläche in einem echten
**Chromium**. Alles läuft in Containern, auf dem Rechner wird nur Docker gebraucht.

```bash
tests/browser/lauf.sh                 # alles (Exitcode ≠ 0 bei Fehlern)
tests/browser/lauf.sh -k rundlauf     # Auswahl; Argumente gehen an pytest
STACK_BEHALTEN=1 tests/browser/lauf.sh   # Stack für den nächsten Lauf stehen lassen
```

Das Skript baut das Test-Image (`Dockerfile`: Chromium aus Debian, Playwright als
Steuerung), startet einen eigenen Wegwerf-Stack (`tests/stack.sh`), führt die Tests mit
vier Browsern parallel aus (stumm, höchstens 3 GB ohne Swap, eigenes Docker-Netz) und
entfernt den Stack wieder. `docker` wird direkt benutzt, sonst `sudo -n docker` – es
läuft damit unverändert in GitHub Actions.

| Variable | Standard | Bedeutung |
|---|---|---|
| `TEST_PROJECT`, `TEST_PORT` | `rbbrowser`, `18081` | eigener Stack; für mehrere Läufe gleichzeitig ändern |
| `BROWSER_PROZESSE` | `4` | gleichzeitige Browser |
| `BROWSER_IMAGE` | `raumbuchung-browsertest` | Name des Test-Images |
| `STACK_BEHALTEN` | – | gesetzt: Stack danach nicht entfernen |

## Was geprüft wird

| Datei | Inhalt |
|---|---|
| `test_seiten.py` | jede HTML-Seite lädt fehlerfrei; Bearbeiten-Formulare; Teil-Admins mit genau einem Recht (erlaubte Seiten heil, fremde gesperrt, Sicherheitsfelder schreibgeschützt) |
| `test_editor.py` | **Rundlauf je Objekttyp** der Werkzeugleiste: jede Eigenschaft im Panel zweimal setzen, einmal als Entwurf und einmal veröffentlicht speichern, neu laden, gleiche Anzeige; Öffnen und Fokussieren ändert nichts; offene Eingaben, Löschen, Rückgängig, Wiederherstellen |
| `test_editor_raeume.py` | realistische Räume mit Maus und Feldern: Zimmer per X/Y-Feld nimmt Tische mit; Beschriftung und Symbole liegen bei L-/U-/T-Form im Zimmer; Tisch außerhalb wird markiert; Griffe verdecken sich nicht; Speichern bleibt im 1-cm-Raster und lässt das Bild stehen; zu großer Plan; Ecken entfernen, Selbstüberschneidung; 25 Zimmer mit 225 Tischen |
| `test_editor_drehung.py` | **gedrehte Ansicht**: dieselbe Handlung (Ziehen, Griffe, Einrasten, Mehrfachauswahl) ergibt bei jedem Winkel dieselben Daten; Pfeiltasten, Wand-/Eckfeld, Zoom/Verschieben bei hohem Ausschnitt, Einfügen, Eckzug, „Zurücksetzen“, Speichern ohne Bildsprung |
| `test_editor_gruppe.py` | Zimmer und Gruppen duplizieren, kopieren, an einer Stelle einfügen und drehen; Wandlängen halten die Winkel; Beschriftung in gedrehter Ansicht lesbar |
| `test_editor_feinheiten.py` | Zimmer nimmt Einrichtung mit; Tisch in der Wand; Tischnamen; Winkelprüfung; Wand rastet ein; schmale Zimmer; Einfügen ohne Stapeln |
| `test_buchen.py` | Buchen (Plan per Tastatur, Liste, Zeitspanne), Stornieren, `can_cancel`, Listengruppen, Strg + Mausrad, Feiertage, Import-Hinweise, Uhrzeit der Anwesenheit, Bereich deaktivieren |
| `test_gleichzeitig.py` | Doppelklicks legen nichts doppelt an; zwei offene Editoren überschreiben sich nur nach Rückfrage |
| `test_rechenregeln.py` | Geometrie im Browser wie im Server; Uhrzeiten und „heute“ in fremden Zeitzonen |
| `test_standorte.py` | Standorte mit Land, Region und Zeitzone, Buchen in Ortszeit, Land der Installation |
| `test_serien.py` | Serie buchen und stornieren, Kalenderdatei, Kalender-Abo, Auslastung |
| `test_ausrichten.py` | Hilfslinien, Ausrichten, Verteilen, Drehung angleichen, Auswahlrahmen – auch in schrägen Zimmern und gedrehter Ansicht |
| `test_englisch.py` | übersetzte Oberfläche (en, fr, es, it, pt): kein Text ohne Übersetzung, kein deutscher Rest; Sprachwahl und Vorgabe durch die Rolle |
| `test_editor_zufall.py` | zufällige, wiederholbare Bedienfolgen im Editor (`ZUFALL=von-bis`): Client und Server urteilen gleich, „Rückgängig“ führt exakt zurück |
| `test_runden_0210.py` | verspätete Antworten, veraltete Formulare, Kontowechsel, Fokus, Sonderfälle im Editor |
| `test_mobil.py` | Handy: keine Seite breiter als das Display, Plan mit einem Finger verschieben und mit zweien zoomen, Uhrzeitfelder im buchbaren Fenster |
| `test_barrierefreiheit.py` | jede Seite mit axe-core (WCAG 2.2 AA), Umfluss bei schmalem Fenster, Tastaturbedienung von Plan, Reitern und Editor |
| `test_texte.py` | HTML in Namen, Räumen, Buchungen, Meldungen … erscheint nur als Text; Fehlermeldung mit Screenshot |
| `test_konto.py` | Anmeldung, Abmeldung, erzwungener Passwortwechsel |
| `test_einrasten.py` | bindet `snap_tests.py` ein (magnetisches Einrasten, siehe unten) |

Jede über die Fixture `oeffne` geöffnete Seite sammelt JS-, Konsolen- und HTTP-Fehler;
`pruefe_seite` sucht zusätzlich nach beschädigten Vorlagen (Attribute wie
`state.selected`, `undefined`, doppelte IDs). Erwartete Statuscodes trägt ein Test in
`page.erlaubt` ein. Neue Objekttypen und Seiten werden automatisch mitgeprüft; neue
Admin-Seiten brauchen einen Eintrag in `RECHT` (`test_seiten.py`).

## Einrasten im Editor (`snap_tests.py`)

Misst nach echten Maus-Zügen in Weltkoordinaten (1 px = 1 cm; Bestehensgrenze < 0,8 px).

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

Die Fälle laufen im Editor von Bereich 1 und speichern nichts.

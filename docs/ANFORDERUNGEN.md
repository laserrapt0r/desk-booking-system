# Anforderungsspezifikation – „Shared-Desk-Buchung"

**Stand:** Version 0.29.1 (Dezember 2026) · erste Fassung vom 03.07.2026, seither mit jeder Version fortgeschrieben

## 1. Zielsetzung

Webbasiertes Buchungssystem für Shared-Desk-Büros: Beschäftigte buchen Schreibtische in Räumen
über einen interaktiven, grafischen Raumplan – am Desktop und am Smartphone. Administratoren
verwalten Räume, Schreibtische, Benutzer, Rollen und sämtliche Systemeinstellungen über eine
Administrationsoberfläche.

Die Recherche zu marktüblichen Desk-Booking-Systemen
ergab als Kernfunktionen: interaktive Raumpläne, Buchung nach Stunde/Tag, Ausstattungsmerkmale
je Arbeitsplatz, „Meine Buchungen"-Übersicht, Rollen-/Rechtekonzept, Buchung für Kollegen/Gäste,
Erinnerungs-Benachrichtigungen und mobile Nutzung. Diese decken sich mit den nachfolgenden
Anforderungen.

## 2. Rahmenbedingungen (technisch)

| Nr. | Anforderung |
|-----|-------------|
| R-01 | Programmiersprache frei wählbar (gewählt: **Python 3.12 / FastAPI**, Frontend HTML/CSS/JS) |
| R-02 | Betrieb der Anwendung in einem **Docker-Container** |
| R-03 | **Open-Source-DBMS** (gewählt: **PostgreSQL 16**), ebenfalls im Docker-Container |
| R-04 | Orchestrierung über `docker-compose` |

## 3. Authentifizierung & Autorisierung

| Nr. | Anforderung |
|-----|-------------|
| A-01 | Login mit **lokalen Konten** (Benutzername + Passwort, sichere Passwort-Hashes) |
| A-02 | Login gegen **Active Directory via LDAP(S)**; LDAP-Anbindung vollständig **über die Adminoberfläche konfigurierbar** (Server, Port, TLS, Bind-DN, Basis-DN, Filter, Attribut-Mapping) |
| A-03 | **SSO unter Windows via Kerberos** (HTTP Negotiate/SPNEGO), aktivierbar/konfigurierbar in der Administration (Service-Principal, Keytab) |
| A-04 | **Rechte- und Rollenkonzept** in der Adminoberfläche: Rollen mit granularen Berechtigungen; Zuordnung an lokale Benutzer direkt und an AD-Benutzer über **AD-Gruppenmitgliedschaften** (Gruppen-→Rollen-Mapping) |
| A-05 | Angemeldete Benutzer sehen ihren **Anzeigenamen** im System |

## 4. Räume & Schreibtische

| Nr. | Anforderung |
|-----|-------------|
| RM-01 | **Gänge/Bereiche** anlegen/bearbeiten/löschen; sie besitzen **Name und Raumnummer** |
| RM-02 | Bereiche enthalten **Zimmer (Räume)** mit **Schreibtischen**, die gebucht werden können |
| RM-03 | **Grafischer Raumeditor** in der Administration: ein Gang zeigt in der Mitte einen **Flur**, an den Seiten liegen **Zimmer** (nicht überall müssen Zimmer sein); alle Objekte frei platzieren, drehen, skalieren |
| RM-04 | Raumkonfiguration **exportierbar und importierbar**; Austauschformat **JSON** (Formatversion 2, Version 1 wird beim Import automatisch migriert) |
| RM-05 | **Parameter/Ausstattungsmerkmale** für Räume und Schreibtische (z. B. Anzahl Bildschirme, Dockingstation, höhenverstellbar); Parameterkatalog in der Administration **verwaltbar (hinzufügen, löschen)** |
| RM-06 | **Default-Konfiguration:** zwei vorkonfigurierte Gänge („Gang 1", „Gang 2") mit je **14 Zimmern (7 gegenüber 7)** entlang des Flurs; die Zimmer enthalten **2 oder 4 Schreibtische**, die **links und rechts gegenüber voneinander** angeordnet sind; **keine Spinde in der Voreinstellung**; alles über den grafischen Editor bearbeitbar |
| RM-15 | Je Zimmer ist einstellbar, ob die **Raumgröße (in Quadratmetern)** im Plan angezeigt wird (**Default: ja**) |
| RM-07 | Im Editor lassen sich **Objekte erstellen und platzieren** (Zimmer, Schreibtische, Schränke, **Spind-Schränke**, Wände, Flure/Gänge, Türen, Fenster, **Treppenhäuser**, Beschriftungen); für Objekte lassen sich **Farben festlegen** |
| RM-08 | **Maßbasierte Gestaltung:** Grundfläche und Zimmer-**Wandlängen (Länge/Breite)** sind in Metern einstellbar – numerisch und **durch Ziehen der Wandlinien** mit **Snap-in** (Raster 10 cm und Kanten benachbarter Zimmer) |
| RM-09 | **Flure (Gänge) können ums Eck gehen** (Polylinie mit verschiebbaren Eckpunkten, einstellbarer Gangbreite) |
| RM-10 | **Maus-Bedienung im Editor:** Verschieben per **Drag & Drop**, **Rotationsgriff** an jedem drehbaren Objekt (15°-Raster), **Größen-Ziehgriff** an der Objektecke; **Zoom mit dem Mausrad** (und Schaltflächen; Buchungsplan ebenfalls zoombar); **Verschieben der Ansicht mit der mittleren Maustaste**; **Entf-Taste** löscht das ausgewählte Objekt; **Undo-Funktion** (Strg+Z und Schaltfläche) |
| RM-14 | Der Editor bietet eine **freie Grundfläche**: Objekte können **in alle Richtungen** (auch nach oben/unten) platziert werden; die dargestellte Fläche **vergrößert und verkleinert sich automatisch** mit dem Inhalt |
| RM-11 | **Platzierungsregeln:** Schreibtische (und Schränke) dürfen **nur innerhalb von Zimmern** platziert/verschoben werden und dürfen sich **nicht überlappen**; Prüfung client- und serverseitig |
| RM-12 | Auf Schreibtischen werden die **Monitore dargestellt**; ein **Icon (↕)** zeigt, ob der Tisch **höhenverstellbar** ist oder nicht |
| RM-13 | **Default-Maße (Länge/Breite)** neuer Objekte (Schreibtisch, Schrank, Zimmer) sind in der Administration konfigurierbar |
| RM-16 | Möbel lassen sich im Editor **aneinander ausrichten**: Einrasten mit Hilfslinien, Kanten/Mitten angleichen, gleiche Abstände, gleiche Drehung – im Achsensystem des Bezugsobjekts, also auch in schrägen Zimmern und bei gedrehter Ansicht |

## 5. Buchung

| Nr. | Anforderung |
|-----|-------------|
| B-01 | Schreibtische sind **stundenweise oder tageweise** buchbar |
| B-02 | Konfigurierbar (Admin): **wie weit im Voraus** gebucht werden darf (Buchungshorizont) |
| B-03 | Konfigurierbar (Admin): ob **angezeigt wird, wer** einen Schreibtisch/Raum gebucht hat |
| B-04 | Konfigurierbar (Admin): ob eine **Vergangenheitsansicht** existiert (wer hatte wann gebucht) |
| B-05 | **„Meine Buchungen"**: Übersicht eigener Buchungen inkl. **Stornierung** |
| B-06 | **Buchung für Dritte**: für AD-Benutzer (Suche im AD) und für **externe Personen mit frei eingebbarem Namen** (berechtigungsgesteuert) |
| B-07 | Keine Doppelbuchungen: Konfliktprüfung bei Überschneidung (serverseitig) |
| B-08 | **Liste freier Zimmer** für einen bestimmten Tag (optional Stundenfenster), **filterbar nach Eigenschaften** der Räume bzw. Schreibtische (z. B. höhenverstellbar, mindestens zwei Monitore) |
| B-09 | **Serienbuchungen** nach Wochentagen und Rhythmus mit Vorschau; nicht buchbare Tage entfallen. Eigenes Recht, je Rolle abschaltbar (Vorgabe: an) |
| B-10 | Eigene Buchungen als **Kalenderdatei** und als **Kalender-Abo** über einen geheimen, widerrufbaren Link; Abo abschaltbar |
| B-11 | **Auslastung** je Bereich ohne Personenbezug |

## 6. Benachrichtigungen / E-Mail

| Nr. | Anforderung |
|-----|-------------|
| M-01 | **Erinnerungsmails** konfigurierbar: ob und **wann** (Vorlauf) sie verschickt werden |
| M-02 | **Mailserver in der Administration konfigurierbar** (Host, Port, TLS/STARTTLS, Absender, Benutzer/Passwort) |
| M-03 | Authentifizierung am Mailserver zusätzlich per **Client-Zertifikat** möglich (Zertifikat + Schlüssel hinterlegbar) |

## 7. Sicherheit

| Nr. | Anforderung |
|-----|-------------|
| S-01 | Schutz gegen **SQL-Injection** (durchgängig parametrisierte Queries/ORM) |
| S-02 | Schutz gegen **XSS** (kontextsensitives Escaping, Content-Security-Policy) |
| S-03 | Schutz gegen **CSRF** (Token-Verfahren für alle zustandsändernden Requests angemeldeter Benutzer; An-/Abmeldung und Passwort-Reset ohne Token, geschützt durch `SameSite=Lax`) |
| S-04 | **Cookie-Sicherheit**: `HttpOnly`, `Secure` (konfigurierbar für HTTPS-Betrieb), `SameSite=Lax/Strict`, Session-Rotation nach Login |
| S-05 | Sichere Passwort-Speicherung (Argon2/bcrypt), Schutz gegen Brute-Force (Rate-Limiting/Sperr-Logik) |
| S-06 | Sicherheits-Header (CSP, X-Content-Type-Options, Referrer-Policy, X-Frame-Options) |
| S-07 | Autorisierungsprüfung serverseitig für jede Aktion (kein Vertrauen in Client) |

## 8. Oberfläche & Barrierefreiheit

| Nr. | Anforderung |
|-----|-------------|
| U-01 | **Modernes, intuitives** Design; Systemname **„Shared-Desk-Buchung"** |
| U-02 | Buchungsoberfläche **responsive** (Desktop-Browser und Smartphone/iOS); Administration ohne spezielle Mobil-Optimierung |
| U-03 | **Barrierefreiheit gemäß deutschen Anforderungen** (BITV 2.0 / EN 301 549, WCAG 2.1 AA): semantisches HTML, Tastaturbedienbarkeit, ausreichende Kontraste, ARIA, Fokus-Sichtbarkeit, `lang` passend zur Sprache, Alternativen zur rein grafischen Buchung (Listenansicht); auch der Raumeditor ist vollständig per Tastatur bedienbar, und jede Zieh-Geste hat eine Alternative ohne Ziehen (seit 0.28.0) |
| U-04 | **Anleitung im Markdown-Format**, abrufbar **im System über einen integrierten md-Viewer**; **rollenbasiert**: Nicht-Administratoren sehen nur das Benutzerhandbuch (normale Benutzung), Administratoren zusätzlich das Adminhandbuch (nur Funktionen innerhalb der Anwendung). **Technische Betriebsinhalte** (Docker, initiales Adminpasswort) erscheinen nicht in der Anwendung, sondern nur in der Betriebsdokumentation des Repositories |

## 9. Administration (Gesamtübersicht)

Alle Funktionen sind in der Administration verwaltbar, insbesondere:

- Benutzerverwaltung (lokal), Rollen & Berechtigungen, AD-Gruppen-Mapping
- LDAP-/Kerberos-Konfiguration, Test-Funktion für LDAP-Verbindung
- Raum- & Schreibtischverwaltung inkl. grafischem Editor, JSON-Export/-Import
- Parameterkatalog (Ausstattungsmerkmale)
- Buchungseinstellungen (Horizont, Stunden-/Tagesmodus, Sichtbarkeit des Buchers, Vergangenheitsansicht)
- Mailserver & Erinnerungsmails
- Systemeinstellungen (z. B. Cookie-`Secure`-Flag, Anzeige-Optionen)

## 10. Erweiterungen Ausbaustufe 3

### 10.1 Gebäudestruktur

| Nr. | Anforderung |
|-----|-------------|
| ST-01 | Es können **mehrere Standorte** angelegt werden, optional mit **Adresse**; Standardname ist „Standort" |
| ST-02 | Ein Standort hat **mehrere Stockwerke**; Namen sind **frei wählbar** (müssen nicht bei 0/1 beginnen), Standardname „Stockwerk"; die **Reihenfolge ist sortierbar** |
| ST-03 | Ein Stockwerk hat **mehrere Gänge**; auch deren **Reihenfolge ist änderbar** |

### 10.2 Editor & Objekte

| Nr. | Anforderung |
|-----|-------------|
| ST-04 | Neue platzierbare Objekte mit Icons: **Feuerlöscher, Defibrillator (Defi), Erste-Hilfe-Koffer** |
| ST-05 | Objekt **„Server"**, in Räumen platzierbar (Rack-Darstellung) |
| ST-06 | Objekte **Kopierer** und **Büromittelschrank** für Räume |
| ST-07 | **Besprechungstische** je Raum; konfigurierbar, ob sie **buchbar** sind |
| ST-08 | Je Zimmer definierbar, ob ein **Beamer** vorhanden ist (Anzeige im Plan und in „Freie Zimmer") |
| ST-09 | **Feste Arbeitsplätze**: Administratoren können einen Schreibtisch einem lokalen oder AD-Benutzer **dauerhaft fest zuweisen**; feste Plätze sind von der freien Buchung ausgenommen und im Plan gekennzeichnet |
| ST-10 | **Löschen eines Schreibtischs entfernt alle verbundenen Buchungen**; bei heutigen/zukünftigen Buchungen erscheint eine **Warnmeldung**, die der Admin bestätigen muss |

### 10.3 Anwesenheit (Privacy by default)

| Nr. | Anforderung |
|-----|-------------|
| AW-01 | **Anwesenheitsliste auf der Startseite**: zeigt alle Personen, die sich anwesend gebucht haben; Schaltflächen zum **An-/Abwesend-Buchen**, optional mit **Raumnummer** |
| AW-02 | Bei der Buchung optional: **automatisch als anwesend anzeigen** für den Buchungstag, mit **einstellbarer Uhrzeit (Default 8 Uhr)**; die Option ist **standardmäßig AUS** (Privacy by default) |
| AW-03 | **Kein Anwesenheitsverlauf**: Es wird nur der aktuelle Zustand gespeichert; automatisch gesetzte Anwesenheit wird **spätestens am Tagesende** zurückgesetzt (nächtliche Leerung der Liste) |
| AW-04 | Auch Personen mit **festen Büros/Arbeitsplätzen** können sich ein- und ausbuchen |
| AW-05 | **Privacy & Security by Default** sind Grundprinzipien der Anwendung |
| AW-06 | Das Raumnummern-Feld der Anwesenheitsbuchung bietet **Autocomplete** mit den vorhandenen Raumnummern; **nicht existierende Raumnummern werden abgelehnt** (serverseitige Prüfung mit verständlicher **Fehlermeldung**); ein leeres Feld bleibt zulässig |
| AW-07 | Die Schaltflächen sind **zustandsabhängig**: „Als anwesend buchen" ist nur sichtbar, wenn man abwesend ist; „Als abwesend buchen" nur, wenn man anwesend ist (die jeweils andere Schaltfläche ist ausgeblendet) |

### 10.4 Konten & Anmeldung

| Nr. | Anforderung |
|-----|-------------|
| KO-01 | Lokale Konten haben eine **E-Mail-Adresse** |
| KO-02 | **Passwort-vergessen-Funktion** für lokale Konten (Reset-Link per E-Mail, 2 h gültig, Token nur als Hash gespeichert, keine User-Enumeration) |
| KO-03 | Beim Passwort-Setzen durch den Admin ist anhakbar: **„Passwort muss beim nächsten Login geändert werden"**; die Anwendung erzwingt dann die Änderung vor weiterer Nutzung |
| KO-04 | In der Administration sind die **LDAP-Attributnamen** für **Vorname, Nachname, Anzeigename, UID und E-Mail-Adresse** konfigurierbar |

### 10.5 Kalender & Buchung

| Nr. | Anforderung |
|-----|-------------|
| KA-01 | Standard-Buchungshorizont: **maximal 4 Wochen** im Voraus; konfigurierbar |
| KA-02 | **Gesetzliche Feiertage** aller Bundesländer werden im Buchungskalender angezeigt; welche, ist in der Administration **je Bundesland und einzeln wählbar** (Voreinstellung: bundesweite); Standorte in anderen Ländern zeigen die Feiertage **ihres Landes und ihrer Region**; eigene freie Tage und Zeiträume sind ergänzbar; **Buchung bleibt an jedem Tag möglich** |
| KA-03 | Im Kalender ist standardmäßig der **nächste Arbeitstag (Mo–Fr)** vorausgewählt (auch wenn er ein Feiertag ist) |
| KA-04 | Startseite zeigt die **Reservierungen des heutigen Tages** (keine bzw. Raumnummer und von–bis) mit Möglichkeit zur **Freigabe** |
| KA-05 | Oberfläche, Meldungen und E-Mails gibt es auf **Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch (Brasilien)**, ebenso Benutzer- und Adminhandbuch (übrige Dokumente: Deutsch und Englisch); wählbar je Person oder **je Rolle vorgegeben** (dann nicht änderbar), Voreinstellung in der Administration |
| KA-06 | Jeder Standort kann eine **eigene Zeitzone** haben. Buchungen gelten in der Ortszeit des Standorts und werden nicht umgerechnet; „heute“, Buchungshorizont, Storno, Erinnerungen und das Leeren der Anwesenheitsliste richten sich danach |

### 10.6 Feedback & Betrieb

| Nr. | Anforderung |
|-----|-------------|
| FB-01 | **Fehlermeldungen** durch Nutzer: Textfelder für Beschreibung und Schritte zum Nachvollziehen; **Bilddateien (Screenshots)** anhängbar; für Admins einsehbar mit änderbarem **Status (neu, in Bearbeitung, behoben)** |
| FB-02 | **Featurewünsche** mit **Voting**: eine Stimme je Nutzer und Wunsch (👍 an-/abwählbar, zurücknehmbar); Sortierung nach Stimmen; Admins markieren Wünsche als **umgesetzt** (grün, ganz unten) und können Wünsche **löschen**. Standardmäßig aus; freigeschaltet über das Recht `feedback.features` je Rolle (seit 0.28.0) |
| BE-01 | **Einstellungen** der Administration als **JSON exportier- und importierbar** (ohne Passwörter) |
| BE-02 | Beim **Image-Build werden Abhängigkeiten aktuell gehalten** (Systempakete; Python-Pakete seit 0.15 über das gehashte Lockfile, siehe V15-01; Frontend bewusst ohne externe JS-Bibliotheken/NPM) |
| BE-03 | **Anwendungsname** ist konfigurierbar (Standard: „Shared-Desk-Buchung") |
| BE-04 | **Featureübersicht** als Markdown-Dokument, geeignet für das Management |
| BE-05 | **Persistenz**: Datenbank, Uploads und Anwendungs-Logs liegen außerhalb der Container (Bind-Mounts unter `./data/`) und überleben Container-Neustarts und Image-Updates |
| BE-06 | **Versionierung**: Startversion **0.1**; je Version wird ein **Changelog** geführt; ein **automatischer Upgradepfad** passt die Datenbank beim Start von **jeder älteren Version** an, sodass keine Funktionen kaputt gehen |
| BE-07 | **Doku-Sichtbarkeit** im md-Viewer dreistufig: Benutzerhandbuch für alle; Adminhandbuch und Featureübersicht **nur für Admins** (inkl. Fachadmins); Changelog (seit 0.16.1), Anforderungen, User Stories und Quellcode-Referenz **nur für Volladministratoren** – nicht für normale Benutzer und Fachadmins |

## 12. Erweiterungen Version 0.2

| Nr. | Anforderung |
|-----|-------------|
| V2-01 | **AD/LDAP:** Statt „UID/Benutzername" gibt es die Attribute **UUID/GUID** und **User Principal Name (UPN)**; die **eindeutige Zuordnung** eines Nutzers erfolgt über die **UUID/GUID** |
| V2-02 | **Raumnummern** werden **je Zimmer** im grafischen Editor vergeben und im Plan angezeigt; Gänge/Bereiche erhalten nur eine **Kennung** (Kürzel), keine Raumnummer |
| V2-03 | **Voreingestellte Maße (Länge × Breite)** sind für **alle** einfügbaren Objekttypen in der Administration konfigurierbar; beim Einfügen im Editor werden sie zunächst angewendet |
| V2-04 | Der Editor lässt sich auf freier Fläche auch mit der **linken Maustaste ziehen** (Pan); über freier Fläche zeigt der Cursor ein **Hand-Icon** |
| V2-05 | Gänge bilden an Ecken einen **Winkel** (nicht rund), gehen also bis an die Wand ins Eck |
| V2-06 | In der Voreinstellung stehen **keine Spinde** auf den Gängen |
| V2-07 | Zimmer können auch **trapezförmig** (freie Vierecke) sein: Die **Ecken lassen sich ziehen**; sie **rasten auf 90°-Winkel** (zu den Nachbarecken) sowie an den **Wänden anderer Zimmer und an Gangkanten** ein; die m²-Anzeige berechnet die Polygonfläche |

## 13. Erweiterungen Version 0.3

| Nr. | Anforderung |
|-----|-------------|
| V3-01 | **Anwesenheit:** Der Zeitpunkt der Anwesenheit wird **weder angezeigt noch erfasst** |
| V3-02 | **Anwesenheit:** „Als anwesend buchen" ist nur sichtbar, wenn man abwesend ist; „Als abwesend buchen" nur, wenn man anwesend ist |
| V3-03 | **Anwesenheit:** Das Raumnummern-Feld zeigt bei Klick (leer) die **vollständige Raumliste** als Dropdown und **filtert beim Tippen**; das Feld ist kompakt (Buttons passen daneben) |
| V3-04 | **Buchen:** Der Raumplan lässt sich **mit der Maus verschieben** (Hand-Cursor über der Fläche); Schreibtische bleiben klickbar |
| V3-05 | **Buchen:** „Zum Raumplan" (aus „Freie Zimmer" und „Liste alle Zimmer") **zentriert das zugehörige Zimmer** im Plan |
| V3-06 | **Buchen:** „Liste" heißt „Liste alle Zimmer"; beide Listen bieten die Schaltflächen **„Details / Buchen"** und **„Zum Raumplan"** |
| V3-07 | **Filter:** „Höhenverstellbar" → „Schreibtisch höhenverstellbar"; „Anzahl Bildschirme" als **Checkbox „Mindestens zwei Bildschirme"** |
| V3-08 | **Meine Reservierungen** (Startseite) zeigen, **für wen** gebucht wurde |
| V3-09 | Admin-Übersicht: Kennzahl **„Aktive Bereiche"** (statt „Aktive Räume") |
| V3-10 | **Raumeditor:** Objekt „Gang" heißt **„Gangabschnitt"**; anfügbar an **beiden Enden**; **Verzweigungen** über Abzweige (mehrere Gangabschnitte an einem Punkt); Länge/Form per Ziehen |
| V3-11 | **Raumeditor:** Der Bereichsparameter „Beamer" entfällt – Beamer ist ausschließlich eine **Zimmer-Eigenschaft** |
| V3-12 | **Benutzeranlage:** E-Mail-Feld ohne Zusatztext; **Formatprüfung** nur bei nicht-leerer Eingabe; Passwort-Hinweis „(mind. 10 Zeichen)" |

## 14. Erweiterungen Version 0.5

| Nr. | Anforderung |
|-----|-------------|
| V5-01 | **Administration → Buchungen:** Übersicht **aller Buchungen aller Personen** mit **einstellbarer Datumsspanne**; Administratoren können **jede Buchung aufheben** |
| V5-02 | Der Rückblick der Übersicht reicht **höchstens 30 Tage** in die Vergangenheit; Buchungen werden **30 Tage nach ihrem Ende automatisch endgültig gelöscht** (Hintergrundjob) |
| V5-03 | **Buchen:** Der Raumplan ist von **überall in der Zeichnung** aus mit der Maus verschiebbar (Hand-Cursor auf der gesamten Darstellung); Schreibtische bleiben klickbar |
| V5-04 | **Legende:** Die Farbkästchen zeigen die Zustandsfarben der Schreibtische; Inline-Styles sind durch CSS-Klassen ersetzt (verträglich mit strikter CSP) |
| V5-05 | **Raumeditor:** Die **Gangbreite** ist per Maus änderbar (Griff an der Gangkante je Segment), zusätzlich über die Eigenschaften |
| V5-06 | **Raumeditor:** Größenänderungen verschieben **rotierte Objekte nicht** (Anker: obere linke Ecke bleibt stehen) |
| V5-07 | **Raumeditor:** „Abzweig ab gewähltem Eckpunkt" beginnt **am gewählten Eckpunkt** und zweigt **senkrecht** vom Gang ab; ohne gewählten Eckpunkt erscheint ein Hinweis |
| V5-08 | **Raumeditor:** „Rückgängig", „Speichern" und **„Verwerfen und zurück zur Bereichsliste"** stehen in einer eigenen Leiste **direkt oberhalb der Zeichenfläche** (unter dem Erklärtext); „Verwerfen" verwirft ungespeicherte Änderungen nach Rückfrage |

## 15. Erweiterungen Version 0.6

| Nr. | Anforderung |
|-----|-------------|
| V6-01 | **Gangabschnitte sind eigenständige Elemente** (freie Vierecke), die sich **einzeln entfernen, ankoppeln und abkoppeln** lassen |
| V6-02 | Die **Breite jedes Gangabschnitts ist individuell** einstellbar (per Maus und exakt in Metern); verbundene Abschnitte werden **nicht** gemeinsam verändert |
| V6-03 | Breiten-/Formänderung **wie bei Zimmern**: **Kantengriffe** verschieben jede Seite **einzeln** (nicht symmetrisch in beide Richtungen); **Eckgriffe** erlauben auch **trapezförmige** Abschnitte |
| V6-04 | **Verbundene Gangabschnitte** gehen **nahtlos** ineinander über – ohne sichtbare Überlappung und ohne Kerbe/Freiraum (gemeinsame Eckkoordinaten, randlose Darstellung); Ecken rasten magnetisch auf Ecken anderer Abschnitte ein |
| V6-05 | **Kompatibilität:** Altformat-Gänge (Polylinie) werden im Buchungsplan weiterhin dargestellt; der Editor zerlegt sie beim Öffnen automatisch in einzelne Abschnitte (Gehrungs-Ecken bleiben gemeinsam) |
| V6-06 | Gangabschnitte lassen sich per **Rotationsgriff drehen** (um den Mittelpunkt, 15°-Raster) |

## 16. Erweiterungen Version 0.7

| Nr. | Anforderung |
|-----|-------------|
| V7-01 | **Legende:** zusätzliche Zeile mit Erklärungen der Plan-Symbole **Höhenverstellbar, Beamer, Erste-Hilfe-Koffer, Feuerlöscher, Defibrillator** (Mini-Icons wie im Plan) |
| V7-02 | **„Liste alle Zimmer" → „Liste alle Schreibtische"**; die Liste enthält die **Zimmernummern** (Spalte „Raum") |
| V7-03 | Die Schreibtisch-Liste hat ein **Suchfeld**, das live über Schreibtisch, Raum, Ausstattung und Status filtert |
| V7-04 | **Raumplan:** Beim **Hovern über einen Schreibtisch** zeigt ein Tooltip, **wer** ihn am gewählten Tag **in welchem Zeitraum** gebucht hat (Name nur, wenn „Buchende anzeigen" aktiv ist; feste Plätze zeigen die zugewiesene Person) |

## 17. Erweiterungen Version 0.8

| Nr. | Anforderung |
|-----|-------------|
| V8-01 | **Buchen-Übersicht:** Es wird nur das **Datum** gewählt (keine Zeit); Schreibtische zeigen den Tageszustand **grün/gelb/rot/lila** (frei / teilweise belegt / ganztägig belegt / fester Arbeitsplatz) |
| V8-02 | Der **Zeitraum** (*Ganzer Tag* oder *Zeitspanne* mit Von/Bis) wird erst **nach Anklicken eines Schreibtischs** im Buchungsdialog festgelegt; der Dialog zeigt die vorhandenen Buchungen des Tages |
| V8-03 | **Feedback:** Unter „Meine Meldungen" ist jede Zeile **anklickbar**; eine aufgleitende Ansicht zeigt die eingereichte Beschreibung samt Schritten |
| V8-04 | **Legende:** Unter „Symbole" erscheinen nur Symbole, die im angezeigten Bereich vorkommen; die Zeichen füllen ihre Icons gut aus |

## 18. Erweiterungen Version 0.9

| Nr. | Anforderung |
|-----|-------------|
| V9-01 | Der Hinweis „(Privacy by default: standardmäßig aus)" im Buchungsdialog **entfällt** (die Option bleibt standardmäßig aus) |
| V9-02 | Die Ansicht **„Freie Zimmer" entfällt**; stattdessen bietet **„Liste alle Schreibtische"** die Ausstattungsfilter **„Mindestens zwei Bildschirme"**, **„Dockingstation"** und **„Schreibtisch höhenverstellbar"** |
| V9-03 | Das **Suchfeld** der Schreibtisch-Liste filtert nur nach **Schreibtisch und Raum** (nicht mehr nach Ausstattung/Status) |
| V9-04 | Die Schreibtisch-Liste ist **nach Raum gruppiert** (Gruppenzeile je Raum); die Gruppen sind **nach Raumnummer aufsteigend** sortiert, die Tische innerhalb einer Gruppe aufsteigend nach Name |
| V9-05 | Das **Erste-Hilfe-Symbol** zeigt ein gut erkennbares, den Kreis ausfüllendes weißes Kreuz (Plan und Legende) |
| V9-06 | **Raumeditor:** Nach dem Einfügen eines neuen Objekts **scrollt die Seite zur Zeichenfläche** und die Ansicht **zentriert** auf das Objekt (Zoomstufe bleibt erhalten) |
| V9-07 | **Raumeditor:** Alle Objekte sind auch über ein **Kontextmenü (Rechtsklick)** hinzufügbar; das Objekt entsteht **an der Stelle des Rechtsklicks** (Platzierungsregeln werden geprüft) |
| V9-08 | **Raumeditor:** In den Zimmer-Eigenschaften steht die **Raumnummer ganz oben** (über der Beschriftung) |
| V9-09 | Die Schreibtisch-Liste hat einen Filter **„Einzelbüro"**: zeigt nur Schreibtische, die **alleine in einem Zimmer** stehen |

## 19. Erweiterungen Version 0.10

| Nr. | Anforderung |
|-----|-------------|
| V10-01 | **Buchungsplan:** Beim Hovern über Layout-Objekte erscheint ein **Mouseover mit dem Objektnamen**; standardmäßig für **Feuerlöscher, Defibrillator, Erste-Hilfe-Koffer, Kopierer, Server und Spind-Schrank** aktiv |
| V10-02 | Das **Standardverhalten je Objekttyp** ist in der Administration konfigurierbar; der Menüpunkt **„Objekt-Maße" heißt jetzt „Objekte"** und bündelt Maße und Mouseover-Voreinstellungen |
| V10-03 | Im **Raumeditor** ist je Objekt festlegbar, ob das Mouseover angezeigt wird (**Standard / Anzeigen / Nicht anzeigen**) |
| V10-04 | Für **Feuerlöscher, Defibrillator und Erste-Hilfe-Koffer** ist im Editor **keine Farbe** wählbar (feste, genormte Symbolik) |
| V10-05 | **Buchen:** Feste Arbeitsplätze sind im Raumplan **nicht anwählbar** |
| V10-06 | **Buchen:** Ganztägig belegte Schreibtische sind im Raumplan nur anwählbar, wenn man sie **selbst gebucht** hat oder sie **für die eigene Person** gebucht wurden |
| V10-07 | **Buchungsdialog:** Die Meldung „Bitte zuerst einen Benutzer auswählen" verschwindet nach der Benutzerwahl; die **Auto-Anwesenheits-Option entfällt** bei Buchungen für andere Personen |

## 20. Erweiterungen Version 0.11

| Nr. | Anforderung |
|-----|-------------|
| V11-01 | **Administration → Standorte:** Stockwerke zeigen **„n Bereiche"** (statt „n Gänge"); in Überschrift/Erklärung steht nur **„Bereiche"** |
| V11-02 | Neue Editor-Objekte: **Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank, Spülmaschine** (eigene Darstellung, Default-Maße, Mouseover-Default an; frei platzierbar) |
| V11-03 | Die Schreibtisch-Liste hat einen Filter **„Beamer im Raum"** (basierend auf der Zimmer-Eigenschaft „Beamer vorhanden" aus dem Editor) |
| V11-04 | **Fehlermeldungen:** Administratoren können neben der Statusänderung **Kommentare hinzufügen** (Verlauf); die meldende Person sieht die Rückmeldungen unter „Meine Meldungen" |

## 21. Erweiterungen Version 0.12

| Nr. | Anforderung |
|-----|-------------|
| V12-01 | **Raumeditor:** Knopf **„Entwurf speichern"** sichert den aktuellen Stand als Entwurf – unter „Buchen" für Nutzer **nicht sichtbar** |
| V12-02 | Knopf **„Entwurf veröffentlichen"** schaltet den aktuellen Stand live (für Nutzer sichtbar); der bisherige Knopf „Speichern" **entfällt** |
| V12-03 | Knopf **„Letzten Entwurf wiederherstellen"** stellt den zuletzt veröffentlichten Stand wieder her und **verwirft** Entwurf und aktuelle Bearbeitung |
| V12-04 | Beim Öffnen des Editors wird ein vorhandener **Entwurf automatisch geladen** (mit Hinweis); die Buchungsseite zeigt stets nur den veröffentlichten Stand |
| V12-05 | Fehlen beim **Veröffentlichen** Schreibtische/Besprechungstische mit **bestehenden Buchungen** (heute/zukünftig), erscheint eine **Rückfrage**; erst nach Bestätigung werden die Tische **inklusive ihrer Buchungen gelöscht**. „Entwurf speichern" löscht nie Tische oder Buchungen |
| V12-06 | Auch **Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank und Spülmaschine** sind im Editor **drehbar** (Rotationsgriff, 15°-Raster) |

## 22. Erweiterungen Version 0.13

| Nr. | Anforderung |
|-----|-------------|
| V13-01 | Je Schreibtisch ist festlegbar, ob eine **Webcam** vorhanden ist; dazu gibt es einen **Filter** in der Schreibtisch-Liste und ein **Icon am Tisch**, das in der **Legende** erklärt wird |
| V13-02 | **Tastatur im Editor:** Pfeiltasten verschieben Objekte um **0,1 m**, mit **Shift um 0,01 m** |
| V13-03 | Neue Editor-Objekte: **WC Damen und WC Herren** (Piktogramme) sowie **Dusche** (Piktogramm im gleichen Schilder-Stil) |
| V13-04 | Neues Editor-Objekt **Aktenvernichter** |
| V13-05 | Die **Editor-Ansicht lässt sich über Schaltflächen frei drehen** (15°-Schritte, Anzeige des Winkels, Zurücksetzen) |
| V13-06 | **Zimmer** können per **Rechtsklick auf eine Wand** zusätzliche **Eckpunkte** erhalten und per Rechtsklick auf den Eckgriff wieder verlieren (mind. 3 Ecken); Zimmer sind **immer geschlossen** (keine fehlenden Wände) – auch Formen „ums Eck" sind möglich; die **Flächenberechnung** bleibt korrekt |
| V13-07 | Statt Länge/Breite werden bei Zimmern die **Längen der einzelnen Wandabschnitte** konfiguriert (die letzte Wand schließt das Zimmer) |
| V13-08 | **Gangabschnitte** werden immer **unterhalb aller anderen Objekte** dargestellt |
| V13-09 | Bei **gedrehter Ansicht** werden neue Objekte (Gangabschnitte, Zimmer, Tische usw.) **um den Drehwinkel gedreht eingefügt** (realitätsnahes Platzieren) |
| V13-10 | Zimmer sind **an den Kanten** (ganze Wand senkrecht verschieben) **und** an den Ecken in der Größe veränderbar – für alle Zimmerformen |
| V13-11 | Objekte drehen standardmäßig in **15°-Schritten**; mit **Shift oder Strg** ist die Drehung **gradgenau**; der Ansichtswinkel ist numerisch eingebbar |
| V13-12 | Die **Zimmer-Beschriftung** (Name, Raumnummer, m²) **rotiert mit** und ist über einen Griff **frei verschiebbar** |
| V13-13 | Ein **Klick auf eine Wand** öffnet ein **kleines Eingabefeld an der Wand** für die Länge in Metern; beim Abwählen verschwindet es |
| V13-14 | Bei **gedrehter Ansicht** arbeiten **Zoom (am Mauszeiger)**, **Tastatur-Verschieben (Bildschirm-Richtung)** und **Auswahlrahmen** korrekt (mitrotierend) |
| V13-15 | **Treppenhaus** zeigt keine Beschriftung „Treppenhaus", sondern einen **mittigen Richtungspfeil**; die **Richtung (hinauf/hinab)** ist einstellbar |
| V13-16 | Das Objekt **Wand** hat dieselbe **Standardfarbe und Standarddicke** wie die Wände von Zimmern |
| V13-17 | Eine **manuell platzierte Zimmer-Beschriftung** wandert beim Verschieben des Zimmers **automatisch mit** |
| V13-18 | Eine **Tür oder ein Fenster**, die/das über einer Wand (freistehend oder Zimmerwand) platziert wird, übernimmt automatisch die **Wanddicke** und liegt **deckend** auf der Wand; die Ausrichtung **links/rechts bleibt unverändert** |
| V13-19 | **Wände, Gangabschnitte und Zimmer snappen bündig aneinander**, wenn sie nahe aneinandergeschoben werden (magnetisch, Ecke-an-Ecke bevorzugt, T-Stöße möglich; auch untereinander und bei gedrehten Elementen); **Zimmer an Zimmer** rasten so ein, dass sich die **Wandstriche zu einer gemeinsamen Wand überlagern**; ebenso rasten die **Eck- und Kantengriffe von Gangabschnitten** beim Ziehen bündig an Zimmer-Ecken, Wand-Enden und -Linien ein, sodass **Ganglängen exakt mit Zimmern und Wänden abschließen**; Gänge und Wände docken aneinander an der **Wand-Außenkante** an, an Zimmern am **sichtbaren Außenrand des Wandstrichs** (Umriss + halbe Wandstärke, äußere Ecken gemitert; Versatz abhängig von der tatsächlichen Wandstärke) – Wand-an-Wand weiterhin an der Mittellinie; bei mehreren Zielen gewinnen **sehr nahe Ecken immer**, sonst das **nächstgelegene Ziel**; der **Fangradius ist zoom-abhängig** (konstantes Bildschirm-Gefühl); abgesichert durch **Browser-Testfälle** (tests/browser) |
| V13-20 | Der Editor verwendet ein **globales 1-cm-Raster** beim Verschieben (statt 10 cm), damit auch **gedrehte Elemente** bündig zusammenpassen; Pfeiltasten weiterhin 10 cm (Shift: 1 cm) |
| V13-21 | Der Bereichsname des Raumplans („Raumplan …") wird **nicht als nativer Browser-Tooltip** angezeigt und überblendet damit **keine eigenen Tooltips** (Schreibtisch-Belegung, Objekt-Mouseover); der Name bleibt für Screenreader erhalten |
| V13-22 | Der **Büromittelschrank** zeigt **nur bei eingegebener Beschriftung** einen Text (kein fester „Büromittel"-Text); die Beschriftungen von **Büromittelschrank und Spind** sind **frei verschiebbar und drehbar** und wandern beim Verschieben des Objekts mit |
| V13-23 | Während des Drehens (Objekte, Gangabschnitte, Objekt-Beschriftungen) zeigt eine **kleine Einblendung den aktuellen Winkel in Grad**; sie verschwindet beim Loslassen der Maustaste |
| V13-24 | Eingaben im Eigenschaften-Panel gehen **nie durch einen Objektwechsel verloren**: Beschriftungen (Name, Text, Raumnummer) werden **sofort beim Tippen** übernommen; offene Eingaben in anderen Feldern werden beim Anklicken eines anderen Objekts **automatisch angewendet** |
| V13-25 | Für das Objekt **Beschriftung** sind **Schriftgröße, Fett, Kursiv und Schriftfarbe** einstellbar; die **Standardwerte** werden in der Administration unter **„Objekte"** gepflegt; platzierte Beschriftungen sind **anklickbar und bearbeitbar** |
| V13-26 | Die **Objektliste** in der Administration („Objekte") und das **Kontextmenü** „Hier hinzufügen" im Editor sind **alphabetisch sortiert** |
| V13-27 | Für die drei **Zimmer-Textausgaben** (Beschriftung, Raumnummer, Fläche) sind **Schriftgröße, Schriftfarbe, Fett und Kursiv je Zimmer** konfigurierbar; die **Standardwerte** stehen in der Administration unter „Objekte" **in der Zeile des Objekts** (Zimmer bzw. Beschriftung) |
| V13-28 | Das gespeicherte Standard-Schriftbild lässt sich auf **alle Zimmer eines auswählbaren Bereichs** anwenden (Bereichsliste + **Sicherheitsabfrage**; wirkt auf veröffentlichtes Layout und gespeicherten Entwurf) |
| V13-29 | Der **Parameterkatalog** wird in der Administration unter **„Objekte" beim Objekt Schreibtisch** gepflegt (aufklappbar); es gibt **keine separate Seite „Parameter"** mehr |
| V13-30 | Die **Überlappungsprüfung** von Tischen und Einrichtung berücksichtigt die **tatsächliche Drehung** der Objekte (exakte Prüfung, keine Hüllrechteck-Näherung); der **rote Ungültig-Rahmen** folgt der gedrehten Objektform |
| V13-31 | **Deaktivierte (nicht buchbare) Schreibtische/Besprechungstische** werden im Buchungsplan **angezeigt** (grau, „nicht buchbar", nicht anwählbar), in der Schreibtisch-Liste geführt (ohne Buchen-Schaltfläche) und im **Editor grau dargestellt**; Buchungen darauf lehnt der Server ab |
| V13-32 | Neue Editor-Objekte **„Fluchtweg links" und „Fluchtweg rechts"**: offizielle Fluchtwegschild-**Vektorgrafik** (Tür, laufende Figur, Richtungspfeil; für „links" gespiegelt); der **Mouseover/Tooltip ist standardmäßig aktiv** |
| V13-33 | Die Piktogramme für **Erste-Hilfe-Koffer**, **Defibrillator** und **Feuerlöscher** verwenden **Vektorgrafiken** der Zeichen nach ISO 7010 (grünes Kreuz, Herz mit Blitz bzw. rotes Brandschutzzeichen F001); Schilderfarben sind fest; die Schilder sind **dreh- und größenveränderbar** (Größen-/Drehgriff wie bei anderen Objekten) |
| V13-34 | Zimmer haben das Attribut **„Viko-Anlage vorhanden"** (Standard: **nicht gesetzt**); im Plan zeigt ein **Kamera-Symbol** oben rechts im Zimmer die Ausstattung, die Symbol-Legende erklärt es |
| V13-35 | Neue Editor-Objekte **„Viko-System"** (Videokonferenz-Bar) und **„Tischkicker"**; beide drehbar, mit Überlappungsprüfung und standardmäßig aktivem Mouseover |
| V13-36 | Der **Kopierer** zeigt **nur bei eingegebener Beschriftung** einen Text (kein fester „Kopierer"-Text) |
| V13-38 | Wände haben **getrennte Ziehgriffe für Länge** (am Wandende) **und Breite/Dicke** (an der Langseite) statt des kombinierten Größen-Griffs; jeder Griff ändert nur seine Dimension |
| V13-37 | **Mehrfachauswahl** im Editor per **Strg+Klick** (macOS: Cmd; alternativ **Umschalt+Klick**) zum An-/Abwählen; die Auswahl wird **gemeinsam verschoben** (Maus und Pfeiltasten) und mit Entf gemeinsam gelöscht; die **Eigenschaften sind dabei ausgegraut** (nicht bearbeitbar) |
| V13-39 | Mit gedrückter **Umschalt-Taste (Shift)** ist der **Magnetismus beim Ziehen abgeschaltet** (Wände, Gangabschnitte, Zimmer, Gang-/Zimmer-Ecken und -Kanten, Tür-/Fenster-Andocken; das 1-cm-Raster bleibt); nach dem **Loslassen** der Taste ist der Magnet beim nächsten Ziehen **automatisch wieder aktiv**; **Umschalt+Klick ohne Bewegung** wählt weiterhin zur Mehrfachauswahl an/ab |
| V13-40 | Nähert sich der Mauszeiger dem **Eckgriff eines Zimmers**, öffnet sich automatisch ein **kleines Winkel-Fenster** mit dem aktuellen **Innenwinkel**; dort ist ein **fester Winkel** (1–359°) eingebbar (auslaufende Wand dreht starr um die Ecke, Wandlängen bleiben, die schließende Wand gleicht aus); feste Winkel **überstehen das Ziehen** von Ecken/Wänden, werden **gespeichert** und **violett markiert**; **„Automatisch"** löst die Vorgabe wieder |
| V13-41 | Der Backend-Container **repariert die Rechte des Datenverzeichnisses selbst**: Start kurz als root, `chown` auf UID 1000 für `/data`, danach Wechsel zum unprivilegierten Anwendungsbenutzer (kein manuelles `chown` auf dem Host nötig) |
| V13-42 | Beim **Eck-Ziehgriff** (ändert Länge und Breite zugleich) hält die gedrückte **Umschalt-Taste das Seitenverhältnis** des Objekts fest (die stärker gezogene Achse führt); gilt auch für gedrehte Objekte |
| V13-43 | Die WC-Objekte heißen **WC Damen**, **WC Herren** und **WC barrierefrei** (neu, Rollstuhl-Piktogramm) und verwenden **Vektorgrafiken** (schwarz auf weißem Grund, abgerundeter Rahmen); alle drei sind dreh- und größenveränderbar, ohne Farbwahl (genormte Schilder) |

## 23. Erweiterungen Version 0.14

| Nr. | Anforderung |
|-----|-------------|
| V14-01 | In der Administration unter **Buchung & System** sind **Tageslimits** konfigurierbar: **eigene Buchungen pro Person und Tag** (Standard **1**) und **Buchungen für andere Personen** (intern und extern zusammen, pro buchender Person und Tag, Standard **6**); **0 = unbegrenzt**; der Server lehnt Buchungen über dem Limit mit einer verständlichen Meldung ab, stornierte Buchungen zählen nicht |

## 24. Erweiterungen Version 0.15

| Nr. | Anforderung |
|-----|-------------|
| V15-01 | Die verwendeten Bibliotheken werden **automatisch auf Supply-Chain-Angriffe untersucht**: Backend-Pakete nur aus einem **gehashten Lockfile** (`--require-hashes`), CI-Scans per **pip-audit** (OSV: Schwachstellen + bekannt bösartige Pakete) und **Trivy** (Container-Images inkl. OS-Schichten) bei jedem Push und wöchentlich, **Dependabot**-Updates mit 7 Tagen Karenzzeit |

## 25. Erweiterungen Version 0.16

| Nr. | Anforderung |
|-----|-------------|
| V16-01 | **Rechtevergabe ohne Ausweitung**: Wer Benutzer und Rollen verwaltet, kann nur Administrationsrechte vergeben oder entziehen, die er selbst besitzt. Systemrollen sind nicht umbenennbar |
| V16-02 | **Sicherheitskritische Einstellungen** (LDAP, Kerberos, Mailserver, Basis-URL, Cookie-Schutz) ändern **nur Volladministratoren**. Ändert sich das Verbindungsziel, muss das gespeicherte Passwort neu eingegeben werden |
| V16-03 | Der **letzte aktive Volladministrator** lässt sich weder löschen, deaktivieren noch herabstufen |
| V16-04 | **Reset-Links** entstehen nur aus der eingestellten **Basis-URL**. Passwortänderungen beenden alle anderen Sitzungen und entwerten offene Links |
| V16-05 | **Deaktivieren** eines Kontos beendet seine Sitzungen und storniert künftige Buchungen; das Deaktivieren eines Bereichs mit künftigen Buchungen verlangt eine Bestätigung |
| V16-06 | Eine **eigene Zertifizierungsstelle** für LDAPS/StartTLS ist hinterlegbar |

## 26. Erweiterungen Version 0.19 und 0.20

| Nr. | Anforderung |
|-----|-------------|
| V19-01 | Zimmer (samt Inhalt), Gruppen und einzelne Objekte lassen sich im Editor **duplizieren, kopieren und einfügen** sowie um einen frei wählbaren Winkel **drehen**. Tische erhalten dabei neue Namen; Raumnummern und feste Zuweisungen werden nicht übernommen |
| V19-02 | Beim **Eingeben einer Wandlänge** bleiben alle Winkel des Zimmers erhalten |
| V20-01 | Neues Objekt **Aufzug**; **Tischnamen** stehen im Editor auf den Tischen |
| V20-02 | Ragt ein Tisch durch eine Wand, wird er **markiert**; Speichern bleibt möglich, solange seine Mitte im Zimmer liegt |
| V20-03 | Beim **Verschieben eines Zimmers** gehen Tische, Einrichtung, Türen und Fenster mit |

## 27. Erweiterungen Version 0.21

| Nr. | Anforderung |
|-----|-------------|
| V21-01 | Die **Anwesenheitsliste** ist einstellbar: für alle Angemeldeten, nur für Rollen mit dem Recht „Anwesenheitsliste einsehen“ oder ausgeschaltet. Die Startseite nennt, wer die eigene Angabe sieht |
| V21-02 | **Notzugang** auf dem Server, falls sich kein Administrator mehr anmelden kann |
| V21-03 | Verwendete **Piktogramme** sind gemeinfrei, CC0-lizenziert oder eigene Zeichnungen; das Projekt steht unter der **MIT-Lizenz** |

## 28. Erweiterungen Version 0.27 und 0.28

| Nr. | Anforderung |
|-----|-------------|
| V27-01 | **Große Anfragen** werden vor der Auswertung abgewiesen: ohne Anmeldung ab 64 KB, mit Anmeldung ab 1 MB. Ausgenommen sind Screenshots zu Fehlermeldungen und die Administration |
| V28-01 | **Optionale Funktionen** wie Featurewünsche sind nach Installation und Update **ausgeschaltet** und werden je Rolle freigeschaltet (siehe FB-02) |
| V28-02 | Zehn Minuten vor dem **Ende der Sitzung** (12 h) erscheint ein Hinweis; nach einer Neuanmeldung in einem anderen Tab geht die Arbeit ohne Verlust weiter |

## 29. Erweiterungen Version 0.29

| Nr. | Anforderung |
|-----|-------------|
| V29-01 | **Eigene Objektarten** für den Raumplan: Name, Maße, Mouseover, Überlappungsregel, Farbe oder Bild. Verwendete Arten sind nicht löschbar; Export und Import nehmen sie mit |
| V29-02 | **Hochgeladene Bilder** (Logo, eigene Objekte) werden aus ihren Bildpunkten neu erzeugt. Ist ein **Virenscanner** eingerichtet, wird ohne dessen Freigabe nichts angenommen, auch keine Screenshots |
| V29-03 | **Logo** links oder rechts in der Kopfzeile; der vorgegebene **Name der Anwendung** folgt der Sprache der Person |
| V29-04 | **Impressum und Datenschutzerklärung** in der Fußzeile, auch ohne Anmeldung: als externer Link oder als Text je Sprache |
| V29-05 | Weitere **Sicherheitszeichen und Piktogramme** (gemeinfrei oder CC0); die Legende zeigt nur, was im Bereich vorkommt |

## 11. Abgrenzung (nicht gefordert)

- Kein Check-in per QR/NFC, keine direkte Anbindung an Microsoft 365/Google
  (nur Kalenderdatei und Kalender-Abo, siehe B-10) – marktüblich, aber nicht Teil des Projektumfangs.
- Kein Mobile-Native-App; mobile Nutzung über den responsiven Browser-Client.

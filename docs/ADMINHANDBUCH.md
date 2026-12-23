# Adminhandbuch – Shared-Desk-Buchung

Dieses Handbuch beschreibt die **Administration innerhalb der Anwendung**. Es richtet sich
an Benutzer mit Administrationsrechten und ist im System unter **Hilfe** abrufbar.
(Die technische Betriebsdokumentation – Installation, Server, Datensicherung – ist nicht
Teil der Anwendung und liegt beim technischen Betrieb.)

Alle Bereiche erreichen Sie über den Menüpunkt **Administration**.

---

## 1. Übersicht

Das Dashboard zeigt Kennzahlen (Benutzer, aktive Bereiche, Schreibtische, heutige Buchungen)
und verlinkt in alle Verwaltungsbereiche.

## 2. Benutzerverwaltung

- **Lokale Benutzer anlegen**: Benutzername, Anzeigename, E-Mail (optional, mit Formatprüfung),
  Passwort (mindestens 10 Zeichen; wird ausschließlich als Hash gespeichert) und Rollen.
- **Bearbeiten**: Anzeigename, E-Mail (beides nur bei lokalen Konten, sonst aus dem AD),
  Rollen und Aktiv-Status ändern; für lokale Konten kann ein **neues Passwort** gesetzt
  werden (Passwort-Reset). Dabei werden alle
  laufenden Sitzungen des Kontos beendet.
- **AD-Benutzer** erscheinen automatisch nach ihrer ersten Anmeldung. Ihre Passwörter und
  Stammdaten verwaltet das Active Directory; Rollen erhalten sie über das
  AD-Gruppen-Mapping (siehe unten).
- Das eigene Konto kann nicht gelöscht oder deaktiviert werden.
- Mindestens ein aktiver **Volladministrator** (alle drei Administrationsrechte) muss
  bestehen bleiben, dessen Rechte nicht am AD hängen: ein lokales Konto oder ein AD-Konto
  mit von Hand zugewiesener Rolle. Änderungen an Benutzern oder Rollen, die den letzten
  beseitigen, werden abgelehnt.
- **Löschen** oder **Deaktivieren** eines Benutzers storniert dessen laufende und
  künftige Buchungen (die Tische werden wieder frei). Deaktivieren beendet außerdem sofort
  alle Sitzungen und entwertet offene Links zum Zurücksetzen des Passworts; beim
  Reaktivieren ist eine neue Anmeldung nötig. Feste Arbeitsplätze bleiben zugewiesen.

## 3. Rollen, Rechte & AD-Gruppen

Berechtigungen werden über **Rollen** vergeben:

| Berechtigung | Bedeutung |
|--------------|-----------|
| Schreibtische buchen | Buchungen für sich selbst anlegen |
| Für andere Personen buchen | Buchungen für AD-Benutzer und Externe anlegen (nur zusammen mit „Schreibtische buchen" wirksam) |
| Serienbuchungen anlegen | Mehrere Termine auf einmal buchen (nur zusammen mit „Schreibtische buchen" wirksam). Zunächst in allen Rollen enthalten |
| Anwesenheitsliste einsehen | Nur von Bedeutung, wenn die Liste auf berechtigte Rollen beschränkt ist (Abschnitt 6) |
| Featurewünsche einsehen, einreichen und darüber abstimmen | Blendet den Bereich „Featurewünsche“ auf der Feedback-Seite ein. **Zunächst in keiner Rolle enthalten** |
| Räume & Editor verwalten | Gänge/Bereiche, Zimmer und Schreibtische pflegen; **außerdem alle Buchungen mit Namen einsehen** (auch wenn „Anzeigen, wer einen Schreibtisch gebucht hat" ausgeschaltet ist) **und stornieren** |
| Benutzer, Rollen & AD-Zuordnungen verwalten | Benutzer- und Rechteverwaltung |
| Systemeinstellungen verwalten | Buchungsregeln, LDAP, E-Mail, Parameter; außerdem Fehlermeldungen und Featurewünsche |

Vordefiniert sind **Administrator**, **Buchungsverwalter** und **Benutzer** (Systemrollen:
nicht löschbar, nicht umbenennbar, Berechtigungen lassen sich außer „Serienbuchungen
anlegen“ und „Featurewünsche“ nur ergänzen, nicht entziehen – sie werden z. B. als Standardrolle für AD-Benutzer per Name referenziert).
Eigene Rollen lassen sich frei definieren. Umbenennen darf eine Rolle nur, wer alle
ihre Administrationsrechte selbst besitzt; die aktuell eingestellte Standardrolle für
AD-Benutzer kann weder gelöscht noch umbenannt werden (erst eine andere Standardrolle
wählen).

**Serienbuchungen abschalten:** Entfernen Sie den Haken bei „Serienbuchungen anlegen“ in den betreffenden Rollen;
das geht auch bei Systemrollen. Rechte mehrerer Rollen addieren sich: Wer
das Recht über irgendeine Rolle hat, darf Serien buchen. Bereits gebuchte Termine bleiben bestehen.

**Featurewünsche freischalten:** Die Featurewünsche sind anfangs ausgeschaltet, auch nach einem Update von einer
älteren Version. Setzen Sie den Haken bei „Featurewünsche einsehen, einreichen und darüber abstimmen“ in den Rollen,
die sie nutzen sollen. Auch die Rolle Administrator braucht ihn, um Wünsche zu verwalten. Ohne das Recht ist auf der
Feedback-Seite nur „Fehler melden“ zu sehen. Vorhandene Wünsche und Stimmen bleiben gespeichert.

**Sprache vorgeben:** Im Rollenformular lässt sich eine Sprache für alle Benutzer der Rolle festlegen. Sie gilt
für Oberfläche, E-Mails und Kalender-Abo, und die Auswahl im Profil ist gesperrt. Angemeldete wechseln beim
nächsten Seitenaufruf. Bei *Nicht vorgeben* gilt die eigene Wahl im Profil, sonst die Voreinstellung aus
Abschnitt 6 (im Auslieferungszustand die Sprache des Browsers). Geben mehrere Rollen einer Person verschiedene Sprachen vor,
gilt die der alphabetisch ersten Rolle. Vor der Anmeldung kann die Vorgabe nicht greifen.

**Sicherheitskritische Einstellungen nur für Volladministratoren:** Alle LDAP- und
Kerberos-Einstellungen (inkl. Keytab), Mailserver, Port, Verschlüsselung,
Zugangsdaten und Client-Zertifikat, die Basis-URL sowie die Cookie-Sicherheit darf
nur **ändern**, wer **alle** Administrationsrechte besitzt – auch per
Einstellungs-Import. Wer sie kontrolliert, könnte sich sonst über einen eigenen
Anmelde- oder Mailserver Zugriff auf beliebige Konten verschaffen. LDAP-
Verbindungstest und Testmail stehen ebenfalls nur Volladministratoren zur
Verfügung; ihre Fehlermeldungen nennen nur die Fehlerart, Details stehen im
Backend-Log.

**Schutz vor Rechteausweitung:** Sie können nur Administrationsrechte vergeben oder
entziehen, die Sie selbst besitzen – das gilt für Rollen, Rollenzuweisungen an
Benutzer, AD-Gruppen-Zuordnungen und die Standardrolle. Konten mit
Administrationsrechten, die Sie selbst nicht haben (z. B. ein Volladministrator),
können Sie weder bearbeiten noch löschen oder ihr Passwort zurücksetzen. Normale
Benutzer sowie die Buchungsrechte („buchen", „für andere buchen") können
Benutzerverwalter weiterhin frei verwalten. Wer nur „Benutzer, Rollen & AD-Zuordnungen
verwalten" hat, kann sich so nicht selbst zum Volladministrator machen.

**AD-Gruppen → Rollen:** Tragen Sie eine AD-Gruppe (vollständiger DN oder nur der
Gruppenname/CN) ein und wählen Sie die Rolle. AD-Benutzer erhalten die **gemappten**
Rollen bei jeder Anmeldung automatisch anhand ihrer Gruppenmitgliedschaften –
inklusive Entzug, wenn eine Gruppe wegfällt. **Manuell** (unter *Benutzer*)
zugewiesene Rollen bleiben von dieser Synchronisation unberührt und überstehen
Anmeldungen – auch wenn dieselbe Rolle später zusätzlich aus einer Gruppe folgt.
Berücksichtigt werden nur **direkte** Mitgliedschaften (`memberOf`), keine
verschachtelten Gruppen und nicht die primäre Gruppe (meist „Domänen-Benutzer").
Ohne passende Gruppen-Zuordnung gilt die konfigurierte **Standardrolle** (siehe
LDAP-Einstellungen). Sie bleibt auch bestehen, wenn Sie dem Benutzer von Hand weitere
Rollen geben. Möchten Sie das nicht, entfernen Sie sie beim Benutzer: Solange er eine
andere Rolle hat, kommt sie bei der Anmeldung nicht zurück.

## 3a. Standorte & Stockwerke

Unter *Standorte* bilden Sie die Gebäudestruktur ab: **Standorte** (optional mit
Adresse, Standardname „Standort") enthalten **Stockwerke** (frei benennbar, Standardname
„Stockwerk", je Standort eindeutig). Reihenfolgen ändern Sie mit den Pfeil-Schaltflächen. Die Zuordnung eines
Gangs zu einem Stockwerk und seine Reihenfolge legen Sie unter *Bereiche* fest; die
Buchungsseite sortiert die Bereiche entsprechend (Standort · Stockwerk – Gang).

Je Standort lassen sich außerdem einstellen:
- **Land** und **Region**: Sie bestimmen, welche gesetzlichen Feiertage beim Buchen erscheinen. Ohne
  Angabe gilt die Auswahl unter *Buchung & System*. Kommunale Feiertage und solche, die nur in Teilen
  einer Region gelten, können fehlen; tragen Sie sie bei Bedarf als eigene Feiertage ein.
- **Zeitzone**: Sie wird passend zum Land vorgeschlagen; bei Ländern mit mehreren Zeitzonen prüfen Sie
  den Vorschlag bitte. Ohne Angabe gilt die Zeitzone der Installation (`TIMEZONE`, siehe Betriebshandbuch).

Buchungen gelten immer in der **Ortszeit des Standorts** und werden für niemanden umgerechnet. Auch
„heute“, der Buchungshorizont, Erinnerungsmails und das tägliche Leeren der Anwesenheitsliste richten
sich danach. Ändern Sie die Zeitzone oder ordnen Sie einen Bereich einem anderen Standort zu, behalten
vorhandene Buchungen ihre Uhrzeit: 8:00 Uhr bleibt 8:00 Uhr. Das buchbare Zeitfenster (z. B. 6 bis
20 Uhr) ist für alle Standorte gleich.

## 4. Gänge/Bereiche & grafischer Editor

Unter **Bereiche** verwalten Sie die buchbaren Bereiche (typisch: ein **Gang** mit Zimmern):
Name, Kennung (Kürzel), Beschreibung, Standort/Stockwerk-Zuordnung, aktiv/inaktiv.
„Grafischer Editor" öffnet den Grundriss.

### 4.1 Grundprinzip

- **Deaktivieren** eines Bereichs mit laufenden oder künftigen Buchungen muss bestätigt
  werden; die Buchungen werden dabei storniert.
- Ein Bereich zeigt in der Mitte einen **Flur (Gang)**; an den Seiten liegen **Zimmer**.
  Der Flur kann **ums Eck** geführt werden, und nicht überall müssen Zimmer liegen.
- **Maßstab:** 1 m = 100 px. Der Editor bietet eine **freie Grundfläche**: Sie können in
  **alle Richtungen** zeichnen; die dargestellte Fläche wächst und schrumpft automatisch
  mit dem Inhalt.
- **Schreibtische** dürfen nur **innerhalb von Zimmern** platziert werden; Tische,
  Schränke und Spinde dürfen sich **nicht überlappen** – ungültige Positionen werden rot
  markiert und beim Loslassen zurückgesetzt; auch beim Speichern wird dies geprüft.
  Maßgeblich ist der **Mittelpunkt** des Tisches; ragt der Tisch durch eine Wand, ist er
  **orange markiert** (nur ein Hinweis). Wird ein Zimmer umgeformt oder
  verkleinert, bleiben seine Tische stehen; liegt einer danach in keinem Zimmer mehr,
  ist er **rot markiert**, bis er verschoben oder das Zimmer angepasst ist.
- **Größe:** Ein Plan darf einschließlich Rand höchstens **200 m × 200 m** groß sein;
  der Editor meldet es beim Speichern, wenn Objekte weiter auseinander liegen.

### 4.2 Objekte

Über die Werkzeugleiste fügen Sie hinzu: **Zimmer, Schreibtisch, Besprechungstisch,
Gangabschnitt, Wand, Tür, Fenster, Schrank, Spind-Schrank, Büromittelschrank, Kopierer,
Server, Treppenhaus, Aufzug, Feuerlöscher, Defibrillator, Erste-Hilfe-Koffer, Wasserspender,
Küchenzeile, Kaffeemaschine, Kühlschrank, Spülmaschine, WC Damen, WC Herren,
WC barrierefrei, Dusche, Fluchtweg links/rechts (grüne Rettungszeichen, Mouseover
standardmäßig aktiv), Viko-System, Tischkicker, Aktenvernichter, Beschriftung**
(das Kontextmenü „Hier hinzufügen" im Editor listet dieselben Objekte alphabetisch).
Die Küchen-Objekte sind frei platzierbar (z. B. die Kaffeemaschine auf der
Küchenzeile); der Aktenvernichter unterliegt wie Schränke der Überlappungsprüfung.
Gangabschnitte liegen in der Darstellung immer unter allen anderen Objekten.
Für jedes Objekt lässt sich eine **Farbe** festlegen – ausgenommen die genormten
Schilder (Feuerlöscher, Defibrillator, Erste-Hilfe-Koffer, Fluchtweg links/rechts,
WC Damen/Herren/barrierefrei); die voreingestellten Maße neuer
Objekte pflegen Sie unter dem Menüpunkt *Objekte*.

Die Palette ist in Gruppen gegliedert, die Sie auf- und zuklappen; der Browser merkt sich das. Dazu gehören
weitere **Sicherheitszeichen** (Brandmelder, Löschschlauch, Sammelstelle, Notruftelefon, Augenspülung, Notdusche) und
**Piktogramme** (Empfang, Garderobe, Telefonkabine, Ruheraum, Kantine, Bibliothek, Poststelle, Pinnwand, Snack- und
Getränkeautomat, Pflanze, Abfalleimer, Wertstoffe, WC für alle, Fahrradstellplatz, Parkplatz, E-Ladestation). Sie haben
keine einstellbare Farbe, lassen sich frei platzieren und erscheinen in der Legende des Buchungsplans, sobald sie im
Bereich vorkommen. Fehlt Ihnen etwas, legen Sie **eigene Objekte** an ([Abschnitt 4a](#4a-objekte-maße--mouseover)).

- **Besprechungstische**: Über „Buchbar (aktiv)" steuern Sie, ob sie gebucht werden können.
- **Zimmer**: Je Zimmer geben Sie eine **Raumnummer** ein (erscheint im Plan und in der
  Schreibtisch-Liste der Buchungsseite). Raumnummern gehören an Zimmer – Gänge/Bereiche
  erhalten unter *Bereiche* nur eine **Kennung** (Kürzel). Die Eigenschaft
  **„Beamer vorhanden"** wird im Plan (Projektor-Symbol) angezeigt. Über **„Raumgröße (m²)
  anzeigen"** steuern Sie je Zimmer, ob die aus den Wandmaßen berechnete Fläche im Plan
  erscheint (Default: an).
- **Feste Arbeitsplätze**: Tragen Sie in den Tisch-Eigenschaften unter **„Fest zugewiesen
  an"** einen Benutzernamen ein (lokal oder AD, mit Suchvorschlägen). Der Platz ist dann
  dauerhaft vergeben und von der freien Buchung ausgenommen; leeres Feld = Shared Desk.
- **Tisch löschen**: Beim Speichern werden entfernte Tische **inklusive aller Buchungen
  gelöscht**. Bestehen heutige oder zukünftige Buchungen, erscheint zuvor eine
  **Warnmeldung**, die Sie ausdrücklich bestätigen müssen.

### 4.3 Bedienung

- **Einfügen:** Neue Objekte fügen Sie über die **Werkzeugleiste** oder per
  **Rechtsklick auf die Zeichenfläche** (Kontextmenü) hinzu – beim Rechtsklick
  entsteht das Objekt **an der Klickstelle** (Platzierungsregeln werden geprüft).
  Beim Einfügen über die Werkzeugleiste scrollt die Seite automatisch zur
  Zeichenfläche und die Ansicht zentriert auf das neue Objekt (Zoomstufe
  bleibt erhalten).
- **Mehrfachauswahl:** **Strg+Klick** (macOS: Cmd; alternativ **Umschalt+Klick**)
  wählt mehrere Objekte an (erneut = abwählen).
  Die Auswahl wird gemeinsam verschoben (Maus-Drag auf ein Objekt der Auswahl oder
  Pfeiltasten) und mit **Entf** gemeinsam gelöscht (Rückfrage); die Eigenschaften
  sind dabei ausgegraut. Schneller geht es mit dem **Auswahlrahmen**: **Umschalt + Ziehen** auf freier Fläche
  fügt alle Objekte im Rahmen der Auswahl hinzu – Möbel, wenn ihre Mitte darin liegt, Zimmer, Gänge
  und Wände nur vollständig.
- **Ausrichten beim Ziehen:** Möbel rasten an Kanten und Mitten benachbarter Möbel sowie an den Wänden und in der
  Mitte ihres Zimmers ein; farbige **Hilfslinien** zeigen, woran. Gerechnet wird in der Drehung des gezogenen
  Objekts: In einem schrägen Zimmer heißt „gleiche Höhe“ parallel zu dessen Wänden. An Nachbarn mit anderer
  Drehung rastet nur die Mitte ein. **Umschalt** schaltet das Einrasten ab.
- **Auswahl ausrichten:** Zwei oder mehr Möbel auswählen und unter **Ausrichten** eine Kante oder Mitte
  anklicken. Das **durchgehend umrandete** Möbelstück ist der Bezug und bleibt stehen, zunächst das zuletzt gewählte;
  ein Klick auf ein anderes der Auswahl macht dieses zum Bezug. Zimmer, Gänge, Wände, Türen und Fenster in der Auswahl bleiben unberührt. Links, rechts, oben und unten gelten so, wie Sie es auf dem Bildschirm sehen, auch bei gedrehter
  Ansicht. **Abstand ↔/↕** verteilt ab drei Objekten die Zwischenräume gleichmäßig. **Drehung
  angleichen** übernimmt die Drehung des Bezugs, bei einem einzelnen Objekt die der nächsten Wand, jeweils auf dem
  kürzesten Weg – gegenüberstehende Tische bleiben also gegenüber. Würden sich Objekte
  überlappen oder Tische außerhalb eines Zimmers liegen, wird nichts verändert.
- **Duplizieren und Kopieren:** **„Duplizieren"** (Strg+D) legt eine Kopie der Auswahl auf den
  nächsten freien Platz, möglichst rechts daneben; **„Kopieren"** (Strg+C) und
  **„Einfügen"** (Strg+V) tun dasselbe in zwei Schritten. Per **Rechtsklick → „Kopie hier
  einfügen"** bestimmen Sie die Stelle selbst. Ein **Zimmer** wird samt Tischen,
  Einrichtung, Türen und Fenstern kopiert und teilt sich die Wand mit dem Original. Die
  Kopie ist danach als Ganzes ausgewählt und lässt sich gemeinsam verschieben. Tische
  erhalten neue Namen; **Raumnummern und feste Zuweisungen** vergeben Sie bitte neu.
- **Auswahl drehen:** Winkel in Grad eintragen und **↺/↻** daneben anklicken. Zimmer drehen
  sich mit ihrem Inhalt, eine Mehrfachauswahl als Ganzes um ihre Mitte. Würden Tische
  dabei außerhalb eines Zimmers liegen oder sich überlappen, wird das Drehen abgelehnt.
- **Verschieben:** Objekt anklicken und ziehen; ein Zimmer nimmt Tische, Einrichtung, Türen
  und Fenster mit (globales 1-cm-Raster – so passen auch
  gedrehte Elemente bündig zusammen). **Wände, Gangabschnitte und Zimmer** rasten beim
  Verschieben magnetisch bündig aneinander ein (Ecke-an-Ecke bevorzugt,
  T-Stöße möglich): Zimmer an Zimmer so, dass sich die **Wandstriche zu einer
  gemeinsamen Wand überlagern**; Gänge und Zimmer schließen an Wänden am
  **sichtbaren Außenrand** ab. **Türen und Fenster** docken beim
  Loslassen an der nächstgelegenen Wand an: Sie übernehmen die **Wanddicke**, richten
  sich parallel aus und liegen deckend auf der Wand; die Position entlang der Wand
  bleibt erhalten. **Umschalt-Taste = Magnet aus:** Solange Shift beim Ziehen
  gedrückt ist, rastet nichts magnetisch ein (nur das 1-cm-Raster bleibt) – so
  lassen sich Elemente bewusst knapp neben einer Snap-Position platzieren. Nach
  dem Loslassen der Taste ist der Magnet beim nächsten Ziehen wieder aktiv;
  Umschalt+Klick ohne Bewegung wählt weiterhin zur Mehrfachauswahl an/ab.
- **Eigenschaften bearbeiten:** Beschriftungen (Name, Text, Raumnummer) werden
  **sofort beim Tippen** übernommen; alle übrigen Felder spätestens beim Verlassen
  des Felds oder beim Anklicken eines anderen Objekts – Eingaben gehen nicht verloren.
- **Beschriftungs-Objekt:** Freier Text im Plan mit einstellbarer **Schriftgröße**,
  **Fett**, **Kursiv** und **Schriftfarbe** (Eigenschaften-Panel). Die Standardwerte
  pflegen Sie unter **Administration → Objekte** direkt in der Zeile „Beschriftung".
- **Viko-Anlage:** Zimmer lassen sich per Checkbox **„Viko-Anlage vorhanden"**
  kennzeichnen (Standard: nicht gesetzt); im Plan erscheint ein Kamera-Symbol
  oben rechts im Zimmer.
- **Zimmer-Schriftbild:** Für die drei Textausgaben eines Zimmers (**Beschriftung,
  Raumnummer, Fläche**) sind Schriftgröße, Schriftfarbe, Fett und Kursiv je Zimmer
  einstellbar (Abschnitt „Schriftbild" in den Zimmer-Eigenschaften). Standardwerte:
  **Administration → Objekte**, Zeile „Zimmer". Dort lässt sich das
  gespeicherte Standard-Schriftbild auch auf **alle Zimmer eines Bereichs**
  anwenden (Bereich wählen, Sicherheitsabfrage bestätigen; wirkt auf das
  veröffentlichte Layout und einen gespeicherten Entwurf).
- **Objekt-Beschriftungen:** Büromittelschränke und Spinde zeigen ihre Beschriftung
  nur, wenn eine eingegeben wurde. Die Beschriftung hat einen **gelben Griff** zum
  freien Verschieben und einen **Drehgriff** daneben (15°-Schritte; mit
  Shift/Strg gradgenau);
  beim Verschieben des Objekts wandert sie mit.
- **Wand-Größe:** Wände haben **zwei getrennte Ziehgriffe** – am **Wandende**
  für die **Länge** (zieht entlang der Wand) und an der **Langseite** für die
  **Breite/Dicke** (zieht senkrecht dazu). Exakte Werte stehen wie gewohnt in
  den Eigenschaften (Länge/Tiefe in Metern).
- **Drehen:** Während des Drehens zeigt eine kleine Einblendung neben dem
  Mauszeiger den **aktuellen Winkel in Grad** (verschwindet beim Loslassen).
  Jedes drehbare Objekt hat einen **Rotationsgriff** (Kreis oberhalb);
  Ziehen dreht in **15°-Schritten**; mit gedrückter **Shift- oder Strg-Taste**
  dreht es **gradgenau**.
- **Größe ändern:** Ziehgriff an der Objektecke (auch für Schränke, Spinde usw.).
  Mit gedrückter **Umschalt-Taste** bleibt dabei das **Seitenverhältnis**
  erhalten – die stärker gezogene Achse führt, die andere folgt.
- **Zimmerwände:** Bei ausgewähltem Zimmer erscheinen **Kantengriffe an allen Wänden**
  (auch bei Polygon-Zimmern): Ziehen verschiebt die ganze Wand senkrecht (Größe an der
  Kante ändern) und rastet an Nachbarzimmern, Wänden und Gängen ein (Umschalt = Magnet aus). Ein **Klick ohne Ziehen** wählt die Wand aus (Hervorhebung) und öffnet
  ein **kleines Feld direkt an der Wand**, in das Sie die Länge in Metern eintragen –
  beim Abwählen verschwindet es. Alle Wandlängen stehen zusätzlich in den Eigenschaften.
  Beim Ändern einer Länge rückt nur die **Nachbarwand parallel**; alle Winkel bleiben
  erhalten (ein Rechteck bleibt ein Rechteck, ein L-Zimmer rechtwinklig). Geht die Form
  mit der Länge nicht auf, meldet es der Editor und ändert nichts.
- **Zimmer-Beschriftung:** Name, Raumnummer und m²-Angabe rotieren mit dem Zimmer und
  lassen sich über den gelben Griff **frei verschieben**. Ohne eigene Lage steht der
  Block im Rechteck oben in der Mitte, sonst mittig **im** Zimmer – auch bei L-, U- und
  T-Form. In schmalen Zimmern steht der Block hochkant oder kleiner. Die Symbole für Beamer und Viko-Anlage sitzen in der Zimmerecke oben rechts,
  bei freien Formen in der nächstgelegenen Ecke, in die sie passen.
- **Griffe:** In weit herausgezoomten Ansichten großer Pläne behalten die Griffe eine
  greifbare Mindestgröße; für feine Arbeiten an kleinen Objekten hineinzoomen.
- **Zimmerecken (Trapez):** Zusätzlich hat jedes Zimmer **Eckgriffe** (grün). Ziehen einer
  Ecke formt das Zimmer frei – auch **trapezförmig**. Wände dürfen sich dabei nicht
  überschneiden: Eine solche Form wird rot markiert und beim Loslassen zurückgesetzt. Die Ecken rasten auf **90°-Winkel**
  (zu den Nachbarecken) sowie an Wänden anderer Zimmer und an Gangkanten ein. Beim ersten
  Eckzug wird ein Rechteck automatisch zur freien Form; über **„In Rechteckform
  umwandeln"** (Eigenschaften) kehren Sie zum Rechteck zurück. Die m²-Anzeige und die
  Regel „Tische nur im Zimmer" berücksichtigen die tatsächliche Form.
- **Eckwinkel fest vorgeben:** Kommt der Mauszeiger in die **Nähe eines Eckgriffs**,
  öffnet sich automatisch ein **kleines Winkel-Fenster** mit dem aktuellen
  **Innenwinkel** der Ecke. Geben Sie dort einen **festen Winkel** (1–359°) ein:
  Die auslaufende Wand dreht sich samt aller Folge-Ecken starr um die Ecke
  (alle Wandlängen bleiben erhalten), die schließende Wand gleicht aus. Fest
  vorgegebene Winkel bleiben auch beim **Ziehen anderer Ecken oder Wände**
  erhalten, werden **mit dem Layout gespeichert** und am Eckgriff **violett**
  markiert. Lassen sich mehrere feste Winkel nicht zugleich einhalten, wird die Änderung
  abgelehnt; beim Entfernen einer Ecke entfallen die Vorgaben ihrer Nachbarecken. Mit **„Automatisch"** lösen Sie die Vorgabe wieder – die Ecke ist
  dann wie gewohnt frei ziehbar.
- **Gangabschnitte:** Ein Gang besteht aus **eigenständigen Gangabschnitten** (freie
  Vierecke). Jeder Abschnitt lässt sich **einzeln löschen (Entf), ankoppeln und
  abkoppeln** und hat eine **eigene Breite**. **Eckgriffe** formen den Abschnitt frei –
  auch **trapezförmig**; die Ecken rasten **magnetisch exakt** auf die Ecken anderer
  Gangabschnitte (nahtloses Ankoppeln) sowie **bündig an Wand-Enden, Wandlinien und
  Zimmerwänden** ein – so schließen Ganglängen ohne Versatz mit Wänden ab.
  **Kantengriffe** verschieben – wie bei
  Zimmern – **jede Seite einzeln**; so ändern Sie die Breite einseitig statt
  symmetrisch. Auch die verschobene Kante rastet ein: Sie legt sich **exakt durch
  nahe Zimmer- und Wand-Ecken** bzw. **bündig an die Außenkante von Wänden**
  (der Fangradius passt sich dem Zoom an).
  Der **Rotationsgriff** (Kreis im Abschnitt, bei schmalen Abschnitten darüber) **dreht** den ganzen Abschnitt
  um seinen Mittelpunkt (15°-Schritte; mit Shift/Strg gradgenau). Exakte Breiten geben Sie in Metern in den
  Eigenschaften ein.
  **„Gangabschnitt anfügen (Anfang/Ende)"** erzeugt einen neuen, trennbaren Abschnitt an
  der geteilten Endkante; **„Abzweig ab gewählter Ecke"** (zuerst Ecke anklicken) legt
  einen bündig anliegenden, senkrechten Abzweig an. **„Ankoppeln an nächsten
  Gangabschnitt"** legt die zugewandte Kante bündig an den nächstgelegenen Abschnitt an,
  **„Abkoppeln (freistellen)"** versetzt den Abschnitt, sodass er frei verschiebbar ist.
  Angekoppelte Abschnitte teilen sich die Kante und gehen **ohne Kerbe oder Überlappung**
  ineinander über. Bestehende Gänge aus früheren Versionen werden beim Öffnen des Editors
  automatisch in einzelne Abschnitte zerlegt (die Verbindungen bleiben nahtlos).
- **Navigation:** **Mausrad** = Zoom (um den Mauszeiger); Ansicht verschieben mit der
  **mittleren Maustaste** oder – auf freier Fläche – mit **gedrückter linker Maustaste**
  (der Mauszeiger wird dort zur Hand); Schaltflächen +/−/„Einpassen".
- **Flure (Gänge)** bilden an ihren Eckpunkten einen **Winkel** und gehen bis an die
  Wand ins Eck (kein Bogen).
- **Mouseover je Objekt:** In den Objekt-Eigenschaften wählen Sie unter
  **„Mouseover im Buchungsplan"** zwischen *Standard* (laut Menüpunkt „Objekte"),
  *Anzeigen* und *Nicht anzeigen*.
- **Löschen:** ausgewähltes Objekt mit der **Entf-Taste** oder der Schaltfläche entfernen.
- **Rückgängig:** **Strg+Z** oder Schaltfläche „↶ Rückgängig" (bis zu 60 Schritte).
- **Tastatur:** Ausgewählte Objekte lassen sich mit den Pfeiltasten um **0,1 m**
  verschieben, mit **Shift um 0,01 m** (Feinjustage); alle Werte sind auch als
  Zahlen editierbar.
  **Tab** steuert die Objekte im Plan an, **Eingabe** wählt aus (mit **Strg** mehrere), nochmals Eingabe
  führt zu den Eigenschaften und **Esc** zurück zum Objekt; Esc im Plan hebt die Auswahl auf. Den Ausschnitt
  verschieben auch die Pfeilknöpfe am Plan.
- **Ohne Maus:** Unter **Ecken** in den Eigenschaften eines Zimmers stellen Sie je Ecke Lage und Winkel ein
  („Automatisch“ löst einen festen Winkel), fügen Ecken ein und entfernen sie. **Lage der Beschriftung** und die
  **Ecke für den Abzweig** eines Gangabschnitts sind dort ebenfalls Felder.
- **Ansicht drehen** (nur die Darstellung; Beschriftungen bleiben lesbar): Über die Schaltflächen **↺/↻** dreht sich die Ansicht in
  15°-Schritten; der Winkel ist auch **als Zahl frei eingebbar** („Zurücksetzen"
  stellt 0° her). Bei gedrehter Ansicht werden **neue Objekte passend zum Drehwinkel
  eingefügt**, es wird **am Mauszeiger korrekt gezoomt**, und das **Verschieben mit
  den Pfeiltasten folgt der Bildschirm-Richtung** – so lassen sich real schräg
  stehende Gebäudeteile naturgetreu zeichnen. Die **Eckgriffe** eines in der gedrehten
  Ansicht gezeichneten Zimmers oder Gangabschnitts rasten dabei auf die
  **Bildschirm-Waagerechte/-Senkrechte** der Nachbarecken (rechte Winkel wie bei 0°).
  „Zurücksetzen" dreht um die Bildmitte zurück – die bearbeitete Stelle bleibt im Bild;
  **Speichern und Veröffentlichen** lassen Drehung, Zoom und Ausschnitt unverändert.
- **Treppenhaus:** Das Objekt zeigt einen **mittigen Richtungspfeil** (keine
  Beschriftung „Treppenhaus"). Über die Eigenschaft **Treppenrichtung** wählen Sie
  **Hinauf ↑** oder **Hinab ↓**.
- **Zimmer-Ecken:** **Rechtsklick auf eine Zimmerwand** fügt dort einen neuen
  **Eckpunkt** ein (auch L-förmige Zimmer „ums Eck" sind möglich); **Rechtsklick auf
  einen Eckgriff** entfernt die Ecke (mindestens drei Ecken). Zimmer sind immer
  geschlossen – es entstehen keine offenen Wandabschnitte; die m²-Anzeige folgt der
  tatsächlichen Form.
- **Wandabschnitte:** In den Zimmer-Eigenschaften wird die **Länge jedes
  Wandabschnitts** einzeln in Metern festgelegt (statt Länge/Breite); die letzte
  Wand schließt das Zimmer und ergibt sich aus den übrigen.
- **Größe & Position:** Größenänderungen verschieben auch **rotierte Objekte nicht** –
  die (in Objektrichtung) obere linke Ecke bleibt als Anker stehen.
- **Aktionen (Entwurf & Veröffentlichung):** Direkt oberhalb der Zeichenfläche stehen
  **„↶ Rückgängig"**, **„Entwurf speichern"** (sichert den Stand als Entwurf – unter
  „Buchen" noch nicht sichtbar), **„Entwurf veröffentlichen"** (schaltet den Stand für
  alle Nutzer live; beim Löschen bebuchter Tische erscheint weiterhin die Warnung),
  **„Letzten Entwurf wiederherstellen"** (verwirft Entwurf und aktuelle Bearbeitung und
  stellt den zuletzt veröffentlichten Stand wieder her) sowie **„Verwerfen und zurück
  zur Bereichsliste"**. Hat inzwischen
  jemand anderes denselben Bereich gespeichert, fragt der Editor vor dem Überschreiben nach. Ein gespeicherter Entwurf wird beim nächsten Öffnen des Editors
  automatisch geladen (mit Hinweis).

### 4.4 Schreibtische

Je Schreibtisch pflegen Sie Name, Buchbarkeit, Farbe, ggf. die feste Zuweisung und die
**Ausstattungsparameter** (z. B. Anzahl Bildschirme, Höhenverstellbar). Monitore und das
↕-Symbol (höhenverstellbar) werden direkt auf dem Tisch dargestellt. Zum Löschen von
Tischen mit Buchungen siehe „Tisch löschen" oben (Warnmeldung mit Bestätigung).

Wird ein Tisch auf **nicht buchbar** gesetzt, werden seine künftigen Buchungen beim
Veröffentlichen storniert; wird er einer Person **fest zugewiesen**, werden die
künftigen Buchungen **anderer** Personen an diesem Tisch storniert. Der Editor
meldet die Anzahl stornierter Buchungen nach dem Veröffentlichen.

### 4.5 Export / Import

Unter *Bereiche* exportieren Sie die gesamte Raumkonfiguration (Bereiche, Grundrisse,
Schreibtische, Parameter) samt Adresse, Land, Region und Zeitzone der Standorte als **JSON** und importieren
sie wieder. Fehlende Standorte legt der Import mit diesen Angaben an, auch solche ohne Bereiche; vorhandene bleiben unverändert; weicht bei einem vorhandenen
Land oder Zeitzone ab, erscheint ein Hinweis. Der Import aktualisiert
Bereiche anhand ihrer Kennung und Schreibtische anhand ihres Namens; ältere Exportdateien
(Version 1) werden automatisch übernommen. Doppelte Tischnamen innerhalb eines Bereichs und
ungültige Farbangaben werden mit einer Fehlermeldung abgelehnt; Tische, die durch den
Import deaktiviert werden, verlieren ihre künftigen Buchungen. Ist ein ganzer Bereich in
der Datei deaktiviert, werden seine künftigen Buchungen storniert und in den Hinweisen gezählt.

- **Ausstattung:** Merkmale, die in der Datei ohne Wert vorkommen, werden beim Import entfernt. So stellt eine Sicherung
  den damaligen Stand wieder her.
- **Feste Arbeitsplätze:** Kennt das System eine zugewiesene Person nicht (auch nicht im
  AD) oder ist ihr Konto deaktiviert, wird der gesamte Import mit Nennung des Namens
  abgelehnt. Legen Sie das Konto an oder entfernen Sie `assigned_username` in der Datei.
- **Platzierung:** Tische außerhalb eines Zimmers und Überlappungen werden importiert, aber
  als Hinweise gemeldet. Der Editor speichert den Bereich erst wieder, wenn sie behoben sind.
- **Eigene Objekte:** Die Datei enthält Ihre eigenen Objektarten samt Bildern. Fehlende legt der Import an, vorhandene bleiben unverändert; weichen sie ab, erscheint ein Hinweis. Dafür genügt das Recht für Räume.

## 4a. Objekte (Maße & Mouseover)

Unter dem Menüpunkt **Objekte** (vorher „Objekt-Maße") legen Sie je Objekttyp zwei
Voreinstellungen fest: das **Standardverhalten des Mouseovers** im Buchungsplan
(Checkbox „Mouseover im Buchungsplan"; standardmäßig aktiv für Aufzug, Feuerlöscher,
Defibrillator, Erste-Hilfe-Koffer, Kopierer, Server, Spind-Schrank, Wasserspender,
Küchenzeile, Kaffeemaschine, Kühlschrank, Spülmaschine, WC Damen/Herren/barrierefrei,
Dusche, Fluchtweg links/rechts, Viko-System, Tischkicker, Aktenvernichter und alle weiteren Sicherheitszeichen und Piktogramme – Schreibtische
zeigen stattdessen immer ihre Buchungen) sowie die voreingestellten Maße
(Länge × Breite/Tiefe in Zentimetern) für **alle** einfügbaren Editor-Objekte –
vom Zimmer über Schreibtische und Schränke bis zu den Sicherheits-Icons. Beim Einfügen
eines Objekts im grafischen Editor werden diese Maße zunächst angewendet; bestehende
Objekte bleiben unverändert. Über „Auf Standardwerte zurücksetzen" lassen sich die
Auslieferungswerte wiederherstellen (anschließend speichern).

### Eigene Objekte

Auf derselben Seite legen Sie unter **Eigene Objekte** zusätzliche Objektarten an, etwa einen Tischtennistisch oder Ihr
Firmenmaskottchen. Dafür brauchen Sie das Recht für Einstellungen. Je Objektart geben Sie an:

- **Name:** erscheint im Editor, im Mouseover und in der Legende (dort nur bei Arten mit Bild). Er wird nicht übersetzt und darf nur einmal vorkommen.
- **Maße** und **Mouseover im Buchungsplan** wie bei den mitgelieferten Objekten.
- **Einrichtung:** Ist das angehakt, darf das Objekt Tische und andere Einrichtung nicht überlappen (wie ein Schrank).
- **Bild** (freiwillig): PNG, JPEG, GIF, WebP oder SVG bis 5 MB und 16 Megapixel. Gut geeignet sind Draufsichten und einfache Piktogramme
  auf durchsichtigem Grund. Ohne Bild erscheint eine Fläche in der gewählten **Farbe** mit dem Namen.

Im Editor stehen die Arten unter „Eigene Objekte“ und lassen sich wie alle anderen verschieben, drehen und in der Größe
ändern. Name, Bild, Mouseover und „Einrichtung“ wirken sofort in
allen Plänen, Maße und Farbe nur bei neu eingefügten Objekten. Überlappt nach dem Einschalten von „Einrichtung“ schon etwas,
ist es im Editor rot, und der Bereich lässt sich erst wieder speichern, wenn das behoben ist. Löschen
lässt sich eine Art erst, wenn kein Plan und kein Entwurf sie mehr enthält; die Meldung nennt die betroffenen Bereiche.
Möglich sind höchstens 200 Arten, deren umgerechnete Bilder zusammen höchstens 8 MB groß sind.

Hochgeladene Bilder erzeugt der Server aus ihren Bildpunkten neu; alles andere in der Datei geht verloren. Ist ein
Virenscanner eingerichtet (Betriebshandbuch), prüft er jede Datei vorher. Verwenden Sie nur Bilder, an denen Sie die
nötigen Rechte haben.

## 4b. Buchungen (alle Personen)

Unter **Buchungen** sehen Sie **alle Buchungen aller Personen** in einer einstellbaren
**Datumsspanne** – mit Schreibtisch, Raum (Zimmer), Bereich, „Gebucht für/von" und Status.
Laufende und künftige Buchungen können Sie dort **aufheben** (Rückfrage, danach als
„storniert" gekennzeichnet); beendete lassen sich nicht mehr ändern.

**Aufbewahrung:** Buchungen werden **30 Tage nach ihrem Ende automatisch endgültig
gelöscht** (nächtlicher Hintergrundjob, zusätzlich beim Start des Backends). Derselbe Lauf entfernt abgelaufene Sitzungen,
abgelaufene Links zum Zurücksetzen des Passworts und alte Einträge der Anmeldesperre. Die Übersicht
kann deshalb höchstens 30 Tage in die Vergangenheit blicken.

**Auslastung:** Darunter steht je Bereich, welcher Anteil der frei buchbaren Schreibtische gebucht ist: im
Durchschnitt, je Wochentag und am stärksten Tag. Gezählt werden Montag bis Freitag ohne die Feiertage des Standorts;
feste Arbeitsplätze und deaktivierte Tische bleiben außen vor. Ein Tisch zählt als gebucht, auch wenn er nur
stundenweise vergeben ist. Grundlage ist der heutige Bestand an Tischen. Die Auswertung enthält keine Personen;
in Bereichen mit nur ein oder zwei Tischen lassen sich trotzdem Rückschlüsse ziehen.

### Hinweis zu Datei-Uploads (PEM, Keytab)

Läuft Ihr Browser in einer Sandbox (Snap/Flatpak, z. B. Firefox unter Ubuntu),
darf er Dateien aus manchen Ordnern nicht lesen. Beim Upload erscheint dann eine
entsprechende Fehlermeldung – kopieren Sie die Datei in Ihren **persönlichen
Ordner** und wählen Sie sie erneut aus.

## 5. Parameterkatalog

Den Parameterkatalog pflegen Sie unter **Objekte** direkt beim Objekt
**Schreibtisch** (Schaltfläche „Parameter…" klappt den Katalog auf):
Ausstattungsmerkmale mit Name, Geltungsbereich
(Schreibtisch/Raum/beides) und Datentyp (Zahl, Ja/Nein, Text). Parameter können hinzugefügt
und gelöscht werden; die Werte werden im Editor gesetzt. Nach den Merkmalen „Anzahl
Bildschirme", „Dockingstation" und „Höhenverstellbar" filtert auch die
**Schreibtisch-Liste** der Buchungsseite.

## 6. Buchungs- & Systemeinstellungen

- **Name der Anwendung:** Leer lassen für den vorgegebenen Namen in der Sprache der jeweiligen Person
  („Shared-Desk-Buchung", englisch „Shared Desk Booking" usw.). Ein eigener Name gilt in allen Sprachen.
- **Logo:** Bilddatei hochladen (PNG, JPEG, GIF, WebP oder SVG bis 5 MB und 16 Megapixel) und links vor dem Namen oder rechts oben
  anzeigen. Es erscheint auch auf der Anmeldeseite. Das Hochladen wirkt sofort, Position und Textalternative mit „Einstellungen speichern". Für hochgeladene Bilder gilt dasselbe wie in [Abschnitt 4a](#4a-objekte-maße--mouseover).
- **Impressum und Datenschutzerklärung:** je Eintrag *Nicht anzeigen*, *Link auf eine andere Webseite* oder *Hier
  eingegebener Text* (je Sprache). Beides steht in der Fußzeile jeder Seite, auch vor der Anmeldung. Leerzeilen trennen
  Absätze, `## Überschrift`, `- Punkt` und `[Text](https://…)` formatieren. Fehlt eine Sprache, erscheint der Text der
  voreingestellten Sprache, sonst der deutsche oder ein anderer vorhandener. Den Inhalt prüft die Anwendung nicht.
- **Buchungshorizont** (Tage im Voraus; Standard 28 Tage = 4 Wochen, höchstens 365),
  **tage-/stundenweise Buchung** (mindestens eine muss aktiv sein) und das Buchungszeitfenster (von/bis Stunde).
- **Tageslimits** (jeweils **0 = unbegrenzt**, höchstens 100): **eigene Buchungen** pro Person
  und Tag (Standard **1**) sowie **Buchungen für andere Personen** – intern und
  extern zusammen – pro buchender Person und Tag (Standard **6**). Über dem
  Limit lehnt das System die Buchung mit einer Meldung ab; stornierte
  Buchungen zählen nicht.
- **Anzeigen, wer einen Schreibtisch gebucht hat** (ein/aus) und **Vergangenheitsansicht** (ein/aus).
- **Anwesenheitsliste:** *Für alle Angemeldeten sichtbar* (Standard), *Nur für berechtigte
  Rollen sichtbar* oder *Ausgeschaltet*. Bei der mittleren Stufe sehen nur Rollen mit dem Recht
  „Anwesenheitsliste einsehen" die Liste; eintragen können sich alle, und die Startseite nennt
  ihnen die berechtigten Rollen. Beim Ausschalten und beim Erweitern auf alle werden vorhandene
  Einträge und die automatische Anzeige bei Buchungen gelöscht. Sehen nur Vorgesetzte die
  Liste, wirkt sie leicht wie eine Kontrolle – im Zweifel vorher mit Datenschutz und
  Personalvertretung abstimmen.
- **Kalender-Abo der eigenen Buchungen** (Standard: ein): Jede Person kann in ihrem Profil einen geheimen Link
  erzeugen, über den Kalenderprogramme ihre Buchungen ohne Anmeldung abrufen. Gespeichert wird nur ein Hash
  des Links. Ausschalten sperrt alle Links sofort; nach dem Einschalten gelten sie wieder. Ein Link endet, wenn die Person ihn
  ersetzt oder löscht, ihr Passwort geändert oder das Konto hier deaktiviert wird. **Wird ein Konto nur im AD
  gesperrt, bleibt der Link gültig** – deaktivieren Sie es dann auch in der Benutzerverwaltung.
- **Feiertage:** Das **Land** hier gilt für alle Standorte ohne eigene Angabe. Bei Deutschland stehen alle
  gesetzlichen Feiertage zur Wahl, voreingestellt sind die bundesweiten; bei anderen Ländern
  wählen Sie nur die Region. Die Auswahl eines **Bundeslands** setzt die passenden Häkchen, danach lässt sich
  jeder Feiertag einzeln ändern. Feiertage, die nur in
  Teilen eines Landes gelten, nennt die Seite zum Selbstanhaken. Sie erscheinen beim Buchen als
  Hinweis und sperren keine Buchung. Unter **Eigene Feiertage und freie Tage** lassen sich
  weitere Tage oder Zeiträume mit eigenem Namen eintragen, auf Wunsch jährlich wiederkehrend –
  etwa Betriebsferien. Sie gelten an allen Standorten; nennen Sie im Namen den Ort, wenn nur einer
  gemeint ist.
- **Sprache** (Karte „Allgemein"): *Nach dem Browser*, *Deutsch*, *English*,
  *Français*, *Español*, *Italiano* oder *Português (Brasil)*. Gilt für alle, die
  in ihrem Profil keine eigene Sprache gewählt haben und deren Rolle keine vorgibt (Abschnitt 3), und für E-Mails an sie (bei *Nach dem
  Browser* sind E-Mails deutsch). Bereits geöffnete Browser anderer Personen übernehmen eine
  Änderung nach dem Abmelden oder dem nächsten Browserstart. Mitgelieferte Rollen und Merkmale erscheinen übersetzt; selbst
  vergebene Namen, Räume und eigene Feiertage bleiben, wie sie eingegeben wurden.
- **Cookie-Sicherheit** (Secure-Flag) für den Betrieb hinter HTTPS.
- **Einstellungen exportieren/importieren**: Alle Einstellungen als JSON-Datei sichern
  und wieder einspielen (ohne das Logo und, aus Sicherheitsgründen, ohne Passwörter).

## 6a. Benutzerkonten: Passwörter

- Beim Anlegen/Bearbeiten lokaler Konten können Sie eine **E-Mail-Adresse** hinterlegen
  (für Erinnerungen und die Passwort-vergessen-Funktion).
- Beim Setzen eines Passworts können Sie anhaken, dass es **beim nächsten Login geändert
  werden muss** (beim Anlegen vorausgewählt) – der Benutzer wird dann bis zur Änderung auf die Profilseite geleitet.
- **Passwort vergessen:** Der Reset-Link in der E-Mail wird aus der **Basis-URL** der
  Anwendung gebildet (Einstellung `app.base_url`, z. B. `https://buchung.firma.de`;
  ersatzweise vom technischen Betrieb als `PUBLIC_BASE_URL` hinterlegt). Ist keine
  Basis-URL konfiguriert, wird **keine** Reset-Mail verschickt. Je Eingabe
  (Benutzername oder E-Mail-Adresse) werden höchstens 5 Anfragen in 15 Minuten bearbeitet
  (je IP-Adresse 20); der Login des
  Kontos bleibt davon unberührt. Nach einem Reset bzw.
  einer Passwortänderung werden alle anderen Sitzungen des Kontos beendet und noch
  offene Reset-Links ungültig.

## 6b. Fehlermeldungen

Unter *Fehlermeldungen* sehen Sie alle Meldungen der Benutzer mit Beschreibung,
Schritten zum Nachvollziehen und angehängten Screenshots. Zusätzlich können Sie je
Meldung **Kommentare hinzufügen** (Verlauf mit Zeitstempel und Autor) – die meldende
Person sieht diese Rückmeldungen unter Feedback → „Meine Meldungen". Den **Status**
stellen Sie je Meldung um: **neu → in Bearbeitung → behoben**. Featurewünsche verwalten Sie direkt auf
der *Feedback*-Seite (als umgesetzt markieren bzw. löschen), sofern Ihre Rolle das Recht für Featurewünsche enthält.

## 7. LDAP / Active Directory & SSO

Unter *LDAP & SSO* konfigurieren Sie die AD-Anbindung vollständig in der Oberfläche:

- Server, Port, LDAPS/StartTLS, Zertifikatsprüfung, Bind-DN und Bind-Passwort
  (Dienstkonto), Basis-DN und Benutzerfilter. Die **Voreinstellung des
  Benutzerfilters** akzeptiert **UPN oder sAMAccountName** als Anmeldenamen:
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))` –
  so funktioniert auch die Auflösung des Kerberos-Principals (Kurzname) nach dem SSO.
  Trifft ein Name auf **mehrere** Konten zu, wird die Anmeldung abgelehnt.
- **Deaktivierte Konten und Computerkonten** werden unabhängig vom Filter abgelehnt und
  erscheinen nicht in der Personensuche. Eine **bereits offene Sitzung** läuft nach dem
  Deaktivieren im AD jedoch bis zu **12 Stunden** weiter. Soll der Zugriff sofort enden,
  deaktivieren Sie das Konto zusätzlich unter *Benutzer*.
- **Attribut-Zuordnung**: Die Attributnamen für **UUID/GUID, UPN, Anzeigename,
  Vorname, Nachname und E-Mail-Adresse** sind frei konfigurierbar (Voreinstellung:
  objectGUID, userPrincipalName, displayName, givenName, sn, mail). Die **eindeutige
  Zuordnung** eines Nutzers erfolgt über die **UUID/GUID** – dadurch wird ein Konto auch
  nach einer Umbenennung korrekt wiedererkannt; der **UPN** dient als Anmeldename.
  Name und E-Mail-Adresse werden bei jeder Anmeldung aus dem AD übernommen; eine dort
  **gelöschte** Adresse wird auch hier entfernt (von Hand ergänzte ebenso).
- **„Verbindung testen"** prüft die aktuellen (auch ungespeicherten) Eingaben sofort.
- **AD nicht erreichbar:** Die Anmeldung meldet das ausdrücklich und zählt es nicht als
  Fehlversuch. **Lokale Konten** (z. B. `admin`) können sich weiterhin anmelden.
- **LDAP abschalten** ist nur möglich, wenn es einen aktiven Volladministrator mit
  **lokalem** Konto gibt; sonst käme niemand mehr in die Administration.
- **Interne Zertifizierungsstelle:** siehe Betriebshandbuch, Abschnitt 3.4. Die
  Zertifikatsprüfung sollte dafür nicht abgeschaltet werden.
- Standardrolle für AD-Benutzer ohne Gruppen-Zuordnung (muss existieren; mitgelieferte Rollen
  auch in den übrigen Sprachen mit ihrem deutschen Namen eintragen, z. B. `Benutzer`).
- **Kerberos-SSO:** aktivieren, Service-Principal eintragen und die **Keytab-Datei**
  hochladen. Eine unlesbare Datei wird abgelehnt (die bisherige bleibt aktiv); passt die
  Keytab nicht zum eingestellten Service-Principal, erscheint ein Hinweis. Danach erscheint auf der Anmeldeseite die „Windows-Anmeldung (SSO)".
  Angenommen werden nur Kerberos-Kennungen aus dem **zulässigen Realm** (Einstellung
  `kerberos.realm`; leer = der Realm des Service-Principals, z. B. `FIRMA.DE` aus
  `HTTP/buchung.firma.de@FIRMA.DE`). Ist **kein** Realm ermittelbar, wird SSO
  abgelehnt. Ist LDAP aktiv, muss die Kennung im AD gefunden
  werden – sonst wird die SSO-Anmeldung abgelehnt.
- **Lokale Konten sind vor AD/SSO geschützt:** Eine AD- oder SSO-Anmeldung übernimmt
  niemals ein **lokales** Konto gleichen Namens (z. B. `admin`); eine solche
  Kollision wird abgelehnt und im Backend-Log vermerkt.
- **Gespeichertes Bind-Passwort und neues Ziel:** Ändern Sie Server, Port,
  LDAPS/StartTLS oder die Zertifikatsprüfung, verlangen Speichern und „Verbindung
  testen" die **erneute Eingabe des Bind-Passworts** – so lässt sich das gespeicherte
  Passwort nicht an einen anderen Server oder unverschlüsselt senden. Ein
  Einstellungs-Import mit anderem Ziel **löscht** das gespeicherte Passwort und meldet das.
  Dasselbe gilt für das Passwort des Mailservers (Server, Port, Verschlüsselung).
- **Standardrolle:** Als Standardrolle für AD-Benutzer lassen sich nur Rollen wählen,
  deren Administrationsrechte Sie selbst besitzen.

## 7a. Version, Changelog & Hilfe-Sichtbarkeit

- Die installierte **Version** sehen Sie in der Fußzeile jeder Seite; das **Changelog**
  ist für Volladministratoren unter *Hilfe* abrufbar. Datenbank-Upgrades laufen beim Start
  automatisch – von jeder älteren Version.
- Benutzer- und Adminhandbuch gibt es in allen sechs Sprachen, die übrigen Dokumente auf Deutsch und Englisch.
- Sichtbarkeit der Hilfe-Dokumente: **Benutzerhandbuch** für alle;
  **Adminhandbuch, Featureübersicht** für alle Admins (auch Fachadmins);
  **Changelog, Anforderungen, User Stories, Quellcode-Referenz** nur für **Volladministratoren**
  (alle drei Admin-Berechtigungen).

## 8. Mailserver & Erinnerungen

Unter *E-Mail* konfigurieren Sie:

- **SMTP-Server** (Host, Port, STARTTLS/SSL/keine Verschlüsselung, Benutzername/Passwort,
  Absenderadresse).
- Optional ein **Client-Zertifikat** (PEM-Zertifikat + privater Schlüssel) zur
  Authentifizierung am Mailserver.
- **Erinnerungsmails**: aktivieren und Vorlauf in Stunden festlegen. Jede Buchung wird
  höchstens einmal erinnert; Empfänger ist die Person, für die gebucht wurde.
- **Testmail** zum Überprüfen der Konfiguration (vorher speichern).

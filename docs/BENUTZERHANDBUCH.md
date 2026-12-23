# Benutzerhandbuch – Shared-Desk-Buchung

Dieses Handbuch erklärt die Nutzung des Buchungssystems. Es ist jederzeit im System
unter **Hilfe** abrufbar.

---

## 1. Anmelden

Öffnen Sie die Anmeldeseite und melden Sie sich an:

- **Mit Ihrem Windows-/AD-Konto**: Benutzername und Windows-Passwort eingeben.
- **Mit einem lokalen Konto**: Zugangsdaten, die Sie von Ihrer Administration erhalten haben.
- **Windows-Anmeldung (SSO)**: Falls die Schaltfläche angezeigt wird, werden Sie ohne
  Passworteingabe angemeldet (nur an Windows-Arbeitsplätzen in der Firmendomäne).

Auf der Anmeldeseite können Sie auch die **Sprache** (Deutsch, Englisch, Französisch,
Spanisch, Italienisch oder Portugiesisch) wählen.

Oben rechts sehen Sie nach der Anmeldung Ihren Namen. Über **Abmelden** beenden Sie
die Sitzung.

## 2. Schreibtisch buchen

1. Seite **Buchen** öffnen.
2. **Datum** wählen (nur das Datum – den Zeitraum legen Sie erst nach der Tischwahl fest).
3. Oben den gewünschten **Gang/Bereich** wählen (Registerkarten).
4. Einen Schreibtisch auswählen – auf zwei Wegen:
   - **Raumplan**: Der Plan zeigt die Zimmer entlang des Flurs mit allen Schreibtischen.
     Grün = frei, gelb = im Tagesverlauf teilweise belegt, rot = ganztägig belegt,
     lila = fester Arbeitsplatz, grau = nicht buchbar (der Status steht zusätzlich
     als Text am Tisch). Mit den
     **Zoom**-Schaltflächen (oder Strg + Mausrad über dem Plan, am Handy mit zwei Fingern) vergrößern Sie den Plan. Wenn Sie mit
     der Maus **über einen Schreibtisch fahren**, zeigt ein Tooltip, wer ihn am gewählten
     Tag in welchem Zeitraum gebucht hat. Die **Legende** unter dem Plan erklärt die
     Farben und Symbole.
   - **Liste alle Schreibtische**: Alle Schreibtische des Bereichs als Tabelle mit Raum
     (Zimmernummer), Ausstattung und Status – **nach Raum gruppiert** (Räume aufsteigend nach
     Raumnummer sortiert) und praktisch am Smartphone und mit Screenreader.
     Das **Suchfeld** filtert nach Schreibtisch oder Raum (z. B. „G1.05"); zusätzlich
     grenzen die Checkboxen **„Mindestens zwei Bildschirme"**, **„Dockingstation"**,
     **„Schreibtisch höhenverstellbar"**, **„Einzelbüro"** (Tisch steht alleine in
     einem Zimmer), **„Beamer im Raum"** und **„Webcam"** die Liste ein.
5. Schreibtisch anklicken. Im Buchungsdialog wählen Sie jetzt den **Zeitraum**:
   *Ganzer Tag* oder *Zeitspanne* (mit Von/Bis-Uhrzeit) – je nachdem, was in Ihrem
   System freigeschaltet ist. Der Dialog zeigt außerdem die vorhandenen Buchungen
   des Tages, sodass Sie freie Zeitfenster direkt sehen.
6. Details prüfen und mit **Buchen** bestätigen.

### Symbole im Raumplan

- **Monitore** werden als kleine Bildschirme auf der Tischplatte dargestellt.
- **↕ (grün)** = der Tisch ist höhenverstellbar; **↕ durchgestrichen (grau)** = nicht
  höhenverstellbar.
- **Kamera-Linse (petrol)** = der Tisch hat eine **Webcam**.
- **Beamer-Symbol** (dunkles Gerät mit gelber Linse) oben rechts im Zimmer = Beamer vorhanden;
  **Kamera-Symbol** (petrol) = Viko-Anlage (Videokonferenz) vorhanden.
- **Grünes Schild mit weißem Kreuz** = Erste-Hilfe-Koffer; **rotes Schild mit
  Feuerlöscher und Flammen** = Feuerlöscher; **grünes Schild mit Herz und
  Blitz** = Defibrillator (Defi);
  **grüne Fluchtwegschilder** (laufende Figur mit Richtungspfeil) zeigen den
  Fluchtweg nach links bzw. rechts.
- Wenn Sie mit der Maus **über ein Objekt** fahren (z. B. Feuerlöscher, Defi,
  Erste-Hilfe-Koffer, Kopierer, Server oder Spind-Schrank), zeigt ein kleines
  Mouseover den Objektnamen (welche Objekte das tun, legt Ihre Administration fest).
- Alle Farben und Symbole sind in der **Legende** unter dem Raumplan erklärt.

### Serie buchen

Wenn Sie die Berechtigung haben, können Sie einen Tisch gleich für mehrere Tage buchen: Haken Sie im
Buchungsdialog **Termin wiederholen** an und wählen Sie Wochentage, Rhythmus und den letzten Tag.
Die Vorschau zeigt, welche Termine gebucht werden und welche warum entfallen, etwa weil der Tisch schon
vergeben ist. **Feiertage** bleiben ausgelassen, solange der Haken gesetzt ist. Eine Serie reicht höchstens so weit
wie der Buchungshorizont, und die Tageslimits gelten für jeden Termin.
Ist der Tisch gerade am gewählten Tag vergeben, öffnen Sie ihn über **Liste alle Schreibtische**; die übrigen
Termine lassen sich trotzdem buchen.

### Für andere Personen buchen

Wenn Sie die entsprechende Berechtigung haben, erscheint im Buchungsdialog der Abschnitt
**Buchen für**:

- **Anderen Benutzer**: Nach Kollegin/Kollege suchen (AD- oder lokales Konto) und
  Treffer anklicken.
- **Externe Person**: Namen frei eingeben (z. B. für Gäste).

### Tageslimits

Die Administration kann festlegen, **wie viele Buchungen pro Tag** möglich sind –
getrennt für **eigene Buchungen** (Voreinstellung: 1 pro Tag) und für
**Buchungen für andere Personen** (Voreinstellung: 6 pro Tag, intern und extern
zusammen). Beim Überschreiten erscheint eine entsprechende Meldung; stornierte
Buchungen zählen nicht mit.

## 2a. Startseite: Heute & Anwesenheit

Oben auf der Buchungsseite finden Sie zwei Bereiche:

- **Meine Reservierungen heute**: Ihre heutigen Buchungen (Raumnummer, Uhrzeit).
  Über **Freigeben** können Sie eine Reservierung sofort für andere freigeben; eine durch
  diese Buchung automatisch gesetzte Anwesenheit endet damit ebenfalls.
- **Anwesenheit**: Die freiwillige Möglichkeit, die Anwesenheit mitzuteilen, dient dazu,
  anderen anwesenden KollegInnen eine Übersicht zu geben, wer gerade anwesend ist (für
  Smalltalk oder gemeinsame Pausen). Die Anwesenheit wird nicht dauerhaft gespeichert
  und ist nicht auswertbar: Es gibt keinen Verlauf – die Liste zeigt nur den aktuellen
  Tag und wird beim Ausbuchen bzw. am Tagesende automatisch geleert. Mit **„Als anwesend buchen"** erscheinen Sie in der Anwesenheitsliste;
  mit **„Als abwesend buchen"** tragen Sie sich wieder aus. Es wird immer nur die gerade
  passende Schaltfläche angezeigt (anwesend buchen nur, wenn Sie abwesend sind – und
  umgekehrt). Optional geben Sie eine **Raumnummer** an: Das Feld schlägt beim Tippen die
  vorhandenen Raumnummern vor (Autocomplete); nicht existierende Raumnummern werden mit
  einer Fehlermeldung abgelehnt, das Feld darf aber leer bleiben. Die Liste zeigt alle
  aktuell eingebuchten Personen. **Datenschutz:** Es wird nur der aktuelle Zustand
  gespeichert – kein Verlauf; die Liste leert sich am Tagesende automatisch. Auch Personen
  mit festen Büros können sich ein- und ausbuchen. **Wer die Liste sieht,** legt die
  Administration fest: alle Angemeldeten oder nur bestimmte Rollen – der Hinweis über dem
  Eingabefeld nennt sie. Ist die Liste ausgeschaltet, fehlt der ganze Bereich.

Im Buchungsdialog können Sie zusätzlich wählen, dass Sie am Buchungstag **automatisch
als anwesend** angezeigt werden (ab einer wählbaren Uhrzeit vor dem Ende der Buchung,
Standard 8:00). Diese
Option ist aus Datenschutzgründen **standardmäßig ausgeschaltet**.

## 2b. Kalender & Feiertage

- Vorausgewählt ist **heute**, am Wochenende der folgende Montag.
- **Feiertage** werden unter dem Datumsfeld angezeigt – welche, hängt vom Standort
  des Bereichs ab. Gebucht werden kann trotzdem an jedem Tag.
- **Standorte in anderen Zeitzonen:** Uhrzeiten gelten immer dort, wo der Schreibtisch steht. Geht die
  Uhr dort anders als bei Ihnen, steht unter dem Datum ein Hinweis mit der Ortszeit.
- Buchungen sind standardmäßig bis zu **4 Wochen** im Voraus möglich (Ihre
  Administration kann das ändern).
- Tische mit violettem Hintergrund sind **feste Arbeitsplätze** – sie sind im Raumplan
  nicht anwählbar; ganztägig belegte Tische lassen sich nur anwählen, wenn Sie sie
  selbst gebucht haben oder sie für Sie gebucht wurden (z. B. zum Stornieren);
  **Besprechungstische** sind speziell gekennzeichnet und – je nach Konfiguration –
  ebenfalls buchbar.

## 3. Meine Buchungen

Unter **Meine Buchungen** sehen Sie alle Buchungen, die für Sie oder von Ihnen angelegt
wurden – mit Datum, Uhrzeit, Schreibtisch, Raum (dem Zimmer, in dem der Schreibtisch
steht) und Bereich. Laufende und zukünftige Buchungen können Sie
dort **stornieren**. Falls freigeschaltet, blenden Sie mit „Vergangene Buchungen anzeigen"
auch frühere Buchungen ein. Buchungen werden **30 Tage nach ihrem Ende automatisch
gelöscht** – weiter zurück reicht kein Verlauf.

Termine einer Serie sind mit **Serie** gekennzeichnet. **Stornieren** hebt nur den einen Termin auf,
**Serie ab hier stornieren** diesen und alle späteren.

**Kalender** lädt eine Buchung als Datei für Ihr Kalenderprogramm. Eine spätere Stornierung kommt dort nicht an –
dafür gibt es das Kalender-Abo in Ihrem Profil.

## 4. Mein Profil

Über Ihren Namen (oben rechts) erreichen Sie **Mein Profil**:

- Ihre Kontodaten und Berechtigungen im Überblick.
- **Sprache**: Wählen Sie, ob die Anwendung auf Deutsch, Englisch, Französisch,
  Spanisch, Italienisch oder Portugiesisch angezeigt wird. Die
  Sprache lässt sich auch auf der Anmeldeseite wählen. Hat Ihre Administration die Sprache für Ihre
  Rolle vorgegeben, ist die Auswahl gesperrt.
- **Kalender-Abo**: **Link erzeugen** liefert eine Adresse, die Sie in Outlook, Thunderbird oder auf dem Smartphone
  als Kalender abonnieren. Er zeigt die für Sie gebuchten Plätze und aktualisiert sich selbst; wie oft, bestimmt
  Ihr Kalenderprogramm. **Behandeln Sie den Link wie ein Passwort:** Wer ihn kennt, sieht Ihre
  Buchungen ohne Anmeldung. Er wird nur einmal angezeigt; ein neuer Link oder ein Passwortwechsel macht den alten
  ungültig. Ihre Administration kann das Abo abschalten.
- **Passwort ändern** (nur lokale Konten): aktuelles Passwort eingeben, neues Passwort
  zweimal eingeben (mindestens 10 Zeichen, anders als das bisherige). AD-Passwörter verwaltet Ihre Windows-Anmeldung.

## 4a. Passwort vergessen

Auf der Anmeldeseite führt **„Passwort vergessen?"** zu einem Formular: Benutzername
oder E-Mail eingeben – falls ein passendes lokales Konto mit hinterlegter E-Mail-Adresse
existiert, erhalten Sie einen Link (2 Stunden gültig), über den Sie ein neues Passwort setzen.
Kommt keine E-Mail an, hilft die Administration weiter. AD-Passwörter werden
über Ihre Windows-Anmeldung verwaltet.

## 4b. Feedback: Wünsche & Fehlermeldungen

Unter **Feedback** können Sie:

- **Featurewünsche** einreichen und mit **👍** für Wünsche anderer stimmen (eine Stimme
  je Wunsch; erneutes Klicken nimmt die Stimme zurück). Umgesetzte Wünsche erscheinen
  grün am Listenende. Diesen Bereich sehen Sie nur, wenn die Administration ihn für Ihre
  Rolle freigeschaltet hat.
- **Fehler melden** mit Beschreibung, Schritten zum Nachvollziehen und angehängten
  **Screenshots**; den Bearbeitungsstatus Ihrer Meldungen sehen Sie darunter.
  Ein **Klick auf eine Meldungszeile** klappt die eingereichte Beschreibung samt
  Schritten auf und wieder zu – dort erscheinen auch die **Rückmeldungen der
  Administration** zu Ihrer Meldung.

## 5. Barrierefreiheit

Das System ist auf Barrierefreiheit ausgelegt (BITV 2.0 / WCAG 2.1 AA):

- Alle Funktionen sind **per Tastatur** bedienbar; im Raumplan erreichen Sie die
  Schreibtische mit der Tab-Taste und wählen sie mit Enter oder Leertaste aus. Der Plan
  rückt den angesteuerten Tisch ins Bild und zeigt seine Angaben; **Esc** blendet sie aus.
- Den vergrößerten Plan verschieben Sie auch **ohne Ziehen** mit den Pfeilknöpfen am Plan.
- Die **Listenansicht** ist eine vollwertige Alternative zum
  grafischen Plan.
- Der Belegungsstatus wird nicht nur über Farbe, sondern immer auch als **Text** vermittelt;
  Meldungen werden Screenreadern aktiv vorgelesen.
- Bei Eingabefehlern springt der Fokus in das betroffene Feld. Pflichtfelder tragen einen **Stern (*)**.
- Eine Anmeldung gilt **12 Stunden**. Zehn Minuten vorher erscheint ein Hinweis: Melden Sie sich in einem neuen Tab
  an, dann arbeiten Sie im bisherigen ohne Unterbrechung weiter.
- Die Sprache im Profil wechselt erst mit **„Sprache übernehmen“**, nicht schon beim Blättern in der Auswahl.

## 6. Häufige Fragen

**Warum kann ich ein Datum nicht auswählen?**
Buchungen sind nur bis zu einem von der Administration festgelegten Zeitraum im Voraus möglich.

**Warum sehe ich nicht, wer einen Tisch gebucht hat?**
Die Anzeige der Buchernamen kann von der Administration deaktiviert sein. Ihre eigenen
Buchungen erkennen Sie immer.

**Ich habe zu oft ein falsches Passwort eingegeben.**
Nach 10 Fehlversuchen wird die Anmeldung 15 Minuten gesperrt. Danach können Sie es erneut
versuchen.

## 7. Hinweis zu künstlicher Intelligenz

Diese Software wurde mit Unterstützung von KI (Claude von Anthropic) entwickelt. Die Anwendung
selbst enthält **keine KI-Funktionen**: Ihre Buchungen und persönlichen Daten werden nicht von
einer KI ausgewertet und nicht an KI-Dienste gesendet. Fällt Ihnen ein Fehler auf, melden Sie
ihn bitte unter *Feedback*.

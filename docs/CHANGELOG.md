# Changelog – Shared-Desk-Buchung

Alle nennenswerten Änderungen der Anwendung. Das Schema der Datenbank wird beim
Start automatisch von jeder älteren Version auf die aktuelle angehoben
(versionierter Upgradepfad, siehe `backend/app/migrations.py`).

## Version 0.29.1 (23.12.2026)

### Sicherheit und Datenschutz
- **Bildverarbeitung (Pillow 13):** schließt mehrere neu gemeldete Lücken, darunter solche beim Lesen von GIF- und
  PNG-Dateien.
- **Nach dem Abmelden** zeigt „Zurück“ im Browser die Seiten der vorigen Person nicht mehr.
- **Protokolle** enthalten keine E-Mail-Adressen mehr, wenn der Mailserver eine Nachricht ablehnt oder zu oft ein neues
  Passwort angefordert wird.

### Behoben
- **Raumplan:** Lange Tischnamen, Personennamen und Zustände werden verkleinert, statt auf den Nachbartisch zu laufen; lange Zimmernamen weichen Tischen
  aus. „Zum Raumplan“ zeigt den Tisch immer im Bild. Auf dem Ausdruck hat die Legende wieder Farben.
- **Objektmaße** waren auf schmalen Bildschirmen abgeschnitten („14“ statt „140“).
- **„Zurück“ im Browser** zeigt auf der Startseite und in den Buchungslisten den aktuellen Stand statt inzwischen
  stornierter Buchungen.
- **Raumimport** nennt bei fehlerhaften Dateien die Stelle und die Regel in der eigenen Sprache; ein zu langer Standortname
  führt nicht mehr zu einem Serverfehler.
- **Personensuche** bietet in der Anwendung deaktivierte AD-Konten nicht mehr an.
- **Merkmale:** Zu lange Texte werden schon bei der Eingabe begrenzt statt erst beim Veröffentlichen abgelehnt.
- **Beschreibungen der mitgelieferten Rollen** erscheinen bei Neuinstallationen immer in der Sprache der Person.
- **Raumimport mit vielen neuen AD-Personen** hält gleichzeitige Anmeldungen nicht mehr auf.
- **Gleichnamige Standorte:** Der Raumimport holt verschobene Bereiche zurück und legt nach einer geänderten Adresse
  keinen zusätzlichen Standort an.
- **Raumeditor:** Bündig stehende Tische lassen sich um 45° drehen und danach speichern. Das Feld für die Wandlänge
  schließt sich, wenn Ecken hinzukommen oder wegfallen. Das Winkelfeld bleibt beim Tippen offen.
  Beide Felder bleiben beim Scrollen an ihrer Wand. Strg+Z und Entf wirken auch nach dem Klick auf ein Kontrollkästchen.
- **Vergangenheitsansicht:** Der Buchungsdialog bietet für vergangene Tage kein Buchen mehr an.
- **Windows-Anmeldung (SSO)** führt zu der Seite, die ursprünglich aufgerufen wurde.
- **Logo rechts** steht auch auf dem Handy rechts.
- **Logo:** Ein ausgewähltes Logo geht nicht mehr verloren, wenn beim Speichern zugleich die Sprache geändert wird.
- **Stockwerke** eines Standorts brauchen jetzt verschiedene Namen, weil Export und Import sie daran erkennen. Vorhandene
  gleiche Namen bleiben; der Import weist darauf hin.
- **Startseite:** Zwei schnell nacheinander freigegebene Reservierungen erscheinen nicht wieder in der Liste.
- **Impressum und Datenschutzerklärung:** Mailadressen in der Form `<name@firma.de>` werden zu Links.
- **Zugriffsprotokoll** des Frontend-Containers folgt der eingestellten Zeitzone.
- **Betriebshandbuch:** Angaben für große Uploads hinter einem eigenen Proxy (3.2) und vollständige Wiederherstellung
  von `data/app` (3.1).

## Version 0.29.0 (23.12.2026)

### Neu
- **Eigene Objekte:** Unter „Objekte“ lassen sich eigene Objektarten für den Raumplan anlegen, mit Name, Maßen,
  Mouseover, Überlappungsregel und eigenem Bild (PNG, JPEG, GIF, WebP oder SVG). Export und Import nehmen sie samt
  Bildern mit.
- **23 weitere Zeichen für den Raumplan:** sechs Sicherheitszeichen nach ISO 7010 (etwa Brandmelder und Sammelstelle)
  und 17 Piktogramme (etwa Empfang, Garderobe, Telefonkabine, Kantine, E-Ladestation), alle gemeinfrei oder CC0. Die
  Legende im Buchungsplan zeigt sie, sobald sie vorkommen, und jetzt auch WC- und Fluchtwegzeichen; die Palette im Editor ist jetzt in Gruppen gegliedert.
- **Logo** links vor dem Namen oder rechts oben, auch auf der Anmeldeseite.
- **Impressum und Datenschutzerklärung** in der Fußzeile, als Link oder als eigener Text je Sprache.
- **Virenprüfung für hochgeladene Bilder:** ClamAV lässt sich als zusätzlicher Container zuschalten (Betriebshandbuch,
  Abschnitt 3.6). Unabhängig davon erzeugt der Server das Logo und die Bilder eigener Objekte
  aus ihren Bildpunkten neu.

### Geändert
- **Name der Anwendung** folgt der Sprache der jeweiligen Person, solange kein eigener Name eingetragen ist. Bisher stand
  in jeder Sprache derselbe. Wer den vorgegebenen Namen nie geändert hat, bekommt das mit dem Update automatisch.
- **Raumimport** nimmt Dateien bis 25 MB an.

### Behoben
Fünf unabhängige Prüfungen des Quellcodes haben diese Fehler gefunden:

- **Viele gleichzeitige Anfragen** führten zu Serverfehlern, wenn sie alle Datenbankverbindungen belegten. Sie warten
  jetzt kurz.
- **Automatische Anwesenheit** zieht beim Wechsel zwischen zwei Buchungen am selben Tag mit in den neuen Raum um.
- **Anwesenheitsliste:** Wer sich genau in dem Moment einträgt, in dem der Kreis der Sehenden erweitert wird, erscheint
  nicht ohne Zustimmung in der neuen Liste.
- **Erinnerungen:** Lehnt der Mailserver eine Adresse nur wegen seiner Weiterleitungsregeln ab, versucht die Anwendung es
  später erneut, statt die Erinnerung zu verwerfen.
- **Gleichnamige Standorte** werden beim Export und Import auseinandergehalten.
- **Rollen einer Person:** Ändern zwei Administratoren sie gleichzeitig, geht keine Änderung mehr verloren.
- **Formulare für Bereiche und Rollen** leeren sich nach dem Speichern nicht mehr, wenn inzwischen ein anderer Eintrag
  geöffnet ist.
- **Fester Arbeitsplatz im Editor:** Der Name der vorherigen Person verschwindet, sobald eine andere eingetragen wird.

### Sicherheit
- Die **Personensuche** steht nur noch zur Verfügung, wenn jemand für andere buchen oder Räume verwalten darf, und liefert
  keine E-Mail-Adressen mehr.

## Version 0.28.0 (23.12.2026)

### Geändert
- **Featurewünsche** sind standardmäßig ausgeschaltet, auch nach dem Update. Das neue Recht „Featurewünsche einsehen,
  einreichen und darüber abstimmen“ schaltet sie je Rolle frei, auch für Administratoren. Vorhandene Wünsche und
  Stimmen bleiben gespeichert.
- **Sprache im Profil:** Sie wechselt erst mit „Sprache übernehmen“ statt schon bei der Auswahl.
- **Meine Reservierungen heute** ist übersichtlicher: Tisch und Raum oben, Uhrzeit und Person darunter, die Knöpfe
  „Freigeben“ bündig am rechten Rand.
- **README** auf Englisch als Hauptfassung mit Funktionsübersicht, dazu Fassungen auf Deutsch, Französisch, Spanisch,
  Italienisch und Portugiesisch.

### Neu
- **Hinweis vor dem Ende der Anmeldung:** Zehn Minuten vor Ablauf der 12 Stunden erscheint eine Meldung. Wer sich in
  einem neuen Tab anmeldet, arbeitet im bisherigen ohne Unterbrechung weiter.

### Barrierefreiheit
Alle Seiten wurden gegen WCAG 2.1 AA (BITV 2.0) und die neuen Kriterien aus WCAG 2.2 AA geprüft, automatisch mit
axe-core und von Hand am Code. Ein Test mit Screenreader-Nutzern steht aus.

- **Raumeditor per Tastatur:** Objekte ansteuern, auswählen und bearbeiten. Ecken, Winkel, Lage der Beschriftung und
  Abzweige haben Felder in den Eigenschaften und brauchen keine Maus mehr.
- **Pläne ohne Ziehen verschieben:** Pfeilknöpfe an Buchungsplan und Editor. Der angesteuerte Tisch rückt ins Bild,
  seine Angaben erscheinen auch bei Tastaturbedienung.
- **Formulare:** Bei Fehlern springt der Fokus ins betroffene Feld, das den Fehler auch Screenreadern nennt.
  Pflichtfelder sind gekennzeichnet.
- **Screenreader:** Knöpfe in Listen nennen ihren Bezug, etwa „Stornieren“ mit Tisch und Tag. Trefferzahlen und
  Statuswechsel werden angesagt, Überschriften und Reiter sind richtig ausgezeichnet.
- **Darstellung:** kräftigere Rahmen und Fokusmarkierungen, kein seitliches Scrollen bei starker Vergrößerung,
  Unterstützung für den Kontrastmodus des Betriebssystems. Breite Tabellen lassen sich per Tastatur scrollen.

### Behoben
- **Raumimport:** Er stellt die Ausstattung wieder so her wie in der Datei; nachträglich gesetzte Merkmale blieben bisher
  stehen. Neu angelegte Standorte behalten die Reihenfolge ihrer Stockwerke, auch solche ohne Bereiche kommen mit.
- **Standorte:** Ein angefangener Stockwerksname geht beim Verschieben oder Umbenennen anderer Stockwerke nicht verloren.
- **Bearbeitungsfenster** für Benutzer und Standorte: Eine verspätete Antwort schließt kein inzwischen geöffnetes anderes.
- **Hilfe und „Meine Buchungen“:** Eine Fehlermeldung verschwindet, sobald das erneute Laden gelingt.
- **Gelöschte Bereiche:** Wer im selben Moment dort bucht oder einen Entwurf speichert, erhält eine verständliche Meldung
  statt eines Serverfehlers.

### Sicherheit
- Große Anfragen lehnt der Server auch bei angemeldeten Personen ab, bevor er sie auswertet. Ausgenommen sind Importe in
  der Administration und Screenshots zu Fehlermeldungen.
- Höchstens 20 Featurewünsche je Person und Tag, wie bei den Fehlermeldungen.

## Version 0.27.0 (23.12.2026)

### Neu
- **Portugiesisch (Brasilien):** Oberfläche, Meldungen, E-Mails, Benutzer- und Adminhandbuch sowie die README. Browser
  mit Portugiesisch als Sprache erhalten es automatisch. Übersetzt und geprüft mit KI, nicht durch Muttersprachler;
  Hinweise auf unpassende Formulierungen sind willkommen.

### Behoben
- **Fester Arbeitsplatz:** Sind Namen ausgeblendet, hieß es „Fester Arbeitsplatz von fest vergeben“. Jetzt steht dort
  nur „Fester Arbeitsplatz – nicht frei buchbar“.
- **Raumeditor:** Gedrehte Wände und Möbel wanderten, wenn man ihre Größe langsam zog. Ein dreieckiger Gangabschnitt
  fiel beim Ändern der Breite auf einen Punkt zusammen. Beim Veröffentlichen schließen die Felder für Wandlänge und
  Winkel, und eine begonnene Eingabe geht beim Schließen des Tabs nicht mehr ohne Rückfrage verloren.
- **Sitzung abgelaufen:** Auf Italienisch und Portugiesisch ließ sich nach der neuen Anmeldung nicht erneut speichern.
- **Abmelden:** Scheitert es, etwa weil der Server gerade neu startet, erscheint eine Meldung statt der Anmeldeseite.
- **Buchen:** Nach dem Abwählen einer Serie mit ungültigem Enddatum reagierte „Buchen“ nicht. Eine neue Personensuche
  hebt die bisherige Auswahl auf; Enter buchte sonst für die vorher gewählte Person.
- **Formulare:** Eingaben gehen nicht mehr verloren, wenn eine Seite nicht vollständig geladen ist. Der Status einer
  Fehlermeldung zeigt nach gescheitertem Speichern wieder den gespeicherten Wert.
- **Passwort zurücksetzen:** Teilen sich mehrere Konten eine E-Mail-Adresse, erhält jedes einen eigenen Link, und die
  E-Mail nennt den Benutzernamen.
- **Langsames Active Directory:** Das Nachschlagen einer Person hält andere Buchungen nicht mehr auf.

### Sicherheit
- Große Anfragen ohne Anmeldung werden abgewiesen, bevor der Server sie auswertet; sie konnten ihn für alle ausbremsen.
  Mehr als 1 MB nimmt er nur noch bei Fehlermeldungen und in der Administration an.
- Eine geänderte E-Mail-Adresse entwertet offene Links zum Zurücksetzen des Passworts.
- Die Sperre nach Fehlversuchen zählt IPv6-Adressen je Netz (/64), nicht mehr einzeln.
- Pläne und Importe mit sehr vielen überlappenden Tischen lasten den Server nicht mehr aus.

## Version 0.26.0 (23.12.2026)

### Neu
- **Benutzer- und Adminhandbuch** auf Französisch, Spanisch und Italienisch. Die Hilfe zeigt sie passend zur Sprache.
- **Quellcode-Referenz** auf Englisch. Damit gibt es alle Dokumente auf Deutsch und Englisch.

### Geändert
- **Französisch, Spanisch und Italienisch** sind keine Beta mehr: Alle Texte der Oberfläche, der Meldungen und der
  E-Mails wurden einzeln gegen das Deutsche durchgesehen und überarbeitet. Diese Durchsicht erfolgte mit KI, nicht
  durch Muttersprachler; Hinweise auf unpassende Formulierungen sind willkommen.

### Behoben
- Der Buchungsstatus und der Status von Bereichen waren auf Französisch, Spanisch und Italienisch falsch gebeugt.
- Meldung zum Tageslimit: „Es ist höchstens 1 Buchung möglich“ statt „Es sind“.
- **Hilfe:** Unterlisten und Listen direkt nach einem Absatz erschienen als Fließtext, etwa die Abnahmekriterien der
  User Stories.

## Version 0.25.0 (23.12.2026)

### Neu
- **Serienbuchungen:** denselben Tisch an mehreren Tagen buchen – Wochentage, Rhythmus (jede bis alle vier
  Wochen) und letzter Tag. Eine Vorschau nennt vorab die Tage, die entfallen, etwa weil der Tisch belegt ist
  oder ein Feiertag dazwischenliegt. „Meine Buchungen“ storniert einzelne Termine oder die Serie ab einem Termin.
- Neues Recht **„Serienbuchungen anlegen“**, zunächst in allen Rollen enthalten und in jeder abwählbar, auch in
  den Systemrollen.
- **Kalender:** Buchungen lassen sich einzeln als Kalenderdatei laden oder über einen persönlichen geheimen Link
  abonnieren (Profil). Das Abo ist in den Einstellungen abschaltbar.
- **Auslastung** je Bereich und Wochentag unter Administration → Buchungen, ohne Angaben zu Personen.
- **Sprache je Rolle vorgeben:** Benutzer einer solchen Rolle können ihre Sprache nicht ändern. Ohne Vorgabe
  bleibt alles wie bisher.
- **Italienisch** als Beta, noch nicht von Muttersprachlern geprüft.
- **Raumeditor, Ausrichten:** Beim Ziehen rasten Möbel an Kanten und Mitten ihrer Nachbarn und an Zimmerwänden ein,
  Hilfslinien zeigen die Flucht. Eine Auswahl lässt sich an Kanten oder Mitten ausrichten, gleichmäßig verteilen
  und in der Drehung angleichen. Alles rechnet in der Drehung des Bezugsobjekts, also auch in schrägen Zimmern.
- **Raumeditor, Auswahlrahmen:** Umschalt + Ziehen auf freier Fläche wählt mehrere Objekte aus.

### Geändert
- **Raumeditor:** Eine Mausbewegung unter drei Bildpunkten gilt als Klick; Zittern verschiebt nichts mehr.
  Strg+Klick auf das einzige gewählte Objekt wählt es ab.
- **Feste Eckwinkel:** Lassen sich mehrere Vorgaben nicht zugleich einhalten, lehnt der Editor die Änderung ab.
  Beim Entfernen einer Ecke entfallen die Vorgaben der Nachbarecken.
- **Raumimport:** Standorte ohne Bereiche werden mit angelegt.
- **Datensparsamkeit:** Der nächtliche Lauf löscht auch abgelaufene Sitzungen, Reset-Links und Fehlversuche.

### Behoben
- **Raumeditor, Tastatur:** Nach einer Zahleneingabe wirkten Entf, Pfeiltasten und Strg+Z erst wieder, wenn das Feld
  verlassen war. Ein Klick in den Plan genügt jetzt. Tastenbefehle während des Ziehens bringen nichts mehr durcheinander.
- **Raumeditor, Speichern:** Rückgängig und Einfügen nach dem Speichern verschieben das Bild und die Kopie nicht mehr.
  Nach einem abgelehnten Speichern zeigen die Eigenschaften die richtige Lage.
- **Raumeditor, Zimmer:** Benachbarte feste Winkel verstellten sich gegenseitig, ein neuer Eckpunkt konnte auf einer
  vorhandenen Ecke landen, und das Längenfeld änderte nach dem Einfügen einer Ecke eine andere Wand.
- **Raumeditor, Sonstiges:** Beschriftungen ohne Text bleiben sichtbar, neue Gangabschnitte nutzen die eingestellte
  Standardlänge, das Kontextmenü schließt beim Klick in den Plan, und die Eigenschaften zeigen übernommene Werte.
- **Verwaltung:** Rollen- und Standortformular überschrieben Änderungen, die andere inzwischen gespeichert hatten,
  und konnten so ein entzogenes Recht zurückgeben. Gesendet wird jetzt nur, was geändert wurde.
- **AD-Rollen:** Eine gelöschte Rolle, die später unter gleichem Namen neu entsteht, geht bei der Anmeldung nicht mehr
  verloren. Umbenennen während einer Anmeldung lässt keine Rolle zurück.
- **Kerberos ohne AD-Abfrage:** Computer- und Dienstkonten erhalten kein Benutzerkonto mehr.
- **Anwesenheit:** Wird ein Tisch im Editor gelöscht, endet auch die automatisch eingetragene Anwesenheit.
- **Raumimport:** Bei zwei gleichnamigen Standorten wechselten Bereiche den Standort.
- **Passwort zurücksetzen:** Der Link aus der E-Mail wirkt auch, wenn die Seite im selben Tab schon offen ist.
- **Buchungen:** Anderswo stornierte Buchungen verschwinden beim Klick aus der Liste. Lange Fehlermeldungen sind im
  Feedback vollständig zu lesen.
- **Tastaturbedienung:** Der Fokus bleibt nach Stornieren, Anwesenheit eintragen und Löschen an sinnvoller Stelle.

## Version 0.24.0 (23.12.2026)

### Neu
- **Zeitzone je Standort:** Buchungen gelten in der Ortszeit des Standorts und werden nie umgerechnet.
  „Heute“, Buchungshorizont, Stornierung, Erinnerungen und das Leeren der Anwesenheitsliste richten sich
  nach der Uhr vor Ort. Geht sie anders als die des Browsers, zeigt die Buchungsseite einen Hinweis.
- **Land und Region je Standort** mit den dortigen gesetzlichen Feiertagen (über 200 Länder). Standorte
  ohne Angabe verhalten sich wie bisher; für Deutschland bleibt die Auswahl einzelner Feiertage.
- **Französisch und Spanisch** für Oberfläche, Meldungen und E-Mails als Beta: noch nicht von
  Muttersprachlern geprüft. Die Hilfe zeigt dort die englischen Handbücher.
- `TIMEZONE` in der `.env` legt die Zeitzone der Installation fest (bisher fest `Europe/Berlin`).
- Der Raumexport enthält Adresse, Land, Region und Zeitzone der Standorte; der Import übernimmt sie für neu
  angelegte Standorte.

### Geändert
- Standorte werden in einem Formular bearbeitet statt in zwei aufeinanderfolgenden Eingabefenstern.
- Die Anwesenheitsliste leert sich um Mitternacht statt um 23:59 Uhr.
- Der Raumimport weist darauf hin, wenn ein vorhandener Standort ein anderes Land oder eine andere Zeitzone hat
  als in der Datei. Vorhandene Standorte bleiben unverändert.

## Version 0.23.2 (23.12.2026)

### Neu
- **Englische Dokumentation:** Adminhandbuch, Betriebshandbuch, Featureübersicht, Anforderungen,
  User Stories und Lizenzübersicht gibt es jetzt auch auf Englisch (`docs/en/`). Bei englischer
  Oberfläche zeigt die Hilfe die englischen Fassungen. Quellcode-Referenz und Test-Anleitungen
  bleiben deutsch. Das Betriebshandbuch ersetzt die englische Kurzanleitung `INSTALLATION.md`.
- Neue Changelog-Einträge erscheinen auch auf Englisch (`docs/en/CHANGELOG.md`, ab 0.23.0).

## Version 0.23.1 (23.12.2026)

### Behoben
- **Anmeldeseite bei sehr langsamem Server:** Sie wartete unbegrenzt auf die Spracheinstellung.
  Wer das Formular vorher abschickte, bekam Benutzername und Passwort in die Adresszeile (betraf
  nur 0.23.0). Die Wartezeit ist jetzt begrenzt, und das Formular überträgt nie per Adresse.
- **Sprache nach Kontowechsel:** Beim Abmelden wird die Sprache vergessen; die nächste Person im
  selben Browser erhält ihre eigene oder die Voreinstellung.
- Eine geänderte Voreinstellung der Sprache wirkt nach dem Speichern sofort im eigenen Browser.
- Der Feiertagshinweis beim Buchen und die direkt geöffnete Seite der Windows-Anmeldung
  erscheinen in der richtigen Sprache.
- **Jährliche freie Zeiträume** behalten um den 29. Februar Anfang und Ende.
- Der Import von Bereichen ohne Standort- oder Stockwerksnamen legt nach einem Sprachwechsel
  keine doppelten Standorte und Stockwerke mehr an.

### Geändert
- Die README ist jetzt englisch mit englischen Bildern; die deutsche Fassung ist `README.de.md`.

## Version 0.23.0 (23.12.2026)

### Neu
- **Englisch**: Oberfläche, Meldungen und E-Mails gibt es auf Deutsch und Englisch. Jede Person
  wählt ihre Sprache im Profil oder auf der Anmeldeseite, die Voreinstellung legt die
  Administration fest (Buchung & System → Sprache). Bestehende Installationen bleiben deutsch.
  Neue richten sich nach dem Browser oder nach `APP_LANGUAGE` in der `.env`.
- **Englische Dokumentation**: README, Installationsanleitung und Benutzerhandbuch. Admin- und
  Betriebshandbuch gibt es weiterhin nur auf Deutsch.
- **Eigene Feiertage und freie Tage** (Buchung & System → Feiertage): mit Name, Datum oder
  Zeitraum, auf Wunsch jährlich wiederkehrend, etwa für Betriebsferien oder Feiertage in
  anderen Ländern. Sie erscheinen im Kalender wie die gesetzlichen; Buchen bleibt möglich.

## Version 0.22.0 (23.12.2026)

### Neu
- **Feiertage wählbar** (Administration → Buchung & System): alle gesetzlichen Feiertage in
  Deutschland, vorbelegt je Bundesland und einzeln an- und abwählbar. Voreingestellt sind die
  bundesweiten; bestehende Installationen behalten ihre bisherige Auswahl (bundesweit, Bayern,
  Augsburger Friedensfest).

### Behoben
- **Zimmerbeschriftung** weicht Tischen aus, statt von ihnen verdeckt zu werden, solange sie
  nicht von Hand verschoben wurde. In neu angelegten Beispielgängen bleibt oben Platz dafür.
- Das Feld **Basis-URL** in den Einstellungen sieht aus wie die übrigen Eingabefelder.

### Geändert
- Mindestversionen der Python-Pakete an die ausgelieferten Versionen angeglichen
  (Dependabot-Vorschläge); die installierten Versionen ändern sich nicht.

## Version 0.21.0 (22.12.2026)

### Neu
- **Anwesenheitsliste einstellbar** (Administration → Buchung & System): für alle Angemeldeten,
  nur für Rollen mit dem neuen Recht „Anwesenheitsliste einsehen" oder ausgeschaltet. Die
  Startseite zeigt, wer die eigene Angabe sieht. Ändert sich der Personenkreis, während die
  Seite offen ist, fragt sie vor dem Eintragen erneut.
- **Notzugang auf dem Server**, wenn sich kein Administrator mehr anmelden kann
  ([BETRIEB.md](BETRIEB.md)).
- **Datenbankpasswort ändern** mit einem Befehl; Sonderzeichen im Passwort sind erlaubt.
- **`HTTP_BIND`** in der `.env` legt Adresse und Port fest. Wer dafür bisher eine eigene
  Override-Datei nutzt, liest vor dem Update den Hinweis in [BETRIEB.md](BETRIEB.md).

### Geändert
- **Lizenz:** Das Projekt steht unter der [MIT-Lizenz](../LICENSE).
- **Piktogramme:** Rettungs-, Brandschutz- und WC-Zeichen durch gemeinfreie, CC0-lizenzierte
  und eigene Zeichnungen ersetzt ([Quellen](LIZENZEN.md#piktogramme)).
- **Exportdateien** tragen die Kennung `shared-desk-buchung/…` ohne Zusatz. Ältere Exporte
  lassen sich weiterhin importieren.
- `POSTGRES_PASSWORD` muss in der `.env` gesetzt sein, sonst startet die Anwendung nicht.
- **Einstellungs-Import mit anderem LDAP- oder Mailserver** gelingt jetzt. Das gespeicherte
  Passwort wird dabei gelöscht und muss neu eingegeben werden.
- **Name und E-Mail von AD-Konten** sind in der Benutzerverwaltung gesperrt, weil die nächste
  Anmeldung sie ohnehin aus dem AD überschreibt.

### Behoben
- **Pfeiltasten bei gedrehter Ansicht** folgen auch nach vielen Schritten genau der Richtung:
  Gerundet wird nur noch die Ziellage, nicht mehr jeder einzelne Schritt.
- **Raumeditor:** Bündig stehende Tische lassen sich schräg drehen, ohne als überlappend zu
  gelten. Ein bloßer Klick erzeugt keinen Rückgängig-Schritt und löscht keine
  Überlappungsmarkierung. Leere Zahlenfelder behalten ihren Wert. „Wiederherstellen" fragt nach,
  bevor es einen fremden Entwurf ersetzt.
- **Große Pläne im Editor** werden beim Bearbeiten schneller neu gezeichnet.
- **Buchen:** Verspätete Antworten landen nicht mehr im falschen Dialog. Wechselt in einem
  anderen Tab das Konto, bucht die Seite nicht unbemerkt für die andere Person. Deaktivierte,
  gelöschte oder fest vergebene Tische führen zum Neuladen des Plans.
- **Verwaltung:** Formulare speichern nur noch geänderte Felder und überschreiben damit keine
  gleichzeitigen Änderungen anderer. Leere Zahlenfelder gelten nicht mehr als „unbegrenzt". Läuft
  die Sitzung beim Speichern ab, bleiben die Eingaben erhalten.
- **AD und Kerberos:** Ein vor der AD-Anbindung per Kerberos angelegtes Konto wird bei der
  ersten AD-Anmeldung weitergeführt, statt doppelt angelegt zu werden.
- **E-Mail:** Ein langsamer Mailserver hält die Hintergrundjobs nicht mehr auf.

## Version 0.20.0 (22.12.2026)

### Neu
- **Raumeditor:** Tischnamen stehen auf den Tischen; neues Objekt **Aufzug**; gezogene
  Zimmerwände rasten an Nachbarzimmern, Wänden und Gängen ein (Umschalt = Magnet aus).
- **Hinweis bei Tischen in der Wand:** Ragt ein Tisch durch eine Wand, ist er orange
  markiert. Speichern bleibt möglich, solange seine Mitte im Zimmer liegt.
- **README** mit Lizenzangaben und Hinweis zur Entwicklung mit KI, dazu
  [LIZENZEN.md](LIZENZEN.md) mit allen Fremdbestandteilen.

### Geändert
- **Zimmer verschieben** nimmt neben den Tischen auch Einrichtung, Türen und Fenster mit.
- **Tischnamen im Buchungsplan** stehen bei gegenüberliegenden Tischen nicht mehr kopfüber.
- **Schmale Zimmer:** Passt die Beschriftung nicht zwischen die Wände, steht sie hochkant
  oder wird verkleinert.
- **Buchungsübersicht** lädt bei sehr vielen Buchungen schneller (41.000 Buchungen: 1,2 statt
  2,2 Sekunden Serverzeit) und zeigt sie in Abschnitten zu 500 Zeilen.

### Behoben
- **Überschneidende Zimmerwände:** Ein Eckwinkel, bei dem sich Wände kreuzen würden, wird
  abgelehnt; auch der Server prüft das beim Speichern.
- **Einfügen über die Werkzeugleiste** legt Objekte nicht mehr genau übereinander.
- **Eckpunkte** entstehen im Abstand voller 10 cm zur vorigen Ecke; der Mauszeiger am
  Größengriff passt zur Drehung.

## Version 0.19.0 (22.12.2026)

### Neu im Raumeditor
- **Duplizieren und Kopieren** (Schaltflächen, Strg+D, Strg+C/Strg+V, Rechtsklick „Kopie hier
  einfügen"): Zimmer werden samt Tischen, Einrichtung, Türen und Fenstern kopiert und
  schließen bündig an das Original an. Tische erhalten neue Namen; Raumnummern und feste
  Zuweisungen werden nicht übernommen.
- **Auswahl drehen:** Zimmer mit Inhalt, Gruppen und einzelne Objekte lassen sich um einen
  frei wählbaren Winkel drehen.

### Geändert
- **Wandlänge eingeben** macht Zimmer nicht mehr schief: Es rückt nur die Nachbarwand, alle
  Winkel bleiben erhalten. Auch die letzte Wand ist einstellbar. Eine Länge, mit der die
  Zimmerform nicht aufgeht, wird abgelehnt.
- **Beschriftungen** stehen bei gedrehter Editor-Ansicht nicht mehr auf dem Kopf.

## Version 0.18.0 (22.12.2026)

### Behoben: Raumeditor mit komplexen Räumen
- **Zimmer über die X/Y-Felder verschieben** ließ die Tische stehen; das Speichern schlug
  danach fehl. Die Tische wandern jetzt mit.
- **Tische außerhalb eines Zimmers** (z. B. nach dem Umformen des Zimmers) sind sofort rot
  markiert, statt erst beim Speichern aufzufallen.
- **L-, U- und T-förmige Zimmer:** Beschriftung sowie Beamer- und Viko-Symbol konnten
  außerhalb des Zimmers liegen, auch auf der Buchungsseite.
- **Griffe:** Der Beschriftungsgriff verdeckte den Griff der oberen Wand, der Drehgriff
  schmaler Gangabschnitte lag unter dem Kantengriff. In der Gesamtansicht großer Pläne
  behalten Griffe eine greifbare Größe.
- **Überschnittene Zimmerformen:** Wird eine Ecke über die gegenüberliegende Wand gezogen,
  springt sie beim Loslassen auf die letzte gültige Form zurück.
- **Speichern** hält gedrehte Objekte im 1-cm-Raster und lässt das Bild nicht mehr
  springen. Ist der Plan zu groß (über 200 m), sagt der Editor das verständlich.
- **Rechteckform:** Ecken eines Rechteck-Zimmers lassen sich per Rechtsklick entfernen; beim
  Zurückwandeln in ein Rechteck bleiben keine festen Eckwinkel zurück.

- **Klick auf eine Wand** (für die Längeneingabe) machte aus einem Rechteck-Zimmer eine
  freie Form und verschob die Beschriftung.

### Behoben: Raumeditor mit gedrehter Ansicht
- **Neue Tische und Schränke** wurden bei gedrehter Ansicht überlappend eingefügt; der Plan
  ließ sich danach nicht speichern.
- **Verschieben des Plans** folgte dem Zeiger nicht, wenn der Ausschnitt hoch und schmal war
  (z. B. bei 90°); auch Magnet und Zoomanzeige rechneten falsch.
- **Leere Ränder:** Außerhalb der Grundfläche lässt sich der Plan jetzt ebenfalls ziehen,
  ein Klick wählt ab.
- **„Zurücksetzen" der Drehung** behält die Bildmitte, **Veröffentlichen** behält Drehung,
  Zoom und Ausschnitt.
- **Ecken ziehen:** Schräg stehende Zimmer rasten in passend gedrehter Ansicht auf 90° ein.
  Gang-Ecken folgen dem Zeiger genau (auch ohne Drehung); mit Umschalt ist der Magnet aus.

### Behoben: übrige Anwendung
- **Raumplan am Handy:** Zwei Finger zoomen den Plan, statt ihn zu verschieben. Bei hohen
  Plänen folgt der Plan beim Ziehen genau dem Zeiger.
- **Buchungsdialog:** Lag das buchbare Zeitfenster außerhalb von 8–17 Uhr, konnten die
  Uhrzeitfelder leer sein.
- **Mail-Zertifikat:** Passen Zertifikat und Schlüssel nicht zusammen, wird das neue Paar
  abgelehnt und das bisherige bleibt in Betrieb.
- **Fehlermeldungen** zu Eingaben erscheinen durchgehend auf Deutsch.
- **Seite „Standorte"** war am Handy breiter als das Display.
- **Lange Texte ohne Leerzeichen** (z. B. eingefügte Links) machten Buchungsseite, Feedback,
  Fehlermeldungen und Standorte breiter als das Display; sie werden jetzt umgebrochen.

### Dokumentation
- **Datensicherung:** Die Betriebsanleitung empfahl, die Dateien der laufenden Datenbank zu
  kopieren; das kann eine unbrauchbare Sicherung ergeben. Sie beschreibt jetzt Sicherung
  und Wiederherstellung mit `pg_dump`. Bitte bestehende Sicherungen darauf prüfen.

## Version 0.17.0 (22.12.2026)

### Behoben
- **Gleichzeitige Bearbeitung im Raumeditor:** Speicherten zwei Personen (oder zwei
  Browser-Tabs) denselben Bereich, überschrieb die zweite Speicherung die erste ohne
  Warnung; dort neu angelegte Tische wurden gelöscht. Jetzt fragt der Editor nach,
  bevor er einen fremden Stand überschreibt. Das gilt auch für Entwürfe und nach einem Import.
- **Doppelklicks:** Standorte, Featurewünsche und Fehlermeldungen wurden bei schnellem
  doppeltem Absenden zweimal angelegt.
- **Erinnerungsmails:** Lehnte der Mailserver eine Adresse endgültig ab, wurde die Mail
  bis zum Buchungsbeginn jede Minute erneut versucht. Endgültige Ablehnungen werden nicht
  mehr wiederholt; ist der Mailserver selbst gestört, pausiert der Versand fünf Minuten.
- **Mails landen seltener im Spam:** Datum und Message-ID fehlten. Automatische
  Abwesenheitsantworten auf Mails der Anwendung werden unterdrückt.
- **Import:** Hinweise nennen jetzt auch stornierte Buchungen an einzelnen Tischen, die
  deaktiviert oder fest vergeben wurden oder im Import fehlen.
- **Anwesenheit:** Wurde eine Buchung genau während des Minutenjobs storniert, konnte die
  Person trotzdem als anwesend erscheinen.
- **Backend nicht erreichbar** (z. B. während eines Updates): Die Oberfläche meldet das
  nach wenigen Sekunden verständlich, statt bis zu einer Minute zu hängen.
- **Benutzersuche:** `%` und `_` wirkten als Platzhalter.

### Tests
- Modellbasierter Test mit zufälligen Buchungsabläufen, Vergleich der doppelt vorhandenen
  Geometrieregeln (Browser/Server), Zeitumstellung in fremden Zeitzonen, Doppelklicks und
  zwei offene Editoren; Lücken aus einem Mutationstest geschlossen.

## Version 0.16.2 (22.12.2026)

### Geändert
- **Standardrolle bleibt neben manuellen Rollen:** AD-Benutzer verloren die automatisch
  vergebene Standardrolle (meist „Benutzer") bei der nächsten Anmeldung, sobald ihnen von
  Hand eine weitere Rolle zugewiesen wurde. Jetzt behalten sie beide. Wird die
  Standardrolle von Hand entzogen, bleibt sie weg, solange eine andere Rolle besteht.
  Wer sie früher auf diesem Weg verloren hat, bekommt sie nicht automatisch zurück:
  bitte unter *Benutzer* einmal zuweisen.
- **Abhängigkeiten:** argon2-cffi 25.1 (vorhandene Passwörter gelten weiter); die
  Mindestversionen von uvicorn, pydantic, email-validator und python-multipart sowie
  die GitHub Actions checkout und setup-python sind angehoben.

## Version 0.16.1 (22.12.2026)

### Behoben (Sicherheit und Datenschutz)
- **Deaktivierte Konten:** Deaktivieren beendet alle Sitzungen, entwertet offene
  Reset-Links und storniert die künftigen Buchungen (wie beim Löschen). Bisher lebten
  alte Sitzungen beim Reaktivieren wieder auf und die Plätze blieben belegt. Für
  deaktivierte Konten kann nicht mehr gebucht werden, Erinnerungsmails entfallen.
- **Beendete Buchungen sind unveränderlich:** Stornieren war nur in der Oberfläche auf
  laufende und künftige Buchungen beschränkt; jetzt prüft es auch der Server.
- **Kein Anwesenheitsverlauf:** Die Angaben zur automatischen Anwesenheit an der Buchung
  werden am Tagesende zurückgesetzt (auch im Altbestand). Das Backend schreibt kein
  Zugriffslog mehr, aus dem sich der Zeitpunkt der Anwesenheitsbuchung ablesen ließe;
  auch der Webserver protokolliert diese Aufrufe nicht mehr.
- **AD-Rollen nach Umbenennung:** Wird eine Rolle umbenannt, erkennt die Anmeldung sie
  weiterhin als AD-verwaltet; bisher blieb sie trotz Entzug der AD-Gruppe erhalten.
- **Import und feste Arbeitsplätze:** Unbekannte oder deaktivierte Personen brechen den
  Import mit Namensnennung ab; bisher wurden ihre Plätze unbemerkt frei buchbar.
  AD-Konten, die sich noch nie angemeldet haben, werden im AD nachgeschlagen.
- **Lahmlegen über Sonderzeichen:** Nicht speicherbare Zeichen (NUL, halbe UTF-16-Zeichen)
  in den Einstellungen konnten Anmeldung und Anwendung dauerhaft blockieren. Alle
  JSON-Eingaben und Import-Dateien mit solchen Zeichen werden abgelehnt, vorhandene
  beim Lesen ersetzt. Einzeilige Namen (Tisch, Bereich, Standort, Rolle, Anzeigename,
  Titel, Anwendungsname) dürfen keine Zeilenumbrüche enthalten und nicht leer sein.
- **Letzter Volladministrator:** Der letzte aktive Volladministrator lässt sich nicht mehr
  entfernen – auch nicht durch Entzug der eigenen Rolle oder wenn zwei Administratoren
  sich gleichzeitig die Rechte nehmen. Rechte allein aus AD-Gruppen zählen nicht als
  Absicherung. Entzogene Rechte gelten auch für bereits wartende Anfragen.
  AD-Konten zählen nur, solange LDAP oder SSO eingeschaltet ist; LDAP lässt sich nur
  abschalten, wenn es einen lokalen Volladministrator gibt.
- **AD-Anmeldung und SSO:** Mehrdeutige Namen, im AD deaktivierte Konten und Computerkonten
  werden abgelehnt. UPN, sAMAccountName und Unicode-Schreibweisen teilen sich die
  Anmeldesperre je Adresse.
- **Passwort-Reset:** Ein Link lässt sich auch bei gleichzeitigen Anfragen nur einmal
  einlösen und akzeptiert das bisherige Passwort nicht. Eine Anmeldung während eines
  Passwortwechsels hinterlässt keine Sitzung.
- **Changelog in der Hilfe** nur noch für Volladministratoren (nennt Betriebsdetails).

### Behoben
- **AD-Ausfall:** klare Meldung statt „falsches Passwort"; niemand wird mehr gesperrt, lokale
  Konten und die Anwendung bleiben nutzbar.
- **Kerberos-SSO:** große Tickets (viele Gruppen), Service-Principal ohne Realm und
  gleichzeitige Erstanmeldungen funktionieren; bei Fehlern erscheint eine Seite mit Link
  zur Anmeldung. Unlesbare Keytabs werden abgelehnt, die bisherige bleibt aktiv.
- **AD-Daten:** Gruppennamen mit Komma, überlange Angaben und im AD gelöschte
  E-Mail-Adressen werden richtig übernommen. Von Hand zugewiesene Rollen bleiben
  erhalten, auch wenn sie zusätzlich aus einer AD-Gruppe kamen.
- **Gedrehte Tische:** Der Server prüft Überlappungen wie der Editor an der tatsächlich
  gedrehten Form; bisher ließen sich gültige Pläne teils nicht speichern.
- **Automatische Anwesenheit** trägt die Raumnummer des Zimmers ein statt der Kennung des
  Bereichs, endet beim Freigeben der Buchung und bleibt nach einem Serverausfall am
  Tagesende nicht mehr aus. Eine Uhrzeit nach dem Buchungsende wird abgelehnt.
- **Erinnerungsmail** nennt Zimmer und Bereich.
- **Schreibtisch löschen:** Eine gestrige Ganztagsbuchung löst keine Rückfrage zu
  „heutigen/zukünftigen" Buchungen mehr aus.
- **Einstellungen:** Der Server erzwingt dieselben Grenzen wie die Oberfläche
  (Buchungshorizont 365 Tage, Tageslimits 100); höhere Altwerte gelten als Höchstwert.
  Tages- und Stundenbuchung lassen sich nicht mehr gleichzeitig abschalten.
- **Gleichzeitige Änderungen:** Löschen eines Bereichs oder Benutzers verliert keine gerade
  entstehende Buchung mehr und hinterlässt keine ohne Person. Parallel geänderte
  Buchungszeiten können sich nicht mehr widersprechen, parallele Importe legen Standorte
  nicht mehr doppelt an.
- **Fehlermeldungen statt „Interner Fehler":** Konflikte (409), ungültige Werte (422) und eine
  nicht erreichbare Datenbank (503) werden auch dann gemeldet, wenn sie erst beim
  Speichern auffallen. Dasselbe gilt für extreme Datums-, Zahlen- und Maßangaben sowie
  zu tief verschachtelte Import-Dateien.
- **Erinnerungsmail** entfällt, wenn die Buchung während des Versands storniert wird.
- Beim Löschen einer Fehlermeldung wird auch ihr Bilderordner entfernt.
- **Seite nach Backend-Neustart nicht erreichbar:** Bekam das Backend eine neue interne
  Adresse, lieferte die Seite dauerhaft „502". Die Adresse wird jetzt laufend aufgelöst.
- **Raumeditor:** „Mouseover im Buchungsplan" und „Treppenrichtung" zeigen wieder den
  gespeicherten Wert (Fehler aus 0.16.0). Bloßes Anklicken eines Felds verändert nichts
  mehr, Positionen stimmen auch nach „Entwurf speichern", Farben in Kurz- oder
  Alpha-Schreibweise und Standardfarben werden richtig angezeigt.
- **Buchen:** Feiertage erscheinen auch in der Vergangenheitsansicht, gleich benannte
  Zimmer bleiben in der Liste getrennt, Stornieren wird nur angeboten, wenn es geht.
- **Barrierefreiheit:** Die Schreibtische im Raumplan sind für Screenreader erreichbar.

### Geändert
- **Bereich deaktivieren** mit künftigen Buchungen verlangt eine Bestätigung und storniert
  sie dann; bisher blieben sie unsichtbar bestehen. Der Import storniert sie und nennt die
  Anzahl in den Hinweisen.
- **Import** meldet Verstöße gegen die Platzierungsregeln als Hinweise.
- **Raumplan (Buchen):** Zoom mit Strg + Mausrad; ohne Strg scrollt die Seite.

### Neu
- **Eigene Zertifizierungsstelle** für LDAPS/StartTLS: `./data/app/ldap-ca.pem` ablegen.

### Technisch
- `tests/integration/lauf.sh` prüft LDAP und SSO gegen OpenLDAP, Samba-AD und MIT-Kerberos.
- `tests/upgrade.sh` prüft das Upgrade von 0.15.2, `tests/jobs_check.py` die
  Hintergrundjobs, `tests/browser/lauf.sh` alle Seiten und Objekttypen im Browser.
- Alle Tests laufen bei jedem Push in GitHub Actions (`.github/workflows/tests.yml`).

## Version 0.16.0 (22.12.2026)

### Behoben (Sicherheit)
- **Passwort-Reset-Link nicht mehr fälschbar:** Der Link in der Reset-Mail wurde aus
  dem `Origin`-Header der Anfrage gebaut – ein Angreifer konnte so Reset-Links auf
  seinen eigenen Server umleiten und Konten übernehmen. Der Link entsteht jetzt
  ausschließlich aus der neuen Einstellung **Basis-URL** (`app.base_url`), ersatzweise
  aus der Umgebungsvariablen `PUBLIC_BASE_URL`. Ohne Basis-URL wird keine Reset-Mail
  versendet (Eintrag im Log), die Antwort bleibt unverändert generisch.
- **Keine Übernahme lokaler Konten über AD/SSO:** AD-Anmeldung und Kerberos-SSO
  ordnen nur noch Konten mit Herkunft „AD" zu; ein gleichnamiges lokales Konto
  (z. B. `admin`) führt zur Ablehnung. Bei aktivem LDAP muss die SSO-Kennung im AD
  gefunden werden; der Kerberos-Realm wird geprüft (neue Einstellung
  `kerberos.realm`, leer = Realm des Service-Principals).
- **Anwesenheit ohne Uhrzeit:** Der Server speicherte den Zeitpunkt des Einbuchens und
  lieferte ihn an alle Angemeldeten aus, obwohl er laut Anforderung V3-01 weder erfasst
  noch angezeigt wird. Gespeichert wird jetzt nur noch der Tag; die Liste ist nach Namen
  statt nach Reihenfolge des Eintreffens sortiert.
- **Brute-Force-Schutz nicht mehr per Header umgehbar:** Als Client-IP gilt
  `X-Real-IP` bzw. der letzte (vom Proxy gesetzte) `X-Forwarded-For`-Eintrag.
- **Sitzungen nach Passwortänderung:** Passwortwechsel, Passwort-Reset und vom
  Admin gesetzte Passwörter beenden alle anderen Sitzungen des Kontos und entwerten
  offene Reset-Links.
- **Keine Rechteausweitung mehr:** Wer Benutzer und Rollen verwaltet, kann nur
  Administrationsrechte vergeben/entziehen, die er selbst besitzt (Rollen,
  Zuweisungen, AD-Gruppen-Zuordnungen), und keine Konten mit weitergehenden
  Administrationsrechten bearbeiten. Normale Benutzer und Buchungsrechte bleiben für
  Benutzerverwalter frei verwaltbar.
  Systemrollen sind nicht mehr umbenennbar und behalten ihre Berechtigungen.
- **Gespeicherte Passwörter nicht mehr ausleitbar:** Ändert sich das Verbindungsziel
  von LDAP (Server, Port, LDAPS/StartTLS, Zertifikatsprüfung) oder Mailserver (Server,
  Port, Verschlüsselung) – beim Speichern, beim Einstellungs-Import oder im
  LDAP-Verbindungstest –, muss das jeweilige Passwort neu eingegeben werden.
- **Standardrolle für AD-Benutzer:** `ldap.default_role` lässt sich nur auf Rollen
  setzen, deren Administrationsrechte die handelnde Person selbst besitzt.
- **Passwort vergessen:** Anfragen werden je Konto und IP-Adresse gedrosselt (ohne
  den Login des Kontos zu sperren – bisher konnten Reset-Anfragen das Konto des
  Opfers für Anmeldungen blockieren); Kontosuche und Mailversand laufen nach der
  Antwort im Hintergrund (keine Rückschlüsse über die Antwortzeit). E-Mail-Adressen
  werden ohne Beachtung der Groß-/Kleinschreibung erkannt.
- **AD-Konten:** Ein AD-Objekt mit anderer GUID übernimmt kein vorhandenes AD-Konto
  gleichen Namens mehr.
- **Startkonto:** `admin` muss sein Startpasswort bei der ersten Anmeldung ändern; ohne
  `INITIAL_ADMIN_PASSWORD` startet eine neue Installation nicht mehr (kein
  eingebautes Standardpasswort).
- **Hilfe-Viewer:** Rohes HTML in den Markdown-Dokumenten wird nicht mehr interpretiert.
- **Sicherheitskritische Einstellungen nur für Volladministratoren:** LDAP, Kerberos
  (inkl. Keytab), Mailserver samt Zugangsdaten und Client-Zertifikat, Basis-URL und
  Cookie-Sicherheit darf nur ändern, wer alle Administrationsrechte hat (auch per
  Import und im Verbindungstest) – bisher konnte ein reiner Einstellungs-Admin über
  einen eigenen LDAP-/Mailserver Volladmin werden. LDAP- und Mailtest nur für
  Volladmins, Fehlermeldungen ohne rohe Netzwerkdetails. LDAP folgt keinen Referrals
  mehr. Ein AD-Eintrag ohne GUID übernimmt kein Konto mit GUID.
- **Startpasswort:** Der Pflichtwechsel akzeptiert das bisherige Passwort nicht mehr;
  bekannte Vorlagenwerte als `INITIAL_ADMIN_PASSWORD` werden bei Neuinstallationen
  abgelehnt.
- **Anmeldesperre je Benutzername und IP:** Niemand kann ein Konto (z. B. `admin`)
  mehr gezielt aussperren; verteiltes Raten bleibt über eine höhere Grenze je Name
  begrenzt. Fehlversuche beim Passwortwechsel werden gedrosselt; Argon2 läuft
  höchstens viermal gleichzeitig; unbekannte Konten antworten gleich schnell.
- **Rollen:** Umbenennen nur mit allen Administrationsrechten der Rolle; die
  eingestellte Standardrolle für AD-Benutzer kann weder gelöscht noch umbenannt
  werden.
- **Kerberos-SSO** wird abgelehnt, wenn kein erwarteter Realm ermittelbar ist.
- **Raumpläne:** Koordinaten, Größen und Winkel werden auf endliche Werte und
  Wertebereiche geprüft, Anzahl von Objekten/Tischen/Punkten begrenzt (Editor und
  Import); ein einzelner kaputter Altwert macht die Pläne nicht mehr für alle
  unlesbar. Validierungsfehler geben die Eingabe nicht mehr zurück.
- **Kleinere Härtungen:** Anmeldename höchstens 200 Zeichen, NUL-Zeichen → 422;
  Reset-Link trägt das Token im URL-Fragment (`#token=`, gelangt nicht in Logs);
  Stornieren fremder Buchungen und Namen trotz ausgeblendeter Bucher nur mit dem
  Recht „Räume verwalten"; höchstens 20 Fehlermeldungen je Benutzer und Tag;
  Benutzereingaben werden im Log maskiert ausgegeben.
- **Farbwerte** (Tische, Layout-Objekte, Schriftbilder) werden serverseitig als
  Hex-Farbe geprüft.

- **Frontend – Weiterleitung nach dem Login** nur noch auf Ziele derselben Adresse
  (auch `/\evil.com`, `//evil.com`, `/.//evil.com`, `javascript:` werden abgewiesen).
- **Frontend – vorgeschalteter Proxy:** Neue Umgebungsvariable `TRUSTED_PROXY` für den
  Frontend-Container (siehe BETRIEB.md 3.2); ohne sie bleiben gefälschte
  `X-Forwarded-For`/`X-Real-IP` wirkungslos, zu weite Netze werden abgelehnt.
  nginx gibt keine Versionsnummer mehr aus, `Permissions-Policy` ergänzt.
- **Frontend – Volladmin-Einstellungen:** LDAP, Kerberos, Mailserver, Basis-URL und
  Cookie-Schutz sowie Keytab-/Zertifikat-Upload und Testknöpfe sind für Teil-Admins
  gesperrt; Seiten mit gemischten Einstellungen bleiben speicherbar. Rechte, die man
  selbst nicht besitzt, sind bei Rollen und Benutzern nicht anwählbar.
- **Frontend – erzwungener Passwortwechsel:** Alle Seiten leiten zur Profilseite,
  bis das Passwort geändert ist. Reset-Token wird nach dem Lesen aus der Adresszeile
  entfernt.
- **Frontend – Ausgabe von Benutzertexten** (Namen, Wünsche, Fehlermeldungen,
  Dateinamen, Raum-/Tischnamen) durchgehend escaped; per Browsertest geprüft.

### Behoben (Fehler)
- **Neue Installation startete nicht:** Auf einer leeren Datenbank scheiterte der
  Start an einem doppelt angelegten Ausstattungsmerkmal „Webcam". Leere Datenbanken
  erhalten jetzt direkt das aktuelle Schema, die Erstbefüllung legt Merkmale nur an,
  wenn sie fehlen.
- **Datenbank-Upgrades verlässlich:** Scheitert ein (idempotenter) Migrationsschritt,
  bricht der Start mit klarer Meldung ab und die Schema-Version bleibt unverändert –
  bisher wurde der Fehler nur protokolliert, die Version aber trotzdem hochgesetzt.
  Die Schema-Version wird nie herabgesetzt.
- **Einstellungen:** Wahrheitswerte als Text („false") werden korrekt erkannt;
  Wertebereiche (z. B. Buchungsbeginn vor -ende, Horizont ≥ 1 Tag, Limits ≥ 0) und
  die Mail-Verschlüsselung werden geprüft (Fehlermeldung statt ungültiger Werte).
  Ein Einstellungs-Import mit falscher Struktur liefert eine Fehlermeldung statt
  eines Serverfehlers.
- **Buchungen:** Ein externer Name nur aus Leerzeichen wird abgelehnt;
  Auto-Anwesenheit gilt nur für eigene Buchungen; parallele Anfragen können das
  Tageslimit nicht mehr gemeinsam überschreiten.
- **Verwaiste Buchungen:** Beim Löschen eines Benutzers, beim Deaktivieren eines
  Tischs und bei einer festen Zuweisung werden die betroffenen künftigen Buchungen
  storniert.
- **Raum-Import:** Doppelte Tischnamen führen zu einer verständlichen Fehlermeldung
  statt eines Serverfehlers.
- **Fehlermeldungen mit Screenshots:** Bei einer ungültigen Datei wird nichts mehr
  teilweise gespeichert.
- **Featurewünsche:** Schnelles doppeltes Abstimmen führt nicht mehr zu einem Fehler.
- **Erinnerungsmails** werden je Buchung sofort als versendet vermerkt (keine
  Doppelmails, wenn eine spätere Mail scheitert); LDAP- und SMTP-Verbindungen
  werden auch im Fehlerfall sauber geschlossen.
- Sicherheits-Header des Backends fehlten bei abgelehnten CSRF-Prüfungen.
- **Last und Nebenläufigkeit:** Viele gleichzeitige Fehl-Anmeldungen konnten den
  Datenbank-Verbindungspool verklemmen; die Middleware erledigt ihre DB-Arbeit jetzt
  im Threadpool statt im Event-Loop, der Pool ist auf den Threadpool abgestimmt.
  Gleichzeitige Fremdbuchungen (A für B, B für A) verklemmen nicht mehr. Stornierungen
  durch Editor bzw. Import und gleichzeitige Buchungen sperren die Tische in fester
  Reihenfolge – es bleiben keine aktiven Buchungen an deaktivierten Tischen zurück.
- **Rollen:** Das Hinzufügen einer Berechtigung zu einer Rolle mit bestehenden
  Rechten scheiterte mit einem Serverfehler.
- **Editor:** Tauschen oder Weiterreichen von Tischnamen scheiterte mit einem
  Serverfehler. Personen mit reinem Recht „Räume verwalten" erhalten die
  Editor-Daten über den neuen Endpunkt `GET /api/admin/editor-config` (bisher 403).
- **Raum-Import:** Feste Zuweisungen stornieren – wie im Editor – künftige Buchungen
  anderer Personen; ein gespeicherter Editor-Entwurf wird verworfen.
- **Einstellungen:** Die Prüfung „Buchungsbeginn vor -ende" greift nur noch, wenn
  einer der beiden Werte geändert wird.

- **Frontend – Zeitzone:** Buchungszeiten werden immer in Europe/Berlin angezeigt,
  unabhängig von der Zeitzone des Browsers.
- **Frontend – Raumeditor:** Zimmer nehmen beim Verschieben (Ziehen, Pfeiltasten,
  X/Y-Felder, Mehrfachauswahl) nur ihre eigenen Tische mit; mitgenommene Tische in
  ungültiger Lage werden rot markiert. Pfeiltasten-Serien sind ein Rückgängig-Schritt.
  Zimmer mit Tischen sind nicht löschbar (Prüfung am tatsächlichen Umriss).
  Während des Speicherns ist der Editor gesperrt, Änderungen gehen nicht verloren;
  bei abgelaufener Sitzung erscheint ein Hinweis statt einer Umleitung.
- **Frontend – Wettläufe:** Schnelles Umschalten von Datum/Bereich und die
  Personensuche zeigen immer das Ergebnis der letzten Anfrage.
- **Frontend – Uploads:** Screenshots in Fehlermeldungen wurden mit 422 abgelehnt
  (fehlender Dateityp); zu große Uploads (über 27 MB) melden sich verständlich.
- **Frontend – Kleinigkeiten:** Erfolgsmeldungen beim Buchen/Freigeben blieben nicht
  stehen; doppelte Klick-Handler auf Admin-Seiten; Objekte-Seite brach ohne Recht
  „Räume verwalten" ab; zweiter Passwortwechsel scheiterte (CSRF-Token);
  Netzwerkfehler und abgelaufene Sitzungen werden verständlich gemeldet.

### Geändert (interne Struktur)
- Die Administrations-API ist in ein Paket `routers/admin/` aufgeteilt; Geschäftslogik
  liegt in `app/services/` (Buchungen, Editor-Layout, Parameter, Benutzer), die
  Layout-Geometrie in `app/geometry.py`. Alle API-Pfade und Antworten bleiben gleich.
- Raumliste und „Freie Zimmer" laden Ausstattungsparameter gebündelt statt je Tisch.
- Eine gemeinsame Middleware für DB-Session, CSRF-Prüfung und Sicherheits-Header.
- Frontend: `editor.js` und `booking.js` in Module unter `js/editor/` und `js/booking/`
  aufgeteilt; gemeinsame Bausteine in `js/geometry.js` und `js/object-types.js`
  (ein Objektkatalog statt mehrerer Kopien). Kein `?v=`-Cache-Busting mehr (nginx
  revalidiert per ETag).

## Version 0.15.2 (05.08.2026)

### Behoben (Sicherheitsupdate der Abhängigkeiten)
- **Python-Pakete aktualisiert:** Das Lockfile wurde erneuert; entscheidend ist
  **pyasn1 0.6.3 → 0.6.4** (drei Denial-of-Service-Schwachstellen beim
  Verarbeiten manipulierter BER-/ASN.1-Daten, CVE-2026-59884/59885/59886 –
  pyasn1 kommt als indirekte Abhängigkeit über die LDAP-Bibliothek). Zusätzlich
  routinemäßige Aktualisierungen (u. a. FastAPI, Starlette, Uvicorn, websockets).
- **Backend-Image gehärtet:** `pip` und `wheel` werden nach der Installation aus
  dem Image **entfernt**. Zur Laufzeit werden sie nicht gebraucht; pip bringt
  eigene mitgelieferte Kopien fremder Pakete mit (msgpack, eine alte
  setuptools-Angabe), die dauerhaft Sicherheitsmeldungen erzeugten, ohne dass
  sie sich patchen ließen. Nebeneffekt: Im Container lassen sich keine Pakete
  mehr nachinstallieren.
- Damit sind die wöchentlichen Lieferketten-Prüfungen (pip-audit und Trivy)
  wieder ohne Befund.

## Version 0.15.1 (08.07.2026)

### Behoben (Rollen von AD-Kennungen)
- **Manuell zugewiesene Rollen gingen bei der Anmeldung verloren:** Bei jeder
  Anmeldung einer AD-Kennung (Passwort oder SSO) wurden sämtliche Rollen aus
  den AD-Gruppen-Mappings neu gesetzt – eine in der Administration von Hand
  vergebene Rolle (z. B. Administrator) verschwand dadurch beim nächsten
  Login. Das System merkt sich jetzt je Kennung, welche Rollen aus dem AD
  stammen (neues Feld `ad_role_names`, Migration 0.15.1): Nur diese werden
  bei der Anmeldung synchronisiert – hinzugefügt **und** entzogen, wenn sich
  die Gruppen ändern –, manuell zugewiesene Rollen bleiben unangetastet. Die
  Standardrolle greift wie bisher nur, wenn sonst keine Rolle übrig bleibt.

## Version 0.15 (08.07.2026)

### Neu (Lieferketten-Sicherheit)
- **Gehashtes Lockfile:** Das Backend-Image installiert seine Python-Pakete nur
  noch aus `backend/requirements.lock` (erzeugt mit `pip-compile
  --generate-hashes`); pip verweigert per `--require-hashes` jedes Artefakt,
  dessen SHA256 nicht im Lockfile steht – untergeschobene Paketversionen
  (kompromittierte Maintainer-Konten, Ersetzungsangriffe) können nicht mehr
  unbemerkt in den Build gelangen. `requirements.txt` bleibt die Eingabe mit
  den direkten Abhängigkeiten.
- **Automatische Scans (GitHub Actions):** Der Workflow „Lieferketten-Sicherheit"
  prüft bei jedem Push/PR und wöchentlich per **pip-audit** alle Python-Pakete
  gegen die OSV-Datenbank (bekannte Schwachstellen **und** bekannt bösartige
  Pakete) und scannt per **Trivy** die selbst gebauten Container-Images sowie
  das postgres-Basisimage inklusive der Betriebssystem-Schichten
  (CRITICAL/HIGH mit verfügbarem Fix lassen den Lauf fehlschlagen).
- **Dependabot mit Karenzzeit:** Wöchentliche Update-Vorschläge für
  Python-Pakete, Docker-Basisimages und GitHub Actions – mit **7 Tagen
  Cooldown**, damit frisch kompromittierte Releases (die typischerweise binnen
  Tagen entdeckt werden) nicht ungeprüft in einen Update-PR gelangen.

## Version 0.14 (08.07.2026)

### Neu (Buchungslimits)
- **Tageslimits für Buchungen:** In der Administration unter **Buchung &
  System** lassen sich zwei Limits festlegen (jeweils **0 = unbegrenzt**):
  **eigene Buchungen pro Person und Tag** (Standard: **1**) sowie **Buchungen
  für andere Personen** – intern und extern zusammen – **pro buchender Person
  und Tag** (Standard: **6**). Beim Überschreiten lehnt der Server die Buchung
  mit einer verständlichen Meldung ab; stornierte Buchungen zählen nicht mit.

### Geändert (Anwesenheits-Hinweis)
- Der Hinweis unter „Anwesenheit" auf der Buchen-Seite stellt zusätzlich klar:
  **Die Anwesenheit wird nicht dauerhaft gespeichert und ist nicht auswertbar**
  (kein Verlauf; die Liste wird beim Ausbuchen bzw. am Tagesende geleert –
  entspricht dem tatsächlichen Verhalten, Privacy by default).

## Version 0.13 (04.–07.07.2026)

### Neu
- **Webcam:** Neues Ausstattungsmerkmal je Schreibtisch (Ja/Nein) mit Icon auf dem
  Tisch, Eintrag in der Symbol-Legende und Filter **„Webcam"** in der
  Schreibtisch-Liste (Migration ergänzt den Parameter in Bestandsdatenbanken).
- **Neue Editor-Objekte:** **WC Damen** und **WC Herren**, **Dusche** (Brausekopf mit Wasserstrahlen,
  gleicher Schilder-Stil), **Fluchtweg links / Fluchtweg rechts** (grüne
  Rettungszeichen mit laufender Figur und Richtungspfeil; **Mouseover
  standardmäßig aktiv**) sowie **Aktenvernichter** (unterliegt der
  Überlappungsprüfung wie Schränke).
- **Ansicht drehbar:** Der Editor lässt sich über Schaltflächen (↺/↻, Zurücksetzen)
  in 15°-Schritten frei drehen; die Gradzahl wird angezeigt. **Neue Objekte werden
  passend zum Drehwinkel eingefügt** (erscheinen bildschirm-gerade) – so lassen sich
  real schräg stehende Gebäudeteile naturgetreu abbilden.
- **Zimmer mit beliebig vielen Ecken:** Rechtsklick auf eine Zimmerwand fügt dort
  einen **neuen Eckpunkt** ein, Rechtsklick auf einen Eckgriff **entfernt** ihn
  (mindestens drei Ecken – Zimmer bleiben immer geschlossen, keine offenen Wände).
  Damit sind auch Zimmer „ums Eck" (L-Form) möglich; die m²-Berechnung
  berücksichtigt weiterhin die tatsächliche Form.
- **Wandabschnitte statt Länge/Breite:** In den Zimmer-Eigenschaften wird die
  **Länge jedes Wandabschnitts** einzeln in Metern konfiguriert; die letzte Wand
  schließt das Zimmer und ergibt sich aus den übrigen.

- **Treppenhaus:** Statt der Beschriftung „Treppenhaus" zeigt das Objekt jetzt einen
  **mittigen Richtungspfeil**; über die Eigenschaft **Treppenrichtung** wählen Sie
  **hinauf ↑** oder **hinab ↓**.
- **Live-Grad-Anzeige beim Drehen:** Während ein Objekt, ein Gangabschnitt oder
  eine Objekt-Beschriftung über den Drehgriff gedreht wird, zeigt eine kleine
  Einblendung neben dem Mauszeiger den **aktuellen Winkel in Grad**; sie
  verschwindet beim Loslassen der Maustaste.
- **Wände, Gangabschnitte und Zimmer snappen bündig:** Wird eine Wand, ein
  **Gangabschnitt** oder ein **Zimmer** nahe an eine andere Wand, einen
  Gangabschnitt oder ein anderes Zimmer geschoben, rastet das Element
  **magnetisch bündig** ein – Zimmer an Zimmer so, dass sich die
  **Wandstriche zu einer gemeinsamen Wand überlagern** (Umriss auf Umriss),
  Zimmer an Gängen mit dem **sichtbaren Außenrand** des Wandstrichs –
  **Ecke-an-Ecke** wird bevorzugt, **T-Stöße** (Ende auf Linie) sind ebenfalls
  möglich. Auch die **Eck- und Kantengriffe** von Gangabschnitten rasten beim
  Ziehen bündig ein – die verschobene **Endkante legt sich exakt durch nahe
  Zimmer- und Wand-Ecken**, sodass Ganglängen ohne Versatz mit Zimmern und
  Wänden abschließen. Der **Fangradius passt sich dem Zoom an** (konstantes
  Bildschirm-Gefühl – auch in der Gesamtansicht greift der Magnet zuverlässig).
  Funktioniert auch mit gedrehten Elementen.

### Behoben (Datei-Uploads)
- **Verständliche Fehlermeldung bei nicht lesbaren Upload-Dateien:**
  Sandbox-Browser (Snap/Flatpak, z. B. Firefox unter Ubuntu) dürfen Dateien aus
  manchen Ordnern nicht lesen – der Upload des Mail-Zertifikats (PEM) oder der
  Kerberos-Keytab brach dann mit einem kryptischen Fehler („Access denied" /
  „Failed to fetch") ab, ohne dass ein Request gesendet wurde. Die Dateien
  werden jetzt vor dem Upload eingelesen; schlägt das fehl, erscheint eine
  klare deutsche Meldung mit Lösungshinweis (Datei in den persönlichen Ordner
  kopieren).
- **Klare Fehlermeldung bei fehlenden Schreibrechten auf ./data/app:** Ist das
  Datenverzeichnis auf dem Docker-Host nicht für den Container-Benutzer
  (UID 1000) beschreibbar – z. B. weil Docker es beim ersten Start als root
  angelegt hat –, schlugen Keytab-/Zertifikat-Uploads mit einem nackten
  „Internal Server Error" fehl (PermissionError nur im Docker-Log). Der Server
  meldet jetzt eine verständliche Ursache samt Lösung
  (`sudo chown -R 1000 ./data/app`), schreibt den Fehler ins persistente
  Anwendungs-Log und **warnt bereits beim Start**, wenn /data nicht
  beschreibbar ist.
- **Datenverzeichnis-Rechte heilen sich selbst:** Der Backend-Container startet
  jetzt kurz als root, setzt die Rechte des eingebundenen Datenverzeichnisses
  `./data/app` automatisch auf den Anwendungsbenutzer (UID 1000) und wechselt
  dann sofort zu diesem unprivilegierten Benutzer (`backend/entrypoint.sh`).
  Ein manuelles `chown` auf dem Host ist damit nicht mehr nötig – auch nicht
  nach dem allerersten Start, bei dem Docker das Verzeichnis als root anlegt.

### Neu (Eckwinkel)
- **Winkel-Fensterchen an Zimmerecken:** Kommt der Mauszeiger in die Nähe eines
  **Eckgriffs** eines ausgewählten Zimmers, öffnet sich automatisch ein kleines
  Fenster mit dem aktuellen **Innenwinkel** der Ecke. Dort lässt sich ein
  **fester Winkel** (1–359°) eingeben: Die auslaufende Wand dreht sich samt
  aller Folge-Ecken starr um die Ecke (Wandlängen bleiben erhalten), die
  schließende Wand gleicht aus. Fest vorgegebene Winkel **überstehen das
  Ziehen** anderer Ecken und Wände (sie werden nach dem Loslassen wieder
  hergestellt), werden **mit dem Layout gespeichert** und am Eckgriff **violett
  markiert**. Die Schaltfläche **„Automatisch"** löst die Vorgabe wieder; die
  Ecke ist dann wie bisher frei.

### Neu (WC-Piktogramme)
- **Vektorisierte WC-Schilder:** Die Objekte **WC Damen** und **WC Herren**
  (vorher „Damen-WC"/„Herren-WC", weiß auf blauem Quadrat) verwenden jetzt die
  Piktogramme als **saubere Vektorgrafiken** – schwarze Figur auf
  weißem Grund mit abgerundetem Rahmen. Neu dazu kommt das Objekt
  **„WC barrierefrei"** (Rollstuhl-Piktogramm im gleichen Stil). Alle drei
  Schilder sind dreh- und größenveränderbar (Shift hält das Seitenverhältnis)
  und haben als genormte Schilder keine Farbwahl. Die weiße Grundfläche folgt
  exakt der Außenkontur des abgerundeten Rahmens – außerhalb des Schilds
  bleibt der Untergrund sichtbar (kein weißer Rand).

### Neu (Größe mit festem Seitenverhältnis)
- **Shift beim Größen-Ziehgriff hält das Seitenverhältnis:** Wird am
  Eck-Ziehgriff (ändert Länge UND Breite zugleich) mit gedrückter
  **Umschalt-Taste** gezogen, bleibt das **Seitenverhältnis des Objekts
  erhalten** – die stärker gezogene Achse führt, die andere folgt im
  Ausgangsverhältnis. Funktioniert auch bei gedrehten Objekten.

### Neu (Shift = Magnet aus)
- **Umschalt-Taste schaltet den Magnetismus ab:** Solange beim Ziehen die
  **Umschalt-Taste (Shift)** gedrückt ist, rasten magnetische Elemente (Wände,
  Gangabschnitte, Zimmer, Gang-Ecken/-Kanten, Zimmer-Ecken sowie das Andocken
  von Türen/Fenstern an Wände) **nicht** ein – nur das globale 1-cm-Raster
  bleibt aktiv. Nach dem **Loslassen** der Umschalt-Taste ist der Magnet beim
  nächsten Ziehen automatisch wieder aktiv. **Umschalt+Klick ohne Bewegung**
  wählt weiterhin Objekte zur Mehrfachauswahl an bzw. ab.

### Geändert (LDAP-Voreinstellung & Anwesenheits-Hinweis)
- **Benutzerfilter-Voreinstellung akzeptiert UPN und sAMAccountName:** Neue
  Installationen erlauben die Anmeldung mit beiden Schreibweisen
  (`(|(userPrincipalName={username})(sAMAccountName={username}))`); dadurch löst
  auch das Kerberos-SSO den Ticket-Kurznamen vollständig im AD auf. Bestehende
  Installationen behalten ihren gespeicherten Filter (unter *LDAP & SSO* anpassbar).
- **Anwesenheit erklärt sich:** Die Buchen-Seite erläutert unter „Anwesenheit",
  dass die freiwillige Mitteilung anderen anwesenden KollegInnen eine Übersicht
  gibt, wer gerade da ist (für Smalltalk oder gemeinsame Pausen).

### Geändert (Drehen)
- **15°-Schritte als Standard beim Drehen:** Der Rotationsgriff (Objekte,
  Gangabschnitte, Objekt-Beschriftungen) rastet jetzt standardmäßig in
  **15°-Schritten** ein; mit gedrückter **Shift- oder Strg-Taste** dreht er
  **gradgenau** (vorher umgekehrt: gradgenau als Standard, Shift = Raster).

### Geändert (Wand-Griffe)
- **Wände: getrennte Griffe für Länge und Breite.** Der kombinierte
  Größen-Ziehgriff (verstellte immer Länge UND Breite gleichzeitig) entfällt
  bei Wänden. Stattdessen gibt es einen Griff **am Wandende** (ändert nur die
  **Länge**, zieht entlang der Wand) und einen **an der Langseite** (ändert nur
  die **Breite/Dicke**, zieht senkrecht dazu) – beide rotationsbewusst; Wände
  dürfen dabei dünner als 10 cm sein.

### Neu (Mehrfachauswahl)
- **Mehrfachauswahl im Editor:** Mit **Strg+Klick** (macOS: Cmd+Klick, alternativ
  **Umschalt+Klick**) lassen sich mehrere Objekte
  gleichzeitig anwählen (erneuter Modifier-Klick wählt wieder ab). Die ausgewählten
  Objekte werden **gemeinsam verschoben** – per Maus-Drag auf ein beliebiges
  Objekt der Auswahl oder mit den **Pfeiltasten** (0,1 m; Shift: 0,01 m);
  ungültige Positionen (z. B. Tisch außerhalb eines Zimmers) werden rot markiert
  und die Bewegung als Ganzes zurückgesetzt. **Entf** löscht die gesamte Auswahl
  (mit Rückfrage). Das Eigenschaften-Panel ist bei Mehrfachauswahl **ausgegraut**
  (nicht bearbeitbar) und erklärt die Bedienung.

### Neu (Viko & Tischkicker)
- **Zimmer-Attribut „Viko-Anlage vorhanden":** Zimmer können als mit
  Videokonferenz-Anlage ausgestattet markiert werden (Checkbox in den
  Zimmer-Eigenschaften, **Standard: nicht gesetzt**). Im Plan erscheint ein
  **Kamera-Symbol** oben rechts im Zimmer (neben dem Beamer-Symbol, falls
  beide); die Symbol-Legende erklärt es.
- **Neue Editor-Objekte:** **Viko-System** (Videokonferenz-Bar mit Kameralinse)
  und **Tischkicker** (Spielfeld mit Stangen und Figuren) – beide drehbar, mit
  Überlappungsprüfung wie Schränke und standardmäßig aktivem Mouseover.

### Behoben (Symbol-Legende)
- **Legende zeigt die echten Piktogramme:** Die Symbol-Legende der
  Buchungsseite verwendete für Feuerlöscher, Defibrillator und
  Erste-Hilfe-Koffer vereinfachte Ersatz-Grafiken, die von den Piktogrammen
  im Raumplan abwichen. Die Legende bezieht die Symbole jetzt aus denselben
  eingebetteten Vektorgrafiken wie der Plan – Legende und Plan sind identisch.

### Behoben (Mehrfachauswahl mit gespeicherten Objekten)
- **Objekt verschwand beim gemeinsamen Verschieben:** Wurde ein aus einem
  gespeicherten Layout geladenes Objekt (z. B. der Tischkicker) zusammen mit
  einem anderen Objekt markiert und verschoben, verschwand es. Ursache: Der
  Server liefert für jedes gespeicherte Element leere `points`-/`corners`-
  Listen mit; das gemeinsame Verschieben hielt ein leeres Eckenfeld für einen
  Gangabschnitt und rechnete daraus ungültige Koordinaten (NaN). Leere Listen
  werden jetzt korrekt ignoriert.

### Behoben (Sicherheits-Piktogramme)
- **Feuerlöscher, Defibrillator und Erste-Hilfe-Koffer sind jetzt in der
  Größe veränderbar und drehbar:** Die drei Piktogramme hatten weder Größen-
  noch Drehgriff (nur Zahlenfelder in den Eigenschaften). Sie erhalten jetzt
  wie die übrigen Schilder beide Griffe; mit **Shift** bleibt beim Ziehen das
  Seitenverhältnis erhalten, und die eingestellte Drehung wird im Plan
  dargestellt.

### Behoben (Tischkicker)
- **Tischkicker war nach dem Platzieren nicht mehr anklickbar:** Alle SVG-Teile
  des Piktogramms – auch der Rahmen – waren für Mausklicks durchlässig
  (`pointer-events: none`), es gab also keine Klickfläche. Der Rahmen nimmt
  Klicks jetzt an: Der Tischkicker lässt sich wieder auswählen, verschieben,
  drehen und löschen; auch der Mouseover-Tooltip im Buchungsplan funktioniert
  dadurch wieder.

### Behoben (Kopierer)
- Der **Kopierer** zeigt keinen fest eingebauten Text „Kopierer" mehr – ein
  Text erscheint nur, wenn eine Beschriftung eingegeben wurde.

### Geändert (Piktogramme)
- **Offizielle Rettungs- und Brandschutzzeichen:** Die Piktogramme für
  **Fluchtweg links/rechts**, **Erste-Hilfe-Koffer**, **Defibrillator** und
  **Feuerlöscher** sind jetzt **Vektorgrafiken**
  (eingebettet als SVG-Pfade): Fluchtwegschild mit Tür/laufender
  Figur/Richtungspfeil (für „links" gespiegelt), grünes Erste-Hilfe-Kreuz,
  Defi-Herz mit Blitz und das rote Feuerlöscher-Schild (F001). Die
  Symbol-Legende zeigt die neuen Darstellungen; die Schilderfarben sind fest
  (keine Farbwahl im Editor).

### Geändert (Administration)
- **Parameterkatalog in „Objekte" integriert:** Die separate Seite „Parameter"
  entfällt. Die Ausstattungsparameter (anlegen/löschen) werden jetzt unter
  **Administration → Objekte** direkt beim Objekt **Schreibtisch** gepflegt
  (aufklappbarer Bereich „Parameter…").

### Neu (Beschriftungen)
- **Schriftbild für Zimmer-Texte:** Für die drei Textausgaben eines Zimmers
  (**Beschriftung, Raumnummer, Fläche**) sind **Schriftgröße, Schriftfarbe, Fett
  und Kursiv** je Zimmer einstellbar (Eigenschaften-Panel, Abschnitt
  „Schriftbild"). Die **Standardwerte** stehen in der Administration unter
  **„Objekte"** direkt in der Zeile „Zimmer (Raum)" und werden bei neu
  eingefügten Zimmern angewendet. Über eine **Bereichsauswahl mit
  Sicherheitsabfrage** lässt sich das gespeicherte Standard-Schriftbild auf
  **alle Zimmer eines Bereichs** anwenden (inkl. eines gespeicherten Entwurfs).
- **Schriftbild für Beschriftungs-Objekte:** Für das Objekt **Beschriftung** sind
  jetzt **Schriftgröße**, **Fett**, **Kursiv** und die **Schriftfarbe** einstellbar
  (Eigenschaften-Panel). Die **Standardwerte** werden in der Administration unter
  **„Objekte"** direkt in der Zeile „Beschriftung" gepflegt und bei
  neu eingefügten Beschriftungen angewendet.
- **Alphabetische Sortierung:** Die Objektliste in der Administration („Objekte")
  und das **Kontextmenü** „Hier hinzufügen" im Editor sind alphabetisch sortiert.

### Behoben
- **Nicht buchbare Schreibtische werden angezeigt:** Deaktivierte („nicht
  buchbare") Schreibtische und Besprechungstische erscheinen jetzt im
  Buchungsplan (grau, Status „nicht buchbar", nicht anwählbar) und in der
  Schreibtisch-Liste (ohne Buchen-Schaltfläche) – vorher fehlten sie komplett.
  Die Farb-Legende erklärt den neuen Zustand; Buchungsversuche lehnt der
  Server unverändert ab.
- **Kollisionsprüfung bei gedrehten Tischen:** Die Überlappungsprüfung
  berücksichtigt jetzt die **tatsächliche Drehung** der Objekte (exakte Prüfung
  über Trennachsen statt achsenparalleler Hüllrechtecke). Vorher wurden bei in
  gedrehter Ansicht eingefügten (rotierten) Tischen Kollisionen gemeldet, wo
  keine waren – die Tische ließen sich nicht nah aneinander platzieren. Der
  **rote Ungültig-Rahmen** folgt jetzt der gedrehten Objektform statt dem
  Hüllrechteck.
- **Beschriftungs-Objekte waren nicht mehr anklickbar:** Einmal platzierte
  Beschriftungen ließen sich nicht erneut auswählen/bearbeiten (der Text nahm
  keine Maus-Ereignisse an). Außerdem fehlte die **Dusche** in der Objektliste
  der Administration.
- **Eingaben im Eigenschaften-Panel gehen nicht mehr verloren:** Beschriftungen
  (Tischname, Objekt-Beschriftung, Raumnummer) werden **sofort bei jedem
  Tastendruck übernommen** (Rückgängig bleibt ein einziger Schritt je
  Bearbeitung). Zusätzlich wird beim Anklicken eines anderen Objekts eine noch
  offene Eingabe (auch Zahlenfelder) **automatisch angewendet** – vorher ging
  der eingegebene Wert verloren, weil das Panel vor dem Übernehmen neu
  aufgebaut wurde.
- **Gang-Kantengriffe reagierten nicht mehr** (Regression durch die Grad-Anzeige:
  ein Verweis auf eine nicht definierte Variable brach das Ziehen der Kanten ab –
  Länge/Breite von Gangabschnitten ließ sich scheinbar nur stark verzögert ändern).
- **Gang-Magnet dockt an der Wand-Außenkante an** statt an der Wand-Mittellinie –
  in beiden Zugrichtungen: Der Gang rastet an der Wand-Außenkante ein, und eine
  gezogene **Wand** dockt mit ihrer gangzugewandten Kante an Gangkanten an
  (Wand-an-Wand-Stöße nutzen weiterhin die Mittellinie). Eine **Umkehr-Regel**
  deckt den Fall ab, dass die Ziel-Ecke mitten vor der eigenen Fläche liegt
  (z. B. kurze Gangkante an einer langen Wand). Ziellinien parallel zur
  Zugrichtung werden ignoriert (sie lieferten keine Ausrichtung und verdrängten
  echte Ziele). **Zimmerwände** werden am **sichtbaren Außenrand des Wandstrichs**
  angedockt (Umriss + halbe Wandstärke, Ecken gemitert – „bis ans äußere Ende
  der Ecke"), nicht mehr auf dem geometrischen Umriss (= Strichmitte); der
  Versatz leitet sich aus der tatsächlichen Wandstärke ab. Bei mehreren Zielen
  in Reichweite gilt zweistufig: **sehr nahe Ecken gewinnen immer** (bündiger
  Eckstoß), ansonsten das **nächstgelegene** Ziel – eine entfernte Fremd-Ecke
  kann die angepeilte Fläche nicht mehr verdrängen.
- **Browser-Testfälle:** Neue automatisierte Tests unter `tests/browser/`
  (headless Chromium via DevTools-Protokoll) prüfen die vier Snapping-Szenarien
  Gang→Wand, Wand→Gang, Wand→Wand (Ecke-an-Ecke, gedreht) und
  Gang-Kantengriff→Wand mit Messung in Weltkoordinaten.
- **Griff-Klicks:** Die gestrichelte Verbindungslinie zum Rotationsgriff fängt
  keine Klicks mehr ab; bei schmalen Gangabschnitten rückt der Rotationsgriff
  näher ans Zentrum und die Kantengriffe liegen über ihm – beide bleiben greifbar.
- **Tooltip „Raumplan …" überblendet nicht mehr:** Der Bereichsname des Plans ist
  jetzt ein reines `aria-label` (statt SVG-`<title>`). Vorher erschien beim Hovern
  nach kurzer Zeit der native Browser-Tooltip „Raumplan …" und verdeckte die
  eigenen Schreibtisch- und Objekt-Tooltips; der Screenreader-Name bleibt erhalten.
- **Zimmer-Beschriftung wandert mit:** Nach dem manuellen Verschieben der
  Beschriftung folgt sie jetzt wieder automatisch, wenn das **Zimmer selbst
  verschoben** wird (Maus, Tastatur, X/Y-Felder, Speichern-Normalisierung).
- **Größen-Ziehgriff** sitzt jetzt an der **echten Objektecke** (um die
  Objekt-Rotation gedreht) statt am Welt-Hüllrechteck – korrekt auch bei
  gedrehter Ansicht und gedrehten Objekten.
- **Einfügen bei gedrehter Ansicht:** Auch Schränke & Co. (freie-Platz-Suche)
  landen jetzt an der tatsächlichen Bildmitte.
- **Gedrehte Ansicht – Zoom, Tastatur, Auswahlrahmen:** Bei gedrehter Editor-Ansicht
  wird jetzt **korrekt am Mauszeiger gezoomt** (Zoom/Fit rechnen im Anzeige-Raum),
  das **Verschieben mit den Pfeiltasten folgt der Bildschirm-Richtung** (das Delta
  wird um den Ansichtswinkel gedreht – „Pfeil rechts" bewegt nach rechts im Bild),
  und der **Auswahlrahmen** wird als SVG in der gedrehten Ebene gezeichnet und
  **rotiert korrekt mit** (vorher eine bildschirm-feste CSS-Outline).
- **Zimmer-Kantengriffe:** Zimmer lassen sich wieder **an den Wänden (Kanten) in der
  Größe ändern** – jetzt für alle Zimmerformen (auch Polygone): Der Kantengriff
  verschiebt die ganze Wand senkrecht.
- **Tastatur-Verschieben** funktioniert zuverlässig (globaler Editor-Handler statt
  fokusabhängigem Element-Handler – die Seite scrollt nicht mehr).

### Geändert
- **Objekt-Beschriftungen (Büromittelschrank, Spind):** Der Büromittelschrank zeigt
  **keinen festen Text „Büromittel"** mehr – eine Beschriftung erscheint nur, wenn
  sie eingegeben wurde. Beschriftungen von Büromittelschränken und Spinden lassen
  sich jetzt **frei verschieben** (gelber Griff) und **frei drehen** (Drehgriff am
  Anker, Shift = 15°-Raster); sie wandern beim Verschieben des Objekts mit.
- **Globales 1-cm-Raster:** Objekte rasten beim Verschieben jetzt auf ein **1-cm-Raster**
  (vorher 10 cm). Hintergrund: Bei **gedrehten** Elementen liegen die Endpunkte nie auf
  einem 10-cm-Raster – Wände und Zimmer ließen sich so nicht bündig zusammensetzen.
  Die Pfeiltasten verschieben weiterhin in 10-cm-Schritten (mit Shift 1 cm).
- **Wand:** Neue Wände haben dieselbe **Standardfarbe und -dicke wie Zimmerwände**
  (Anthrazit, 8 cm); bestehende Wände behalten ihre Werte.
- **Tür/Fenster an Wand:** Wird eine Tür oder ein Fenster auf eine Wand
  (freistehende Wand oder Zimmerwand) gezogen, übernimmt sie/es automatisch die
  **Wanddicke**, richtet sich **parallel** aus und liegt **deckend** auf der Wand
  (steht vorne/hinten nicht über); die
  Position entlang der Wand (links/rechts) bleibt unverändert.
- **Tastatur:** Pfeiltasten verschieben Objekte um **0,1 m**, mit **Shift um 0,01 m**
  (vorher Shift = größere Schritte).
- **Freie Rotation:** Objekte drehen jetzt **gradgenau** (1°-Schritte); mit
  **Shift** rastet die Drehung im 15°-Raster ein. Der **Ansichtswinkel** ist als
  Zahl frei eingebbar (zusätzlich zu ↺/↻).
- **Zimmer-Beschriftung (Name, Raumnummer, m²):** rotiert mit dem Zimmer mit
  (bei gedreht eingefügten Zimmern) und ist über einen eigenen **Griff frei
  verschiebbar**; die Position wird gespeichert.
- **Wandlängen direkt am Plan:** Ein **Klick auf einen Wand-Kantengriff** wählt die
  Wand aus (Hervorhebung) und öffnet ein **kleines Eingabefeld an der Wand**, in das
  die Länge in Metern eingetragen wird; beim Abwählen verschwindet es wieder.
- **Zeichenreihenfolge:** Gangabschnitte liegen jetzt **immer unterhalb** aller
  anderen Objekte (Editor und Buchungsplan).

## Version 0.12 (04.07.2026)

### Behoben
- **Raumeditor:** Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank und
  Spülmaschine lassen sich jetzt wie andere Einrichtung **drehen**
  (Rotationsgriff, 15°-Raster).

### Geändert
- **Raumeditor – Entwurf & Veröffentlichung:** Der bisherige Knopf „Speichern"
  entfällt. Stattdessen: **„Entwurf speichern"** (sichert den Stand, unter „Buchen"
  für Nutzer noch nicht sichtbar), **„Entwurf veröffentlichen"** (schaltet den Stand
  live; inklusive der bekannten Warnung beim Löschen bebuchter Tische) und
  **„Letzten Entwurf wiederherstellen"** (verwirft Entwurf und aktuelle Bearbeitung,
  stellt den zuletzt veröffentlichten Stand wieder her). Beim Öffnen des Editors
  wird ein vorhandener Entwurf automatisch geladen (mit Hinweis). Neue Spalte
  `rooms.draft` (automatische Migration).

## Version 0.11 (04.07.2026)

### Neu
- **Neue Editor-Objekte:** Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank
  und Spülmaschine – mit eigener Darstellung, Default-Maßen und Mouseover
  (standardmäßig an); frei platzierbar (z. B. Kaffeemaschine auf der Küchenzeile).
- **Filter „Beamer im Raum":** Die Schreibtisch-Liste filtert nach der
  Zimmer-Eigenschaft „Beamer vorhanden" (gepflegt im Editor je Zimmer).
- **Fehlermeldungen: Kommentare.** Administratoren können zu jeder Fehlermeldung
  Kommentare hinzufügen (Verlauf mit Zeitstempel und Autor); die meldende Person
  sieht die Rückmeldungen unter „Meine Meldungen" in der aufklappbaren Detailzeile.
  Neue Tabelle `bug_report_comments` (automatische Migration).

### Geändert
- **Administration → Standorte:** Stockwerke zeigen „n Bereiche" (statt „n Gänge");
  die Erklärung spricht nur noch von „Bereichen".

## Version 0.10 (04.07.2026)

### Neu
- **Mouseover für Plan-Objekte:** Im Buchungsplan zeigt ein kleines Mouseover den
  Objektnamen (z. B. Feuerlöscher, Defibrillator, Erste-Hilfe-Koffer, Kopierer,
  Server, Spind-Schrank) – standardmäßig für genau diese sechs Typen aktiv.
- **Administration → Objekte** (vorher „Objekt-Maße"): Neben den voreingestellten
  Maßen wird dort jetzt je Objekttyp das **Standardverhalten des Mouseovers**
  konfiguriert (Checkbox „Mouseover im Buchungsplan").
- **Raumeditor:** In den Objekt-Eigenschaften lässt sich je Objekt festlegen, ob
  das Mouseover angezeigt wird: **Standard** (laut „Objekte"-Einstellung),
  **Anzeigen** oder **Nicht anzeigen** (Feld `hover` im Layout).
- **Raumeditor:** Für Feuerlöscher, Defibrillator und Erste-Hilfe-Koffer entfällt
  die Farbwahl – diese Symbole tragen eine feste, genormte Farbgebung.
- **Buchen:** **Feste Arbeitsplätze** sind im Raumplan **nicht mehr anwählbar**;
  **ganztägig belegte** Schreibtische nur noch, wenn man sie selbst gebucht hat
  oder sie für einen gebucht wurden (zum Stornieren/Freigeben).
- **Buchungsdialog:** Die Fehlermeldung „Bitte zuerst einen Benutzer auswählen"
  verschwindet, sobald ein Benutzer gewählt wird; die Option „Mich am Buchungstag
  automatisch als anwesend anzeigen" erscheint nur noch bei Buchungen
  **für die eigene Person**.

## Version 0.9 (04.07.2026)

### Geändert
- **Buchen:** Die Ansicht **„Freie Zimmer" entfällt**. Ihre Filterfunktion steckt jetzt
  direkt in **„Liste alle Schreibtische"**: Checkboxen **„Mindestens zwei Bildschirme"**,
  **„Dockingstation"** und **„Schreibtisch höhenverstellbar"** grenzen die Liste nach
  Ausstattung ein. Das **Suchfeld** filtert nur noch nach Schreibtisch und Raum.
  (Die API `/api/free-rooms` bleibt unverändert bestehen.)
- **Buchungsdialog:** Der Zusatz „(Privacy by default: standardmäßig aus)" bei der
  automatischen Anwesenheitsanzeige wurde entfernt; die Option bleibt standardmäßig aus.
- **Schreibtisch-Liste:** nach **Raum gruppiert** (Gruppenzeile je Raum); Gruppen
  **aufsteigend nach Raumnummer** sortiert, Tische je Gruppe aufsteigend nach Name. Such- und
  Ausstattungsfilter blenden leere Gruppen automatisch aus.
- **Erste-Hilfe-Symbol:** Das weiße Kreuz wird als Grafik gezeichnet (statt als
  Textzeichen) und füllt den grünen Kreis jetzt deutlich sichtbar aus – im Plan
  und in der Legende.
- **Raumeditor:** Nach dem Einfügen eines neuen Objekts **scrollt die Seite
  automatisch zur Zeichenfläche** und die Ansicht **zentriert auf das neue
  Objekt** (die aktuelle Zoomstufe bleibt erhalten), sodass man weder scrollen
  noch suchen muss.
- **Raumeditor:** Alle Objekte lassen sich auch über ein **Kontextmenü**
  (Rechtsklick auf die Zeichenfläche) hinzufügen – das Objekt wird an der
  **Stelle des Rechtsklicks** platziert; die Platzierungsregeln (Tische nur in
  Zimmern, keine Überlappung) werden dabei geprüft.
- **Raumeditor:** In den Zimmer-Eigenschaften steht die **Raumnummer** jetzt
  **ganz oben** (über der Beschriftung).
- **Schreibtisch-Liste:** neuer Filter **„Einzelbüro"** – zeigt nur
  Schreibtische, die alleine in einem Zimmer stehen.

## Version 0.8 (04.07.2026)

### Geändert
- **Neuer Buchungsablauf:** In der Buchen-Übersicht wird nur noch das **Datum** gewählt.
  Die Schreibtische zeigen ihren **Tageszustand**: grün = frei, gelb = im Tagesverlauf
  teilweise belegt, rot = ganztägig belegt, lila = fester Arbeitsplatz. Erst nach dem
  Anklicken eines Schreibtischs wird im Buchungsdialog der **Zeitraum** festgelegt –
  *Ganzer Tag* oder *Zeitspanne* (Von/Bis); der Dialog zeigt dazu die vorhandenen
  Buchungen des Tages.
- **Legende:** Unter „Symbole" erscheinen nur noch Symbole, die im angezeigten Bereich
  tatsächlich vorkommen; „+" (Erste-Hilfe) und „F" (Feuerlöscher) füllen ihre Kreise
  jetzt besser aus (auch im Plan).

### Neu
- **Feedback:** Unter „Meine Meldungen" lässt sich jede Zeile **anklicken** – die
  eingereichte Fehlerbeschreibung samt Schritten klappt mit einer Slide-Animation
  auf und wieder zu.

## Version 0.7 (04.07.2026)

### Neu
- **Legende erweitert:** Eine zweite Zeile „Symbole" erklärt die Plan-Icons –
  Höhenverstellbar (↕), Beamer, Erste-Hilfe-Koffer, Feuerlöscher und Defibrillator –
  mit denselben Mini-Symbolen wie im Plan.
- **Tooltip im Raumplan:** Beim Überfahren eines Schreibtischs mit der Maus zeigt
  ein Tooltip, **wer** ihn am gewählten Tag **in welchem Zeitraum** gebucht hat
  (bzw. „belegt", wenn die Anzeige der Buchenden deaktiviert ist); bei festen
  Arbeitsplätzen die zugewiesene Person.
- **Suchfeld in der Schreibtisch-Liste:** filtert live über Schreibtisch, Raum,
  Ausstattung und Status.

### Geändert
- **„Liste alle Zimmer" heißt jetzt „Liste alle Schreibtische"** und zeigt in einer
  neuen Spalte **„Raum"** die Zimmernummer, in der jeder Schreibtisch steht.

## Version 0.6 (04.07.2026)

### Geändert
- **Raumeditor – Gangabschnitte grundlegend überarbeitet:** Jeder Gangabschnitt ist
  jetzt ein **eigenständiges Element** (freies Viereck mit vier Eckpunkten), das sich
  **einzeln löschen, ankoppeln und abkoppeln** lässt. Die **Breite ist je Abschnitt
  individuell** einstellbar – per Maus über **Kantengriffe**, die (wie bei Zimmern)
  **jede Seite einzeln** verschieben, oder exakt in Metern. Über die **Eckgriffe**
  sind Abschnitte auch **trapezförmig** formbar; Ecken rasten **magnetisch exakt**
  auf die Ecken anderer Gangabschnitte ein. Angekoppelte Abschnitte teilen sich die
  Kante und gehen **nahtlos** ineinander über (keine Kerbe, keine Überlappung);
  „Gangabschnitt anfügen (Anfang/Ende)" erzeugt einen **neuen, trennbaren** Abschnitt
  an der geteilten Endkante, „Abzweig ab gewählter Ecke" einen bündig anliegenden
  senkrechten Abzweig. Neue Schaltflächen: **„Ankoppeln an nächsten Gangabschnitt"**
  und **„Abkoppeln (freistellen)"**. Über den **Rotationsgriff** (Kreis oberhalb) lässt
  sich jeder Abschnitt um seinen Mittelpunkt **drehen** (15°-Raster).
- **Kompatibilität:** Bestehende Gänge (Polylinien-Altformat) bleiben gültig – der
  Buchungsplan zeigt beide Formate an; der Editor zerlegt Altformat-Gänge beim Öffnen
  automatisch in einzelne Abschnitte mit gemeinsamen Gehrungs-Ecken und speichert im
  neuen Format. Kein Datenbank-Upgrade erforderlich.

## Version 0.5 (04.07.2026)

### Neu
- **Administration → Buchungen:** Übersicht aller Buchungen aller Personen mit
  einstellbarer Datumsspanne (Rückblick bis 30 Tage). Administratoren können dort
  jede Buchung **aufheben**; stornierte Buchungen werden gekennzeichnet.
- **Automatische Löschung:** Buchungen werden 30 Tage nach ihrem Ende automatisch
  und endgültig aus dem System gelöscht (nächtlicher Hintergrundjob, zusätzlich
  Lauf beim Start des Backends).

### Behoben
- **Buchen:** Der Raumplan lässt sich jetzt von **überall in der Zeichnung** aus mit
  der Maus verschieben (Hand-Cursor auf der gesamten Darstellung), nicht mehr nur von
  der freien Fläche; Schreibtische bleiben klickbar.
- **Legende:** Die Farbkästchen waren weiß, weil die Content-Security-Policy
  Inline-Styles blockiert. Alle Inline-Styles der Anwendung wurden durch
  CSS-Klassen ersetzt – die Legende zeigt jetzt die Zustandsfarben der
  Schreibtische (frei/teilweise belegt/belegt/fester Arbeitsplatz); die CSP bleibt strikt.
- **Editor:** Die **Gangbreite** lässt sich per Maus ändern (Griff an der Gangkante
  in der Mitte jedes Segments), zusätzlich weiterhin über die Eigenschaften.
- **Editor:** Größenänderungen **verschieben rotierte Objekte nicht mehr** (z. B.
  gedrehte Wände): Die obere linke Ecke bleibt als Anker an Ort und Stelle.
- **Editor:** **„Abzweig ab gewähltem Eckpunkt"** beginnt jetzt exakt am gewählten
  Eckpunkt und zweigt senkrecht vom Gang ab (vorher konnte der neue Abschnitt
  deckungsgleich im bestehenden Gang liegen und wirkte wie ein loses Element).
  Ohne gewählten Eckpunkt erscheint ein erklärender Hinweis.

### Geändert
- **Editor:** „Rückgängig", „Speichern" und der neue Knopf **„Verwerfen und zurück
  zur Bereichsliste"** stehen jetzt in einer eigenen Leiste direkt oberhalb der
  Zeichenfläche (unter dem Erklärtext), getrennt von der Objektpalette. „Verwerfen"
  verwirft alle ungespeicherten Änderungen nach Rückfrage.

## Version 0.4 (04.07.2026)

### Geändert
- **Meine Buchungen:** Die bisherige Spalte „Raum" (sie zeigte den Bereich) heißt jetzt
  **„Bereich"**. Neu ist eine Spalte **„Raum"**, die das Zimmer anzeigt, in dem der
  gebuchte Schreibtisch steht (Raumnummer, ersatzweise Beschriftung). Auch die
  „Meine Reservierungen"-Liste auf der Startseite nennt jetzt das Zimmer statt des
  Bereichs.

### Behoben
- **Raumnummern-Autocomplete (Anwesenheit):** Bei Bestandsdatenbanken aus Versionen vor
  0.2 hatten die vom Seed angelegten Zimmer keine Raumnummern – die Vorschlagsliste war
  daher leer. Das Datenbank-Upgrade 0.3 → 0.4 trägt die Raumnummern automatisch aus der
  Zimmer-Beschriftung nach („Zimmer G1.01" → Raumnummer „G1.01"); von Hand gepflegte
  Zimmer bleiben unberührt. Ist die Liste leer, zeigt das Feld nun einen erklärenden
  Hinweis statt gar nichts.
- Der Migrationsmechanismus unterstützt jetzt auch **Daten-Migrationen** (Python-Schritte)
  zusätzlich zu SQL-Statements.

## Version 0.3 (04.07.2026)

### Behoben
- **Anwesenheit:** Es wird nur noch die passende Schaltfläche gezeigt (Ursache war eine
  CSS-Regel, die `[hidden]` bei Buttons überschrieb – global behoben). Der Zeitpunkt
  („seit") wird weder angezeigt noch erfasst. Das Raumnummern-Feld hat eine echte
  Autocomplete-Liste (Klick zeigt alle Räume, Tippen filtert), ist kompakter; die
  Hinweistexte wurden entfernt.
- Buchungsplan lässt sich mit der Maus **verschieben** (Hand-Cursor); Tische bleiben
  klickbar. Zoom per Mausrad und Schaltflächen.
- Statische Dateien werden dank `Cache-Control: no-cache` nach Updates zuverlässig neu
  geladen.

### Geändert
- **Freie Zimmer / Liste alle Zimmer:** „Zum Raumplan" zentriert das jeweilige Zimmer;
  beide Listen haben die Schaltflächen **„Details / Buchen"** und **„Zum Raumplan"**.
  „Liste" heißt jetzt „Liste alle Zimmer".
- **Filter:** „Höhenverstellbar" → „Schreibtisch höhenverstellbar"; „Anzahl Bildschirme"
  ist jetzt eine Checkbox **„Mindestens zwei Bildschirme"**.
- **Meine Reservierungen** (Startseite) zeigen, für wen gebucht wurde.
- Admin-Übersicht: „Aktive Räume" → **„Aktive Bereiche"**.
- **Raumeditor:** „Gang" → **„Gangabschnitt"**; Gangabschnitte lassen sich an **beiden
  Enden** anfügen und über **Abzweige** verzweigen (mehrere Gangabschnitte an einem
  Punkt); Länge/Form per Eckgriffe ziehbar.
- Der Bereichsparameter **„Beamer" wurde entfernt** – Beamer ist eine Eigenschaft der
  Zimmer. *Datenbank-Upgrade 0.2 → 0.3 entfernt den Parameter automatisch.*
- Benutzeranlage: E-Mail-Feld ohne Zusatztext, mit **Formatprüfung** (nur bei nicht-leerer
  Eingabe); Passwort-Hinweis auf „(mind. 10 Zeichen)" gekürzt.

## Version 0.2 (03.07.2026)

### Geändert
- **AD/LDAP:** Statt „UID/Benutzername" gibt es nun die Attribute **UUID/GUID** und
  **User Principal Name (UPN)**. Die eindeutige Zuordnung eines Nutzers erfolgt über die
  **UUID/GUID** (stabil auch bei Umbenennung); der UPN dient als Anmeldename.
  *Datenbank-Upgrade 0.1 → 0.2 fügt die Spalten `users.ldap_uuid` und `users.upn`
  automatisch hinzu.*
- **Raumnummern** gehören jetzt an **Zimmer** (im grafischen Editor je Zimmer eingebbar
  und im Plan angezeigt), nicht mehr an Gänge. Gänge/Bereiche haben nur noch eine
  **Kennung** (Kürzel).
- **Voreingestellte Objektmaße:** In der Administration lassen sich für **alle**
  einfügbaren Objekttypen Default-Maße (Länge × Breite) festlegen; beim Einfügen im
  Editor werden diese angewendet. Eigener Menüpunkt **„Objekt-Maße"** mit
  Zurücksetzen-Funktion.

### Neu / Verbessert
- **Anwesenheitsbuchung:** Raumnummern-Feld mit **Autocomplete** (vorhandene
  Raumnummern); nicht existierende Raumnummern werden mit Fehlermeldung abgelehnt.
  Es wird nur die passende Schaltfläche angezeigt (anwesend buchen nur im Zustand
  abwesend und umgekehrt). Menüpunkt „Räume" heißt jetzt „Bereiche".
- **Trapezförmige Zimmer:** Zimmerecken lassen sich mit Eckgriffen ziehen (Snap auf
  90°-Winkel sowie an Wände anderer Zimmer und Gangkanten); m²-Anzeige und
  Platzierungsregeln berücksichtigen die Polygonform; „In Rechteckform umwandeln"
  stellt das Rechteck wieder her.
- Editor lässt sich auf freier Fläche auch mit der **linken Maustaste ziehen** (Pan);
  über freier Fläche erscheint ein **Hand-Cursor**.
- Gänge bilden an Ecken jetzt einen **Winkel** statt eines Bogens (bis an die Wand ins Eck).
- Default-Auslieferung: **keine Spinde** mehr auf den Gängen.

## Version 0.1 (03.07.2026) – Erstveröffentlichung

Erster versionierter Stand mit vollem Funktionsumfang:

### Buchung
- Interaktiver, zoombarer Raumplan (SVG) mit Zimmern entlang der Flure;
  Listenansicht und filterbare Liste „Freie Zimmer" (Ausstattung, Beamer)
- Buchung tage- oder stundenweise; Buchung für Dritte (AD-Nutzer oder Externe);
  „Meine Buchungen" mit Stornierung; Standard-Buchungshorizont 4 Wochen (konfigurierbar)
- Kalender: Vorauswahl des nächsten Arbeitstags (Mo–Fr); Anzeige bundesweiter und
  bayerischer Feiertage inkl. Mariä Himmelfahrt und Augsburger Friedensfest
- Besprechungstische (buchbar ein/aus); feste Arbeitsplätze (dauerhafte Zuweisung
  an lokale/AD-Nutzer, von der freien Buchung ausgenommen)

### Startseite & Anwesenheit
- Heutige Reservierungen mit Freigeben-Funktion
- Anwesenheitsliste mit An-/Abwesend-Buchung (optionale Raumnummer);
  nur aktueller Zustand, nächtliche Leerung (Privacy by default)
- Optionale automatische Anwesenheitsanzeige je Buchung (Default aus, Uhrzeit
  wählbar, Standard 8 Uhr)

### Gebäudestruktur & grafischer Editor
- Standorte (optional mit Adresse) → sortierbare Stockwerke → sortierbare Gänge
- Editor mit freier Grundfläche (Auto-Größe), Mausrad-Zoom, Pan (mittlere Maustaste),
  Drag & Drop, Rotations-/Größen-Griffen, Undo (Strg+Z), Entf-Taste
- Zimmer mit ziehbaren Wänden (Snap-in), Wandmaße in Metern, Beamer-Kennzeichnung,
  abschaltbare Raumgrößen-Anzeige (m², Default an); Flure auch ums Eck
- Objekte: Schreibtische, Besprechungstische, Schränke, Spinde, Büromittelschränke,
  Kopierer, Server, Treppenhäuser, Türen, Fenster, Feuerlöscher, Defibrillator,
  Erste-Hilfe-Koffer, Beschriftungen – Farben und Default-Maße konfigurierbar
- Platzierungsregeln: Tische nur in Zimmern, keine Überlappung von Einrichtung
- Raumkonfiguration als JSON exportier-/importierbar

### Verwaltung
- Rollen-/Rechtekonzept mit AD-Gruppen-Mapping; lokale Konten und Active Directory
  (LDAP, konfigurierbare Attribute für UID, Vor-/Nachname, Anzeigename, E-Mail);
  Kerberos-SSO; Passwort-vergessen per E-Mail; erzwungener Passwortwechsel
- Mailserver mit Client-Zertifikat; konfigurierbare Erinnerungsmails
- Einstellungen als JSON exportier-/importierbar; Anwendungsname konfigurierbar
- Fehlermeldungen mit Screenshots und Status-Workflow; Featurewünsche mit 👍-Voting
- Rollenbasierte In-App-Hilfe (Benutzerhandbuch für alle, Adminhandbuch und
  Featureübersicht für Admins, Entwicklungsdokumente nur für Volladministratoren)

### Betrieb & Sicherheit
- Drei Docker-Container (Frontend nginx, Backend FastAPI, PostgreSQL);
  persistente Daten und Logs als Bind-Mounts unter `./data/`
- Privacy & Security by Default: Argon2-Hashes, serverseitige Sessions,
  CSRF-Schutz, strikte CSP, Brute-Force-Sperre, kein Anwesenheitsverlauf
- Abhängigkeiten werden bei jedem Image-Build aktualisiert
- Versionierter Datenbank-Upgradepfad (Tabelle `schema_info`)
- Barrierefreiheit nach BITV 2.0 / WCAG 2.1 AA

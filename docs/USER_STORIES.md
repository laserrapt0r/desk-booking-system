# User Stories – „Shared-Desk-Buchung"

**Stand:** Version 0.29.0 (Dezember 2026)

Rollen: **Besucher** (nicht angemeldet), **Benutzer** (angemeldet, lokal oder AD),
**Buchungsverwalter** (darf für Dritte buchen), **Administrator**.

Jede Story hat Akzeptanzkriterien (AK). Priorität: M = Muss, S = Soll.

---

## Epic 1: Authentifizierung & Konten

**US-101 (M)** – Als *Besucher* möchte ich mich mit meinem **lokalen Konto** (Benutzername/Passwort) anmelden, um das System zu nutzen.
- AK1: Falsche Zugangsdaten führen zu einer neutralen Fehlermeldung (kein User-Enumeration-Hinweis).
- AK2: Passwörter werden ausschließlich als sicherer Hash (Argon2) gespeichert.
- AK3: Nach Login wird die Session-ID erneuert (Session-Fixation-Schutz).

**US-102 (M)** – Als *Besucher* mit AD-Konto möchte ich mich mit meinen **Windows-Zugangsdaten (LDAP)** anmelden, ohne ein separates Konto zu benötigen.
- AK1: Authentifizierung erfolgt per Bind gegen den konfigurierten LDAP-Server.
- AK2: Anzeigename und E-Mail werden aus dem AD übernommen.
- AK3: AD-Gruppenmitgliedschaften werden beim Login eingelesen und auf Rollen abgebildet.

**US-103 (S)** – Als *Windows-Benutzer* möchte ich per **SSO (Kerberos)** ohne Passworteingabe angemeldet werden.
- AK1: Bei aktiviertem SSO führt „Windows-Anmeldung" den SPNEGO-Handshake durch.
- AK2: Schlägt SSO fehl, steht der normale Login weiterhin zur Verfügung.

**US-104 (M)** – Als *Benutzer* möchte ich meinen **Namen im System angezeigt** bekommen, damit ich sehe, als wer ich angemeldet bin.

**US-105 (M)** – Als *Benutzer* möchte ich mich **abmelden** können; die Session wird serverseitig invalidiert.

---

## Epic 2: Rollen & Rechte (Administration)

**US-201 (M)** – Als *Administrator* möchte ich **Rollen mit granularen Berechtigungen** anlegen, bearbeiten und löschen (z. B. „buchen", „für Dritte buchen", „Räume verwalten", „Administration").
- AK1: Berechtigungen werden serverseitig bei jeder Aktion geprüft.

**US-202 (M)** – Als *Administrator* möchte ich **lokalen Benutzern Rollen zuweisen**.

**US-203 (M)** – Als *Administrator* möchte ich **AD-Gruppen auf Rollen mappen**, damit AD-Benutzer ihre Rechte automatisch über Gruppenmitgliedschaften erhalten.
- AK1: Mapping wird bei jedem LDAP-Login neu ausgewertet.

**US-204 (M)** – Als *Administrator* möchte ich **lokale Benutzer anlegen, deaktivieren und Passwörter zurücksetzen**.

---

## Epic 3: LDAP-/SSO-Konfiguration (Administration)

**US-301 (M)** – Als *Administrator* möchte ich die **LDAP-Anbindung in der Adminoberfläche konfigurieren** (Server, Port, LDAPS/StartTLS, Bind-DN + Passwort, Basis-DN, Benutzerfilter, Attribut-Mapping), ohne die Anwendung neu zu starten.
- AK1: Eine **„Verbindung testen"**-Funktion prüft die Konfiguration und meldet das Ergebnis.

**US-302 (S)** – Als *Administrator* möchte ich **Kerberos-SSO konfigurieren** (aktivieren, Service-Principal, Keytab-Upload).

---

## Epic 4: Räume & grafischer Editor (Administration)

**US-401 (M)** – Als *Administrator* möchte ich **Gänge/Bereiche mit Name und Raumnummer** anlegen, bearbeiten und löschen.

**US-402 (M)** – Als *Administrator* möchte ich das **Aussehen eines Gangs im grafischen Editor** gestalten: Zimmer, Schreibtische, Wände, Flure, Türen, Fenster, Treppenhäuser und Beschriftungen platzieren, verschieben, drehen und löschen.
- AK1: Änderungen werden erst durch „Speichern" wirksam.
- AK2: Der Editor ist mit der Maus bedienbar; Positionen/Größen sind zusätzlich numerisch editierbar (Barrierefreiheit).
- AK3: Ein Gang zeigt in der Mitte einen Flur; an den Seiten liegen Zimmer (nicht überall müssen Zimmer sein).

**US-407 (M)** – Als *Administrator* möchte ich **Zimmer anhand von Maßen gestalten** (Wandlängen in Metern) und **Wände durch Ziehen der Linie** anpassen.
- AK1: Beim Ziehen rasten Wände am Raster (10 cm) und an Kanten benachbarter Zimmer ein (Snap-in).
- AK2: Die Maße sind zusätzlich exakt numerisch (in Metern) einstellbar.

**US-408 (M)** – Als *Administrator* möchte ich **Flure (Gänge) ums Eck führen** können sowie **Treppenhäuser und Türen einzeichnen**.
- AK1: Der Flur ist eine Polylinie mit per Maus verschiebbaren Eckpunkten und einstellbarer Breite.
- AK2: Eckpunkte lassen sich hinzufügen und entfernen.

**US-409 (M)** – Als *Administrator* möchte ich Objekte **per Drag & Drop verschieben**, über einen **Rotationsgriff mit der Maus drehen** (jedes drehbare Element, nicht nur über das Eigenschaften-Menü), über einen **Ziehgriff in der Größe ändern** (auch Schränke etc.) und die Ansicht **mit dem Mausrad zoomen** sowie **mit der mittleren Maustaste verschieben**.
- AK1: Rotation rastet in 15°-Schritten ein; Verschieben rastet am 10-cm-Raster ein.
- AK2: Zoom zusätzlich über Schaltflächen (+/−/Einpassen).

**US-412 (M)** – Als *Administrator* möchte ich das ausgewählte Objekt mit der **Entf-Taste löschen** und Änderungen über eine **Undo-Funktion** (Strg+Z oder Schaltfläche) **rückgängig machen**.

**US-413 (M)** – Als *Administrator* möchte ich auf einer **freien Grundfläche in alle Richtungen** (auch nach oben und unten) zeichnen; die dargestellte Fläche **wächst und schrumpft automatisch** mit dem Inhalt.

**US-410 (M)** – Als *Administrator* möchte ich, dass **Schreibtische nur innerhalb von Zimmern** platziert werden können und sich **Einrichtungsobjekte nicht überlappen**, damit die Pläne konsistent bleiben.
- AK1: Ungültige Positionen werden im Editor rot markiert und beim Loslassen zurückgesetzt.
- AK2: Der Server lehnt ungültige Layouts beim Speichern mit verständlicher Fehlermeldung ab.

**US-411 (S)** – Als *Administrator* möchte ich **Default-Maße (Länge/Breite)** für neue Objekte (Schreibtisch, Schrank, Zimmer) in der Administration festlegen.

**US-403 (M)** – Als *Administrator* möchte ich die **Raumkonfiguration als JSON exportieren und importieren**, um Layouts zu sichern oder zu übertragen.
- AK1: Export enthält Räume, Elemente, Schreibtische und deren Parameter.
- AK2: Import validiert das JSON und meldet Fehler verständlich.

**US-404 (M)** – Als *Administrator* möchte ich, dass **bei Erstinbetriebnahme zwei Gänge („Gang 1", „Gang 2") vorkonfiguriert** sind, die ich im grafischen Editor weiterbearbeiten kann.
- AK1: Jeder Gang enthält im Default **14 Zimmer** (je 7 gegenüberliegend entlang des Flurs).
- AK2: Es gibt Zimmer mit **zwei und mit vier Schreibtischen**; die Tische sind **links und rechts gegenüber voneinander** angeordnet.
- AK3: Am Flur stehen Spind-Schränke.

**US-406 (M)** – Als *Administrator* möchte ich im Editor **Objekte wie Schränke und Schreibtische erstellen und platzieren** und für Objekte **Farben festlegen**, damit der Raumplan die reale Einrichtung widerspiegelt.

**US-405 (M)** – Als *Administrator* möchte ich einen **Parameterkatalog** (z. B. „Anzahl Bildschirme", „Dockingstation") pflegen (hinzufügen, löschen) und Werte je Raum/Schreibtisch setzen.

---

## Epic 5: Buchung (Benutzer)

**US-501 (M)** – Als *Benutzer* möchte ich auf einem **interaktiven Raumplan** freie und belegte Schreibtische für einen gewählten Zeitraum sehen und einen Schreibtisch **buchen** – wahlweise **ganztägig oder stundenweise**.
- AK1: Belegte Tische sind visuell und per Text (Screenreader) unterscheidbar.
- AK2: Doppelbuchungen werden serverseitig verhindert.
- AK3: Es kann höchstens bis zum konfigurierten Buchungshorizont gebucht werden.

**US-502 (M)** – Als *Benutzer* möchte ich Schreibtische alternativ in einer **Listenansicht** (mit Ausstattungsparametern) sehen und buchen (Barrierefreiheit, Mobilnutzung).

**US-503 (M)** – Als *Benutzer* möchte ich unter **„Meine Buchungen"** meine kommenden (und optional vergangenen) Buchungen sehen und **stornieren** können.

**US-504 (M)** – Als *Benutzer* möchte ich – falls vom Administrator freigegeben – **sehen, wer** einen Schreibtisch gebucht hat, um Kollegen zu finden.

**US-505 (S)** – Als *Benutzer* möchte ich – falls freigegeben – **in die Vergangenheit schauen**, um nachzuvollziehen, wer wann gebucht hatte.

**US-506 (M)** – Als *Buchungsverwalter* möchte ich **für andere Personen buchen**: für AD-Benutzer (per Suche) und für **Externe mit frei eingegebenem Namen**.
- AK1: Die Buchung weist den abweichenden Nutzer und den Buchenden aus.

**US-507 (M)** – Als *Benutzer* möchte ich die Buchungsoberfläche **am Smartphone (iOS-Safari) und Desktop** gleichermaßen nutzen können.

**US-508 (M)** – Als *Benutzer* möchte ich eine **Liste freier Zimmer für einen bestimmten Tag** sehen und sie **nach Eigenschaften filtern** (z. B. höhenverstellbar, mindestens zwei Monitore), um schnell einen passenden Platz zu finden.
- AK1: Filter werden dynamisch aus dem Parameterkatalog aufgebaut (Zahl = Mindestwert, Ja/Nein = Merkmal vorhanden, Text = exakter Wert).
- AK2: Aus der Liste kann direkt zum Raumplan des Bereichs gewechselt werden.

**US-509 (M)** – Als *Benutzer* möchte ich im Raumplan **die Monitore auf den Tischen sehen** und am **↕-Icon erkennen, ob ein Tisch höhenverstellbar** ist, um die Ausstattung auf einen Blick zu erfassen.
- AK1: Die Informationen sind auch als Text verfügbar (Listenansicht, aria-Labels).

**US-510 (M)** – Als *Benutzer* möchte ich den Raumplan **zoomen** können (Schaltflächen und Strg + Mausrad), um auch große Grundrisse bequem zu betrachten.

---

## Epic 6: Buchungseinstellungen (Administration)

**US-601 (M)** – Als *Administrator* möchte ich den **Buchungshorizont** (Tage im Voraus) festlegen.

**US-602 (M)** – Als *Administrator* möchte ich festlegen, ob **Buchernamen angezeigt** werden.

**US-603 (M)** – Als *Administrator* möchte ich die **Vergangenheitsansicht aktivieren/deaktivieren**.

**US-604 (M)** – Als *Administrator* möchte ich festlegen, ob **stundenweise, tageweise oder beides** buchbar ist, inkl. Buchungszeitfenster (z. B. 06–20 Uhr).

---

## Epic 7: E-Mail & Erinnerungen (Administration)

**US-701 (M)** – Als *Administrator* möchte ich einen **Mailserver konfigurieren** (Host, Port, Verschlüsselung, Absender, Login), inklusive optionalem **Client-Zertifikat** zur Authentifizierung.
- AK1: Eine Testmail-Funktion prüft die Konfiguration.

**US-702 (M)** – Als *Administrator* möchte ich **Erinnerungsmails aktivieren und den Vorlauf konfigurieren** (z. B. 24 h vor Buchungsbeginn).
- AK1: Erinnerungen werden nur einmal je Buchung versendet.

**US-703 (S)** – Als *Benutzer* möchte ich bei bevorstehender Buchung eine **Erinnerungsmail** erhalten (sofern aktiviert und E-Mail bekannt).

---

## Epic 8: Hilfe & Barrierefreiheit

**US-801 (M)** – Als *Benutzer* möchte ich eine **Anleitung** direkt im System über einen **Markdown-Viewer** lesen können.
- AK1: **Rollenbasiert:** Nicht-Administratoren sehen ausschließlich das **Benutzerhandbuch** (normale Benutzung); Administratoren zusätzlich das **Adminhandbuch**, das nur Funktionen innerhalb der Anwendung erklärt.
- AK2: Technische Betriebsinhalte (z. B. Docker-Befehle, initiales Adminpasswort) erscheinen **nicht** in der Anwendung, sondern nur in der Betriebsdokumentation des Repositories (`docs/BETRIEB.md`).

**US-802 (M)** – Als *Benutzer mit Einschränkungen* möchte ich das System **per Tastatur und Screenreader** bedienen können (BITV 2.0/WCAG 2.1 AA: Kontraste, Fokus, ARIA, semantisches HTML, Formular-Labels).

---

## Epic 10: Gebäudestruktur (Standorte & Stockwerke)

**US-1001 (M)** – Als *Administrator* möchte ich **mehrere Standorte** (optional mit Adresse, Standardname „Standort") anlegen und sortieren.

**US-1002 (M)** – Als *Administrator* möchte ich je Standort **Stockwerke mit frei wählbaren Namen** (Standardname „Stockwerk") anlegen, umbenennen und **in der Reihenfolge sortieren**.

**US-1003 (M)** – Als *Administrator* möchte ich **Gänge Stockwerken zuordnen** und ihre **Reihenfolge** festlegen; die Buchungsansicht gruppiert die Bereiche entsprechend.

## Epic 11: Anwesenheit (Privacy by default)

**US-1101 (M)** – Als *Benutzer* möchte ich mich auf der Startseite mit einem Klick **anwesend oder abwesend buchen** (optional mit Raumnummer) und die **Anwesenheitsliste** aller eingebuchten Personen sehen.
- AK1: Es wird nur der **aktuelle Zustand** gespeichert – kein Verlauf.
- AK2: Auch Personen mit festen Arbeitsplätzen können sich ein-/ausbuchen.
- AK3: Das Raumnummern-Feld bietet **Autocomplete** mit den vorhandenen Raumnummern; eine **nicht existierende Raumnummer wird mit Fehlermeldung abgelehnt** (leeres Feld bleibt zulässig).
- AK4: Es wird nur die jeweils **sinnvolle Schaltfläche** angezeigt: „Als anwesend buchen" nur im Zustand abwesend, „Als abwesend buchen" nur im Zustand anwesend.

**US-1102 (M)** – Als *Benutzer* möchte ich bei einer Buchung **optional** wählen, dass ich am Buchungstag **automatisch als anwesend** angezeigt werde, ab einer einstellbaren **Uhrzeit (Default 8:00)**.
- AK1: Die Option ist **standardmäßig aus** (Privacy by default).
- AK2: Automatisch gesetzte Anwesenheit wird **spätestens am Tagesende** zurückgesetzt.

**US-1103 (M)** – Als *Benutzer* möchte ich auf der Startseite meine **heutigen Reservierungen** sehen (Raumnummer, von–bis) und sie bei Bedarf **freigeben**.

## Epic 12: Konten, Passwörter & Attribute

**US-1201 (M)** – Als *lokaler Benutzer* möchte ich über **„Passwort vergessen"** einen Reset-Link an meine hinterlegte E-Mail-Adresse erhalten und ein neues Passwort setzen.
- AK1: Die Antwort verrät nicht, ob ein Konto existiert; der Link ist 2 Stunden gültig und einmalig nutzbar.

**US-1202 (M)** – Als *Administrator* möchte ich beim Setzen eines Passworts anhaken, dass es **beim nächsten Login geändert werden muss**; der Benutzer wird dann bis zur Änderung auf die Passwort-Ändern-Seite geleitet.

**US-1203 (M)** – Als *Administrator* möchte ich die **LDAP-Attributnamen für Vorname, Nachname, Anzeigename, UID und E-Mail** in der Oberfläche konfigurieren.

## Epic 13: Ausstattung, feste Plätze & Kalender

**US-1301 (M)** – Als *Administrator* möchte ich **Besprechungstische** hinzufügen und festlegen, ob sie **buchbar** sind, sowie je Zimmer angeben, ob ein **Beamer** vorhanden ist.

**US-1302 (M)** – Als *Administrator* möchte ich **Kopierer, Büromittelschränke, Server** sowie **Feuerlöscher, Defibrillator und Erste-Hilfe-Koffer** (mit Icons) im Plan platzieren.

**US-1303 (M)** – Als *Administrator* möchte ich einen Schreibtisch einem **lokalen oder AD-Benutzer dauerhaft fest zuweisen** (fester Arbeitsplatz).
- AK1: Feste Plätze sind von der freien Buchung ausgenommen und im Plan gekennzeichnet.

**US-1304 (M)** – Als *Administrator* möchte ich beim **Löschen eines Schreibtischs** gewarnt werden, wenn heutige/zukünftige Buchungen existieren, und muss **zustimmen**; mit dem Tisch werden **alle verbundenen Buchungen gelöscht**.

**US-1305 (M)** – Als *Benutzer* möchte ich im Buchungskalender die von der Administration ausgewählten **gesetzlichen Feiertage** angezeigt bekommen, aber an jedem Tag buchen können; vorausgewählt ist der **nächste Arbeitstag (Mo–Fr)**.

**US-1306 (M)** – Als *Betreiber* möchte ich, dass Buchungen standardmäßig **höchstens 4 Wochen** im Voraus möglich sind (konfigurierbar).

**US-1307 (M)** – Als *Administrator* möchte ich je Standort **Land, Region und Zeitzone** festlegen, damit Feiertage, „heute“ und Uhrzeiten vor Ort stimmen.
- AK1: Buchungen gelten in der Ortszeit des Standorts; ein Hinweis nennt sie, wenn die Uhr des Browsers anders geht.
- AK2: Beim Ändern der Zeitzone behalten vorhandene Buchungen ihre Uhrzeit.

## Epic 14: Feedback & Betrieb

**US-1401 (M)** – Als *Benutzer* möchte ich **Fehler melden** (Beschreibung, Schritte zum Nachvollziehen, **Screenshots als Anhang**) und den Status meiner Meldungen sehen.

**US-1402 (M)** – Als *Administrator* möchte ich Fehlermeldungen einsehen und den **Status ändern** (neu, in Bearbeitung, behoben).

**US-1403 (M)** – Als *Benutzer* möchte ich **Featurewünsche** einbringen und mit **👍 abstimmen** (eine Stimme je Wunsch, zurücknehmbar); die Liste ist nach Stimmen sortiert. Die Funktion ist standardmäßig aus und wird je Rolle freigeschaltet (seit 0.28.0).

**US-1404 (M)** – Als *Administrator* möchte ich Wünsche als **umgesetzt markieren** (grün, ganz unten einsortiert) oder **löschen**.

**US-1405 (M)** – Als *Administrator* möchte ich die **Einstellungen als JSON exportieren und importieren** und den **Anwendungsnamen** konfigurieren.

**US-1406 (S)** – Als *Betreiber* möchte ich, dass beim **Image-Build** die Abhängigkeiten aktualisiert werden.

**US-1407 (M)** – Als *Betreiber* möchte ich eine **versionierte Anwendung** (Startversion 0.1) mit **Changelog**; beim Start passt ein **automatischer Upgradepfad** die Datenbank von jeder älteren Version an, ohne dass Funktionen kaputt gehen.

**US-1408 (M)** – Als *Administrator* möchte ich je Zimmer einstellen, ob die **Raumgröße in m²** im Plan angezeigt wird (Default: ja).

**US-1409 (M)** – Als *Betreiber* möchte ich, dass **Entwicklungsdokumente** (Anforderungen, User Stories, Quellcode-Referenz) im md-Viewer **nur Volladministratoren** sehen – nicht normale Benutzer und nicht Fachadmins; das **Adminhandbuch** sehen nur Admins.

## Epic 15: Version 0.2

**US-1501 (M)** – Als *Administrator* möchte ich die AD-Anbindung über **UUID/GUID** (eindeutige Zuordnung) und **UPN** konfigurieren; ein Nutzer wird auch bei Umbenennung eindeutig über die UUID wiedererkannt.

**US-1502 (M)** – Als *Administrator* möchte ich **Raumnummern je Zimmer** im grafischen Editor vergeben (nicht am Gang); die Raumnummer erscheint im Plan und in der Liste „Freie Zimmer".

**US-1503 (M)** – Als *Administrator* möchte ich **für alle Objekttypen Default-Maße** (Länge × Breite) festlegen, die beim Einfügen angewendet werden.

**US-1504 (M)** – Als *Administrator* möchte ich den Editor auf freier Fläche auch **mit der linken Maustaste ziehen** (Hand-Cursor signalisiert dies) und dass **Gänge an Ecken einen Winkel** bilden.

**US-1505 (M)** – Als *Administrator* möchte ich Zimmer auch **trapezförmig** gestalten: Ich ziehe die **Ecken** eines Zimmers mit der Maus; die Ecken **rasten auf 90°-Winkel** ein und die Wände **rasten an anderen Wänden und am Gang** ein.
- AK1: Beim ersten Eckzug wird ein Rechteck-Zimmer automatisch zur freien Form; „In Rechteckform umwandeln" stellt das Rechteck wieder her.
- AK2: Die Platzierungsregel („Tische nur im Zimmer") und die m²-Anzeige berücksichtigen die Polygonform.

## Epic 16: Version 0.3 (Korrekturen & Verfeinerungen)

**US-1601 (M)** – Als *Benutzer* möchte ich mich an-/abwesend buchen, ohne dass ein Zeitpunkt erfasst oder angezeigt wird; es erscheint jeweils nur die sinnvolle Schaltfläche.

**US-1602 (M)** – Als *Benutzer* möchte ich beim Buchen der Anwesenheit im Raumnummern-Feld bei Klick die **vollständige Raumliste** sehen und beim Tippen eine **gefilterte** Liste.

**US-1603 (M)** – Als *Benutzer* möchte ich den **Buchungsplan mit der Maus verschieben** (Hand-Cursor); Schreibtische bleiben klickbar. „Zum Raumplan" **zentriert das Zimmer**.

**US-1604 (M)** – Als *Benutzer* möchte ich in „Liste alle Zimmer" und „Freie Zimmer" jeweils **„Details / Buchen"** und **„Zum Raumplan"**; in „Meine Reservierungen" sehe ich, **für wen** gebucht wurde.

**US-1605 (M)** – Als *Benutzer* möchte ich nach **„Schreibtisch höhenverstellbar"** und **„Mindestens zwei Bildschirme"** (Checkbox) filtern.

**US-1606 (M)** – Als *Administrator* möchte ich **Gangabschnitte** an beiden Enden anfügen und **verzweigen**; „Beamer" ist nur eine Zimmer-Eigenschaft; die E-Mail bei der Benutzeranlage wird bei Eingabe auf ein gültiges Format geprüft.

## Epic 17: Version 0.5 (Admin-Buchungsübersicht & Editor-Verfeinerungen)

**US-1701 (M)** – Als *Administrator* möchte ich unter „Administration → Buchungen" **alle Buchungen aller Personen** sehen, die **Datumsspanne einstellen** und **jede Buchung aufheben** können.
- AK1: Der Rückblick reicht höchstens 30 Tage in die Vergangenheit.
- AK2: Stornierte Buchungen sind als „storniert" gekennzeichnet.

**US-1702 (M)** – Als *Betreiber* möchte ich, dass Buchungen **30 Tage nach ihrem Ende automatisch endgültig gelöscht** werden (Datensparsamkeit).

**US-1703 (M)** – Als *Benutzer* möchte ich den Buchungsplan **von überall in der Zeichnung** aus mit der Maus verschieben (Hand-Cursor); Schreibtische bleiben klickbar. Die **Legende** zeigt die Zustandsfarben der Schreibtische.

**US-1704 (M)** – Als *Administrator* möchte ich im Editor die **Gangbreite per Maus** ändern (Griff an der Gangkante) und dass Größenänderungen **rotierte Objekte nicht verschieben**.

**US-1705 (M)** – Als *Administrator* möchte ich, dass ein **Abzweig am gewählten Eckpunkt beginnt** und senkrecht abgeht, sowie die Knöpfe „Rückgängig", „Speichern" und **„Verwerfen und zurück zur Bereichsliste"** direkt oberhalb der Zeichenfläche.

## Epic 18: Version 0.6 (Gangabschnitte als eigenständige Elemente)

**US-1801 (M)** – Als *Administrator* möchte ich, dass jeder **Gangabschnitt ein eigenes Element** ist, das ich **einzeln löschen, ankoppeln und abkoppeln** kann.
- AK1: „Gangabschnitt anfügen (Anfang/Ende)" erzeugt einen neuen, trennbaren Abschnitt an der geteilten Endkante.
- AK2: „Ankoppeln an nächsten Gangabschnitt" legt die zugewandte Kante bündig an; „Abkoppeln (freistellen)" versetzt den Abschnitt zum freien Verschieben.

**US-1802 (M)** – Als *Administrator* möchte ich die **Breite jedes Gangabschnitts individuell** ändern – per **Kantengriffen, die jede Seite einzeln verschieben** (wie bei Zimmern, nicht symmetrisch in beide Richtungen) sowie exakt in Metern.

**US-1803 (M)** – Als *Administrator* möchte ich Gangabschnitte über **Eckgriffe** auch **trapezförmig** formen und über den **Rotationsgriff drehen** (15°-Raster); die Ecken rasten **magnetisch** an den Ecken anderer Gangabschnitte ein.

**US-1804 (M)** – Als *Benutzer* möchte ich, dass **verbundene Gangabschnitte nahtlos** ineinander übergehen – ohne sichtbare Überlappung und ohne Kerbe mit Freiraum.

## Epic 19: Version 0.7 (Legende, Schreibtisch-Liste, Plan-Tooltip)

**US-1901 (M)** – Als *Benutzer* möchte ich in der **Legende** auch die Plan-Symbole erklärt bekommen: Höhenverstellbar (↕), Beamer, Erste-Hilfe-Koffer, Feuerlöscher und Defibrillator.

**US-1902 (M)** – Als *Benutzer* möchte ich unter **„Liste alle Schreibtische"** alle Schreibtische mit ihrer **Zimmernummer** sehen und die Liste über ein **Suchfeld** filtern (Schreibtisch, Raum, Ausstattung, Status).

**US-1903 (M)** – Als *Benutzer* möchte ich im Raumplan beim **Überfahren eines Schreibtischs** sehen, **wer** ihn am gewählten Tag **in welchem Zeitraum** gebucht hat.
- AK1: Ist „Buchende anzeigen" deaktiviert, erscheint statt des Namens nur „belegt".
- AK2: Feste Arbeitsplätze zeigen die zugewiesene Person.

## Epic 20: Version 0.8 (Buchungsablauf & Feedback-Details)

**US-2001 (M)** – Als *Benutzer* möchte ich in der Buchen-Übersicht **nur das Datum** wählen und die Schreibtische als **grün/gelb/rot/lila** (frei / teilweise / ganztägig belegt / fester Platz) sehen.

**US-2002 (M)** – Als *Benutzer* möchte ich **nach dem Anklicken eines Schreibtischs** im Dialog den Zeitraum wählen: **Ganzer Tag oder Zeitspanne** (Von/Bis); die Buchungen des Tages sehe ich dort zur Orientierung.

**US-2003 (M)** – Als *Benutzer* möchte ich unter „Meine Meldungen" eine **Zeile anklicken** und in einer **aufgleitenden Ansicht** mein eingereichtes Anliegen (Beschreibung, Schritte) lesen.

**US-2004 (S)** – Als *Benutzer* möchte ich in der Legende nur **Symbole sehen, die im angezeigten Bereich vorkommen**.

## Epic 21: Version 0.9 (Schreibtisch-Liste mit Ausstattungsfiltern)

**US-2101 (M)** – Als *Benutzer* möchte ich in **„Liste alle Schreibtische"** über die Checkboxen **„Mindestens zwei Bildschirme"**, **„Dockingstation"** und **„Schreibtisch höhenverstellbar"** nach Ausstattung filtern; die separate Ansicht „Freie Zimmer" entfällt dafür.

**US-2102 (M)** – Als *Benutzer* möchte ich, dass das **Suchfeld** der Liste nur nach **Schreibtisch und Raum** filtert und der Buchungsdialog ohne den Zusatz „(Privacy by default: standardmäßig aus)" auskommt.

**US-2103 (M)** – Als *Benutzer* möchte ich die Schreibtisch-Liste **nach Raum gruppiert** sehen (Gruppenzeile je Raum, Räume aufsteigend nach Raumnummer sortiert), damit zusammengehörige Tische beieinanderstehen.

**US-2104 (S)** – Als *Benutzer* möchte ich das **Erste-Hilfe-Symbol** klar erkennen: ein weißes Kreuz, das den grünen Kreis ausfüllt (im Plan und in der Legende).

**US-2105 (M)** – Als *Administrator* möchte ich im Editor neue Objekte auch per **Kontextmenü (Rechtsklick)** an der Klickstelle hinzufügen; beim Einfügen über die Werkzeugleiste **scrollt die Seite automatisch zur Zeichenfläche** und zentriert auf das Objekt (Zoomstufe bleibt erhalten).

**US-2106 (M)** – Als *Administrator* möchte ich die **Raumnummer** in den Zimmer-Eigenschaften **ganz oben** eingeben; als *Benutzer* möchte ich über den Filter **„Einzelbüro"** nur Schreibtische sehen, die **alleine in einem Zimmer** stehen.

## Epic 22: Version 0.10 (Mouseover für Plan-Objekte)

**US-2201 (M)** – Als *Benutzer* möchte ich im Buchungsplan beim **Hovern über Feuerlöscher, Defi, Erste-Hilfe-Koffer, Kopierer, Server oder Spind-Schrank** ein kleines Mouseover mit dem Objektnamen sehen.

**US-2202 (M)** – Als *Administrator* möchte ich unter **Administration → Objekte** (vorher „Objekt-Maße") je Objekttyp das **Standardverhalten des Mouseovers** festlegen.

**US-2203 (M)** – Als *Administrator* möchte ich im **Editor je Objekt** bestimmen, ob ein Mouseover erscheint (Standard laut „Objekte", Anzeigen oder Nicht anzeigen).

**US-2204 (M)** – Als *Benutzer* möchte ich im Raumplan **keine festen Arbeitsplätze anwählen** können und **ganztägig belegte** Tische nur dann, wenn ich sie selbst gebucht habe oder sie für mich gebucht wurden (um sie zu stornieren).

**US-2205 (M)** – Als *Buchungsverwalter* möchte ich beim Buchen für andere, dass die Fehlermeldung nach der **Benutzerwahl verschwindet** und die **Auto-Anwesenheits-Option** (gilt nur für mich selbst) **ausgeblendet** wird.

## Epic 23: Version 0.11 (Küchen-Objekte, Beamer-Filter, Fehlermeldungs-Kommentare)

**US-2301 (M)** – Als *Administrator* möchte ich im Editor auch **Wasserspender, Küchenzeile, Kaffeemaschine, Kühlschrank und Spülmaschine** platzieren; im Buchungsplan zeigen sie standardmäßig ein Mouseover.
- AK1: Die Küchen-Objekte sind wie andere Einrichtung **drehbar** (Rotationsgriff, 15°-Raster) und in der Größe änderbar.

**US-2302 (M)** – Als *Benutzer* möchte ich in der Schreibtisch-Liste nach **„Beamer im Raum"** filtern.

**US-2303 (M)** – Als *Administrator* möchte ich zu einer **Fehlermeldung Kommentare** hinzufügen (Verlauf mit Zeitstempel); als *meldende Person* sehe ich diese Rückmeldungen unter „Meine Meldungen".

**US-2304 (S)** – Als *Administrator* möchte ich unter „Standorte" die Anzahl der **Bereiche** je Stockwerk sehen (einheitliche Benennung statt „Gänge").

## Epic 24: Version 0.12 (Editor-Entwürfe)

**US-2401 (M)** – Als *Administrator* möchte ich im Editor einen **Entwurf speichern**, der unter „Buchen" **nicht sichtbar** ist, um Umbauten vorzubereiten.

**US-2402 (M)** – Als *Administrator* möchte ich einen Entwurf **veröffentlichen**; erst dann sehen die Nutzer den neuen Stand. Der bisherige „Speichern"-Knopf entfällt.
- AK1: Fehlen im veröffentlichten Stand Tische mit heutigen/zukünftigen Buchungen, erscheint eine **Rückfrage**; nach Bestätigung werden die Tische **inklusive aller Buchungen** gelöscht.
- AK2: „Entwurf speichern" löscht niemals Tische oder Buchungen.

**US-2403 (M)** – Als *Administrator* möchte ich mit **„Letzten Entwurf wiederherstellen"** den zuletzt veröffentlichten Stand zurückholen; Entwurf und aktuelle Bearbeitung werden verworfen.
- AK1: Beim Öffnen des Editors wird ein vorhandener Entwurf automatisch geladen (mit Hinweis).

## Epic 25: Version 0.13 (Webcam, Drehung, freie Zimmerformen)

**US-2501 (M)** – Als *Benutzer* möchte ich sehen und filtern, ob ein Schreibtisch eine **Webcam** hat (Icon am Tisch, Eintrag in der Legende, Filter in der Liste).

**US-2502 (M)** – Als *Administrator* möchte ich Objekte mit den **Pfeiltasten um 0,1 m** verschieben, mit **Shift um 0,01 m** (Feinjustage).

**US-2503 (M)** – Als *Administrator* möchte ich **WC-Piktogramme (Damen/Herren)**, ein **Dusche-Piktogramm** und einen **Aktenvernichter** im Editor platzieren.

**US-2504 (M)** – Als *Administrator* möchte ich die **Ansicht frei drehen** (Schaltflächen, 15°-Schritte) und dass **neue Objekte passend zum Drehwinkel** eingefügt werden, um schräge Gebäudeteile realitätsnah abzubilden.

**US-2505 (M)** – Als *Administrator* möchte ich Zimmern per **Rechtsklick auf eine Wand** neue **Eckpunkte** hinzufügen und sie am Eckgriff wieder entfernen; Zimmer bleiben **immer geschlossen** und die **m²-Anzeige** stimmt weiterhin (auch bei L-Formen).

**US-2506 (M)** – Als *Administrator* möchte ich die **Länge jedes Wandabschnitts** eines Zimmers einzeln in Metern festlegen; die letzte Wand schließt das Zimmer.

**US-2507 (S)** – Als *Benutzer* möchte ich, dass **Gangabschnitte stets unter allen anderen Objekten** liegen.

**US-2508 (M)** – Als *Administrator* möchte ich Zimmer **an den Kanten und Ecken** in der Größe ändern, Objekte **gradgenau drehen** (Shift = 15°-Raster), die **Zimmer-Beschriftung frei verschieben** (sie rotiert mit dem Zimmer) und per **Klick auf eine Wand** deren Länge in einem kleinen Feld direkt am Plan eintragen.

**US-2509 (M)** – Als *Administrator* möchte ich, dass bei **gedrehter Ansicht** Zoom (am Mauszeiger), Tastatur-Verschieben (in Bildschirm-Richtung) und der Auswahlrahmen korrekt funktionieren.

**US-2510 (M)** – Als *Administrator* möchte ich beim **Treppenhaus** statt der Beschriftung einen **Richtungspfeil** sehen und die Richtung (**hinauf/hinab**) einstellen.

**US-2511 (M)** – Als *Administrator* möchte ich, dass eine **Tür oder ein Fenster**, die/das ich auf eine Wand ziehe, automatisch die **Wanddicke** übernimmt und **deckend** auf der Wand liegt (nicht vorne/hinten übersteht); die Position **entlang der Wand** bleibt erhalten. Neue **Wände** sehen aus wie Zimmerwände (Farbe/Dicke).

**US-2512 (M)** – Als *Administrator* möchte ich, dass eine **manuell platzierte Zimmer-Beschriftung** beim Verschieben des Zimmers **mitwandert**.

**US-2513 (M)** – Als *Administrator* möchte ich, dass **Wände und Gangabschnitte bündig aneinandersnappen**, wenn ich sie nahe aneinanderschiebe – auch untereinander, gedreht und an Zimmerwänden –, damit keine sichtbaren Versätze oder Lücken entstehen; auch beim **Ziehen der Gang-Eckpunkte** (Länge/Breite) rasten die Ecken bündig an Wand-Enden und anderen Gangabschnitten ein. Damit das grundsätzlich möglich ist, rasten Objekte auf ein **feines 1-cm-Raster** statt auf 10 cm.

**US-2514 (M)** – Als *Benutzer* möchte ich, dass die **Tooltips im Raumplan** (Belegung eines Schreibtischs, Objektnamen) **nicht vom Bereichsnamen-Tooltip** („Raumplan …") **überblendet** werden.

**US-2515 (M)** – Als *Administrator* möchte ich, dass der **Büromittelschrank** nur dann einen Text zeigt, wenn ich eine **Beschriftung** eingegeben habe, und dass ich die Beschriftungen von **Büromittelschränken und Spinden frei verschieben und drehen** kann.

**US-2516 (M)** – Als *Administrator* möchte ich beim **Drehen** eines Objekts, Gangabschnitts oder einer Beschriftung den **aktuellen Winkel in Grad** klein neben dem Mauszeiger sehen; die Anzeige verschwindet, sobald ich die Maustaste loslasse. Außerdem sollen **Ganglängen** über die Eck- und Kantengriffe **bündig an Zimmerecken und Wänden einrasten** – mit einem Fangradius, der sich dem Zoom anpasst.

**US-2517 (M)** – Als *Administrator* möchte ich, dass Gänge und Wände beim Snapping an der **Wand-Außenkante** (der dem Gang zugewandten Seite) abschließen – nicht an der Wandmitte – und dass bei mehreren Zielen in Reichweite das **nächstgelegene** gewählt wird, damit der Magnet vorhersehbar dorthin snappt, wo ich hinziele. Die Snapping-Szenarien sind durch **automatisierte Browser-Tests** abgesichert.

**US-2518 (M)** – Als *Administrator* möchte ich, dass auch **Zimmer magnetisch snappen**: an **andere Zimmer** so, dass sich die **Wände überlagern** (eine gemeinsame Wand statt doppelter Striche), an **Gangabschnitte** mit dem sichtbaren **Außenrand** des Wandstrichs und an freistehende Wände.

**US-2519 (M)** – Als *Administrator* möchte ich, dass eine **Beschriftung sofort beim Eintippen übernommen** wird und meine Eingabe **nicht verloren geht**, wenn ich danach direkt ein anderes Objekt anklicke.

**US-2520 (M)** – Als *Administrator* möchte ich beim Objekt **Beschriftung** die **Schriftgröße**, **Fett/Kursiv** und die **Schriftfarbe** festlegen können – mit **Standardwerten**, die ich zentral in der Administration unter **„Objekte"** pflege. Platzierte Beschriftungen muss ich **jederzeit wieder anklicken und bearbeiten** können.

**US-2521 (S)** – Als *Administrator* möchte ich die **Objektliste** in der Administration und das **Kontextmenü** im Editor **alphabetisch sortiert** sehen, um Objekte schnell zu finden.

**US-2522 (M)** – Als *Administrator* möchte ich für **Beschriftung, Raumnummer und Fläche eines Zimmers** jeweils **Schriftgröße, Schriftfarbe, Fett und Kursiv** einstellen können – mit Standardwerten, die ich in der Administration unter „Objekte" **direkt in der Zeile „Zimmer (Raum)"** pflege.

**US-2523 (M)** – Als *Administrator* möchte ich das Standard-Schriftbild **auf alle Zimmer eines Bereichs** anwenden können: Bereich aus einer **Liste** wählen, **Sicherheitsabfrage** bestätigen – fertig.

**US-2524 (S)** – Als *Administrator* möchte ich den **Parameterkatalog** direkt beim Objekt **Schreibtisch** unter „Objekte" pflegen, statt auf einer separaten Seite.

**US-2525 (M)** – Als *Administrator* möchte ich **gedrehte Schreibtische** (z. B. in gedrehter Ansicht eingefügt) genauso **dicht nebeneinander** platzieren können wie ungedrehte – die Kollisionsprüfung und der rote Ungültig-Rahmen müssen der **tatsächlichen Drehung** folgen.

**US-2526 (M)** – Als *Benutzer* möchte ich **nicht buchbare Schreibtische** im Raumplan **sehen** (grau markiert, „nicht buchbar"), damit der Plan den Raum vollständig abbildet – buchen kann ich sie selbstverständlich nicht.

**US-2527 (M)** – Als *Administrator* möchte ich **Fluchtweg-Schilder (links/rechts)** als Piktogramme im Editor platzieren; im Buchungsplan zeigen sie **standardmäßig einen Tooltip** mit dem Objektnamen.

**US-2528 (M)** – Als *Administrator* möchte ich Zimmer mit dem Attribut **„Viko-Anlage vorhanden"** kennzeichnen können (Standard: nicht gesetzt) und im Editor die Objekte **Viko-System** und **Tischkicker** platzieren.

**US-2529 (S)** – Als *Administrator* möchte ich, dass der **Kopierer** nur dann einen Text zeigt, wenn ich eine **Beschriftung** eingegeben habe.

**US-2530 (M)** – Als *Administrator* möchte ich mit **Strg+Klick mehrere Objekte gleichzeitig anwählen** und **gemeinsam verschieben** (mit Maus und Tastatur); die Eigenschaften sind währenddessen **ausgegraut**, damit keine mehrdeutigen Änderungen passieren.

**US-2531 (M)** – Als *Administrator* möchte ich bei **Wänden** die **Länge und die Breite getrennt** per Ziehgriff ändern können (ein Griff am Wandende, einer an der Langseite) – der kombinierte Griff verstellte immer beides zugleich.

**US-2532 (M)** – Als *Administrator* möchte ich, dass sich Objekte standardmäßig in **15-Grad-Sprüngen** drehen und nur mit gedrückter **Shift- oder Strg-Taste gradgenau** – so werden Grundrisse ohne Frickelei sauber ausgerichtet.

**US-2533 (M)** – Als *Administrator* möchte ich, dass magnetische Elemente **aufhören magnetisch zu sein, solange ich die Umschalt-Taste gedrückt halte** – erst wenn ich sie loslasse und das Objekt erneut bewege, greift der Magnet wieder. So kann ich Objekte auch bewusst knapp neben einer Snap-Position platzieren.

**US-2534 (M)** – Als *Administrator* möchte ich, dass sich **in der Nähe einer Zimmerecke automatisch ein kleines Fenster öffnet**, in dem ich den **Winkel der Ecke** sehe und **fest vorgeben** kann; über **„Automatisch"** stelle ich den Winkel wieder frei. Feste Winkel sollen auch beim Weiterbearbeiten des Zimmers erhalten bleiben.

**US-2535 (M)** – Als *Betreiber* möchte ich, dass der Backend-Container die **Dateirechte des Datenverzeichnisses beim Start selbst repariert**, damit Uploads und Logs auch dann funktionieren, wenn Docker das Verzeichnis als root angelegt hat – ohne dass ich auf dem Host manuell `chown` ausführen muss.

**US-2536 (M)** – Als *Administrator* möchte ich beim **Größenändern über den Eck-Ziehgriff** mit gedrückter **Umschalt-Taste das Seitenverhältnis beibehalten**, damit Symbole beim Vergrößern nicht verzerren.

**US-2537 (M)** – Als *Administrator* möchte ich die WC-Objekte mit **Piktogrammen** (schwarz auf weißem Grund, abgerundeter Rahmen) sehen – als **saubere Vektorgrafiken** –, sie sollen **WC Herren** und **WC Damen** heißen, und zusätzlich möchte ich ein Objekt **„WC barrierefrei"** (Rollstuhl-Piktogramm) platzieren können.

**US-2538 (M)** – Als *Administrator* möchte ich unter **Buchung & System** **Tageslimits** festlegen: höchstens **1 eigene Buchung** pro Person und Tag (Standard) und höchstens **6 Buchungen für andere Personen** (intern und extern zusammen) pro buchender Person und Tag – damit Schreibtische fair verteilt bleiben und niemand den Plan „leerbucht". 0 bedeutet unbegrenzt.

**US-2539 (M)** – Als *Betreiber* möchte ich, dass die verwendeten **Bibliotheken automatisch auf Supply-Chain-Angriffe untersucht** werden: Builds akzeptieren nur per Hash verifizierte Pakete, CI-Scans (pip-audit, Trivy) laufen bei jedem Push und wöchentlich, und Abhängigkeits-Updates kommen mit Karenzzeit als geprüfte Pull Requests.

**US-2540 (M)** – Als *Benutzer* möchte ich einen Tisch als **Serie** für mehrere Tage buchen und vorher sehen, welche Termine entfallen. Als *Administrator* möchte ich das **je Rolle abschalten** können.

**US-2541 (S)** – Als *Benutzer* möchte ich meine Buchungen in meinem **Kalenderprogramm** sehen, ohne sie abzutippen.

**US-2542 (S)** – Als *Administrator* möchte ich die **Auslastung** der Bereiche sehen, ohne Personen auszuwerten.

**US-2543 (M)** – Als *Administrator* möchte ich Tische im Editor leicht **auf gleiche Höhe** bringen, gleichmäßig verteilen und in der Drehung angleichen, auch in schräg stehenden Räumen.

**US-2544 (M)** – Als *Administrator* möchte ich die **Sprache über die Rolle vorgeben**. Ohne Vorgabe gilt die Browsersprache, und Benutzer wählen selbst.

**US-2545 (M)** – Als *Administrator* möchte ich Zimmer samt Inhalt **duplizieren, kopieren und drehen**, um gleichartige Räume nicht mehrfach zu zeichnen.

**US-2546 (M)** – Als *Administrator* möchte ich festlegen, **wer die Anwesenheitsliste sieht** (alle, nur berechtigte Rollen, niemand). Als *Benutzer* möchte ich vor dem Eintragen wissen, wer meine Angabe sieht.

**US-2547 (M)** – Als *Betreiber* möchte ich auf dem Server einen **Notzugang** haben, falls sich kein Administrator mehr anmelden kann.

**US-2548 (M)** – Als *Administrator* möchte ich den **Raumeditor vollständig per Tastatur** bedienen und Pläne ohne Ziehen verschieben.

**US-2549 (M)** – Als *Administrator* möchte ich **Featurewünsche je Rolle freischalten**; ohne Freischaltung sind sie ausgeblendet.

**US-2550 (M)** – Als *Administrator* möchte ich **eigene Objektarten** mit Bild, Maßen und Mouseover anlegen und im Editor wie die mitgelieferten verwenden.

**US-2551 (M)** – Als *Administrator* möchte ich unser **Logo** links oder rechts oben zeigen und **Impressum und Datenschutzerklärung** in der Fußzeile verlinken oder als Text hinterlegen.

**US-2552 (S)** – Als *Betreiber* möchte ich hochgeladene Bilder von einem **Virenscanner** prüfen lassen.

## Epic 9: Sicherheit (Querschnitt)

**US-901 (M)** – Als *Betreiber* möchte ich, dass das System **SQL-Injection, XSS und CSRF** wirksam verhindert und **sichere Cookies** (HttpOnly, SameSite, Secure) sowie Security-Header setzt.

**US-902 (M)** – Als *Betreiber* möchte ich, dass **fehlgeschlagene Logins ratenbegrenzt** werden (Brute-Force-Schutz).

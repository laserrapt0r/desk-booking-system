# Featureübersicht – Shared-Desk-Buchung

*Management-Überblick über den Funktionsumfang. Stand: Version 0.29.1 (Dezember 2026).*

## Was ist die Anwendung?

Shared-Desk-Buchung ist eine webbasierte Lösung für die Arbeitsplatzbuchung in Büros mit
geteilten Schreibtischen (Desk Sharing). Beschäftigte buchen Arbeitsplätze über einen
interaktiven Gebäudeplan – am PC oder Smartphone. Die Verwaltung erfolgt vollständig
über eine integrierte Administrationsoberfläche, ohne technisches Spezialwissen.

## Nutzen auf einen Blick

- **Weniger Fläche, mehr Flexibilität**: Arbeitsplätze werden nach Bedarf gebucht statt
  fest vorgehalten; die filterbare Schreibtisch-Liste findet passende Plätze nach Ausstattung.
- **Transparenz**: Anwesenheitsliste und Tagesübersicht zeigen, wer im Haus ist und
  welche Reservierungen anstehen – unter strikter Beachtung des Datenschutzes.
- **Niedrige Einstiegshürde**: Anmeldung mit dem Windows-Konto (Active Directory,
  optional per Single Sign-on) oder mit lokalen Konten; auf Barrierefreiheit nach BITV 2.0 ausgelegt.
- **Volle Kontrolle**: Alle Regeln (Buchungshorizont, Sichtbarkeiten, E-Mails, Rechte)
  sind durch die eigene Administration konfigurierbar.

## Funktionen für Beschäftigte

| Bereich | Funktionen |
|---|---|
| **Buchen** | Interaktiver, zoombarer Gebäudeplan mit Tageszustand je Schreibtisch (frei / teilweise / ganztägig belegt / fester Platz / nicht buchbar – grau, wird angezeigt, aber nicht anwählbar) und Buchungs-Tooltip beim Überfahren (Objekte wie Feuerlöscher, Defi, Erste-Hilfe, Kopierer, Server oder Spinde zeigen ihren Namen als konfigurierbares Mouseover); Zeitraumwahl (ganzer Tag oder Zeitspanne) im Buchungsdialog nach der Tischwahl; Schreibtisch-Liste **nach Raum gruppiert** (aufsteigend nach Raumnummer) mit Suche (Schreibtisch/Raum) und Ausstattungsfiltern (mind. zwei Bildschirme, Dockingstation, höhenverstellbar, Einzelbüro, Beamer im Raum, Webcam); Buchung für Kolleginnen/Kollegen oder externe Gäste (mit Berechtigung); **Serienbuchungen** mit Vorschau, je Rolle abschaltbar |
| **Kalender** | Vorauswahl des nächsten Arbeitstags; gesetzliche Feiertage von über 200 Ländern samt Regionen (je Standort; für Deutschland auch einzeln wählbar), eigene freie Tage ergänzbar, Buchung bleibt an jedem Tag möglich; Standard-Buchungshorizont 4 Wochen (konfigurierbar) |
| **Sprachen** | Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch (Brasilien), einschließlich Benutzer- und Adminhandbuch; je Person wählbar oder je Rolle vorgegeben, Voreinstellung in der Administration |
| **Zeitzonen** | Je Standort einstellbar; Buchungen, Erinnerungen und Anwesenheitsliste folgen der Ortszeit des Standorts |
| **Startseite** | Heutige Reservierungen mit Freigabe-Möglichkeit; An-/Abwesend-Buchung mit optionaler Raumnummer; Anwesenheitsliste aller eingebuchten Personen |
| **Ausstattung sichtbar** | Monitore werden auf den Tischen dargestellt; Symbole für höhenverstellbare Tische und Webcams; Besprechungstische, Beamer-Kennzeichnung je Zimmer; dynamische Legende (zeigt nur, was im Plan vorkommt) |
| **Selbstverwaltung** | „Meine Buchungen" mit Stornierung; Buchungen als Kalenderdatei oder Kalender-Abo; Profil mit Passwort-Änderung; Passwort-vergessen-Funktion per E-Mail |
| **Mitgestaltung** | Featurewünsche mit Abstimmung (👍, eine Stimme pro Person, zurücknehmbar), je Rolle freischaltbar; Fehlermeldungen mit Screenshots direkt aus der Anwendung |

## Funktionen für die Administration

| Bereich | Funktionen |
|---|---|
| **Gebäudestruktur** | Mehrere **Standorte** (optional mit Adresse) → frei benennbare, sortierbare **Stockwerke** → **Gänge** mit Zimmern; Reihenfolgen frei wählbar |
| **Grafischer Editor** | Grundrisse maßstabsgetreu zeichnen: Zimmer mit frei vielen Ecken (auch L-förmig) und einstellbaren Wandabschnitt-Längen, trapezfähige Gangabschnitte, Schreibtische, Besprechungstische, Schränke, Spinde, Kopierer, Büromittelschränke, Server, Treppenhäuser (mit Richtungspfeil), Türen, Fenster, Küchenzeile mit Geräten (Kaffeemaschine, Kühlschrank, Spülmaschine, Wasserspender), WC Damen/Herren/barrierefrei (vektorisierte Piktogramme), Dusche, Fluchtweg-Schilder (links/rechts), Viko-System, Tischkicker, Aktenvernichter sowie Sicherheits-Icons (Feuerlöscher, Defibrillator, Erste-Hilfe-Koffer, Brandmelder, Sammelstelle und weitere), Piktogramme (Empfang, Garderobe, Telefonkabine, Kantine, Parkplatz und weitere) und **eigene Objekte** mit Bild; Drag & Drop mit feinem 1-cm-Raster, **Mehrfachauswahl** (Strg/Umschalt+Klick, gemeinsames Verschieben), **Ausrichten mit Hilfslinien**, gleiche Abstände und Drehung angleichen (auch in schrägen Räumen), **bündiges Andocken** (Wände/Gangabschnitte/Zimmer magnetisch, Türen/Fenster übernehmen die Wanddicke; **Umschalt-Taste hält den Magnet aus**), **Eckwinkel je Zimmerecke fest vorgebbar** (automatisches Winkel-Fensterchen am Eckgriff, „Automatisch" löst die Vorgabe), Drehen in 15°-Schritten (Shift/Strg gradgenau) mit Live-Gradanzeige, getrennte Wand-Griffe für Länge und Breite, **drehbare Ansicht** für schräge Gebäudeteile, Größe ziehen (mit **Umschalt: Seitenverhältnis bleibt**), Zoom, Undo, Entf-Taste, Einfügen per Kontextmenü; Farben, Default-Maße und **Schriftbilder** (Zimmer-Texte, Beschriftungen) konfigurierbar; offizielle **Rettungs-/Brandschutzzeichen** als Vektorgrafiken; Parameterkatalog direkt beim Objekt Schreibtisch; **Entwurfs-Workflow** (Entwurf speichern, veröffentlichen, wiederherstellen – Änderungen erst nach Veröffentlichung sichtbar) |
| **Feste Arbeitsplätze** | Schreibtische dauerhaft einzelnen Personen (lokal oder AD) zuweisen – diese Plätze sind von der freien Buchung ausgenommen und im Raumplan nicht anwählbar |
| **Benutzer & Rechte** | Rollen mit granularen Berechtigungen; automatische Rechtevergabe über AD-Gruppen; lokale Konten mit Passwort-Regeln („Änderung beim nächsten Login") |
| **Anbindung** | Active Directory (LDAP) vollständig über die Oberfläche konfigurierbar inkl. Attribut-Zuordnung (UUID, UPN, Vor-/Nachname, Anzeigename, E-Mail) und Verbindungstest; Windows-SSO (Kerberos); Mailserver mit Client-Zertifikat |
| **Buchungsübersicht** | Alle Buchungen aller Personen mit einstellbarer Datumsspanne (Rückblick bis 30 Tage); Administratoren können jede Buchung aufheben; **Auslastung** je Bereich und Wochentag ohne Personenbezug; Buchungen werden 30 Tage nach ihrem Ende automatisch endgültig gelöscht |
| **Betriebsführung** | Buchungsregeln inkl. **Tageslimits** (eigene Buchungen / Buchungen für andere, 0 = unbegrenzt), Erinnerungsmails, Anwendungsname, **Logo**, **Impressum und Datenschutzerklärung** in der Fußzeile, Parameterkatalog; Raumkonfiguration und Einstellungen als JSON exportier-/importierbar; Fehlermeldungen mit Status-Workflow (neu → in Bearbeitung → behoben) und Admin-Kommentaren, die die meldende Person sieht |

## Datenschutz & Sicherheit (Privacy & Security by Default)

- **Anwesenheit ohne Verlauf**: Es wird nur der aktuelle Zustand gespeichert; die Liste
  wird am Tagesende automatisch geleert. Die automatische Anwesenheitsanzeige bei
  Buchungen ist **standardmäßig aus** und muss aktiv gewählt werden.
- Anzeige der Buchernamen und Vergangenheitsansicht sind abschaltbar bzw.
  standardmäßig deaktiviert.
- Passwörter ausschließlich als moderne Hashes (Argon2); Brute-Force-Sperre;
  serverseitige Sessions mit sicheren Cookies; CSRF-Schutz; Schutz vor SQL-Injection
  und XSS; strikte Content-Security-Policy; Berechtigungsprüfung bei jedem Zugriff.
- **Hochgeladene Bilder:** Logo und Bilder eigener Objekte werden neu erzeugt; auf Wunsch prüft ein Virenscanner (ClamAV) sie und die Screenshots zu Fehlermeldungen.
- **Lieferketten-Sicherheit**: Backend-Pakete nur aus gehashtem Lockfile
  (`--require-hashes`), automatische CI-Scans (pip-audit/OSV, Trivy) und
  Dependabot-Updates mit Karenzzeit.
- Betrieb vollständig **on-premises** in Docker-Containern (PostgreSQL als Datenbank;
  Dateirechte des Datenverzeichnisses repariert der Backend-Container beim Start selbst) –
  keine Cloud-Abhängigkeit; Systempakete werden beim Image-Build aktualisiert, Python-Pakete
  gezielt über das Lockfile.

## Barrierefreiheit

Ausgelegt auf BITV 2.0 / WCAG 2.1 AA: vollständige Tastaturbedienung auch im Raumeditor, Screenreader-
Unterstützung, Listenansichten als Alternative zum Grafikplan, Status nie nur über Farbe.

## Qualitätssicherung

Über 300 automatisierte End-to-End-Tests decken Buchungslogik, Rechteprüfung,
Sicherheitsmechanismen und Administration ab; vollständige technische Dokumentation
(Anforderungen, User Stories, Quellcode-Referenz, Betriebshandbuch) liegt im Repository.

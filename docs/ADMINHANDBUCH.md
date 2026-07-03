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

- **Lokale Benutzer anlegen**: Benutzername, Anzeigename, E-Mail (für Erinnerungen),
  Passwort (mindestens 10 Zeichen; wird ausschließlich als Hash gespeichert) und Rollen.
- **Bearbeiten**: Anzeigename, E-Mail, Rollen und Aktiv-Status ändern; für lokale Konten
  kann ein **neues Passwort** gesetzt werden (Passwort-Reset).
- **AD-Benutzer** erscheinen automatisch nach ihrer ersten Anmeldung. Ihre Passwörter und
  Stammdaten verwaltet das Active Directory; Rollen erhalten sie über das
  AD-Gruppen-Mapping (siehe unten).
- Das eigene Konto kann nicht gelöscht oder deaktiviert werden.

## 3. Rollen, Rechte & AD-Gruppen

Berechtigungen werden über **Rollen** vergeben:

| Berechtigung | Bedeutung |
|--------------|-----------|
| Schreibtische buchen | Buchungen für sich selbst anlegen |
| Für andere Personen buchen | Buchungen für AD-Benutzer und Externe anlegen |
| Räume & Editor verwalten | Gänge/Bereiche, Zimmer und Schreibtische pflegen |
| Benutzer, Rollen & AD-Zuordnungen verwalten | Benutzer- und Rechteverwaltung |
| Systemeinstellungen verwalten | Buchungsregeln, LDAP, E-Mail, Parameter |

Vordefiniert sind **Administrator**, **Buchungsverwalter** und **Benutzer** (Systemrollen,
nicht löschbar). Eigene Rollen lassen sich frei definieren.

**AD-Gruppen → Rollen:** Tragen Sie eine AD-Gruppe (vollständiger DN oder nur der
Gruppenname/CN) ein und wählen Sie die Rolle. AD-Benutzer erhalten ihre Rollen bei jeder
Anmeldung automatisch anhand ihrer Gruppenmitgliedschaften. Ohne passende Zuordnung greift
die konfigurierte Standardrolle (siehe LDAP-Einstellungen).

## 4. Gänge/Bereiche & grafischer Editor

Unter **Räume** verwalten Sie die buchbaren Bereiche (typisch: ein **Gang** mit Zimmern):
Name, Raumnummer, Beschreibung, aktiv/inaktiv. „Grafischer Editor" öffnet den Grundriss.

### 4.1 Grundprinzip

- Ein Bereich zeigt in der Mitte einen **Flur (Gang)**; an den Seiten liegen **Zimmer**.
  Der Flur kann **ums Eck** geführt werden, und nicht überall müssen Zimmer liegen.
- **Maßstab:** 1 m = 100 px. Der Editor bietet eine **freie Grundfläche**: Sie können in
  **alle Richtungen** zeichnen; die dargestellte Fläche wächst und schrumpft automatisch
  mit dem Inhalt.
- **Schreibtische** dürfen nur **innerhalb von Zimmern** platziert werden; Tische,
  Schränke und Spinde dürfen sich **nicht überlappen** – ungültige Positionen werden rot
  markiert und beim Loslassen zurückgesetzt; auch beim Speichern wird dies geprüft.

### 4.2 Objekte

Über die Werkzeugleiste fügen Sie hinzu: **Zimmer, Schreibtisch, Flur (Gang), Wand, Tür,
Fenster, Schrank, Spind-Schrank, Treppenhaus, Beschriftung**. Für jedes Objekt lässt sich
eine **Farbe** festlegen. Die Default-Maße neuer Schreibtische, Schränke und Zimmer stellen
Sie unter *Buchung & System* ein.

### 4.3 Bedienung

- **Verschieben:** Objekt anklicken und ziehen (Raster 10 cm).
- **Drehen:** Jedes drehbare Objekt hat einen **Rotationsgriff** (Kreis oberhalb); ziehen
  dreht in 15°-Schritten.
- **Größe ändern:** Ziehgriff an der Objektecke (auch für Schränke, Spinde usw.).
- **Zimmerwände:** Bei ausgewähltem Zimmer erscheinen Griffe an den vier Wänden. Ziehen
  einer Wand ändert die Wandlänge; sie **rastet** am Raster und an den Kanten benachbarter
  Zimmer **ein** (Snap-in). Die Wandlängen lassen sich zusätzlich exakt in Metern eingeben.
- **Flur (Gang):** Bei ausgewähltem Flur sind die **Eckpunkte** verschiebbar; über
  „Eckpunkt hinzufügen" führen Sie den Flur ums Eck. Die Gangbreite ist einstellbar.
- **Navigation:** **Mausrad** = Zoom (um den Mauszeiger), **mittlere Maustaste** =
  Ansicht verschieben, Schaltflächen +/−/„Einpassen".
- **Löschen:** ausgewähltes Objekt mit der **Entf-Taste** oder der Schaltfläche entfernen.
- **Rückgängig:** **Strg+Z** oder Schaltfläche „↶ Rückgängig" (bis zu 60 Schritte).
- **Tastatur:** Ausgewählte Objekte lassen sich mit den Pfeiltasten verschieben
  (Shift = größere Schritte); alle Werte sind auch als Zahlen editierbar.

### 4.4 Schreibtische

Je Schreibtisch pflegen Sie Name, Buchbarkeit, Farbe und die **Ausstattungsparameter**
(z. B. Anzahl Bildschirme, Höhenverstellbar). Monitore und das ↕-Symbol (höhenverstellbar)
werden direkt auf dem Tisch dargestellt. Beim Entfernen eines Tisches mit vorhandenen
Buchungen wird er automatisch nur **deaktiviert**, damit die Buchungshistorie erhalten bleibt.

### 4.5 Export / Import

Unter *Räume* exportieren Sie die gesamte Raumkonfiguration (Bereiche, Grundrisse,
Schreibtische, Parameter) als **JSON** und importieren sie wieder. Der Import aktualisiert
Bereiche anhand der Raumnummer und Schreibtische anhand ihres Namens; ältere Exportdateien
(Version 1) werden automatisch übernommen.

## 5. Parameterkatalog

Unter *Parameter* pflegen Sie Ausstattungsmerkmale: Name, Geltungsbereich
(Schreibtisch/Raum/beides) und Datentyp (Zahl, Ja/Nein, Text). Parameter können hinzugefügt
und gelöscht werden; die Werte werden im Editor gesetzt. Nach diesen Merkmalen filtert auch
die Liste **Freie Zimmer** auf der Buchungsseite.

## 6. Buchungs- & Systemeinstellungen

- **Buchungshorizont** (Tage im Voraus), **tage-/stundenweise Buchung** und das
  Buchungszeitfenster (von/bis Stunde).
- **Anzeigen, wer gebucht hat** (ein/aus) und **Vergangenheitsansicht** (ein/aus).
- **Cookie-Sicherheit** (Secure-Flag) für den Betrieb hinter HTTPS.
- **Default-Maße** neuer Editor-Objekte (Schreibtisch, Schrank, Zimmer) in Zentimetern.

## 7. LDAP / Active Directory & SSO

Unter *LDAP & SSO* konfigurieren Sie die AD-Anbindung vollständig in der Oberfläche:

- Server, Port, LDAPS/StartTLS, Zertifikatsprüfung, Bind-DN und Bind-Passwort
  (Dienstkonto), Basis-DN, Benutzerfilter und Attribut-Zuordnung.
- **„Verbindung testen"** prüft die aktuellen (auch ungespeicherten) Eingaben sofort.
- Standardrolle für AD-Benutzer ohne Gruppen-Zuordnung.
- **Kerberos-SSO:** aktivieren, Service-Principal eintragen und die **Keytab-Datei**
  hochladen. Danach erscheint auf der Anmeldeseite die „Windows-Anmeldung (SSO)".

## 8. Mailserver & Erinnerungen

Unter *E-Mail* konfigurieren Sie:

- **SMTP-Server** (Host, Port, STARTTLS/SSL/keine Verschlüsselung, Benutzername/Passwort,
  Absenderadresse).
- Optional ein **Client-Zertifikat** (PEM-Zertifikat + privater Schlüssel) zur
  Authentifizierung am Mailserver.
- **Erinnerungsmails**: aktivieren und Vorlauf in Stunden festlegen. Jede Buchung wird
  höchstens einmal erinnert; Empfänger ist die Person, für die gebucht wurde.
- **Testmail** zum Überprüfen der Konfiguration (vorher speichern).

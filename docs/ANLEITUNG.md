# Anleitung – Shared-Desk-Buchung

Diese Anleitung beschreibt die Nutzung und Administration des Buchungssystems.
Sie ist jederzeit im System unter **Hilfe** abrufbar.

---

## 1. Erste Schritte

### 1.1 System starten

```bash
docker compose up -d --build
```

Die Anwendung ist danach unter **http://localhost:8080** erreichbar
(Frontend-Container; die API läuft im Backend-Container, die Daten in PostgreSQL).

### 1.2 Erste Anmeldung

Bei der Erstinbetriebnahme wird automatisch ein Administrationskonto angelegt:

| Benutzername | Passwort |
|--------------|----------|
| `admin` | `Bitte-aendern!1` |

> **Wichtig:** Bitte ändern Sie dieses Passwort nach der ersten Anmeldung unter
> **Profil → Passwort ändern**. Das Startpasswort kann vor dem ersten Start auch in der
> Datei `.env` (`INITIAL_ADMIN_PASSWORD`) geändert werden. Alle Passwörter werden
> ausschließlich als Argon2-Hash gespeichert.

Außerdem sind zwei Beispielbereiche vorkonfiguriert: **Gang 1 (G1)** und **Gang 2 (G2)**
mit je 8 Schreibtischen. Beide lassen sich im grafischen Editor beliebig anpassen.

---

## 2. Schreibtisch buchen

1. Seite **Buchen** öffnen.
2. **Datum** wählen (bis zum konfigurierten Buchungshorizont im Voraus).
3. **Buchungsart** wählen: *Ganzer Tag* oder *Stundenweise* (Von/Bis).
4. Raum über die **Raum-Registerkarten** wählen.
5. Im **Raumplan** einen grünen (freien) Schreibtisch anklicken – alternativ die
   **Listenansicht** verwenden (z. B. am Smartphone oder mit Screenreader).
6. Im Dialog die Details prüfen (Ausstattung, vorhandene Buchungen) und auf **Buchen** klicken.

Farblegende im Plan: **grün** = frei, **gelb** = im Tagesverlauf teilweise belegt,
**rot** = im gewählten Zeitraum belegt. Der Status steht zusätzlich als Text am Schreibtisch.

### 2.1 Für andere Personen buchen

Mit der Berechtigung *„Für andere Personen buchen"* (Rolle **Buchungsverwalter**) erscheint im
Buchungsdialog der Abschnitt **Buchen für**:

- **Anderen Benutzer**: Suche nach AD- oder lokalen Benutzern, Treffer anklicken.
- **Externe Person**: Name frei eingeben (z. B. Gäste ohne AD-Konto).

### 2.2 Meine Buchungen

Unter **Meine Buchungen** sehen Sie alle Buchungen, die für Sie oder von Ihnen angelegt wurden.
Zukünftige Buchungen können dort **storniert** werden. Ist die Vergangenheitsansicht aktiviert,
lassen sich auch vergangene Buchungen einblenden.

---

## 3. Administration

Alle folgenden Funktionen erreichen Sie über **Administration** (sichtbar nur mit Admin-Rechten).

### 3.1 Benutzerverwaltung

- **Lokale Benutzer** anlegen (Benutzername, Anzeigename, E-Mail, Passwort, Rollen).
- Benutzer bearbeiten, deaktivieren, löschen, **Passwort zurücksetzen**.
- AD-Benutzer erscheinen automatisch nach ihrer ersten Anmeldung; ihre Passwörter
  verwaltet das Active Directory.
- Lokale Benutzer können ihr Passwort selbst ändern (**Profil**).

### 3.2 Rollen, Rechte & AD-Gruppen

Das System nutzt ein Rollen-/Rechtekonzept mit folgenden Berechtigungen:

| Berechtigung | Bedeutung |
|--------------|-----------|
| `booking.create` | Schreibtische buchen |
| `booking.others` | Für andere Personen buchen (AD-Nutzer und Externe) |
| `admin.rooms` | Räume, Schreibtische und Raumeditor verwalten |
| `admin.users` | Benutzer, Rollen und AD-Zuordnungen verwalten |
| `admin.settings` | Systemeinstellungen verwalten |

Vordefinierte Rollen: **Administrator** (alle Rechte), **Buchungsverwalter**
(buchen + für Dritte buchen), **Benutzer** (buchen). Eigene Rollen können ergänzt werden.

**AD-Gruppen-Zuordnung:** Unter *Rollen & AD-Gruppen* werden AD-Gruppen (voller DN oder nur
Gruppenname/CN) auf Rollen abgebildet. AD-Benutzer erhalten ihre Rollen bei jeder Anmeldung
automatisch anhand ihrer Gruppenmitgliedschaften. Ohne passende Zuordnung gilt die
konfigurierte Standardrolle (Voreinstellung: *Benutzer*).

### 3.3 Räume & grafischer Editor

- Räume anlegen mit **Name und Raumnummer**, bearbeiten, deaktivieren, löschen.
- **Grafischer Editor** je Raum:
  - Raumgröße über **Maße festlegen** (Länge × Breite in Metern, Maßstab 1 m = 100 px).
  - Objekte hinzufügen: **Schreibtische, Wände, Gänge, Türen, Fenster, Schränke, Beschriftungen**.
  - Objekte mit der Maus verschieben (Raster 10 cm) oder – barrierefrei – per Pfeiltasten
    und über die Zahlenfelder (Position/Größe in Metern, Drehung in Grad).
  - Für jedes Objekt lässt sich eine **Farbe** festlegen.
  - Je Schreibtisch: Name, Buchbarkeit und **Ausstattungsparameter** (z. B. Anzahl Bildschirme).
  - **Speichern** überträgt alle Änderungen; Schreibtische mit vorhandenen Buchungen werden
    beim Entfernen automatisch nur deaktiviert (Historie bleibt erhalten).
- **Export/Import:** Die gesamte Raumkonfiguration (Räume, Layouts, Schreibtische, Parameter)
  kann als **JSON** exportiert und wieder importiert werden (Menüpunkt *Räume*).

### 3.4 Parameterkatalog

Unter *Parameter* definieren Sie Ausstattungsmerkmale (Name, gilt für Schreibtisch/Raum/beides,
Datentyp Zahl/Ja-Nein/Text) und können sie löschen. Die Werte werden im Raumeditor gepflegt
und im Buchungsdialog sowie der Listenansicht angezeigt.

### 3.5 Buchungs- & Systemeinstellungen

- **Buchungshorizont**: wie viele Tage im Voraus gebucht werden darf.
- **Tageweise / stundenweise Buchung** einzeln erlauben, inkl. Buchungszeitfenster (von/bis Stunde).
- **Anzeigen, wer gebucht hat** (ein/aus).
- **Vergangenheitsansicht** (ein/aus): erlaubt den Blick auf frühere Belegungen.
- **Cookie-Sicherheit**: Secure-Flag für den Betrieb hinter HTTPS.

### 3.6 LDAP / Active Directory & SSO

Unter *LDAP & SSO* wird die AD-Anbindung vollständig konfiguriert:

- Server, Port, LDAPS/StartTLS, Zertifikatsprüfung
- Bind-DN + Passwort (Dienstkonto), Basis-DN, Benutzerfilter
- Attribut-Zuordnung (Benutzername, Anzeigename, E-Mail, Gruppen)
- **„Verbindung testen"** prüft die Einstellungen sofort.

**Kerberos-SSO (Windows):** SSO aktivieren, Service-Principal eintragen
(z. B. `HTTP/buchung.firma.de@FIRMA.DE`) und die zugehörige **Keytab-Datei** hochladen.
Auf der Anmeldeseite erscheint dann „Windows-Anmeldung (SSO)". Voraussetzung: Der Browser
ist für Integrated Windows Authentication konfiguriert und der Client ist Domänenmitglied.

### 3.7 Mailserver & Erinnerungen

- SMTP-Server, Port, Verschlüsselung (STARTTLS/SSL), Benutzername/Passwort, Absender.
- Optional **Client-Zertifikat** (PEM-Zertifikat + Schlüssel) zur Authentifizierung am Mailserver.
- **Erinnerungsmails** aktivieren und Vorlauf in Stunden festlegen; jede Buchung wird höchstens
  einmal erinnert. **Testmail**-Funktion zur Überprüfung.

---

## 4. Barrierefreiheit

Das System orientiert sich an **BITV 2.0 / WCAG 2.1 AA**:

- Vollständige Tastaturbedienbarkeit (inkl. Raumplan: Schreibtische sind fokussierbar,
  Auswahl mit Enter/Leertaste; im Editor Verschieben per Pfeiltasten).
- **Listenansicht** als gleichwertige Alternative zum grafischen Raumplan.
- Statusinformationen als Text (nicht nur über Farbe), Live-Regionen für Meldungen,
  sichtbarer Fokus, ausreichende Kontraste, `lang="de"`, semantisches HTML und Beschriftungen.

## 5. Sicherheit (Überblick)

- Passwörter: Argon2-Hash; Brute-Force-Schutz (Sperre nach 10 Fehlversuchen für 15 Minuten).
- Sessions: serverseitig gespeichert, HttpOnly-Cookie, SameSite=Lax, optional Secure.
- CSRF-Schutz über sessiongebundene Token, SQL-Injection-Schutz durch ORM-Parametrisierung,
  XSS-Schutz durch Escaping und strikte Content-Security-Policy.

## 6. Betrieb & Datensicherung

- Konfigurationsdaten liegen in PostgreSQL (Docker-Volume `dbdata`),
  Keytab/Zertifikate im Volume `appdata`.
- Backup: `docker compose exec db pg_dump -U deskbooking deskbooking > backup.sql`
- Für den Produktivbetrieb wird der Einsatz hinter einem HTTPS-Reverse-Proxy empfohlen
  (danach in der Administration das Secure-Cookie-Flag aktivieren).

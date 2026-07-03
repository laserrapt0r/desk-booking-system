# Anforderungsspezifikation – „Shared-Desk-Buchung"

**Version:** 2.0 · **Datum:** 2026-07-03 · **Status:** Abgestimmt (inkl. Nachträge)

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
| RM-06 | **Default-Konfiguration:** zwei vorkonfigurierte Gänge („Gang 1", „Gang 2") mit je **14 Zimmern (7 gegenüber 7)** entlang des Flurs; die Zimmer enthalten **2 oder 4 Schreibtische**, die **links und rechts gegenüber voneinander** angeordnet sind; Spinde am Flur; alles über den grafischen Editor bearbeitbar |
| RM-07 | Im Editor lassen sich **Objekte erstellen und platzieren** (Zimmer, Schreibtische, Schränke, **Spind-Schränke**, Wände, Flure/Gänge, Türen, Fenster, **Treppenhäuser**, Beschriftungen); für Objekte lassen sich **Farben festlegen** |
| RM-08 | **Maßbasierte Gestaltung:** Grundfläche und Zimmer-**Wandlängen (Länge/Breite)** sind in Metern einstellbar – numerisch und **durch Ziehen der Wandlinien** mit **Snap-in** (Raster 10 cm und Kanten benachbarter Zimmer) |
| RM-09 | **Flure (Gänge) können ums Eck gehen** (Polylinie mit verschiebbaren Eckpunkten, einstellbarer Gangbreite) |
| RM-10 | **Maus-Bedienung im Editor:** Verschieben per **Drag & Drop**, **Rotationsgriff** an jedem drehbaren Objekt (15°-Raster), **Größen-Ziehgriff** an der Objektecke; **Zoom mit dem Mausrad** (und Schaltflächen; Buchungsplan ebenfalls zoombar); **Verschieben der Ansicht mit der mittleren Maustaste**; **Entf-Taste** löscht das ausgewählte Objekt; **Undo-Funktion** (Strg+Z und Schaltfläche) |
| RM-14 | Der Editor bietet eine **freie Grundfläche**: Objekte können **in alle Richtungen** (auch nach oben/unten) platziert werden; die dargestellte Fläche **vergrößert und verkleinert sich automatisch** mit dem Inhalt |
| RM-11 | **Platzierungsregeln:** Schreibtische (und Schränke) dürfen **nur innerhalb von Zimmern** platziert/verschoben werden und dürfen sich **nicht überlappen**; Prüfung client- und serverseitig |
| RM-12 | Auf Schreibtischen werden die **Monitore dargestellt**; ein **Icon (↕)** zeigt, ob der Tisch **höhenverstellbar** ist oder nicht |
| RM-13 | **Default-Maße (Länge/Breite)** neuer Objekte (Schreibtisch, Schrank, Zimmer) sind in der Administration konfigurierbar |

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
| S-03 | Schutz gegen **CSRF** (Token-Verfahren für alle zustandsändernden Requests) |
| S-04 | **Cookie-Sicherheit**: `HttpOnly`, `Secure` (konfigurierbar für HTTPS-Betrieb), `SameSite=Lax/Strict`, Session-Rotation nach Login |
| S-05 | Sichere Passwort-Speicherung (Argon2/bcrypt), Schutz gegen Brute-Force (Rate-Limiting/Sperr-Logik) |
| S-06 | Sicherheits-Header (CSP, X-Content-Type-Options, Referrer-Policy, X-Frame-Options) |
| S-07 | Autorisierungsprüfung serverseitig für jede Aktion (kein Vertrauen in Client) |

## 8. Oberfläche & Barrierefreiheit

| Nr. | Anforderung |
|-----|-------------|
| U-01 | **Modernes, intuitives** Design; Systemname **„Shared-Desk-Buchung"** |
| U-02 | Buchungsoberfläche **responsive** (Desktop-Browser und Smartphone/iOS); Administration ohne spezielle Mobil-Optimierung |
| U-03 | **Barrierefreiheit gemäß deutschen Anforderungen** (BITV 2.0 / EN 301 549, WCAG 2.1 AA): semantisches HTML, Tastaturbedienbarkeit, ausreichende Kontraste, ARIA, Fokus-Sichtbarkeit, `lang="de"`, Alternativen zur rein grafischen Buchung (Listenansicht) |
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

## 10. Abgrenzung (nicht gefordert)

- Kein Check-in per QR/NFC, keine Auslastungs-Analytics, keine Kalender-Integration
  (Microsoft 365/Google) – marktüblich, aber nicht Teil des Auftrags.
- Kein Mobile-Native-App; mobile Nutzung über den responsiven Browser-Client.

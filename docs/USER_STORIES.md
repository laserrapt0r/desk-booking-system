# User Stories – „Shared-Desk-Buchung"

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

**US-401 (M)** – Als *Administrator* möchte ich **Räume mit Name und Raumnummer** anlegen, bearbeiten und löschen.

**US-402 (M)** – Als *Administrator* möchte ich das **Aussehen eines Raums im grafischen Editor** gestalten: Schreibtische, Wände, Gänge, Türen, Fenster und Beschriftungen platzieren, verschieben, drehen und löschen.
- AK1: Änderungen werden erst durch „Speichern" wirksam.
- AK2: Der Editor ist mit der Maus bedienbar; Positionen/Größen sind zusätzlich numerisch editierbar (Barrierefreiheit).

**US-403 (M)** – Als *Administrator* möchte ich die **Raumkonfiguration als JSON exportieren und importieren**, um Layouts zu sichern oder zu übertragen.
- AK1: Export enthält Räume, Elemente, Schreibtische und deren Parameter.
- AK2: Import validiert das JSON und meldet Fehler verständlich.

**US-404 (M)** – Als *Administrator* möchte ich, dass **bei Erstinbetriebnahme zwei Gänge („Gang 1", „Gang 2") vorkonfiguriert** sind, die ich im grafischen Editor weiterbearbeiten kann.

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

**US-802 (M)** – Als *Benutzer mit Einschränkungen* möchte ich das System **per Tastatur und Screenreader** bedienen können (BITV 2.0/WCAG 2.1 AA: Kontraste, Fokus, ARIA, semantisches HTML, Formular-Labels).

---

## Epic 9: Sicherheit (Querschnitt)

**US-901 (M)** – Als *Betreiber* möchte ich, dass das System **SQL-Injection, XSS und CSRF** wirksam verhindert und **sichere Cookies** (HttpOnly, SameSite, Secure) sowie Security-Header setzt.

**US-902 (M)** – Als *Betreiber* möchte ich, dass **fehlgeschlagene Logins ratenbegrenzt** werden (Brute-Force-Schutz).

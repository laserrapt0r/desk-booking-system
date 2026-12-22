# Eigenes Datenbank-Image auf Basis des offiziellen postgres:16-alpine.
# Das offizielle Image wird nur in groesseren Abstaenden neu gebaut; bis dahin
# enthaelt es teils Alpine-Pakete mit bereits behobenen Sicherheitsluecken
# (z.B. busybox). apk upgrade zieht diese Korrekturen beim Bauen nach.
# Bestehende Datenbestaende unter ./data/db bleiben unveraendert nutzbar
# (gleiche PostgreSQL-Hauptversion 16).
FROM postgres:16-alpine
RUN apk upgrade --no-cache
# Passwort aus der .env nachträglich in eine bestehende Datenbank übernehmen (docs/BETRIEB.md)
COPY --chmod=755 passwort-uebernehmen /usr/local/bin/

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Abhängigkeiten aktuell halten: Systempakete beim Build aktualisieren;
# krb5 wird für Kerberos-SSO (python-gssapi) benötigt.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends libkrb5-dev gcc krb5-user \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

# Installation ausschliesslich aus dem gehashten Lockfile (requirements.lock,
# erzeugt mit pip-compile --generate-hashes aus requirements.txt): pip verweigert
# jedes Artefakt, dessen SHA256 nicht im Lockfile steht - Schutz vor
# untergeschobenen Paketversionen (Supply-Chain). Updates: siehe docs/BETRIEB.md.
#
# pip und wheel werden anschliessend ENTFERNT: zur Laufzeit braucht die
# Anwendung sie nicht, und pip bringt eigene, mitgelieferte (vendored) Kopien
# fremder Pakete mit, die dauerhaft eigene Sicherheitsmeldungen erzeugen -
# ohne dass wir sie patchen koennten. Nebeneffekt: Wer im Container Code
# ausfuehren kann, kann keine Pakete mehr nachinstallieren.
COPY requirements.lock .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --require-hashes -r requirements.lock \
    && pip uninstall --yes pip wheel

COPY app ./app
COPY entrypoint.sh /entrypoint.sh

# UID 1000 = üblicher Host-Benutzer, damit das Bind-Mount ./data/app beschreibbar ist.
# Der Entrypoint startet als root, setzt die Rechte auf /data (selbstheilend,
# falls Docker das Host-Verzeichnis als root angelegt hat) und wechselt dann
# per setpriv zu appuser.
RUN useradd --system --create-home --uid 1000 appuser \
    && mkdir -p /data && chown appuser /data \
    && chmod +x /entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
# Bewusst EIN Worker-Prozess (kein --workers): Die Hintergrundjobs (Erinnerungen,
# Auto-Anwesenheit, Aufräumen) laufen per APScheduler im Anwendungsprozess und
# würden bei mehreren Workern mehrfach ausgeführt (doppelte Erinnerungsmails).
# Kein Zugriffslog: Es hielte fest, wann von welcher Adresse die Anwesenheit
# gebucht wurde (Anforderung V3-01); nginx protokolliert die übrigen Zugriffe.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

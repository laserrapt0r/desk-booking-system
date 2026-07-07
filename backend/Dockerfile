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

# Python-Abhängigkeiten: pip aktualisieren, Pakete mit ~=-Bereichen installieren
# (holt beim Build automatisch die neuesten kompatiblen Versionen)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --upgrade -r requirements.txt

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
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

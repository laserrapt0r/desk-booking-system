#!/bin/sh
# Startet als root, korrigiert die Rechte des Bind-Mounts /data (Docker legt
# das Host-Verzeichnis ./data/app beim ersten Start sonst als root an - Uploads
# und Datei-Logging schlugen dann mit Permission denied fehl) und wechselt
# anschliessend zum unprivilegierten Anwendungsbenutzer.
set -e

if [ "$(id -u)" = "0" ]; then
    mkdir -p /data
    chown -R appuser /data || echo "WARNUNG: /data konnte nicht angepasst werden" >&2
    exec setpriv --reuid=appuser --regid=appuser --init-groups "$@"
fi

exec "$@"

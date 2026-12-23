"""Optionaler Virenscan hochgeladener Dateien über ClamAV (clamd, INSTREAM-Protokoll).

Eingeschaltet durch CLAMAV_HOST. Dann gilt: Ohne Ergebnis des Scanners wird nichts angenommen."""
import logging
import socket
import struct
from threading import BoundedSemaphore

from fastapi import HTTPException

from . import config
from .i18n import tr

log = logging.getLogger(__name__)
CHUNK = 64 * 1024
WAIT = 30  # Sekunden
QUEUE_WAIT = 10  # auf einen freien Platz
_busy = BoundedSemaphore(4)  # ein hängender Scanner soll nicht alle Anfragen aufhalten


def enabled() -> bool:
    return bool(config.CLAMAV_HOST)


def _ask(data: bytes) -> str:
    host, _, port = config.CLAMAV_HOST.rpartition(":") if ":" in config.CLAMAV_HOST else (config.CLAMAV_HOST, "", "3310")
    with socket.create_connection((host, int(port)), timeout=5) as conn:
        conn.settimeout(WAIT)
        conn.sendall(b"zINSTREAM\0")
        for start in range(0, len(data), CHUNK):
            part = data[start:start + CHUNK]
            conn.sendall(struct.pack("!L", len(part)) + part)
        conn.sendall(struct.pack("!L", 0))
        answer = b""
        while not answer.endswith(b"\0") and (part := conn.recv(4096)):
            answer += part
    return answer.rstrip(b"\0").decode("utf-8", "replace").strip()


def _unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail=tr("Der Virenscanner ist nicht erreichbar. Ohne Prüfung werden keine Dateien angenommen."))


def check(data: bytes) -> None:
    """HTTPException, wenn die Datei befallen ist oder nicht geprüft werden konnte."""
    if not enabled():
        return
    if not _busy.acquire(timeout=QUEUE_WAIT):
        log.error("Virenscanner %s ausgelastet", config.CLAMAV_HOST)
        raise _unavailable()
    try:
        answer = _ask(data)
    except (OSError, ValueError) as exc:
        log.error("Virenscanner %s nicht erreichbar: %s", config.CLAMAV_HOST, exc)
        answer = ""
    finally:
        _busy.release()
    if answer.endswith(" FOUND"):
        log.warning("Upload abgelehnt, Virenscanner meldet: %s", answer)
        raise HTTPException(status_code=422, detail=tr("Die Datei wurde abgelehnt: Der Virenscanner hat Schadsoftware gefunden."))
    if answer != "stream: OK":
        if answer:
            log.error("Virenscanner antwortet unerwartet: %s", answer)
        raise _unavailable()

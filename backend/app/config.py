import os
from zoneinfo import available_timezones

APP_NAME = "Shared-Desk-Buchung"  # Fallback; konfigurierbar über Einstellung "app.name"
APP_VERSION = "0.29.0"  # Bei Änderungen: docs/CHANGELOG.md und docs/en/CHANGELOG.md pflegen, ggf. Migration ergänzen

# Buchungen werden so viele Tage nach ihrem Ende endgültig gelöscht;
# die Admin-Übersicht kann höchstens so weit zurückblicken.
BOOKING_RETENTION_DAYS = 30

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://deskbooking:deskbooking@localhost:5432/deskbooking"
)
# Getrennt von der URL: Sonderzeichen im Passwort (@ / % …) würden sie sonst zerlegen
DATABASE_PASSWORD = os.environ.get("DATABASE_PASSWORD", "")
# Pflicht beim ersten Start (leere Datenbank) - ohne Wert verweigert seed() den Start
INITIAL_ADMIN_PASSWORD = os.environ.get("INITIAL_ADMIN_PASSWORD", "")
# Fallback für die Einstellung app.base_url (Links in E-Mails, z. B. Passwort-Reset)
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")
# Sprache der Erstbefüllung und Voreinstellung (de | en | fr | es | it | pt); leer = nach dem Browser
APP_LANGUAGE = os.environ.get("APP_LANGUAGE", "").strip().lower()
# Zeitzone der Installation (im Compose-Aufbau: TIMEZONE in der .env); Standorte können abweichen
TIMEZONE = os.environ.get("TZ", "").strip() or "Europe/Berlin"
if TIMEZONE not in available_timezones():
    raise RuntimeError(f"Unbekannte Zeitzone TIMEZONE='{TIMEZONE}' - erwartet wird z. B. Europe/Berlin.")
DATA_DIR = os.environ.get("DATA_DIR", "/data")
DOCS_DIR = os.environ.get("DOCS_DIR", "/docs")

SESSION_COOKIE = "sdb_session"
SESSION_LIFETIME_HOURS = 12

# Brute-Force-Schutz
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_MINUTES = 15

# Optionaler Virenscanner (clamd) für hochgeladene Bilder, z. B. clamav:3310; leer = ohne
CLAMAV_HOST = os.environ.get("CLAMAV_HOST", "").strip()

LOGO_PATH = os.path.join(DATA_DIR, "logo.png")
KEYTAB_PATH = os.path.join(DATA_DIR, "krb5.keytab")
# Optional: Zertifikat(e) der internen Zertifizierungsstelle für LDAPS/StartTLS (PEM)
LDAP_CA_PATH = os.path.join(DATA_DIR, "ldap-ca.pem")
MAIL_CERT_PATH = os.path.join(DATA_DIR, "mail_client_cert.pem")
MAIL_KEY_PATH = os.path.join(DATA_DIR, "mail_client_key.pem")

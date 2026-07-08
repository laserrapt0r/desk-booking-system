import os

APP_NAME = "Shared-Desk-Buchung"  # Fallback; konfigurierbar über Einstellung "app.name"
APP_VERSION = "0.15.1"  # Bei Änderungen: docs/CHANGELOG.md pflegen, ggf. Migration ergänzen

# Buchungen werden so viele Tage nach ihrem Ende endgültig gelöscht;
# die Admin-Übersicht kann höchstens so weit zurückblicken.
BOOKING_RETENTION_DAYS = 30

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://deskbooking:deskbooking@localhost:5432/deskbooking"
)
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret")
INITIAL_ADMIN_PASSWORD = os.environ.get("INITIAL_ADMIN_PASSWORD", "ChangeMe123!")
DATA_DIR = os.environ.get("DATA_DIR", "/data")
DOCS_DIR = os.environ.get("DOCS_DIR", "/docs")

SESSION_COOKIE = "sdb_session"
SESSION_LIFETIME_HOURS = 12

# Brute-Force-Schutz
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_MINUTES = 15

KEYTAB_PATH = os.path.join(DATA_DIR, "krb5.keytab")
MAIL_CERT_PATH = os.path.join(DATA_DIR, "mail_client_cert.pem")
MAIL_KEY_PATH = os.path.join(DATA_DIR, "mail_client_key.pem")

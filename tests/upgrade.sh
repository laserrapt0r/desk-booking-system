#!/bin/bash
# Upgrade-Test: startet eine alte Version mit Daten, aktualisiert auf den aktuellen
# Stand (gleiche Datenbank) und prüft Daten, Anmeldung und Migration.
#   tests/upgrade.sh [Commit]     Standard: der Commit von Version 0.15.2
# Eigener Wegwerf-Stack; TEST_PROJECT/TEST_PORT wie bei tests/stack.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
new=$PWD
commit=${1:-$(git log -1 --format=%h --grep='^Version 0\.15\.2:')}
[ -n "$commit" ] || { echo "Version 0.15.2 nicht in der Git-Historie gefunden" >&2; exit 1; }
# Alte Versionen bauen das Datenbankpasswort unmaskiert in die Verbindungs-URL ein
export POSTGRES_PASSWORD=test
export TEST_PROJECT=${TEST_PROJECT:-rbupgrade} TEST_PORT=${TEST_PORT:-18082}
export TEST_ADMIN_PASSWORD=${TEST_ADMIN_PASSWORD:-Test-Zugang!7q4}
DOCKER=(docker)
docker info >/dev/null 2>&1 || DOCKER=(sudo -n docker)
old=$(mktemp -d)
repair=
cleanup() {
    [ -z "$repair" ] || kill "$repair" 2>/dev/null || true
    "$new/tests/stack.sh" down >/dev/null 2>&1 || true
    rm -rf "$old"
}
trap cleanup EXIT
client() {
    "${DOCKER[@]}" run --rm -i --network host --memory 256m --memory-swap 256m --user "$(id -u):$(id -g)" \
        -e BASE="http://127.0.0.1:$TEST_PORT" -e PASSWORD="$TEST_ADMIN_PASSWORD" \
        python:3.12-slim python - "$1" < "$new/tests/upgrade_check.py"
}

git archive "$commit" | tar -x -C "$old"
cp tests/stack.sh tests/docker-compose.test.yml "$old/tests/"
"$new/tests/stack.sh" down >/dev/null 2>&1 || true

echo "== Alte Version ($commit) starten"
# 0.15.2 scheitert auf leerer Datenbank: Migration UND Erstbefüllung legen den Parameter
# 'Webcam' an. Zeile löschen, solange es keine Benutzer gibt; der Container startet
# sich selbst neu (restart: unless-stopped).
(while sleep 2; do
    "$old/tests/stack.sh" psql -qc "DELETE FROM parameter_definitions WHERE name = 'Webcam'
        AND NOT EXISTS (SELECT 1 FROM users)" >/dev/null 2>&1 || true
done) & repair=$!
"$old/tests/stack.sh" up
kill "$repair"; wait "$repair" 2>/dev/null || true; repair=
client anlegen
# Lagen, die sich über die API nicht herstellen lassen
"$old/tests/stack.sh" psql -q -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO bookings (desk_id, user_id, booked_by_id, start_at, end_at, is_full_day, status,
                      reminder_sent, auto_presence, auto_presence_hour, auto_presence_done, created_at)
SELECT d.id, u.id, u.id, current_date - 3, current_date - 2, true, 'active', false, true, 9, true, now()
FROM users u, desks d WHERE u.username = 'altnutzer' ORDER BY d.id LIMIT 1;
SQL

echo "== Auf den aktuellen Stand aktualisieren"
tests/stack.sh up
client pruefen
version=$(tests/stack.sh psql -Atc "SELECT version FROM schema_info")
spuren=$(tests/stack.sh psql -Atc "SELECT count(*) FROM bookings WHERE end_at <= current_date
    AND (auto_presence OR auto_presence_done OR auto_presence_hour <> 8)")
sitzungen=$(tests/stack.sh psql -Atc "SELECT count(*) FROM sessions s JOIN users u ON u.id = s.user_id WHERE NOT u.is_active")
erwartet=$(sed -n 's/^APP_VERSION = "\([^"]*\)".*/\1/p' backend/app/config.py)
[ "$version" = "$erwartet" ] || { echo "Schema-Version $version statt $erwartet" >&2; exit 1; }
[ "$spuren" = 0 ] || { echo "$spuren alte Buchungen mit Anwesenheitsangaben" >&2; exit 1; }
[ "$sitzungen" = 0 ] || { echo "$sitzungen Sitzungen deaktivierter Konten" >&2; exit 1; }
echo "Upgrade-Test bestanden: $commit -> $version"

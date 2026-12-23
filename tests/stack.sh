#!/bin/bash
# Wegwerf-Teststack: eigene Datenbank, eigener Port, berührt ./data nie.
#   tests/stack.sh up               bauen, starten, warten bis bereit
#   tests/stack.sh test [Argumente] frischer Stack + API-Tests (pytest im Container) + Jobprüfungen
#   tests/stack.sh logs | psql ... | down   (down löscht auch die Testdatenbank)
# Mehrere Stacks parallel: TEST_PROJECT und TEST_PORT setzen.
set -euo pipefail
cd "$(dirname "$0")/.."
export TEST_PORT=${TEST_PORT:-18080} TEST_ADMIN_PASSWORD=${TEST_ADMIN_PASSWORD:-Test-Zugang!7q4}
# Sonderzeichen: das Datenbankpasswort darf die Verbindungs-URL nicht zerlegen
export POSTGRES_PASSWORD=${POSTGRES_PASSWORD-'te@st/%41:x'} SECRET_KEY=test INITIAL_ADMIN_PASSWORD=$TEST_ADMIN_PASSWORD
export PUBLIC_BASE_URL=${PUBLIC_BASE_URL:-} TRUSTED_PROXY=${TRUSTED_PROXY:-} APP_LANGUAGE=${APP_LANGUAGE:-} CLAMAV_HOST=${CLAMAV_HOST:-}
export COMPOSE_PROFILES= TIMEZONE=  # nicht aus der .env übernehmen: Der Virenscanner nutzte sonst ./data/clamav
DOCKER=(docker)
docker info >/dev/null 2>&1 || DOCKER=(sudo -n --preserve-env=TEST_PORT,POSTGRES_PASSWORD,SECRET_KEY,INITIAL_ADMIN_PASSWORD,PUBLIC_BASE_URL,TRUSTED_PROXY,APP_LANGUAGE,CLAMAV_HOST,COMPOSE_PROFILES,TIMEZONE docker)
dc() { "${DOCKER[@]}" compose -p "${TEST_PROJECT:-rbtest}" -f docker-compose.yml -f tests/docker-compose.test.yml "$@"; }
up() {
    dc up -d --build --quiet-pull >/dev/null
    for _ in $(seq 90); do
        curl -sf -o /dev/null "http://127.0.0.1:$TEST_PORT/api/health" && return 0
        sleep 1
    done
    dc logs --tail=60 backend >&2; echo "Teststack wurde nicht bereit" >&2; return 1
}
cmd=${1:-test}; shift || true
case $cmd in
    up) up;;
    down) dc down -v --remove-orphans;;
    logs) dc logs --no-color backend;;
    psql) dc exec -T db psql -U deskbooking -d deskbooking "$@";;
    test)
        dc down -v >/dev/null 2>&1 || true
        up
        "${DOCKER[@]}" run --rm --network host --memory 1g --memory-swap 1g --user "$(id -u):$(id -g)" \
            -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e TEST_BASE_URL="http://127.0.0.1:$TEST_PORT" \
            -e TEST_ADMIN_PASSWORD="$TEST_ADMIN_PASSWORD" -v "$PWD":/w:ro -w /w python:3.12-slim \
            sh -c 'pip install -q --user --disable-pip-version-check pytest requests && python -m pytest -p no:cacheprovider -q --ignore=tests/browser --ignore=tests/integration tests "$@"' sh "$@"
        dc exec -T -u appuser backend python - < tests/jobs_check.py
        dc exec -T -u appuser backend python - < tests/auth_race_check.py;;
    *) echo "Unbekannt: $cmd" >&2; exit 2;;
esac

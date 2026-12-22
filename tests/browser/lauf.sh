#!/bin/bash
# Browser-Tests: startet den Wegwerf-Teststack und führt Chromium im Container aus.
#   tests/browser/lauf.sh [pytest-Argumente]   z. B. -k editor
# Exitcode ≠ 0, sobald ein Test scheitert. Läuft auch in GitHub Actions (docker ohne sudo).
#   TEST_PROJECT, TEST_PORT   eigener Stack-Name/Port (mehrere Läufe parallel)
#   STACK_BEHALTEN=1          Stack danach weiterlaufen lassen (schnellere Wiederholung)
#   BROWSER_PROZESSE=4        gleichzeitige Browser
set -euo pipefail
cd "$(dirname "$0")/../.."
export TEST_PROJECT=${TEST_PROJECT:-rbbrowser} TEST_PORT=${TEST_PORT:-18081}
export TEST_ADMIN_PASSWORD=${TEST_ADMIN_PASSWORD:-Test-Zugang!7q4}
IMAGE=${BROWSER_IMAGE:-raumbuchung-browsertest}
DOCKER=(docker)
docker info >/dev/null 2>&1 || DOCKER=(sudo -n docker)

aufraeumen() {
    [ -n "${STACK_BEHALTEN:-}" ] || tests/stack.sh down >/dev/null 2>&1 || true
}
trap aufraeumen EXIT

"${DOCKER[@]}" build -q -t "$IMAGE" tests/browser >/dev/null &
bau=$!
tests/stack.sh up
wait "$bau"

# Im Netz des Stacks (kein Port nach außen); keine Tonausgabe, harte Speichergrenze ohne Swap
im_container() {
    "${DOCKER[@]}" run --rm --init --network "${TEST_PROJECT}_default" \
        --memory 3g --memory-swap 3g --shm-size 512m --user "$(id -u):$(id -g)" \
        -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e TEST_BASE_URL=http://frontend \
        -e TEST_ADMIN_PASSWORD="$TEST_ADMIN_PASSWORD" -v "$PWD":/w:ro -w /w "$IMAGE" \
        python3 -m pytest -p no:cacheprovider -q "$@"
}
# Zuerst allein: Pflichtwechsel des Startkontos (danach ist es für alle Prozesse nutzbar)
im_container tests/browser/test_konto.py -k startkonto
im_container -n "${BROWSER_PROZESSE:-4}" --dist worksteal --durations 5 \
    tests/browser --deselect tests/browser/test_konto.py::test_startkonto "$@"

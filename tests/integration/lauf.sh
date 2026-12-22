#!/bin/bash
# LDAP-/Kerberos-Integrationstests gegen echte Server: OpenLDAP (vier Instanzen mit
# verschiedenen Zertifikaten), Samba als AD-Domänencontroller, MIT-KDC mit zwei Realms.
# Nur Wegwerf-Container ohne zusätzliche Rechte, mit Speichergrenzen, ohne offene Ports.
#   tests/integration/lauf.sh             alles: aufbauen, testen, abräumen
#   tests/integration/lauf.sh up|down     nur aufbauen bzw. abräumen
#   tests/integration/lauf.sh test [...]  nur testen (Argumente gehen an pytest)
set -euo pipefail
cd "$(dirname "$0")"
STACK=${STACK:-../stack.sh}   # Teststack-Skript des Projekts
export TEST_PROJECT=${TEST_PROJECT:-rbldap} TEST_PORT=${TEST_PORT:-18092}
export STACK_NETZ=${TEST_PROJECT}_default
DOCKER=(docker)
docker info >/dev/null 2>&1 || DOCKER=(sudo -n --preserve-env=STACK_NETZ docker)
dc() { "${DOCKER[@]}" compose -p "$TEST_PROJECT-infra" -f docker-compose.yml "$@"; }
up() {
    "$STACK" up
    dc up -d --build --quiet-pull
    for _ in $(seq 60); do   # die AD-Keytab entsteht als Letztes
        dc exec -T kdc bash -c 'test -s /zertifikate/ca.pem && test -s /zertifikate/ad.keytab &&
            : </dev/tcp/ldap.firma.test/389 && : </dev/tcp/dc1.ad.test/636' 2>/dev/null && break
        sleep 2
    done
    # Interne Zertifizierungsstelle wie in docs/BETRIEB.md beschrieben hinterlegen
    dc exec -T kdc cat /zertifikate/ca.pem |
        "${DOCKER[@]}" exec -i "$TEST_PROJECT-backend-1" sh -c 'cat > /data/ldap-ca.pem'
}
tests() {
    dc exec -T -w /tests -e PYTHONDONTWRITEBYTECODE=1 -e "TEST_ADMIN_PASSWORD=${TEST_ADMIN_PASSWORD:-Test-Zugang!7q4}" \
        kdc python3 -m pytest -p no:cacheprovider -q --tb=short "$@"
}
down() { dc down -v --rmi local --remove-orphans; "$STACK" down; }
cmd=${1:-alles}; shift || true
case $cmd in
    up) up;;
    test) tests "$@";;
    down) down;;
    alles) trap down EXIT; up; tests;;
    *) echo "Unbekannt: $cmd" >&2; exit 2;;
esac

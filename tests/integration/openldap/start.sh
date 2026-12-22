#!/bin/bash
# Vier slapd-Instanzen mit gleichem Datenbestand, je eigenem Zertifikat:
#   389/636   gültig (von der Test-CA)      1389/1636 selbstsigniert
#   2389/2636 abgelaufen                    3389      ohne TLS
# Falscher Hostname: Netz-Alias falsch.firma.test (steht in keinem Zertifikat).
set -euo pipefail
Z=/zertifikate; W=/tmp/ldap; H=ldap.firma.test
rm -rf "$W"; mkdir -p "$W"; cd "$W"
SAN="subjectAltName=DNS:$H"
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=Test-CA" -keyout ca.key -out ca.pem 2>/dev/null
touch index.txt; echo "unique_subject = no" > index.txt.attr; echo 01 > serial
cat > ca.cnf <<C
[ca]
default_ca = d
[d]
database = $W/index.txt
serial = $W/serial
new_certs_dir = $W
default_md = sha256
policy = p
copy_extensions = copy
[p]
commonName = supplied
C
zert() { # name startdatum enddatum
    openssl req -newkey rsa:2048 -nodes -subj "/CN=$H" -addext "$SAN" -keyout "$1.key" -out "$1.csr" 2>/dev/null
    openssl ca -batch -notext -config ca.cnf -cert ca.pem -keyfile ca.key -in "$1.csr" -out "$1.pem" \
        -startdate "$2" -enddate "$3" 2>/dev/null
}
zert gueltig "$(date -u -d '-1 day' +%Y%m%d%H%M%SZ)" "$(date -u -d '+30 days' +%Y%m%d%H%M%SZ)"
zert abgelaufen 20200101000000Z 20210101000000Z
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=$H" -addext "$SAN" \
    -keyout selbst.key -out selbst.pem 2>/dev/null
bash /opt/openldap/daten.sh > daten.ldif
instanz() { # name ldap-port ldaps-port|-
    mkdir -p "$W/$1.db"
    {   for s in core cosine inetorgperson; do echo "include /etc/ldap/schema/$s.schema"; done
        cat <<C
include /opt/openldap/ad.schema
modulepath /usr/lib/ldap
moduleload back_mdb
pidfile $W/$1.pid
sizelimit 500
C
        [ "$3" = - ] || printf 'TLSCACertificateFile %s/ca.pem\nTLSCertificateFile %s/%s.pem\nTLSCertificateKeyFile %s/%s.key\n' "$W" "$W" "$1" "$W" "$1"
        cat <<C
database mdb
maxsize 67108864
suffix "dc=firma,dc=test"
rootdn "cn=admin,dc=firma,dc=test"
rootpw Admin-Pass!123
directory $W/$1.db
access to attrs=userPassword by anonymous auth by * none
access to * by users read by * none
C
    } > "$1.conf"
    slapadd -f "$1.conf" -l daten.ldif
    urls="ldap://:$2"; [ "$3" = - ] || urls="$urls ldaps://:$3"
    slapd -f "$1.conf" -h "$urls" -d 0 &
}
instanz gueltig 389 636
instanz selbst 1389 1636
instanz abgelaufen 2389 2636
instanz ohnetls 3389 -
cp ca.pem "$Z/ca.pem"
wait -n

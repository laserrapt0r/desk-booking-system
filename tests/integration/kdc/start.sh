#!/bin/bash
# MIT-KDC für zwei Realms mit Vertrauensstellung FREMD.TEST -> FIRMA.TEST.
# Dient zugleich als Testclient (kinit, curl --negotiate, pytest).
set -euo pipefail
cp /opt/kdc/krb5.conf /etc/krb5.conf
D=/var/lib/krb5kdc; T=/opt/keytabs; mkdir -p "$T" /etc/krb5kdc
{   echo "[realms]"
    for r in FIRMA.TEST FREMD.TEST; do
        printf '%s = {\n database_name = %s/%s\n key_stash_file = /etc/krb5kdc/stash.%s\n}\n' "$r" "$D" "$r" "$r"
    done; } > /etc/krb5kdc/kdc.conf
a() { r=$1; shift; kadmin.local -r "$r" -q "$*" >/dev/null; }
for r in FIRMA.TEST FREMD.TEST; do
    kdb5_util create -s -r "$r" -P master >/dev/null
    a "$r" "addprinc -pw Vertrauen!1 krbtgt/FIRMA.TEST@FREMD.TEST"
    a "$r" "addprinc -pw Nutzer-Pass!1 mmuster@$r"
done
for n in jmüller nichtimad deaktiviert admin doppelt chef wettlauf langname; do
    a FIRMA.TEST "addprinc -pw Nutzer-Pass!1 $n"
done
a FIRMA.TEST "addprinc -pw Dienst HTTP/buchung.firma.test"
a FIRMA.TEST "addprinc -pw Dienst HTTP/anderer.firma.test"
a FIRMA.TEST "ktadd -norandkey -k $T/gut.keytab HTTP/buchung.firma.test"
a FIRMA.TEST "ktadd -norandkey -k $T/anderer.keytab HTTP/anderer.firma.test"
exec krb5kdc -n -r FIRMA.TEST -r FREMD.TEST

#!/bin/bash
# Testkonten im Samba-AD (offline, direkt in der sam.ldb)
set -euo pipefail
P='Nutzer-Pass!1'
st() { samba-tool "$@" >/dev/null; }
st domain passwordsettings set --complexity=off --min-pwd-length=1 --max-pwd-age=0 --account-lockout-threshold=0
st user create svc-buchung 'Dienst-Pass!1'
st user create mmuster "$P" --given-name=Max --surname=Muster --mail-address=max@ad.test
st user create abteilung.leiterin "$P" --given-name=Änne --surname=Größe --mail-address=aenne@ad.test
st user create gesperrt "$P" --given-name=Gerd --surname=Gesperrt
st user disable gesperrt
st user create abgelaufen "$P" --given-name=Abel --surname=Abgelaufen
st user setexpiry abgelaufen --days=0
st user create mustchange "$P" --must-change-at-next-login
st user create umlautä "$P" --given-name=Uwe --surname=Umlaut
st user create ohneupn "$P" --given-name=Otto --surname=OhneUpn
for i in $(seq 1 14); do st user create "massen$i" "$P" --given-name=Massen --surname="Test$i"; done
for g in Buchung-Admins Buchung-Aussen Buchung-Innen; do st group add "$g"; done
# samba-tool scheitert an Kommas im Gruppennamen: direkt per LDIF anlegen
ldbadd -H /var/lib/samba/private/sam.ldb >/dev/null <<'L'
dn: CN=Nord\, Verwaltung,CN=Users,DC=ad,DC=test
objectClass: group
sAMAccountName: Nord-Verwaltung
L
st group addmembers Buchung-Admins mmuster
st group addmembers Nord-Verwaltung abteilung.leiterin
st group addmembers Buchung-Aussen Buchung-Innen
st group addmembers Buchung-Innen abteilung.leiterin
st computer create PC01
st user setpassword 'PC01$' --newpassword='Rechner-Pass!1'
# SPN und Keytab wie im echten AD (setspn/ktpass)
st user create svc-http 'Http-Pass!1'
st spn add HTTP/buchung.ad.test svc-http
st domain exportkeytab /zertifikate/ad.keytab --principal=HTTP/buchung.ad.test
chmod 644 /zertifikate/ad.keytab

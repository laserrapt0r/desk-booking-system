#!/bin/bash
# Erzeugt den LDIF-Datenbestand (Passwort aller Personen: Nutzer-Pass!1)
B=dc=firma,dc=test
cat <<L
dn: $B
objectClass: domain
dc: firma

dn: ou=Personen,$B
objectClass: organizationalUnit
ou: Personen

dn: ou=Extern,$B
objectClass: organizationalUnit
ou: Extern

dn: cn=dienst,$B
objectClass: organizationalRole
objectClass: simpleSecurityObject
cn: dienst
userPassword: Dienst-Pass!1

dn: ou=Verweis,$B
objectClass: referral
objectClass: extensibleObject
ou: Verweis
ref: ldap://kdc.firma.test:4389/ou=Verweis,$B

L
b64() { printf %s "$1" | base64 -w0; }
nr=0
person() { # sam upn anzeigename [weitere LDIF-Zeilen] ; OU über $OU
    nr=$((nr + 1))
    echo "dn: cn=p$nr,ou=${OU:-Personen},$B"
    echo "objectClass: user"; echo "cn: p$nr"
    echo "sn:: $(b64 "Nachname$nr")"; echo "givenName: Vorname$nr"
    [ -z "$1" ] || echo "sAMAccountName:: $(b64 "$1")"
    [ -z "$2" ] || echo "userPrincipalName:: $(b64 "$2")"
    [ -z "$3" ] || echo "displayName:: $(b64 "$3")"
    [ -n "${OHNE_GUID:-}" ] || echo "objectGUID:: $(printf "%016d" "$nr" | base64 -w0)"
    echo "userPassword: Nutzer-Pass!1"
    [ -z "${4:-}" ] || printf '%s\n' "$4"
    echo
}
lang() { printf "%0$1d" 0 | tr 0 "$2"; }
G="ou=Gruppen,$B"
person mmuster mmuster@firma.test 'Max Muster' "mail: max@firma.test
userAccountControl: 512
memberOf: CN=Buchung-Admins,$G"
person jmüller jörg.müller@firma.test 'Jörg Müller-Lüdenscheidt' 'mail: joerg@firma.test'
person 'o(klammer)*x\y' 'o(klammer)*x\y@firma.test' 'Otto (Klammer) *'
person deaktiviert deaktiviert@firma.test 'Dea Aktiviert' 'userAccountControl: 514'
person doppelt doppelt1@firma.test 'Doppelt Eins'
OU=Extern person doppelt doppelt2@extern.test 'Doppelt Zwei'
person chef chef@firma.test 'Echte Chefin'
OU=Extern person fremd chef 'Fremder mit UPN chef'
person admin admin 'AD-Admin mit UPN admin'
person langname langname@firma.test "$(lang 256 L)"
person langupn "$(lang 250 u)@firma.test" 'Langer UPN'
person ohneupn '' 'Ohne UPN'
OHNE_GUID=1 person ohneguid ohneguid@firma.test 'Ohne GUID'
person ohnename ohnename@firma.test ''
person umbenannt umbenannt@firma.test 'Vor Umbenennung' "mail: alt@firma.test"
person neuanlage neuanlage@firma.test 'Alte Kennung'
person wettlauf wettlauf@firma.test 'Wettlauf'
person gruppen gruppen@firma.test 'Gruppen' "memberOf: CN=Buchung-Aussen,$G"
person komma komma@firma.test 'Komma' "memberOf: CN=Nord\\, Verwaltung,$G"
person fremdou fremdou@firma.test 'Fremde OU' "memberOf: CN=Buchung-Admins,ou=Extern,$B"
person html html@firma.test '<img src=x onerror=alert(1)>'
person nurbuchung nurbuchung@firma.test 'Nie Angemeldet' 'mail: nie@firma.test'
for i in $(seq 1 14); do person "massen$i" "massen$i@firma.test" "Massen Test $i"; done

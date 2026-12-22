#!/bin/bash
# Samba als echter AD-Domänencontroller, ohne zusätzliche Capabilities:
# posix:eadb legt die NT-ACLs in einer TDB ab statt in security.*-xattrs
# (dafür wäre CAP_SYS_ADMIN nötig).
set -euo pipefail
PW='Admin-Pass!123'
EADB=/var/lib/samba/private/eadb.tdb
if [ ! -f /var/lib/samba/private/sam.ldb ]; then
    rm -f /etc/samba/smb.conf
    samba-tool domain provision --realm=AD.TEST --domain=AD --server-role=dc \
        --dns-backend=NONE --adminpass="$PW" --host-name=dc1 \
        --option="posix:eadb=$EADB" --option="ldap server require strong auth=no" \
        --option="bind interfaces only=no" >/tmp/provision.log 2>&1 || { tail -40 /tmp/provision.log; exit 1; }
    bash /opt/samba/daten.sh
fi
cp /var/lib/samba/private/krb5.conf /etc/krb5.conf
exec samba --foreground --no-process-group --debug-stdout -d1

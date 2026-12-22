# Testinfrastruktur für die LDAP-/Kerberos-Integrationstests (nie produktiv nutzen)
FROM debian:12-slim AS basis
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates

FROM basis AS openldap
RUN apt-get install -y --no-install-recommends slapd ldap-utils && rm -rf /var/lib/ldap/* /etc/ldap/slapd.d
COPY openldap/ /opt/openldap/
CMD ["bash", "/opt/openldap/start.sh"]

FROM basis AS samba
RUN apt-get install -y --no-install-recommends samba samba-ad-dc samba-ad-provision samba-dsdb-modules samba-vfs-modules winbind ldb-tools krb5-user python3-setproctitle
COPY samba/ /opt/samba/
CMD ["bash", "/opt/samba/start.sh"]

FROM basis AS kdc
RUN apt-get install -y --no-install-recommends krb5-kdc krb5-admin-server krb5-user curl python3-pytest python3-requests python3-gssapi python3-ldap3
COPY kdc/ /opt/kdc/
CMD ["bash", "/opt/kdc/start.sh"]

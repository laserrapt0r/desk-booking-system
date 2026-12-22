#!/bin/sh
# Vorgelagerter HTTPS-Proxy: TRUSTED_PROXY (IP des Proxys, z. B. 172.18.0.5; mehrere durch
# Komma/Leerzeichen getrennt; enge Netze ab /16 bzw. IPv6 ab /48 erlaubt; leer = keiner). Nur von diesen Adressen wird X-Forwarded-For als echte
# Client-IP übernommen (ngx_http_realip_module). Ohne die Variable bleiben gefälschte
# X-Forwarded-For/X-Real-IP-Header wirkungslos (nginx.conf setzt beide auf $remote_addr).
set -eu

OUT=/etc/nginx/conf.d/00-trusted-proxy.conf
VALUE=$(printf '%s' "${TRUSTED_PROXY:-}" | tr ',' ' ')

if [ -z "$(printf '%s' "$VALUE" | tr -d ' \t')" ]; then
    echo "# Kein TRUSTED_PROXY gesetzt: Client-IP = direkte Verbindungsadresse" > "$OUT"
    echo "$0: kein TRUSTED_PROXY gesetzt – X-Forwarded-For wird ignoriert"
    exit 0
fi

valid_ipv4() {
    printf '%s' "$1" | grep -Eq '^((25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])\.){3}(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])(/([0-9]|[12][0-9]|3[0-2]))?$'
}
valid_ipv6() {
    printf '%s' "$1" | grep -Eq '^[0-9A-Fa-f:.]*:[0-9A-Fa-f:.]*(/([0-9]|[1-9][0-9]|1[01][0-9]|12[0-8]))?$' \
        && [ "$(printf '%s' "${1%%/*}" | tr -cd ':' | wc -c)" -le 7 ]
}

{
    echo "# Erzeugt aus TRUSTED_PROXY durch $0"
    for entry in $VALUE; do
        if valid_ipv4 "$entry"; then
            min=16
        elif valid_ipv6 "$entry"; then
            min=48
        else
            echo "FEHLER: TRUSTED_PROXY enthält ungültigen Wert '$entry' (erwartet die IP-Adresse des Proxys, z. B. 172.18.0.5)." >&2
            exit 1
        fi
        # Zu weite Netze ablehnen (jedes /0, IPv4 kürzer als /16, IPv6 kürzer als /48):
        # sonst könnten beliebige Clients ihre IP per X-Forwarded-For fälschen
        case "$entry" in
            */*)
                prefix=${entry##*/}
                if [ "$prefix" -lt "$min" ]; then
                    echo "FEHLER: TRUSTED_PROXY='$entry' ist ein zu weites Netz (mindestens /$min) – bitte nur die Adresse des Proxys eintragen, z. B. 172.18.0.5." >&2
                    exit 1
                fi;;
        esac
        echo "set_real_ip_from $entry;"
    done
    echo "real_ip_header X-Forwarded-For;"
    echo "real_ip_recursive on;"
} > "$OUT.tmp" || { rm -f "$OUT.tmp"; exit 1; }
mv "$OUT.tmp" "$OUT"
echo "$0: vertrauenswürdiger Proxy: $VALUE"

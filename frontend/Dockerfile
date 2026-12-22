# nginx:alpine ist ein gleitender Tag – jeder Build zieht die aktuelle Version;
# zusätzlich werden die Alpine-Pakete beim Build aktualisiert.
# Das Frontend nutzt bewusst KEINE externen JS-Bibliotheken (kein npm) –
# Aktualität wird über Image-Rebuilds sichergestellt.
FROM nginx:alpine

RUN apk upgrade --no-cache

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
# Schreibt beim Start aus TRUSTED_PROXY die realip-Konfiguration (vorgelagerter Proxy)
COPY docker-entrypoint.d/15-trusted-proxy.sh /docker-entrypoint.d/15-trusted-proxy.sh
RUN chmod 755 /docker-entrypoint.d/15-trusted-proxy.sh
COPY public /usr/share/nginx/html

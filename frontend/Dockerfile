# nginx:alpine ist ein gleitender Tag – jeder Build zieht die aktuelle Version;
# zusätzlich werden die Alpine-Pakete beim Build aktualisiert.
# Das Frontend nutzt bewusst KEINE externen JS-Bibliotheken (kein npm) –
# Aktualität wird über Image-Rebuilds sichergestellt.
FROM nginx:alpine

RUN apk upgrade --no-cache

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY public /usr/share/nginx/html

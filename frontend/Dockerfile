# Nginx sin privilegios (usuario no-root, puerto 8080).
FROM nginxinc/nginx-unprivileged:alpine
# Parche puntual: brotli-libs CVE-2026-111497 (corregido en 1.2.1-r0).
USER root
RUN apk upgrade --no-cache brotli-libs
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1

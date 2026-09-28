#!/usr/bin/env bash
# Get the first HTTPS certificate, then start nginx. Run once on the server, after
# deploy/deploy.sh has started the app, with DOMAIN and CERTBOT_EMAIL set in .env and the
# domain's A record pointing at this instance.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
: "${DOMAIN:?Set DOMAIN in .env}" "${CERTBOT_EMAIL:?Set CERTBOT_EMAIL in .env}"
mkdir -p certbot/www certbot/conf

# nginx cannot start with the HTTPS block before the certificate exists, so answer the
# challenge from a temporary HTTP-only nginx.
docker compose stop nginx 2>/dev/null || true
docker rm -f rethread-acme >/dev/null 2>&1 || true
docker run -d --name rethread-acme -p 80:80 -e DOMAIN="$DOMAIN" \
  -v "$PWD/deploy/nginx/bootstrap:/etc/nginx/templates:ro" \
  -v "$PWD/deploy/nginx/default.conf:/etc/nginx/conf.d/default.conf:ro" \
  -v "$PWD/certbot/www:/var/www/certbot:ro" nginx:1.27-alpine >/dev/null
trap 'docker rm -f rethread-acme >/dev/null 2>&1 || true' EXIT
sleep 2

docker compose --profile certbot run --rm certbot certonly --webroot \
  --webroot-path /var/www/certbot --email "$CERTBOT_EMAIL" --agree-tos --no-eff-email \
  -d "$DOMAIN"

docker rm -f rethread-acme >/dev/null
docker compose up -d nginx
echo "HTTPS is up: https://$DOMAIN/console"

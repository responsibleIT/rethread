#!/usr/bin/env bash
# Renew the certificate if it is close to expiry (certbot decides), then reload nginx so it
# serves the new one. Run from cron twice a day; it does nothing most days.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
docker compose --profile certbot run --rm certbot renew --webroot --webroot-path /var/www/certbot --quiet
docker compose exec -T nginx nginx -s reload

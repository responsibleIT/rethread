#!/usr/bin/env bash
# Create the server's .env from deploy/env.production.example, with the database password
# and staff token generated. Run once on the server; it never overwrites an existing .env.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env ]; then
  echo ".env already exists; not touching it. Edit it by hand, or move it away first."
  exit 1
fi
umask 077
password=$(openssl rand -hex 24)
token=$(openssl rand -hex 24)
sed -e "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$password/" \
    -e "s/^STAFF_TOKEN=$/STAFF_TOKEN=$token/" \
    deploy/env.production.example > .env
chmod 600 .env
echo ".env created (readable by you only), with a generated database password and staff token."
echo "Your staff token, for signing in to the console (also in .env):"
echo "  $token"
echo
echo "Still to fill in, with: nano .env"
grep -nE '^(DOMAIN|CERTBOT_EMAIL|RETHREAD_PROXY_KEY)=$' .env | sed 's/^/  line /'

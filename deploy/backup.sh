#!/usr/bin/env bash
# Dump the Rethread database to backups/, keep the last 14, and copy to S3 if configured.
#
#   deploy/backup.sh                       # from the repository root on the server
#   BACKUP_S3_URI=s3://bucket/rethread deploy/backup.sh
#
# Run it before every deploy (deploy.sh does) and nightly from cron. The dump holds the
# decision log and, while storage is on, participants' messages: keep backups private.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; [ -f .env ] && . ./.env; set +a
mkdir -p backups
chmod 700 backups
file="backups/rethread-$(date +%Y%m%d-%H%M%S).sql.gz"

docker compose exec -T db pg_dump -U "${POSTGRES_USER:-rethread}" "${POSTGRES_DB:-rethread}" \
  | gzip > "$file"
chmod 600 "$file"
echo "backup: $file ($(du -h "$file" | cut -f1))"

# Keep the most recent 14.
ls -1t backups/rethread-*.sql.gz | tail -n +15 | xargs -r rm --

if [ -n "${BACKUP_S3_URI:-}" ]; then
  aws s3 cp "$file" "$BACKUP_S3_URI/" --only-show-errors
  echo "copied to $BACKUP_S3_URI/"
fi

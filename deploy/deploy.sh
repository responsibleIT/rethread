#!/usr/bin/env bash
# Deploy a version of Rethread on the server, with the careful steps in order.
#
#   deploy/deploy.sh                    # the latest main
#   deploy/deploy.sh v2026.10-pilot     # a tag: exactly what runs on the day
#
# It refuses to run while a round is live, because a restart ends the round for everyone
# (OVERVIEW section 7). FORCE=1 overrides that, for emergencies only.
set -euo pipefail
cd "$(dirname "$0")/.."
version="${1:-main}"

[ -f .env ] || { echo "No .env here. Copy deploy/env.production.example to .env first."; exit 1; }
set -a; . ./.env; set +a
if [ "${COMPOSE_FILE:-}" != "compose.yaml" ]; then
  echo "Refusing: the server's .env must set COMPOSE_FILE=compose.yaml (no development extras)."
  exit 1
fi
export COMPOSE_FILE

# Nothing required may be empty: better to stop here than to start half configured.
missing=()
required=(POSTGRES_PASSWORD STAFF_TOKEN)
if [ "${NGINX_TEMPLATES:-templates}" = "http-only" ]; then
  echo "WARNING: NGINX_TEMPLATES=http-only. Plain HTTP by IP address, unencrypted: testing only."
else
  required+=(DOMAIN CERTBOT_EMAIL)
fi
for name in "${required[@]}"; do
  [ -n "${!name:-}" ] || missing+=("$name")
done
if [ "${CLASSIFIER_BACKEND:-}" = "litellm" ] && [ -z "${RETHREAD_PROXY_KEY:-}" ]; then
  missing+=("RETHREAD_PROXY_KEY")
fi
if [ ${#missing[@]} -gt 0 ]; then
  echo "Refusing: these are still empty in .env: ${missing[*]}"
  exit 1
fi

# 1. Never during a live round.
if curl -sf http://127.0.0.1:8000/api/health >/dev/null; then
  live=$(curl -s -H "Authorization: Bearer ${STAFF_TOKEN:-}" http://127.0.0.1:8000/api/staff/sessions \
    | python3 -c 'import json,sys
try:
    print(" ".join(s["join_code"] for s in json.load(sys.stdin) if s["phase"] == "round"))
except Exception:
    print("")')
  if [ -n "$live" ] && [ "${FORCE:-}" != "1" ]; then
    echo "Refusing: a round is live ($live). Deploying now would end it. Try again after it."
    exit 1
  fi
fi

# 2. A backup first, in case a migration goes wrong.
if docker compose ps --status running db 2>/dev/null | grep -q db; then
  deploy/backup.sh
fi

# 3. The requested version: a tag exactly, or a branch fast-forwarded.
git fetch --tags --prune --quiet
if git rev-parse -q --verify "refs/tags/$version" >/dev/null; then
  git checkout --quiet "refs/tags/$version"
else
  git checkout --quiet "$version"
  git merge --quiet --ff-only "origin/$version"
fi
echo "version: $(git describe --tags --always) ($(git log -1 --format=%h))"

# 4. Build and restart. Database migrations run when the app starts.
docker compose up -d --build

# 5. Wait until it answers, then say what is running.
for _ in $(seq 1 60); do
  curl -sf http://127.0.0.1:8000/api/health >/dev/null && break
  sleep 2
done
curl -sf http://127.0.0.1:8000/api/health >/dev/null || { echo "The app did not come up. Check: docker compose logs app"; exit 1; }
curl -s -H "Authorization: Bearer ${STAFF_TOKEN:-}" http://127.0.0.1:8000/api/staff/config \
  | python3 -c 'import json,sys
c = json.load(sys.stdin)
print("running: prompt", c["prompt_hash"], "| writer", c["coach_prompt_hash"], "| storage", c["storage_mode"], "| debug console", c["debug_console"])'

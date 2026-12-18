#!/usr/bin/env bash
# Usage: scripts/factory/verify.sh <checkout-path>
# Rebuilds only the `api` service of the running compose stack (project fantasy-api, port 8000) from
# the given checkout, waits for /docs, then runs the /verify-running-app curl flow. Exits non-zero,
# with output, on any failed step. Pass the main checkout to restore the main stack afterwards.
# The api image runs `alembic upgrade head` on start and shares the db, so a checkout whose
# backend/migrations differs from main's is refused (FACTORY_ALLOW_MIGRATIONS=1 overrides, and
# the restore from main will then need a manual downgrade).
set -euo pipefail
command -v flock >/dev/null || { echo "flock is required (Linux)" >&2; exit 1; }
wt=$(cd "${1:?usage: verify.sh <checkout-path>}" && pwd)
main=$(dirname "$(git -C "$wt" rev-parse --path-format=absolute --git-common-dir)")
exec 9>/tmp/fantasy-factory.lock
flock -n 9 || { echo "another factory task holds the lock" >&2; exit 1; }

api=http://localhost:8000
jar=$(mktemp)
trap 'rm -f "$jar"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
env_file=()
[ -f "$main/.env" ] && env_file=(--env-file "$main/.env")
compose() { docker compose -p fantasy-api "${env_file[@]}" -f "$wt/docker-compose.yml" "$@"; }
docs_code() { curl -s -o /dev/null -w '%{http_code}' $api/docs; }

if [ -z "${FACTORY_ALLOW_MIGRATIONS:-}" ] \
  && ! diff -rq -x __pycache__ "$main/backend/migrations" "$wt/backend/migrations"; then
  fail "backend/migrations differs from main; building would upgrade the shared db"
fi

# Same project name as the main stack, so only `api` is replaced.
compose up -d --build --no-deps api || fail "docker build/up"
for _ in $(seq 60); do
  [ "$(docs_code)" = 200 ] && break
  sleep 2
done
[ "$(docs_code)" = 200 ] || { compose logs --tail 40 api; fail "/docs never returned 200"; }
echo "docs -> 200"

# call <expected-status> <label> <curl args...>: prints status and body (left in $body), fails on mismatch.
call() {
  local want=$1 label=$2 out code
  shift 2
  out=$(curl -s -w '\n%{http_code}' -b "$jar" -c "$jar" -H 'X-Requested-With: curl' "$@") \
    || fail "$label: curl error"
  code=${out##*$'\n'}
  body=${out%$'\n'*}
  echo "$label -> $code ${body:0:200}"
  [ "$code" = "$want" ] || fail "$label expected $want"
}

u="factory$(date +%s%N)"
call 201 register -X POST $api/api/v1/auth/register -H 'Content-Type: application/json' \
  -d "{\"username\":\"$u\",\"email\":\"$u@example.com\",\"password\":\"factory-pass-1\"}"
call 204 login -X POST $api/api/v1/auth/login -d "username=$u" -d "password=factory-pass-1"
call 201 create_game -X POST $api/api/v1/games -H 'Content-Type: application/json' -d '{"num_teams": 8}'
gid=$(echo "$body" | python3 -c 'import json,sys; print(json.load(sys.stdin)["game_id"])') || fail "no game id"
call 200 pool $api/api/v1/games/$gid/pool
echo "OK: verified $wt"

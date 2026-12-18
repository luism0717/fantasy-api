#!/usr/bin/env bash
# Usage: scripts/factory/verify.sh <checkout-path>
# Rebuilds only the `api` service of the running compose stack (project fantasy-api, port 8000) from
# the given checkout, waits for /docs, then runs the /verify-running-app curl flow. Exits non-zero,
# with output, on any failed step. Pass the main checkout to restore the main stack afterwards.
# The api image runs `alembic upgrade head` on start and shares the db, so a checkout whose
# backend/migrations differs from the main checkout's (what a restore runs) is refused;
# FACTORY_ALLOW_MIGRATIONS=1 overrides, and the restore will then need a manual downgrade.
# Verifying the main checkout itself is never refused. Needs git >= 2.31, curl >= 7.79.
set -euo pipefail
command -v flock >/dev/null || { echo "flock is required (Linux)" >&2; exit 1; }
printf '7.79\n%s\n' "$(curl --version | awk 'NR==1{print $2}')" | sort -V -C || { echo "curl >= 7.79 required" >&2; exit 1; }
wt=$(cd "${1:?usage: verify.sh <checkout-path>}" && pwd -P)
common=$(git -C "$wt" rev-parse --path-format=absolute --git-common-dir)
[[ $common == /* && $common != *$'\n'* ]] || { echo "git >= 2.31 required" >&2; exit 1; }
main=$(dirname "$common")
exec 9>/tmp/fantasy-factory.lock
echo "waiting for lock (up to 600s)"
flock -w 600 9 || { echo "timed out after 600s: another factory task holds the lock" >&2; exit 1; }

api=http://localhost:8000
jar=$(mktemp)
replaced=
cleanup() {
  local rc=$?
  rm -f "$jar"
  [ "$rc" = 0 ] || [ -z "$replaced" ] || [ "$wt" = "$main" ] \
    || echo "api may have been replaced from $wt; restore main with: $(realpath "$0") $main" >&2
}
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
env_file=()
[ -f "$main/.env" ] && env_file=(--env-file "$main/.env")
compose() { docker compose -p fantasy-api "${env_file[@]}" -f "$wt/docker-compose.yml" "$@"; }
docs_code() { curl -s -o /dev/null -w '%{http_code}' $api/docs; }

if [ "$wt" != "$main" ] && [ -z "${FACTORY_ALLOW_MIGRATIONS:-}" ]; then
  diff -rq -x __pycache__ "$main/backend/migrations" "$wt/backend/migrations" \
    || fail "backend/migrations differs from the main checkout's; building would upgrade the shared db"
fi
git -C "$main" diff --quiet origin/main -- backend/migrations \
  || echo "warning: main checkout's migrations differ from origin/main" >&2

# Same project name as the main stack, so only `api` is replaced.
replaced=1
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

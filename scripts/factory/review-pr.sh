#!/usr/bin/env bash
# Usage: scripts/factory/review-pr.sh [--dry-run] <pr-number>
# Runs `/code-review high <PR>` in a fresh headless session (no author transcript) from a throwaway
# worktree at the PR head SHA, and posts the findings as ONE PR comment. A comment by the current gh
# user carrying the marker for that SHA makes the script skip. --dry-run skips that check and prints
# the comment instead of posting. Exits non-zero, with output, on any failure.
set -euo pipefail
dry=
[ "${1:-}" = --dry-run ] && { dry=1; shift; }
pr=${1:?usage: review-pr.sh [--dry-run] <pr-number>}
[[ $pr =~ ^[0-9]+$ ]] || { echo "PR number must be numeric" >&2; exit 1; }
cd "$(dirname "$0")/../.."
command -v flock >/dev/null || { echo "flock is required (Linux)" >&2; exit 1; }
exec 9>"/tmp/fantasy-review-$pr.lock"
flock -n 9 || { echo "a review of PR #$pr is already running" >&2; exit 1; }

sha=$(gh pr view "$pr" --json headRefOid -q .headRefOid)
marker="<!-- factory-review sha=$sha -->"
if [ -z "$dry" ]; then
  me=$(gh api user -q .login)
  mine=$(gh pr view "$pr" --json comments -q ".comments[] | select(.author.login == \"$me\") | .body")
  if grep -qF -- "$marker" <<<"$mine"; then
    echo "PR #$pr already reviewed at $sha; skipping"
    exit 0
  fi
fi

out=$(mktemp)
err=$(mktemp)
wt=$(mktemp -d)
cleanup() { git worktree remove --force "$wt" 2>/dev/null || true; rm -rf "$wt"; rm -f "$out" "$err"; }
trap cleanup EXIT
git fetch -q origin "pull/$pr/head"
[ "$(git rev-parse FETCH_HEAD)" = "$sha" ] || { echo "fetched head is not $sha (PR moved?)" >&2; exit 1; }
git worktree add -q --detach "$wt" "$sha"
[ "$(git -C "$wt" rev-parse HEAD)" = "$sha" ] || { echo "worktree is not at $sha" >&2; exit 1; }

# Edit/Write are denied and Bash is limited to a few exact commands, but this is a guardrail, not a
# sandbox: Read/Grep/Glob can read anything the user can, and the PR's own .claude/ is loaded. Writes
# that slip through land in the throwaway worktree and are discarded.
cd "$wt"
timeout 20m claude -p "/code-review high $pr" --max-turns 60 \
  --allowedTools "Read" "Grep" "Glob" "Bash(git diff origin/main...HEAD)" \
    "Bash(git log --oneline origin/main..HEAD)" "Bash(gh pr view:*)" "Bash(gh pr diff:*)" \
    "Bash(gh issue view:*)" \
  --disallowedTools "Edit" "Write" "NotebookEdit" "Agent" >"$out" 2>"$err" \
  || { echo "review session failed:" >&2; cat "$out" "$err" >&2; exit 1; }
if ! grep -qF '```json' "$out" && ! grep -qi 'no findings' "$out"; then
  echo "output has neither a JSON findings block nor a 'no findings' line:" >&2
  cat "$out" "$err" >&2
  exit 1
fi
# Narrow backstop for a few known token formats; the real guard is the read-only session.
if grep -qE 'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|sk-ant-|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY' "$out"; then
  echo "output matches a known token format; not posting" >&2
  exit 1
fi

# GitHub caps comments at 65536 chars; stay well under.
body=$(printf '%s\n\n## Automated review (head %s)\n\nFresh session, report only.\n\n%s\n' "$marker" "$sha" "$(head -c 60000 "$out")")
if [ -n "$dry" ]; then
  printf '%s\n' "$body"
else
  gh pr comment "$pr" --body "$body"
fi

#!/usr/bin/env bash
# Usage: scripts/factory/review-pr.sh [--dry-run] <pr-number>
# Runs `/code-review high <PR>` in a fresh read-only headless session (no author transcript) and posts
# the findings as ONE PR comment. A comment carrying the marker for the PR's current head SHA is
# skipped, so reruns are no-ops until new commits land. --dry-run prints the comment instead of
# posting. Exits non-zero, with output, on any failure.
set -euo pipefail
dry=
[ "${1:-}" = --dry-run ] && { dry=1; shift; }
pr=${1:?usage: review-pr.sh [--dry-run] <pr-number>}
[[ $pr =~ ^[0-9]+$ ]] || { echo "PR number must be numeric" >&2; exit 1; }
cd "$(dirname "$0")/../.."

sha=$(gh pr view "$pr" --json headRefOid -q .headRefOid)
marker="<!-- factory-review sha=$sha -->"
if gh pr view "$pr" --json comments -q '.comments[].body' | grep -qF -- "$marker"; then
  echo "PR #$pr already reviewed at $sha; skipping"
  exit 0
fi

out=$(mktemp)
err=$(mktemp)
trap 'rm -f "$out" "$err"' EXIT
# Read-only: no Edit/Write, and Bash limited to git/gh view commands. Anything else is denied headless.
timeout 20m claude -p "/code-review high $pr" --max-turns 60 \
  --allowedTools "Read" "Grep" "Glob" "Agent" "Bash(git diff:*)" "Bash(git log:*)" "Bash(git show:*)" \
    "Bash(gh pr view:*)" "Bash(gh pr diff:*)" "Bash(gh issue view:*)" \
  --disallowedTools "Edit" "Write" "NotebookEdit" >"$out" 2>"$err" \
  || { echo "review session failed:" >&2; cat "$out" "$err" >&2; exit 1; }
[ -s "$out" ] || { echo "review session produced no output" >&2; exit 1; }
if grep -qE 'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|sk-ant-|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY' "$out"; then
  echo "output looks like it contains a secret; not posting" >&2
  exit 1
fi

body=$(printf '%s\n\n## Automated review (head %s)\n\nFresh session, report only.\n\n%s\n' "$marker" "$sha" "$(cat "$out")")
if [ -n "$dry" ]; then
  printf '%s\n' "$body"
else
  gh pr comment "$pr" --body "$body"
fi

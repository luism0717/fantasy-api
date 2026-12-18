#!/usr/bin/env bash
# Usage: scripts/factory/new-worktree.sh <issue>
# Creates branch factory/<issue> off origin/main in <main root>/.claude/worktrees/factory-<issue> and prints the path.
# Works from any worktree. Needs git >= 2.31 (rev-parse --path-format).
set -euo pipefail
issue=${1:-}
[[ $issue =~ ^[0-9]+$ ]] || { echo "usage: new-worktree.sh <issue-number>" >&2; exit 1; }
common=$(git rev-parse --path-format=absolute --git-common-dir)
[[ $common == /* && $common != *$'\n'* ]] || { echo "git >= 2.31 required" >&2; exit 1; }
root=$(dirname "$common")
path="$root/.claude/worktrees/factory-$issue"
git -C "$root" fetch -q origin main
git -C "$root" worktree add -q --no-track -b "factory/$issue" "$path" origin/main
echo "$path"

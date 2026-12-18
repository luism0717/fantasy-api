#!/usr/bin/env bash
# Usage: scripts/factory/new-worktree.sh <issue>
# Creates branch factory/<issue> off origin/main in .claude/worktrees/factory-<issue> and prints the path.
set -euo pipefail
issue=${1:-}
[[ $issue =~ ^[0-9]+$ ]] || { echo "usage: new-worktree.sh <issue-number>" >&2; exit 1; }
root=$(git rev-parse --show-toplevel)
path="$root/.claude/worktrees/factory-$issue"
git -C "$root" fetch -q origin main
git -C "$root" worktree add -q -b "factory/$issue" "$path" origin/main
echo "$path"

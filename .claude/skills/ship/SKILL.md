---
name: ship
description: Pre-PR gate - run checks, sync docs, review the diff, and prepare a commit message/PR description. Use only when the user says ship, wrap up, or is ready to commit/PR.
disable-model-invocation: true
---
1. `/check` must pass (mypy is report-only until #1: new errors from this change block, known ones don't).
2. `/sync-docs`.
3. Run the `code-reviewer` agent on `git diff main`; fix important findings.
4. Show `git status --short` and a proposed commit message (`feat:|fix:|docs:|refactor:|test:|chore:` + short imperative summary) and a PR description (what changed, why, how tested).
5. **Stop and ask before** committing, pushing, or opening the PR. On approval: branch off main if on main (`feat/...`/`fix/...`), commit with no Co-Authored-By trailer, push, `gh pr create`.
Never stage `.env`, `data/`, `venv/`, or caches.

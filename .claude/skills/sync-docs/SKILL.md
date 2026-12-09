---
name: sync-docs
description: Audit and update the markdown docs (README, docs/*, CONTRIBUTING) so they match the code. Use after any feature, refactor, route, model, migration, config or tooling change, and before shipping.
---
1. Get the change set: `git diff main --stat` plus `git status --short`.
2. Map changes to docs using the table in CLAUDE.md ("Docs must stay in sync"). Read only the affected docs.
3. Verify claims against code, don't trust the doc: route tables vs `app/routers/` + `app/main.py`, file tree vs `ls app tests`, migration list vs `migrations/versions/`, env vars vs `app/config.py` and `.env.example`, commands vs `.github/workflows/ci.yml`.
4. Edit docs minimally: fix what is wrong or missing, keep existing tone/format, no rewrites. Update the README roadmap summary to match the milestones.
5. Output: list of docs changed with one line each, plus docs checked and found current. Do not commit.

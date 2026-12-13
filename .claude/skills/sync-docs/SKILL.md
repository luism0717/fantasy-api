---
name: sync-docs
description: Audit and update the markdown docs (README, docs/*, CONTRIBUTING) so they match the code. Use after any feature, refactor, route, model, migration, config or tooling change, and before shipping.
---
1. Get the change set: `git diff main --stat` plus `git status --short`.
2. Map changes to docs using the table below. Read only the affected docs.
   - routes/auth requirements -> `docs/api.md`
   - models, data flow, auth, deployment -> `docs/architecture.md` (+ README mermaid if the flow changes)
   - file/dir added, moved, removed; migrations list -> `docs/project-structure.md`
   - setup, env vars, commands -> `docs/local-setup.md`, `backend/.env.example`
   - `frontend/` files added, moved, removed -> `docs/project-structure.md`; its scripts, env vars, Node version -> `docs/local-setup.md`, `CONTRIBUTING.md`; screens/routes/conventions that differ from the design -> `docs/design/frontend.md`
   - `docker-compose.yml`, `.github/workflows/*` -> commands/checks docs: `docs/local-setup.md`, `CONTRIBUTING.md`
   - workflow/style/checks -> `CONTRIBUTING.md`
   - features, stack, roadmap -> `README.md`
   - new concept learned -> `docs/learning-notes.md`
   - design/spikes -> `docs/design/`, `docs/spike-*.md`
3. Verify claims against code, don't trust the doc: route tables vs `backend/app/routers/` + `backend/app/main.py`, file tree vs `ls backend/app backend/tests`, migration list vs `backend/migrations/versions/`, env vars vs `backend/app/config.py` and `backend/.env.example`, commands vs `.github/workflows/ci.yml` and `frontend.yml`, `frontend/package.json` scripts, `ls frontend/src frontend/src/features`.
4. Edit docs minimally: fix what is wrong or missing, keep existing tone/format, no rewrites. Update the README roadmap summary to match the milestones.
5. Output: list of docs changed with one line each, plus docs checked and found current. Do not commit.

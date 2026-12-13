# fantasy-api

FastAPI + PostgreSQL + SQLAlchemy + Alembic learning project. Layout: `docs/project-structure.md`.

## Direction
Fantasy football "all-time" game on nflverse data: spin a random season, snake-draft a team, simulate season + playoffs (solo mode vs AI teams).
Design: `docs/design/fantasy-all-time.md` (once it exists). Roadmap: GitHub issues/milestones.

## Hard rules (from past sessions)
- **Never `git commit`, `git push`, or open a PR unless explicitly asked** (`.claude/settings.json` prompts on each). "Make changes" / "update the readme" means edit files only.
- Don't deploy or suggest paid services; the project is intentionally undeployed.
- No new files beyond the layering and what the task needs; ask before adding any others.

## Code standards
- Minimal code: smallest change that solves the task. No speculative abstractions, unused params, dead code, or comments restating the code.
- Scope first: list every place a change must reach (callers, tests, fixtures, config, exports) before writing. Bug fix: reproduce with a failing test first, grep every caller, fix the root cause once in the shared code. A guard, retry or swallowed error is a fix only if the state it handles is legitimate.
- Reuse in order: existing code, then stdlib/platform, then an installed dependency. Never add a dependency for a few lines.
- Moved or merged code keeps its validation and error handling. Never cut: validation at trust boundaries, data-loss handling, security, accessibility.
- Deliberate shortcut: comment `shortcut: <limit>, <when to upgrade>`.
- End replies with what was skipped or not checked, plus any risk.
- Layering: routers are thin (parse, call service, shape response); logic + queries live in `backend/app/services/`; services raise `ServiceError` subclasses, never `HTTPException`. New routes go under the `/api/v1` router in `backend/app/main.py`. Ruff (`TID251`, `S105`-`S107`) and `backend/tests/test_layering.py` enforce these and config-only-via-`config.py`; a failure's message names the fix.
- Schema change in `backend/app/models.py` => Alembic migration (autogenerate, then review by hand).
- Every behavior change needs a test in `backend/tests/`.
- Type hints on new code (mypy runs with `check_untyped_defs`). No secrets in code; config via `backend/app/config.py`.

## Frontend (`frontend/`, design: `docs/design/frontend.md`)
- Server is the source of truth: no game logic in the browser (no snake order, slot fitting, scoring, bracket math).
- API types come from `npm run gen:api` into `src/api/schema.d.ts` (committed, never hand-edited). All API calls go through `src/api/client.ts` (ESLint bans `fetch`).
- Layout: `src/features/<kebab-name>/` per screen; shared code only when 2+ features use it. `PascalCase.tsx` components, `useThing.ts` hooks, `camelCase.ts` modules (ESLint enforces), tests beside code, no barrel files.
- The backend lacks something the UI needs: run `/api-gap`, don't work around it. No component libraries beyond the design doc (Tailwind + shadcn, added on demand with `npx shadcn add`).
- MSW-mocked tests can't catch frontend/API contract bugs (e.g. form-encoded vs JSON bodies). Run `/verify` for auth/API changes, or say they are unverified.

## Checks & docs
- Start non-trivial tasks with `/work` (bug, feature or refactor playbook; it sequences the skills below and the `code-reviewer` agent).
- Run `/check` before saying "done" (it runs the changed half: backend from `backend/`, frontend from `frontend/`; CI runs ruff, mypy, alembic, pytest, and the frontend.yml steps).
- After any change, run `/docs` (it holds the change-to-doc map).

## Skills
- If a skill's steps prove wrong or incomplete during a task, propose a fix to that skill at the end. If the same multi-step workflow comes up a second time, propose a new skill. Propose only; write nothing until approved.

## Token hygiene
- `git diff --stat` before a full diff; read file ranges, not whole files; `pytest -q` and show only failures.
- Reads of `backend/data`, `.venv`, `node_modules`, `dist`, `.env` and `schema.d.ts` are denied in `.claude/settings.json`; grep `schema.d.ts` for a path or type instead.

# fantasy-api

FastAPI + PostgreSQL + SQLAlchemy + Alembic learning project.

## Direction
Fantasy football "all-time" game on nflverse data: spin a random season, snake-draft a team, simulate season + playoffs (solo mode vs AI teams).
Design: `docs/design/fantasy-all-time.md`. Roadmap: GitHub issues/milestones.

## Hard rules (from past sessions)
- **Never `git commit`, `git push`, or open a PR unless explicitly asked** (`.claude/settings.json` prompts on each). "Make changes" / "update the readme" means edit files only. Exception: a run the human started in autonomous mode under the factory profile may commit, push to `factory/*` branches and open a draft PR (see `/dev-mode`).
- Don't deploy or suggest paid services; the project is intentionally undeployed.
- No new files beyond the layering and what the task needs; ask before adding any others.

## Code standards
- Never weaken a check to pass it (removed ruff/ESLint rule, widened ignore, deleted or skipped test, `test_layering.py` edit): flag it in the reply.
- Minimal code: smallest change that solves the task. No speculative abstractions, unused params, dead code, or comments restating the code.
- Scope first: list every place a change must reach (callers, tests, fixtures, config, exports) before writing. Fix root causes once in shared code: a guard, retry or swallowed error is a fix only if the state it handles is legitimate. Bug and refactor steps live in `/dev-mode`.
- Reuse in order: existing code, then stdlib/platform, then an installed dependency. Never add a dependency for a few lines.
- Moved or merged code keeps its validation and error handling. Never cut: validation at trust boundaries, data-loss handling, security, accessibility.
- Deliberate shortcut: comment `shortcut: <limit>, <when to upgrade>`.
- End replies with what was skipped or not checked, plus any risk.
- Layering: routers are thin (parse, call service, shape response); logic + queries live in `backend/app/services/`; services raise `ServiceError` subclasses, never `HTTPException`; new routes go under the `/api/v1` router in `backend/app/main.py`; config and secrets only via `backend/app/config.py`. Ruff and `backend/tests/test_layering.py` enforce these, and the failure message names the fix. Declare each route's error codes with `responses_for(...)` (`services/errors.py`); the suite fails if a declared 4xx is never tested or a tested 4xx is undeclared.
- Schema change in `backend/app/models.py` => Alembic migration (`/make-migration`; CI's `alembic check` fails without one).
- Every behavior change needs a test in `backend/tests/`. Type hints on new code (ruff `ANN` will enforce this: issue #64).
- Say so when a request is a bad idea or doesn't earn its place. Agreement is not the default.

## Frontend (`frontend/`, design: `docs/design/frontend.md`)
- Server is the source of truth: no game logic in the browser (no snake order, slot fitting, scoring, bracket math).
- API types come from `npm run gen:api` into `src/api/schema.d.ts` (committed, never hand-edited). All API calls go through `src/api/client.ts` (ESLint bans `fetch`).
- Layout: `src/features/<kebab-name>/` per screen; shared code only when 2+ features use it. `PascalCase.tsx` components, `useThing.ts` hooks, `camelCase.ts` modules (ESLint enforces), tests beside code, no barrel files.
- The backend lacks something the UI needs: run `/file-api-gap`, don't work around it. No component libraries beyond the design doc (Tailwind + shadcn, added on demand with `npx shadcn add`).
- MSW-mocked tests can't catch frontend/API contract bugs (e.g. form-encoded vs JSON bodies). Run `/verify-running-app` for auth/API changes, or say they are unverified.

## Checks & docs
- Start non-trivial tasks with `/dev-mode`; it sequences `/run-ci-checks`, `/verify-running-app`, `/simplify`, `/update-docs` and `/code-review`.
- Any change: `/run-ci-checks` before saying "done", `/update-docs` after.

## Skills
- If a skill's steps prove wrong or incomplete during a task, propose a fix to that skill at the end. If the same multi-step workflow comes up a second time, propose a new skill. Propose only; write nothing until approved.

## Token hygiene
- `git diff --stat` before a full diff; read file ranges, not whole files; `pytest -q` and show only failures.
- Reads of `backend/data`, `.venv`, `node_modules`, `dist`, `.env` and `schema.d.ts` are denied in `.claude/settings.json`, and that blocks `grep` on them too. To see what the API offers, grep `backend/openapi.json` (gitignored; run `npm run gen:api` first if it is missing or the backend changed) or read `backend/app/routers/`.

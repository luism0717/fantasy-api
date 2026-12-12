# fantasy-api

FastAPI + PostgreSQL + SQLAlchemy + Alembic learning project. Layout: `docs/project-structure.md`.

## Direction
Fantasy football "all-time" game on nflverse data: spin a random season, snake-draft a team, simulate season + playoffs (solo mode vs AI teams).
Design: `docs/design/fantasy-all-time.md` (once it exists). Roadmap: GitHub issues/milestones.

## Hard rules (from past sessions)
- **Never `git commit`, `git push`, or open a PR unless explicitly asked.** "Make changes" / "update the readme" means edit files only.
- Don't deploy or suggest paid services; the project is intentionally undeployed.
- No new files beyond the layering and what the task needs; ask before adding any others.

## Code standards
- Minimal code: smallest change that solves the task. No speculative abstractions, unused params, dead code, or comments restating the code.
- Layering: routers are thin (parse, call service, shape response); logic + queries live in `backend/app/services/`; services raise `ServiceError` subclasses, never `HTTPException`. New routes go under the `/api/v1` router in `backend/app/main.py`.
- Schema change in `backend/app/models.py` => Alembic migration (autogenerate, then review by hand).
- Every behavior change needs a test in `backend/tests/`.
- Type hints on new code (mypy runs with `check_untyped_defs`). No secrets in code; config via `backend/app/config.py`.

## Checks & docs
- Run `/check` before saying "done" (backend commands run from `backend/`; CI runs ruff, mypy, alembic, pytest).
- After any change, run `/sync-docs` (it holds the change-to-doc map).

## Skills
- If a skill's steps prove wrong or incomplete during a task, propose a fix to that skill at the end. If the same multi-step workflow comes up a second time, propose a new skill. Propose only; write nothing until approved.

## Token hygiene
- `git diff --stat` before a full diff; read file ranges, not whole files; `pytest -q` and show only failures.
- Never read `backend/data/**` or `backend/.venv/**`.

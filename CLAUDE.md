# fantasy-api

FastAPI + PostgreSQL + SQLAlchemy + Alembic learning project. Layout: `docs/project-structure.md`.

## Hard rules (from past sessions)
- **Never `git commit`, `git push`, or open a PR unless explicitly asked.** "Make changes" / "update the readme" means edit files only.
- Don't deploy or suggest paid services; the project is intentionally undeployed.
- Prefer a single file over splitting into several; ask before adding new files beyond what a task needs.

## Code standards
- Minimal code: smallest change that solves the task. No speculative abstractions, unused params, dead code, or comments restating the code.
- Layering: routers are thin (parse, call service, shape response); logic + queries live in `app/services/`; services raise `ServiceError` subclasses, never `HTTPException`. New routes go under the `/api/v1` router in `app/main.py`.
- Schema change in `app/models.py` => Alembic migration (autogenerate, then review by hand).
- Every behavior change needs a test in `tests/`.
- Type hints on new code (mypy runs with `check_untyped_defs`). No secrets in code; config via `app/config.py`.

## Checks (run before saying "done"; CI runs ruff, alembic and pytest, not mypy)
```
ruff check . && ruff format --check .
mypy app   # report only: known errors until #1 (Mapped[] conversion); don't fix them in unrelated changes
alembic upgrade head && alembic check
pytest -q
```
Use `/check`. Ruff config is in `pyproject.toml` (E,F,I,UP,B; line length 100).

## Docs must stay in sync
After any change, run `/sync-docs`. Mapping:
- routes/auth requirements -> `docs/api.md`
- models, data flow, auth, deployment -> `docs/architecture.md` (+ README mermaid if the flow changes)
- file/dir added, moved, removed; migrations list -> `docs/project-structure.md`
- setup, env vars, commands -> `docs/local-setup.md`, `.env.example`
- workflow/style/checks -> `CONTRIBUTING.md`
- features, stack, roadmap -> `README.md`
- new concept learned -> `docs/learning-notes.md`
- design/spikes -> `docs/design/`, `docs/spike-*.md`

## Skills & agents
`/check`, `/sync-docs`, `/new-endpoint`, `/db-migration`, `/ship` (skills in `.claude/skills/`); `code-reviewer`, `docs-auditor` (agents in `.claude/agents/`).

When #1 lands: make mypy blocking, add it to `ci.yml`, and update this section, `/check` and `/ship`.

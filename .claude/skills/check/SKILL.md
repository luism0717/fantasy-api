---
name: check
description: Run the same lint, format, type, migration and test checks CI runs, and fix failures. Use before declaring any code change done, or when CI failed.
---
Ruff config is in `backend/pyproject.toml` (E,F,I,UP,B; line length 100). Run from `backend/`. Shell state does not persist between Bash calls, so start every call with `cd backend && source .venv/bin/activate &&` (never `ls`/read inside `.venv`):

1. `ruff check . --fix && ruff format .` (CI uses `ruff==0.8.6`; match its output)
2. `mypy app` (blocking, as in CI; must report no errors)
3. `alembic upgrade head && alembic check` (fails if models.py drifted from migrations -> use `/db-migration`)
4. `pytest -q` (needs the Postgres test DB from `backend/.env`/`TEST_DATABASE_URL`; if the DB is down, say so rather than skipping)

Fix root causes, not symptoms: no `# noqa`/`type: ignore` unless justified in one line. Report a one-line pass/fail per step. Do not commit.

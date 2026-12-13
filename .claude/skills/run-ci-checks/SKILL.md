---
name: run-ci-checks
description: Run the CI checks and fix failures. Use before saying a change is done.
---
Run only the half(s) that changed (`git status --short`); both if unsure. Shell state does not persist between Bash calls, so start every call with `cd backend && source .venv/bin/activate &&` (backend) or `cd frontend &&` (frontend). Never `ls`/read inside `.venv` or `node_modules`.

Backend (ruff config in `backend/pyproject.toml`: E,F,I,UP,B; line length 100):

1. `ruff check . --fix && ruff format .` (CI uses `ruff==0.8.6`; match its output; never `--unsafe-fixes`, one such rewrite of a SQLAlchemy result broke 17 tests)
2. `mypy app` (blocking, as in CI; must report no errors)
3. `alembic upgrade head && alembic check` (fails if models.py drifted from migrations -> use `/make-migration`)
4. `pytest -q` (needs the Postgres test DB from `backend/.env`/`TEST_DATABASE_URL`; if the DB is down, say so rather than skipping)

Frontend (same steps as `.github/workflows/frontend-ci.yml`; `npm ci` first if `node_modules` is missing):

5. `npm run lint && npm run format:check` (fix with `npm run format`)
6. `npm run typecheck && npm test && npm run build`
7. If backend schemas or routes changed: `npm run gen:api` (needs `uv` and the backend config, `backend/.env` locally), and commit the regenerated `src/api/schema.d.ts`: CI fails if the committed file differs from what the backend produces. `gen:api` also writes the gitignored `backend/openapi.json`; it is not part of the diff.

Fix root causes, not symptoms: no `# noqa`/`type: ignore` unless justified in one line. Report a one-line pass/fail per step. If you also run pre-commit, pass `--files <changed files>`, not `--all-files`: its whitespace hooks rewrite old migration files. Do not commit.

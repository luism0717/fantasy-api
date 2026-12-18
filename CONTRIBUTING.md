# Contributing

Issues and pull requests are welcome.

## Setup

The quickest path is Docker: `docker compose up --build`. For development with tests and linting,
follow [docs/local-setup.md](docs/local-setup.md), then install the hooks:

```bash
cd backend
uv sync
pre-commit install
```

## Workflow

1. Branch off `main` (`feat/...`, `fix/...`, `docs/...`).
2. Make your change. If you edit `backend/app/models.py`, add an Alembic migration
   (`alembic revision --autogenerate -m "..."`) and review it.
3. Add or update tests: `backend/tests/` for the API, and tests beside the code in `frontend/src/`.
4. Run the checks CI runs.

   Backend, from `backend/`:

   ```bash
   ruff check . && ruff format --check .
   alembic upgrade head && alembic check
   mypy app
   pytest -v
   ```

   Frontend, from `frontend/`: `npm ci`, then `npm run lint`, `format:check`, `typecheck`, `test`
   and `build`. After backend schema changes also run `npm run gen:api` and commit
   `src/api/schema.d.ts`.

   The Playwright end-to-end test (`npm run e2e`, after `npx playwright install chromium`) needs the
   API, Postgres and some loaded seasons: `docker compose up -d --build db api`, then see
   [Quick start](README.md#quick-start) for loading data.
5. Open a pull request describing what changed and why.

### Worktree runner (optional)

`scripts/factory/new-worktree.sh <issue>` creates `factory/<issue>` off `origin/main` in
`.claude/worktrees/`. With the compose stack running (`docker compose up -d`),
`scripts/factory/verify.sh <checkout>` rebuilds only `api` from that checkout against the shared db,
then runs the register, login, create-game and pool curl flow. It holds a lock, so one task verifies
at a time. Run it with the main checkout path to put the main stack's `api` back afterwards.

Limits: Linux only (needs `flock`); hardcodes port 8000 and project name `fantasy-api`; leaves a
test user and game in the shared db. The api image runs `alembic upgrade head` on start, so a
checkout whose `backend/migrations` differs from main's is refused (`FACTORY_ALLOW_MIGRATIONS=1`
overrides, at the cost of a manual downgrade before restoring main).

### Pull request checklist

- [ ] Tests added or updated for the behavior change
- [ ] Migration included for any change to `backend/app/models.py`
- [ ] Docs updated if setup, behavior or conventions changed
- [ ] CI is green

## CI

| Workflow | Checks | Runs on |
|---|---|---|
| `backend-ci.yml` | ruff, mypy, migrations, pytest | every PR |
| `frontend-ci.yml` | lint, format, typecheck, Vitest, build, generated-types check | every PR |
| `e2e-ci.yml` | Playwright against the compose `db` and `api` | pushes to `main`, and PRs touching `frontend/`, `backend/` or `docker-compose.yml` |

## Style

- `ruff` handles formatting and linting for Python (config in `backend/pyproject.toml`);
  ESLint and Prettier do the same for the frontend.
- Keep routers thin. Put logic and database queries in `backend/app/services/` and raise
  `ServiceError` subclasses (see `backend/app/services/errors.py`) rather than `HTTPException`.
- Declare each route's error codes with `responses_for(...)`. The test run fails if a declared code is
  never tested, or a tested code is not declared.
- New routes go under the `/api/v1` router in `backend/app/main.py`.
- The server is the source of truth: the frontend contains no game logic. See
  [docs/design/frontend.md](docs/design/frontend.md) for frontend conventions.

## License

By contributing you agree your contributions are licensed under the [MIT License](LICENSE).

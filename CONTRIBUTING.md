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
5. Open a pull request. The template in `.github/PULL_REQUEST_TEMPLATE.md` asks for a summary,
   type, testing, what is not covered, a checklist and the issue's acceptance items; CI must be green.

### Issues

Open issues from the forms in `.github/ISSUE_TEMPLATE/` (feature, bug, tech debt, spike, API gap);
blank issues are disabled. Each form sets its label and title prefix. Feature, bug and tech-debt forms
require a **Done means** line, and features also an **Acceptance** checklist, which is the finish condition
copied into the PR (other forms use Done means). `blank_issues_enabled: false` only affects the web UI;
issues filed with `gh` or a skill follow the forms by hand and do not set milestones.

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

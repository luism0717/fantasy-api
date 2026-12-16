# Contributing

Thanks for your interest! This is a small learning project, but issues and PRs are welcome.

## Setup

The quickest path is Docker (`docker compose up --build`). For development with tests and
linting, follow [docs/local-setup.md](docs/local-setup.md).

```bash
cd backend
uv sync
pre-commit install
```

## Workflow

1. Branch off `main` (`feat/...`, `fix/...`).
2. Make your change. If you edit `backend/app/models.py`, add an Alembic migration
   (`alembic revision --autogenerate -m "..."`) and review it.
3. Add or update tests in `backend/tests/`.
4. Run the checks CI runs (from `backend/`):
   ```bash
   ruff check . && ruff format --check .
   alembic upgrade head && alembic check
   mypy app
   pytest -v
   ```
   For frontend changes, run `npm ci`, `npm run lint`, `format:check`, `typecheck`, `test` and
   `build` from `frontend/`; after backend schema changes also `npm run gen:api`.
   The Playwright end-to-end test (`npm run e2e`, first `npx playwright install chromium`) needs the
   API and Postgres up: `docker compose up -d --build db api`.
5. Open a pull request describing what changed and why.

## CI pipelines

One workflow file per area, named `<area>-ci.yml`, in `.github/workflows/`:

| File | Runs |
|---|---|
| `backend-ci.yml` | ruff, mypy, migrations, pytest. Every PR |
| `frontend-ci.yml` | lint, format, typecheck, Vitest, build, generated-types check. Every PR |
| `e2e-ci.yml` | Playwright against the compose `db` and `api`, after loading seasons 2022-2024. Only PRs touching `frontend/`, `backend/` or `docker-compose.yml` |

**Placement rule:** fast checks that must always report go in a workflow with no `paths:` filter. A slow check gets its own workflow file, because `paths:` applies to a whole file, not to one job.

**Required-check risk:** if branch protection requires a check from a path-filtered workflow, a PR that skips the filter never gets that check and cannot merge (it waits on "Expected" forever). Do not mark `E2E CI` as required. To require a slow check, drop the `paths:` filter and skip the slow steps inside the job instead.

## Working with an agent

Start any non-trivial task with `/dev-mode <task or issue #>`. It picks a playbook and calls the
other skills (in `.claude/skills/`) as steps; nothing is committed until you ask.

```mermaid
flowchart TD
    W["/dev-mode task"] --> T{Task type}
    T --> B["Bug: reproduce first (failing test or /verify-running-app), prove the cause with runtime evidence, fix once"]
    T --> F["Feature: read issue and nearby code, build with /add-endpoint /add-screen /make-migration"]
    T --> R["Refactor: pin behavior (/run-ci-checks plus a test if thin), small steps, migrate all callers"]
    F -. API missing .-> G["/file-api-gap, then stop"]
    B --> C["/run-ci-checks"]
    F --> C
    R --> C
    C --> V{"Touches API, auth or a screen?"}
    V -- yes --> VF["/verify-running-app: real app via curl and browser"]
    V -- no --> DS
    VF --> DS["/deslop: strip filler from the diff"]
    DS --> D["/update-docs"]
    D --> RV["code-reviewer agent on git diff main, fix Must fix items"]
    RV --> C2["/run-ci-checks again, last"]
    C2 --> S["Summary: changes, how verified, what was skipped"]
    S --> E(["You decide: commit, push, PR"])
```

Unsure which skill fits? `/dev-help <question>` answers and drafts the prompt without starting work.

## Style

- Formatting and linting are handled by `ruff` (config in `backend/pyproject.toml`).
- Declare a route's error codes with `responses_for(...)`; the test run fails if a declared code is never tested, or a tested code is not declared.
- Keep routers thin; put logic and DB queries in `backend/app/services/` and raise `ServiceError`
  subclasses (see `backend/app/services/errors.py`) rather than `HTTPException`.
- New routes go under the `/api/v1` router in `backend/app/main.py`.

## License

By contributing you agree your contributions are licensed under the [MIT License](LICENSE).

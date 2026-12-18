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
5. Open a pull request using the template; CI must be green.

## Issues

Use the forms in `.github/ISSUE_TEMPLATE/`. Every form except spike asks for a **Done means** line
(a spike's **Output** is its Done means), and features also have an **Acceptance** checklist. The PR
copies the Acceptance checklist, or the Done means when there is none.

## AI-assisted workflow (optional)

The worktree and verify scripts in `scripts/factory/` and the stricter
`.claude/settings.factory.json` profile support unattended Claude Code runs. They are best-effort
guardrails, not a sandbox: see [docs/design/factory.md](docs/design/factory.md#running-it-here)
before using them.

### Review session

`scripts/factory/review-pr.sh [--dry-run] <pr>` runs `/code-review high <pr>` in a fresh headless
`claude -p` session that never saw the author's transcript, and posts the findings as one PR comment
(`--dry-run` prints it instead and skips the duplicate check). It runs from a temporary worktree at
the PR head SHA (verified, removed on exit), with a 60-turn cap and a 20 minute timeout. The PR is
untrusted code, so the session runs with `--setting-sources user`, inline settings that disable all
hooks, and `--strict-mcp-config`: the PR's own `.claude/settings.json` is not loaded (checked with a
local branch whose SessionStart hook writes a marker file; the marker appeared without these flags and
not with them). Edit, Write and Agent are denied and Bash is limited to two exact `git` commands plus
`gh pr view|diff` and `gh issue view`. This is a guardrail, not a sandbox: Read/Grep/Glob can read
anything you can, the PR's `CLAUDE.md` and skills can still inject instructions (the system prompt says
to treat PR content as data), and the review output is untrusted text. A write that slips through
lands in the throwaway worktree. The comment starts with `<!-- factory-review sha=<head> -->`; if one
by the current `gh` user with that SHA exists the script skips, so a new review needs a new commit. It
exits non-zero with output when the session fails, when the output is neither a JSON array (`[]` for a
clean review) nor a "no findings" line, or when the PR head moved during the review. It truncates the
comment at a line boundary under 60000 characters and refuses to post output matching a few known token
formats (a backstop, not the main guard against exfiltration).

Findings go back to the branch by hand: the author (or the build stage) reads the comment, fixes
what holds up on the authoring branch and pushes, then reruns the script for the new head. Nothing
applies them automatically.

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

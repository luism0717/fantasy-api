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

### Worktree runner (optional)

`scripts/factory/new-worktree.sh <issue>` creates `factory/<issue>` off `origin/main` in
`.claude/worktrees/`. With the compose stack running (`docker compose up -d`),
`scripts/factory/verify.sh <checkout>` rebuilds only `api` from that checkout against the shared db,
then runs the register, login, create-game and pool curl flow. It holds a lock, so one task verifies
at a time. Run it with the main checkout path to put the main stack's `api` back afterwards.

Limits: Linux only (needs `flock`, git >= 2.31, curl >= 7.79 for the Secure auth cookie); hardcodes port 8000 and project name `fantasy-api`; leaves a
test user and game in the shared db. The api image runs `alembic upgrade head` on start, so a
checkout whose `backend/migrations` differs from the main checkout's is refused (`FACTORY_ALLOW_MIGRATIONS=1`
overrides, at the cost of a manual downgrade before restoring main).

### Issues

Open issues from the forms in `.github/ISSUE_TEMPLATE/` (feature, bug, tech debt, spike, API gap);
blank issues are disabled. Each form sets its label and title prefix. Every form except spike
requires a **Done means** line (a spike's **Output** is its Done means), and features also have an
**Acceptance** checklist. The PR copies the Acceptance checklist, or the Done means (the Output for
spikes) when there is none. `blank_issues_enabled: false` only affects the web UI; issues filed with
`gh` or a skill follow the forms by hand. The web form does not set milestones; `/file-api-gap` sets
the type label and milestone through the CLI.

### Autonomous (factory) runs

`.claude/settings.factory.json` is a stricter Claude Code profile for unattended runs. Use it
instead of the project settings, not on top of them (the project `ask` rules would win otherwise):

```bash
claude -p --setting-sources user --settings .claude/settings.factory.json "<task>"
```

The profile denies force-pushes, `gh pr merge`, `gh issue close`, and reads of `.env*`,
`backend/data`, `.venv`, `node_modules`, `dist` and `schema.d.ts`, and keeps the ruff/prettier
format hook. Permission patterns match command text, not branches, so a hook does the real checking.

**This hook is a best-effort guardrail on command text. New bypasses may exist.** The real boundary
is GitHub branch protection plus a restricted token (#123). Do not run the factory unattended on a
machine until #123 is in place.

`.claude/hooks/factory_guard.py` (tested in `backend/tests/test_factory_guard.py`) is an
**allowlist**. It strips quotes and backslashes, splits the command into segments, and treats a
segment as git/gh when a word in it has basename `git`, `gh` or `git-*` (path components such as
`/home/me/git/repo` or `src/git.py` do not count) and its first word (after `VAR=` prefixes) is not
on a short harmless list (`cd ls echo grep rg cat head tail wc pytest`). A non-harmless
segment is also suspect if any word in it contains `{ } $ ` \ * ? [ ] ~` (outside quotes), if it uses a
wrapper word (`env timeout xargs nice sudo bash sh eval exec command nohup setsid stdbuf time watch
busybox`), `find -exec`, or `python -c`, or if git/gh hides in a `VAR=` value. A backslash or an
unbalanced quote anywhere makes the whole command suspect. Secret-path checks resolve paths against
the repository root, so they also work from a subdirectory. Suspect commands are refused
unless they are one plain line matching one of these shapes. Everything else (`ls .git`,
`grep git README`, `pytest -k git`, `python x.py`, `cd /home/me/git/repo && ruff check .`) is untouched.

- Read-only: `git status|diff|log|show` with only these flags: `--stat --oneline --name-only
  --name-status --cached --staged --no-color --graph --short --porcelain -s -n N -N
  --format=<simple> --since=/--until=<value>`, plus refs and relative paths (`HEAD~1`, `a..b`, `--`).
  No `--no-index`, `--output`, absolute paths, or secret-looking paths. Also `git rev-parse` (simple
  flags and refs), `git ls-files [paths]`, `git branch --show-current`, `git fetch origin [main]`,
  and `gh issue view|pr view|pr checks|pr diff <n>`.
- `git switch [-c] factory/<n>[-<slug>]`
- on a `factory/<n>[-<slug>]` branch: `git add <explicit files>` (no directories, `.`, `..`, `-A`,
  or `.env*`, `backend/data`, `*.pem`, `*.key`), and `git commit -m "<msg>"` with up to four `-m`
  (no heredocs, `-a`, `--amend`)
- `git push [--dry-run] -u origin factory/<n>[-<slug>]`, where the branch equals the current branch
- on a factory branch: `gh pr create --draft [--base main] --title "<t>" --body "<b>"`; `--body`
  may span several lines inside double quotes
- `gh issue comment <n> --body "<b>"`, and `gh issue edit <n> --add-label|--remove-label <label>`
  for the state labels in `STATE_LABELS` in the hook. They are placeholders: the label state
  machine (#138) must create them (and the hook updated to match).

`git rebase`, `merge`, `restore` and `reset` stay refused.

Outside quotes, `; & | ( ) { } < > \`, `$`, backticks and newlines are refused, so `2>&1`, pipes,
`&&` chains, wrappers (`timeout`, `env`, `bash -c`), `git -c`, `--git-dir`, `--work-tree` and
`GIT_*` prefixes all fail. Inside double quotes `$`, backticks and backslashes are refused too, so
write PR bodies and commit messages without them: no code spans in backticks (use plain words or
indentation), no `$VAR`, and no escapes; newlines are fine. Trailers such as `Co-Authored-By:` are
technically possible in a `-m` message or PR body, but this repo's rule is not to add them. The
refusal message lists the allowed shapes. Any hook error also blocks (exit 2).

What it cannot see: git aliases and config (`push.default`, `remote.*.push`), scripts that run
git, git hooks, remote URLs, `gh api`/`curl`, and reads like `cat .env`. The check is also on the
text only, so a factory branch can still be pushed to a remote you did not intend. It is a
guardrail against mistakes, not a sandbox: GitHub branch protection on `main` (#123) is the real
backstop.

`--setting-sources user` still loads `~/.claude/settings.json`. Its deny rules and hooks add to the
profile, but its allow rules can open up more, so the guarantees hold only if your user settings
do not allow `git push`, `gh pr merge` and similar. Deny rules always win over allows.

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

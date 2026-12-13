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
5. Open a pull request describing what changed and why.

## Working with an agent

Start any non-trivial task with `/work <task or issue #>`. It picks a playbook and calls the
other skills (in `.claude/skills/`) as steps; nothing is committed until you ask.

```mermaid
flowchart TD
    W["/work task"] --> T{Task type}
    T --> B["Bug: reproduce first (failing test or /verify), trace root cause, fix once"]
    T --> F["Feature: read issue and nearby code, build with /endpoint /screen /migrate"]
    T --> R["Refactor: /check baseline, small steps, grep all callers"]
    F -. API missing .-> G["/api-gap, then stop"]
    B --> C["/check"]
    F --> C
    R --> C
    C --> V{"Touches API, auth or a screen?"}
    V -- yes --> VF["/verify: real app via curl and browser"]
    V -- no --> D
    VF --> D["/docs"]
    D --> RV["code-reviewer agent on git diff main, fix Must fix items"]
    RV --> S["Summary: changes, how verified, what was skipped"]
    S --> E(["You decide: commit, push, PR"])
```

| Situation | Use |
|---|---|
| Bug, feature or refactor | `/work` |
| Tiny edit | ask directly, then `/check` |
| UI needs an API that does not exist | `/api-gap` |
| Unsure the real app works | `/verify` |
| CI failed | `/check` |

## Style

- Formatting and linting are handled by `ruff` (config in `backend/pyproject.toml`). It also bans `HTTPException` outside routers and `security.py`, `os.environ`/`os.getenv` outside `config.py`, and hardcoded secrets; `tests/test_layering.py` and ESLint's `fetch` ban cover the rest of the layering rules.
- Keep routers thin; put logic and DB queries in `backend/app/services/` and raise `ServiceError`
  subclasses (see `backend/app/services/errors.py`) rather than `HTTPException`.
- New routes go under the `/api/v1` router in `backend/app/main.py`.

## License

By contributing you agree your contributions are licensed under the [MIT License](LICENSE).

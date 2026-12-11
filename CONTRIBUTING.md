# Contributing

Thanks for your interest! This is a small learning project, but issues and PRs are welcome.

## Setup

The quickest path is Docker (`docker compose up --build`). For development with tests and
linting, follow [docs/local-setup.md](docs/local-setup.md).

```bash
uv sync
pre-commit install
```

## Workflow

1. Branch off `main` (`feat/...`, `fix/...`).
2. Make your change. If you edit `app/models.py`, add an Alembic migration
   (`alembic revision --autogenerate -m "..."`) and review it.
3. Add or update tests in `tests/`.
4. Run the checks CI runs:
   ```bash
   ruff check . && ruff format --check .
   alembic upgrade head && alembic check
   mypy app
   pytest -v
   ```
5. Open a pull request describing what changed and why.

## Style

- Formatting and linting are handled by `ruff` (config in `pyproject.toml`).
- Keep routers thin; put logic and DB queries in `app/services/` and raise `ServiceError`
  subclasses (see `app/services/errors.py`) rather than `HTTPException`.
- New routes go under the `/api/v1` router in `app/main.py`.
- PR titles (they become the squash-merge commit): `Area: imperative summary (#issue)` (e.g. `Simulation engine: playoffs and consolation (#18)`).

## License

By contributing you agree your contributions are licensed under the [MIT License](LICENSE).

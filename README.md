# FANTASY Sports API

[![CI](https://github.com/luism0717/fantasy-api/actions/workflows/ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/luism0717/fantasy-api/branch/main/graph/badge.svg)](https://codecov.io/gh/luism0717/fantasy-api)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A production-style REST API for a fantasy sports app built from scratch with **FastAPI** and **PostgreSQL**. Built as a learning project to learn new techstacks.

---

## Try It

There is no hosted demo at the moment (the project isn't deployed anywhere yet). Run it locally
with one command - see [Quick Start](#quick-start) - then open the interactive API docs at
http://localhost:8000/docs to click through every endpoint.

---

## Tech Stack

| Layer | Tool | Why I chose it |
|---|---|---|
| Framework | FastAPI | Modern Python framework with automatic docs generation |
| Database | PostgreSQL | Industry-standard relational database |
| ORM | SQLAlchemy | Type-safe database queries without writing raw SQL |
| Migrations | Alembic | Versioned schema changes instead of `create_all()` |
| Config | pydantic-settings | Typed settings from env vars / `.env`; fails fast if required values are missing |
| Auth | JWT (python-jose) | Stateless authentication - learned how tokens work under the hood |
| Password Hashing | bcrypt (passlib) | Industry standard - never store plain text passwords |
| Testing | pytest + httpx | Isolated test suite with a separate test database |
| Tooling | ruff, pre-commit | Linting and formatting, enforced locally and in CI |
| CI | GitHub Actions + Codecov | Lint, migrations check, tests with coverage on every push/PR |
| Containers | Docker + Compose | One-command local setup (API + Postgres) |
| Deployment | Docker (Procfile included) | The container applies migrations on start, so it can run on any container host; not currently deployed |

---

## API at a Glance

Resources live under `/api/v1`: **auth**, **players**, **leagues** (create / join by invite code),
and **rosters**. Auth is a JWT bearer token. The full route table with auth requirements is in
[docs/api.md](docs/api.md), and every endpoint is explorable at http://localhost:8000/docs.

---

## Architecture

```mermaid
flowchart LR
    Client([Client]) --> MW[Middleware<br/>request ID, logging, CORS]
    MW --> R[Routers<br/>HTTP + validation]
    R --> S[Services<br/>business rules]
    S --> DB[(PostgreSQL)]
```

Routers stay thin; services hold the rules and raise domain errors that one handler maps to
HTTP responses. See [docs/architecture.md](docs/architecture.md) for the data model, auth flow
and deployment diagrams.

---

## Quick Start

```bash
git clone https://github.com/luism0717/fantasy-api
cd fantasy-api
docker compose up --build
```

The API is then at http://localhost:8000 (docs at `/docs`). Migrations run automatically on
startup. The compose file uses insecure dev defaults; set `SECRET_KEY` and `POSTGRES_PASSWORD`
in your environment for anything beyond local use.

Prefer running without Docker, running tests, or making an admin user? See
[docs/local-setup.md](docs/local-setup.md). Code layout is in
[docs/project-structure.md](docs/project-structure.md); design is in
[docs/architecture.md](docs/architecture.md).

---

## Future Features

- [ ] Live scoring by syncing with a sports data API
- [ ] Weekly matchup system
- [ ] Player stats and fantasy point calculation
- [ ] React frontend
- [ ] Waiver wire system for adding/dropping players
- [ ] Investigate moving dependencies into `pyproject.toml` (with a lock file via `uv`/`pip-compile`) and dropping the `requirements*.txt` files
- [ ] Convert models to SQLAlchemy `Mapped[]` typing and add DB constraints. Do this before matchups, scoring and the waiver wire, which will each add several tables, so those migrations start from a clean base
- [ ] Rate limiting, caching, async SQLAlchemy and background workers. Not needed yet add them when a feature calls for them

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE). What I learned
building this: [docs/learning-notes.md](docs/learning-notes.md).

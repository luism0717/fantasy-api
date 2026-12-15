# Fantasy All-Time Draft

[![Backend CI](https://github.com/luism0717/fantasy-api/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/backend-ci.yml)
[![codecov](https://codecov.io/gh/luism0717/fantasy-api/branch/main/graph/badge.svg)](https://codecov.io/gh/luism0717/fantasy-api)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A fantasy football "all-time" game on nflverse data, built with **FastAPI** and **PostgreSQL**: spin a random NFL season, snake-draft a team against AI opponents, then simulate the regular season and playoffs.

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
| Tooling | uv, ruff, pre-commit | Locked dependencies (`backend/pyproject.toml` + `backend/uv.lock`); linting and formatting, enforced locally and in CI |
| CI | GitHub Actions + Codecov | Lint, migrations check, tests with coverage on pushes to main and every pull request |
| Containers | Docker + Compose | One-command local setup (API + Postgres) |
| Deployment | Docker (Procfile included) | The container applies migrations on start, so it can run on any container host; not currently deployed |

---

## API at a Glance

Resources live under `/api/v1`: **auth**, **players**, **leagues** (create / join by invite code),
**rosters**, and **games** (solo all-time game: create, draft, simulate, results). Auth is a JWT bearer token. Every endpoint, with its auth requirements and error cases, is documented
in the interactive docs at http://localhost:8000/docs.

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
[docs/local-setup.md](docs/local-setup.md). Design is in
[docs/architecture.md](docs/architecture.md), and the all-time game's design is in
[docs/design/fantasy-all-time.md](docs/design/fantasy-all-time.md); the frontend's is in
[docs/design/frontend.md](docs/design/frontend.md).

---

## Roadmap

Planned work is tracked in [GitHub Issues](https://github.com/luism0717/fantasy-api/issues),
grouped by [milestone](https://github.com/luism0717/fantasy-api/milestones). In short:

- **Done:** `backend/pyproject.toml` + lock file, design doc, nflverse spike and ingest, fantasy scoring, random-season spin, snake draft, season and playoff simulation, solo mode with AI teams, results
- **In progress:** React frontend (scaffold, API client, login and register, new game, game redirect, draft shell, pool table with position filter and drafting, reroll and simulate, pick log, results header and standings; see [docs/design/frontend.md](docs/design/frontend.md))
- **Planned:** remaining results sections (brackets, week-by-week), team roster screen, multiplayer (#14, #15), performance and testing (#29)

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).

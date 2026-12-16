# Fantasy All-Time Draft

[![Backend CI](https://github.com/luism0717/fantasy-api/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/luism0717/fantasy-api/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/frontend-ci.yml)
[![E2E CI](https://github.com/luism0717/fantasy-api/actions/workflows/e2e-ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/e2e-ci.yml)
[![codecov](https://codecov.io/gh/luism0717/fantasy-api/branch/main/graph/badge.svg)](https://codecov.io/gh/luism0717/fantasy-api)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A fantasy football "all-time" game built on [nflverse](https://github.com/nflverse/nflverse-data) data. Each draft round spins a random NFL season; you snake-draft a nine-player lineup against AI teams, then simulate the regular season and playoffs.

## Features

- Solo games with 4 to 12 teams, a snake draft over 9 rounds, and two season rerolls per game.
- PPR scoring computed from real weekly stats for seasons 1999-2024.
- Deterministic season and playoff simulation, with a consolation bracket.
- REST API (FastAPI) with JWT authentication, and a React web client.

## Quick start

Requires Docker.

```bash
git clone https://github.com/luism0717/fantasy-api
cd fantasy-api
docker compose up --build
```

- Web app: http://localhost:5173
- API: http://localhost:8000, with interactive docs at `/docs`

Migrations run on startup. The compose file uses insecure development defaults; set `SECRET_KEY` and `POSTGRES_PASSWORD` in your environment for anything beyond local use.

The game needs player stats, which are not bundled. Load a few seasons into the running database:

```bash
python3 backend/scripts/download_nflverse.py backend/data/nflverse 2022 2024
docker compose run --rm -T \
  -v "$PWD/backend/scripts:/app/scripts" \
  -v "$PWD/backend/data/nflverse:/app/data/nflverse" \
  api python scripts/ingest_nflverse.py data/nflverse
```

For a full 1999-2024 load, running without Docker, tests and admin users, see [docs/local-setup.md](docs/local-setup.md).

## Tech stack

| Area | Tools |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic, pydantic-settings |
| Database | PostgreSQL |
| Auth | JWT in an httpOnly cookie (python-jose), bcrypt password hashing (passlib) |
| Frontend | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query |
| Backend tests | pytest, httpx |
| Frontend tests | Vitest, Testing Library, MSW, Playwright (end to end) |
| Tooling | uv, ruff, mypy, ESLint, Prettier, pre-commit |
| CI and containers | GitHub Actions, Codecov, Docker Compose |

## Documentation

- [Architecture](docs/architecture.md): request flow, data model, auth, deployment.
- [Game design](docs/design/fantasy-all-time.md): rules, draft, simulation, playoffs, API surface.
- [Frontend design](docs/design/frontend.md): stack, data flow, conventions, testing.
- [Local setup](docs/local-setup.md): running without Docker, tests, lint, admins.
- [Contributing](CONTRIBUTING.md)

## Status

The solo game is playable end to end. Multiplayer is planned. Open work is tracked in [GitHub Issues](https://github.com/luism0717/fantasy-api/issues) and [milestones](https://github.com/luism0717/fantasy-api/milestones).

## License

[MIT](LICENSE)

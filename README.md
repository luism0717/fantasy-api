# FANTASY Sports API

[![CI](https://github.com/luism0717/fantasy-api/actions/workflows/ci.yml/badge.svg)](https://github.com/luism0717/fantasy-api/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/luism0717/fantasy-api/branch/main/graph/badge.svg)](https://codecov.io/gh/luism0717/fantasy-api)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A production-ready REST API for a fantasy sports app built from scratch with **FastAPI** and **PostgreSQL**. Built as a learning project to learn new techstacks.

---

## Live Demo

**Interactive API Docs:** https://web-production-eb184.up.railway.app/docs

No setup needed - open the link, click any endpoint, and test it live.

---

## Tech Stack

| Layer | Tool | Why I chose it |
|---|---|---|
| Framework | FastAPI | Modern Python framework with automatic docs generation |
| Database | PostgreSQL | Industry-standard relational database |
| ORM | SQLAlchemy | Type-safe database queries without writing raw SQL |
| Auth | JWT (python-jose) | Stateless authentication - learned how tokens work under the hood |
| Password Hashing | bcrypt (passlib) | Industry standard - never store plain text passwords |
| Testing | pytest + httpx | Isolated test suite with a separate test database |
| Hosting | Railway | Simple cloud deployment connected to GitHub |

---

## API Endpoints

| Method | Route | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/players` | No | List all players |
| GET | `/api/v1/players/{id}` | No | Get one player |
| POST | `/api/v1/players` | Admin | Add a player |
| DELETE | `/api/v1/players/{id}` | Admin | Remove a player (also drops it from all rosters) |
| GET | `/health` | No | Health check; verifies DB connectivity (503 if down) |
| POST | `/api/v1/auth/register` | No | Create account |
| POST | `/api/v1/auth/login` | No | Get JWT token |
| GET | `/api/v1/leagues` | No | List all leagues |
| GET | `/api/v1/leagues/{id}` | No | Get one league |
| POST | `/api/v1/leagues` | Yes | Create a league |
| POST | `/api/v1/leagues/{id}/join` | Yes | Join with invite code |
| POST | `/api/v1/rosters` | Yes | Add player to roster |
| GET | `/api/v1/rosters/{team_id}` | No | Get team roster |
| DELETE | `/api/v1/rosters/{id}` | Yes | Drop a player |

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
[docs/project-structure.md](docs/project-structure.md).

---

## Future Features

- [ ] Live scoring by syncing with a sports data API
- [ ] Weekly matchup system
- [ ] Player stats and fantasy point calculation
- [ ] React frontend
- [ ] Waiver wire system for adding/dropping players
- [ ] Verify team ownership on `DELETE /rosters/{id}` and `POST /rosters` (currently only requires login)
- [ ] Investigate moving dependencies into `pyproject.toml` (with a lock file via `uv`/`pip-compile`) and dropping the `requirements*.txt` files

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE). What I learned
building this: [docs/learning-notes.md](docs/learning-notes.md).

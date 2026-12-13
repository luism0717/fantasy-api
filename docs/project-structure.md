# Project structure

```
backend/app/
├── main.py          # App entry point: CORS, error handler, /api/v1 router, / and /health
├── config.py        # Settings loaded from env vars / .env (pydantic-settings)
├── database.py      # PostgreSQL connection and session management
├── middleware.py    # Request ID, per-request access log, 500 handling
├── logging_config.py # Structured (JSON-capable) logging setup
├── models.py        # SQLAlchemy database table definitions
├── schemas.py       # Pydantic request/response models
├── security.py      # Password hashing, JWT creation/validation, get_current_user, require_admin
├── pagination.py    # Shared ?limit= / ?offset= dependency
├── routers/         # Thin HTTP layer: parse input, call a service, shape the response
│   ├── auth.py      # Register and login endpoints
│   ├── players.py   # Player endpoints (create/delete are admin-only)
│   ├── leagues.py   # League create/list/get/join endpoints
│   ├── rosters.py   # Roster endpoints (writes require team ownership)
│   └── games.py     # Game endpoints: create game, state, team roster, picks, season pool, reroll, simulate, results
└── services/        # Business logic and DB queries
    ├── errors.py    # ServiceError subclasses (NotFound, Forbidden, Conflict, StateConflict, Unauthorized) -> HTTP
    ├── auth.py
    ├── players.py
    ├── leagues.py
    ├── rosters.py
    ├── draft.py     # Draft helpers: snake order, open slots, seeded round season spin, reroll, pool, AI picks, create game, submit pick
    ├── simulation.py  # Weekly team scores (weeks 1-17), regular-season schedule + results, standings order, playoff/consolation brackets, champion and trophy
    └── nflverse.py  # nflverse ingest: CSV adapter, PPR scoring, upsert into nfl_players/player_weeks
backend/scripts/     # download_nflverse.py (fetch CSVs), ingest_nflverse.py (load them), nflverse_spike.py (issue #9 analysis)
backend/migrations/  # Alembic environment and versions/ (0001 initial schema, 0002 users.is_admin, 0003 constraints, 0004 NOT NULL defaults + max_teams check, 0005 game/draft/matchup tables, 0006 nfl_players + player_weeks)
backend/tests/
├── conftest.py      # Shared test config and isolated test database
├── test_health.py   # Health check tests
├── test_auth.py     # Auth endpoint tests
├── test_players.py  # Player endpoint tests
├── test_leagues.py  # League endpoint tests
├── test_rosters.py  # Roster endpoint tests
├── test_models.py   # DB constraint and default tests
├── test_logging.py  # Logging setup tests
├── test_nflverse.py # nflverse ingest: parsing, scoring, idempotent upsert
├── test_draft.py    # Snake order, season spin, rerolls, pool, solo draft and AI picks
└── test_simulation.py # Weekly scoring, regular-season schedule, results, standings tiebreaks, brackets (byes, reseeding, ties), simulate and results routes
backend/Dockerfile                # Container image (runs migrations, then uvicorn)
docker-compose.yml               # Local stack (db + api), builds from backend/
Procfile                         # `release` runs migrations, `web` starts the server (not deployed)
backend/alembic.ini, backend/.env.example   # Migration config, env template
.pre-commit-config.yaml, LICENSE # Hooks, license
docs/, .claude/                  # Documentation; Claude Code skills and agents
.github/workflows/ci.yml         # Lint, migration check, tests + coverage
backend/pyproject.toml, backend/uv.lock # Dependencies (runtime + dev group), lock file, ruff/pytest/mypy config
```

Request flow: router -> service -> database. Services raise `ServiceError` subclasses, and
`main.py` turns them into JSON `{"detail": ...}` responses with the matching status code.

List endpoints (`/api/v1/players`, `/api/v1/leagues`, `/api/v1/rosters/{team_id}`, `/api/v1/games/{id}/pool`) accept `?limit=` (1–100,
default 50) and `?offset=` (default 0).

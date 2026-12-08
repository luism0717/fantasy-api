# Project structure

```
app/
├── main.py          # App entry point — registers all routers
├── models.py        # SQLAlchemy database table definitions
├── schemas.py       # Pydantic request/response models
├── database.py      # PostgreSQL connection and session management
├── security.py      # JWT token creation and validation
└── routers/
    ├── auth.py      # Register and login endpoints
    ├── players.py   # Player CRUD endpoints
    ├── leagues.py   # League management endpoints
    └── rosters.py   # Roster management endpoints
tests/
├── conftest.py      # Shared test config and isolated test database
├── test_auth.py     # Auth endpoint tests
├── test_players.py  # Player endpoint tests
├── test_leagues.py  # League endpoint tests
└── test_rosters.py  # Roster endpoint tests
```

List endpoints (`/players`, `/leagues`, `/rosters/{team_id}`) accept `?limit=` (1–100,
default 50) and `?offset=` (default 0).

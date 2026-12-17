# Architecture

The API is a layered FastAPI app: **middleware -> router -> service -> database**. Routers stay
thin, and all business rules and queries live in services.

## Request flow

```mermaid
flowchart LR
    Client([Client]) --> MW["RequestContextMiddleware<br/>request ID + access log"]
    MW --> CORS[CORSMiddleware]
    CORS --> R["Router<br/>validate input (Pydantic)<br/>auth dependency"]
    R --> S["Service<br/>business rules + queries"]
    S --> DB[(PostgreSQL)]
    S -. raises .-> E[ServiceError]
    E -. exception handler .-> J["JSON {detail} + status code"]
```

- **Middleware** ([backend/app/middleware.py](../backend/app/middleware.py)) assigns an `X-Request-ID`, logs one
  line per request, and turns unhandled exceptions into a 500 that carries the request ID.
- **Routers** ([backend/app/routers/](../backend/app/routers/)) parse input, resolve dependencies
  (`get_db`, `get_current_user`, `require_admin`, pagination) and call one service function.
- **Services** ([backend/app/services/](../backend/app/services/)) enforce rules (ownership, league capacity,
  duplicates) and raise `ServiceError` subclasses, never `HTTPException`, so they stay
  independent of HTTP.
- **Error mapping**: `main.py` registers one handler that converts `NotFoundError` (404),
  `ForbiddenError` (403), `ConflictError` (400), `StateConflictError` (409), and `UnauthorizedError` (401) into
  `{"detail": ...}` responses. Routes declare the codes they can return with `responses_for(...)`, and
  the test run fails if those declarations and the codes the tests see disagree.

## Data model

```mermaid
erDiagram
    USERS ||--o{ LEAGUES : commissions
    USERS ||--o{ TEAMS : owns
    LEAGUES ||--o{ TEAMS : contains
    TEAMS ||--o{ ROSTERS : has
    PLAYERS ||--o{ ROSTERS : "appears on"
    USERS ||--o{ GAMES : plays
    GAMES ||--o{ GAME_TEAMS : has
    GAMES ||--o{ DRAFT_SPINS : has
    GAME_TEAMS ||--o{ DRAFT_PICKS : makes
    GAME_TEAMS ||--o{ MATCHUPS : "home or away"

    USERS {
        int id PK
        string username UK
        string email UK
        string hashed_password
        bool is_admin
    }
    LEAGUES {
        int id PK
        string name
        string invite_code UK
        int max_teams
        int commissioner_id FK
    }
    TEAMS {
        int id PK
        int league_id FK
        int owner_id FK
    }
    PLAYERS {
        int id PK
        string name
        string position
        string nfl_team
    }
    ROSTERS {
        int id PK
        int team_id FK
        int player_id FK
    }
    GAMES {
        int id PK
        int user_id FK
        string status
        int num_teams
        int seed
        int rerolls_used
    }
    GAME_TEAMS {
        int id PK
        int game_id FK
        string name
        bool is_human
        int draft_slot
    }
    DRAFT_PICKS {
        int id PK
        int game_id FK
        int team_id FK
        int pick_no
        string gsis_id
    }
    DRAFT_SPINS {
        int id PK
        int game_id FK
        int round
        int reroll_no
    }
    MATCHUPS {
        int id PK
        int game_id FK
        int week
        string round_type
    }
```

`rosters` has a unique constraint on `(team_id, player_id)`, so a player can be on a team once.
A concurrent duplicate insert is caught as an `IntegrityError` and returned as a conflict.
`leagues.max_teams` has a check constraint (2–32), and defaulted columns (`sport`, `max_teams`, `total_points`, `is_starter`, timestamps) are `NOT NULL` with server defaults.
The all-time game tables (`games`, `game_teams`, `draft_picks`, `draft_spins`, `matchups`) follow [the design doc](design/fantasy-all-time.md). `draft_picks` is unique on `(game_id, gsis_id)` (a player is drafted once per game) and `(game_id, pick_no)`, and per team on `(team_id, slot)` and `(team_id, round)`, so a lineup slot or round cannot be filled twice. `draft_picks.round` (1–9) and `slot` (QB, RB1, RB2, WR1, WR2, TE, FLEX1, FLEX2, K), `matchups.week` (1–17) and `matchups.home_team_id <> away_team_id` are checked. `games.num_teams` (4–12), `games.rerolls_used` and `draft_spins.reroll_no` (0–2), `games.status` and `matchups.round_type` have check constraints. Nothing in the database ties a pick or matchup team to the same game; the service layer builds those rows. `nfl_players` (PK `gsis_id`) and `player_weeks` (PK `gsis_id, season, week`, regular-season lines with computed `fantasy_points`) hold the ingested nflverse data. `draft_picks.gsis_id` references `nfl_players.gsis_id`.
Columns shown are abbreviated; see [backend/app/models.py](../backend/app/models.py) for the full schema.

## Auth

```mermaid
sequenceDiagram
    participant C as Client
    participant A as /auth/login
    participant P as Protected route
    C->>A: username + password (form)
    A-->>C: 204 + httpOnly JWT cookie
    C->>P: cookie + X-Requested-With header
    P->>P: get_current_user decodes JWT, loads user
    P-->>C: 200, or 401 / 403
```

Passwords are hashed with bcrypt. Tokens are stateless JWTs in an `httpOnly` cookie;
`POST /auth/logout` clears it and `GET /auth/me` returns the current user. State-changing
`/api/` requests that carry the cookie but not the `X-Requested-With` header get a 403 (CSRF). Admin-only routes use
`require_admin`, which checks `users.is_admin`.

## Deployment

```mermaid
flowchart LR
    subgraph Container
      M["alembic upgrade head"] --> U[uvicorn app.main:app]
    end
    U --> PG[(PostgreSQL)]
```

The container applies migrations on start, then serves the API. Locally, `docker compose`
runs the API and Postgres together. CI runs lint, a migrations check, and the test suite
against a separate test database.

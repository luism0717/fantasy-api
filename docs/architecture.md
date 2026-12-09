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

- **Middleware** ([app/middleware.py](../app/middleware.py)) assigns an `X-Request-ID`, logs one
  line per request, and turns unhandled exceptions into a 500 that carries the request ID.
- **Routers** ([app/routers/](../app/routers/)) parse input, resolve dependencies
  (`get_db`, `get_current_user`, `require_admin`, pagination) and call one service function.
- **Services** ([app/services/](../app/services/)) enforce rules (ownership, league capacity,
  duplicates) and raise `ServiceError` subclasses, never `HTTPException`, so they stay
  independent of HTTP.
- **Error mapping**: `main.py` registers one handler that converts `NotFoundError` (404),
  `ForbiddenError` (403), `ConflictError` (400), and `UnauthorizedError` (401) into
  `{"detail": ...}` responses.

## Data model

```mermaid
erDiagram
    USERS ||--o{ LEAGUES : commissions
    USERS ||--o{ TEAMS : owns
    LEAGUES ||--o{ TEAMS : contains
    TEAMS ||--o{ ROSTERS : has
    PLAYERS ||--o{ ROSTERS : "appears on"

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
```

`rosters` has a unique constraint on `(team_id, player_id)`, so a player can be on a team once.
A concurrent duplicate insert is caught as an `IntegrityError` and returned as a conflict.
`leagues.max_teams` has a check constraint (2–32), and defaulted columns (`sport`, `max_teams`, `total_points`, `is_starter`, timestamps) are `NOT NULL` with server defaults.
Columns shown are abbreviated; see [app/models.py](../app/models.py) for the full schema.

## Auth

```mermaid
sequenceDiagram
    participant C as Client
    participant A as /auth/login
    participant P as Protected route
    C->>A: email + password (form)
    A-->>C: JWT access token
    C->>P: Authorization: Bearer <token>
    P->>P: get_current_user decodes JWT, loads user
    P-->>C: 200, or 401 / 403
```

Passwords are hashed with bcrypt. Tokens are stateless JWTs. Admin-only routes use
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

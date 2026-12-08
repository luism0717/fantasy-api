# FANTASY Sports API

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

## Project Structure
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

## Run Locally

**1. Clone and install dependencies**
```bash
git clone https://github.com/luism0717/fantasy-api
cd fantasy-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**2. Set up PostgreSQL**
```bash
sudo -i -u postgres
psql
CREATE DATABASE fantasy_db;
CREATE USER fantasy_user WITH PASSWORD 'password123';
GRANT ALL PRIVILEGES ON DATABASE fantasy_db TO fantasy_user;
\c fantasy_db
GRANT ALL ON SCHEMA public TO fantasy_user;
\q
exit
```

**3. Create a `.env` file**
Copy the template and fill in real values (the app refuses to start if required settings are missing):
```bash
cp .env.example .env
```
Required: `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS` (comma-separated). Optional: `ACCESS_TOKEN_EXPIRE_MINUTES` (default 1440). `TEST_DATABASE_URL` is required to run the tests.

**4. Apply database migrations**
```bash
alembic upgrade head
```
After changing `models.py`, generate a migration with `alembic revision --autogenerate -m "describe change"`, review it, then upgrade. If your database was created by the old `create_all()` startup, run `alembic stamp head` once instead.

**5. Run the server**
```bash
uvicorn app.main:app --reload
```

**6. Open the docs**
Visit `http://localhost:8000/docs`

---

## Run Tests
```bash
pytest tests/ -v
```

Tests run against an isolated `fantasy_test_db` database — your real data is never touched. 17 tests covering auth, players, leagues, and rosters.

List endpoints (`/players`, `/leagues`, `/rosters/{team_id}`) accept `?limit=` (1–100, default 50) and `?offset=` (default 0). Admins are set via the `users.is_admin` column (e.g. `UPDATE users SET is_admin = true WHERE username = '...'`).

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

## Concepts

- Design and build a REST API from scratch
- How JWT authentication works under the hood
- Writing SQL relationships with SQLAlchemy ORM
- Writing a test suite with an isolated test database
- Deploying a Python app to production with Railway

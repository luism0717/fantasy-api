# Local setup

How to run the backend and frontend directly on your machine. For the one-command Docker setup, see the
[README](../README.md#quick-start).

## Backend

### 1. Install dependencies

```bash
git clone https://github.com/luism0717/fantasy-api
cd fantasy-api/backend
uv sync   # creates .venv from uv.lock (install uv: https://docs.astral.sh/uv/)
source .venv/bin/activate
```

### 2. Create the databases

```bash
sudo -i -u postgres
psql
```

```sql
CREATE DATABASE fantasy_db;
CREATE DATABASE fantasy_test_db;
CREATE USER fantasy_user WITH PASSWORD 'password123';
GRANT ALL PRIVILEGES ON DATABASE fantasy_db TO fantasy_user;
GRANT ALL PRIVILEGES ON DATABASE fantasy_test_db TO fantasy_user;
\c fantasy_db
GRANT ALL ON SCHEMA public TO fantasy_user;
\c fantasy_test_db
GRANT ALL ON SCHEMA public TO fantasy_user;
```

### 3. Configure the environment

```bash
cp .env.example .env
```

Required: `DATABASE_URL`, `SECRET_KEY` and `CORS_ORIGINS` (comma-separated). Optional:
`ACCESS_TOKEN_EXPIRE_MINUTES` (default 1440), `COOKIE_SECURE` (default true; false only for plain-http hosts other than `localhost`). `TEST_DATABASE_URL` is required to run the tests. The
app refuses to start if a required setting is missing.

### 4. Apply migrations

The remaining backend commands run from `backend/`.

```bash
alembic upgrade head
```

After changing `models.py`, generate a migration with
`alembic revision --autogenerate -m "describe change"`, review it, then upgrade.

### 5. Load nflverse stats

```bash
python scripts/download_nflverse.py data/nflverse 1999 2024
python scripts/ingest_nflverse.py data/nflverse
```

Ingest reads `stats_player_week_{yr}.csv`, keeps regular-season QB/RB/WR/TE/K lines and upserts them,
so it is safe to rerun. The 2002 and 2019 files are missing upstream (404), and ingest warns about
those seasons. Loading fewer seasons works too (for example `2022 2024`) and ingest warns about the
rest.

### 6. Run the server

```bash
uvicorn app.main:app --reload
```

Interactive API docs are at http://localhost:8000/docs, and http://localhost:8000/health checks
database connectivity.

## Frontend

Requires Node 24 (see `frontend/.nvmrc`). With the API running on port 8000, from `frontend/`:

```bash
npm ci
npm run dev
```

The app is at http://localhost:5173. The dev server proxies `/api` to the API (`API_URL`, default
`http://localhost:8000`).

After a backend schema change, run `npm run gen:api` (needs `backend/.env` and `uv`) and commit
`src/api/schema.d.ts`.

## Tests and linting

Backend, from `backend/`:

```bash
pytest tests/ -v          # add --cov=app for coverage, as CI does
ruff check . && ruff format --check .
```

Tests run against `TEST_DATABASE_URL` (`fantasy_test_db` in the setup above), so your real data is
never touched. `pre-commit install` runs the linters on every commit.

Frontend checks and the end-to-end test are listed in [CONTRIBUTING.md](../CONTRIBUTING.md#workflow).

## Admin users

Admins are set with the `users.is_admin` column, for example:

```sql
UPDATE users SET is_admin = true WHERE username = '...';
```

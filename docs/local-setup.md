# Local setup (without Docker)

**1. Clone and install dependencies**
```bash
git clone https://github.com/luism0717/fantasy-api
cd fantasy-api/backend
uv sync   # creates .venv from uv.lock (install uv: https://docs.astral.sh/uv/)
source .venv/bin/activate
```

**2. Set up PostgreSQL**
```bash
sudo -i -u postgres
psql
CREATE DATABASE fantasy_db;
CREATE DATABASE fantasy_test_db;
CREATE USER fantasy_user WITH PASSWORD 'password123';
GRANT ALL PRIVILEGES ON DATABASE fantasy_db TO fantasy_user;
GRANT ALL PRIVILEGES ON DATABASE fantasy_test_db TO fantasy_user;
\c fantasy_db
GRANT ALL ON SCHEMA public TO fantasy_user;
\c fantasy_test_db
GRANT ALL ON SCHEMA public TO fantasy_user;
\q
exit
```

**3. Create a `backend/.env` file**
```bash
cp .env.example .env
```
Required: `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS` (comma-separated). Optional:
`ACCESS_TOKEN_EXPIRE_MINUTES` (default 1440). `TEST_DATABASE_URL` is required to run the tests.
The app refuses to start if required settings are missing.

**4. Apply database migrations** (all remaining commands run from `backend/`)
```bash
alembic upgrade head
```
After changing `models.py`, generate a migration with
`alembic revision --autogenerate -m "describe change"`, review it, then upgrade. If your database
was created by the old `create_all()` startup (before `users.is_admin` existed), run
`alembic stamp 0001` once and then `alembic upgrade head`. Do not `stamp head`: that would skip the
`is_admin` column.

**5. Load nflverse stats (for the all-time game)**
```bash
python scripts/download_nflverse.py data/nflverse 1999 2024
python scripts/ingest_nflverse.py data/nflverse
```
Old `player_stats_*.csv` and `player_stats_kicking_*.csv` files left in `data/nflverse` are no longer used and can be deleted.
Ingest reads `stats_player_week_{yr}.csv`, keeps regular-season QB/RB/WR/TE/K lines and upserts
them, so it is safe to rerun. The 2002 and 2019 files are missing upstream (404); ingest warns about those seasons.

**6. Run the server**
```bash
uvicorn app.main:app --reload
```
Docs are at `http://localhost:8000/docs`; `http://localhost:8000/health` checks DB connectivity.

## Frontend
Needs Node 24 (`frontend/.nvmrc`). With the API running on port 8000, from `frontend/`:
```bash
npm ci
npm run dev
```
The app is at `http://localhost:5173`; the dev server proxies `/api` to the API (`API_URL`, default
`http://localhost:8000`). `docker compose up --build` starts it too, as the `web` service.
Checks CI runs: `npm run lint`, `format:check`, `typecheck`, `test`, `build`. After a backend schema
change run `npm run gen:api` (needs `backend/.env` and `uv`) and commit `src/api/schema.d.ts`.

## Tests
```bash
pytest tests/ -v
```
Add `--cov=app` for coverage (what CI does).
Tests run against the database in `TEST_DATABASE_URL` (`fantasy_test_db` in the setup above); your
real data is never touched.

## Lint and format
```bash
ruff check . && ruff format --check .
```
`pre-commit install` runs these automatically on each commit.

## Admins
Admins are set via the `users.is_admin` column, e.g.
`UPDATE users SET is_admin = true WHERE username = '...'`.

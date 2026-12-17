---
name: verify-running-app
description: Test the real running app, not just mocks. Use after API, auth or screen changes.
argument-hint: "<flow to verify>"
---
Evidence over claims: show real output, never "should work". Unit or MSW tests passing is not a pass.

1. `docker compose up -d --build` if `curl -s localhost:8000/docs -o /dev/null -w '%{http_code}'` is not 200. Stop only what you started.
2. Reproduce first. For a bug, run the failing call before the fix and keep its output.
3. Drive the flow with `curl` against `localhost:8000/api/v1` (fresh `username`/`email` per run):
   - `POST /auth/register` JSON `{username, email, password}` (password >= 8 chars)
   - `POST /auth/login` **form-encoded** (`-d username=... -d password=...`) with `-c jar`; the token is an httpOnly cookie, so send `-b jar -H 'X-Requested-With: curl'` on later calls (the header is required on cookie-authenticated POST/PUT/DELETE)
   - `POST /games` `{"num_teams": 8}`, `GET /games/{id}/pool`, `POST /games/{id}/picks` `{"gsis_id": ...}`, then `/simulate` and `/results` once the draft is full
   Only run as far as the change needs.
4. Frontend change: open `localhost:5173` in a browser and exercise the screen, including one error path.
5. Report each step as call -> status -> the field that proves it, plus failing-then-passing output for a bug. Anything you could not reach (stack down, no browser) is "unverified", not passed.
Do not commit.

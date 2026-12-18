---
name: update-docs
description: Update the docs to match the code. Use after any change.
---
1. Get the change set: `git diff main --stat` plus `git status --short`.
2. Map changes to docs using the table below. Read only the affected docs.
   - route behavior, auth, status codes -> the route's docstring and `responses_for(...)` in `backend/app/routers/` (they are the API reference; Swagger at `/docs` renders them; the test suite checks the declared codes). After a docstring or schema change run `npm run gen:api` and keep `schema.d.ts` in the change
   - models, data flow, auth, deployment -> `docs/architecture.md` (+ README mermaid if the flow changes)
   - setup, env vars, commands, scripts, Node version -> `docs/local-setup.md`, `backend/.env.example`
   - `docker-compose.yml`, `.github/workflows/*`, lint rules -> `CONTRIBUTING.md`; skills, factory scripts or the agent flow -> `docs/design/factory.md`
   - features, stack, roadmap -> `README.md`
   - screens, routes or conventions that differ from the design -> `docs/design/frontend.md`; game rules -> `docs/design/fantasy-all-time.md`; data findings -> `docs/spike-*.md`
3. Verify claims against code, don't trust the doc: env vars vs `backend/app/config.py` and `backend/.env.example`, commands vs `.github/workflows/backend-ci.yml`, `frontend-ci.yml` and `frontend/package.json` scripts, route docstrings vs the service's actual errors.
4. Edit docs minimally: fix what is wrong or missing, keep existing tone/format, no rewrites. Update the README roadmap summary to match the milestones.
5. Output: list of docs changed with one line each, plus docs checked and found current.

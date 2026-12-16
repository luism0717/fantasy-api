# Design: Frontend architecture (issue #42)

Architecture for the web client of Fantasy All-Time Draft. The backend is feature-complete for the solo game (see [fantasy-all-time.md](fantasy-all-time.md)); this doc fixes the frontend decisions before any frontend code exists. Each decision has a choice, a reason and the alternatives considered. Decisions marked **Decided in planning** were made before the spike and are recorded here with their reasoning.

## 1. Repo and file structure (decided in planning)

**Choice:** `backend/` and `frontend/` at the repo root, with shared `docs/` and `.claude/`. Issue #50 does the move. Claude Code skills, agents and settings for the frontend are #49.

**Why:** The frontend adds its own toolchain (Node, lockfile, lint config, build output). Next to the current layout, `package.json`, `vite.config.ts` and `tsconfig.json` would sit among `pyproject.toml`, `alembic.ini` and `Dockerfile`, and each CI job and ignore file would need path carve-outs. Two sibling folders give each side one root for tooling, and `docs/` and `.claude/` stay shared because they describe both.

**The move touches:** Dockerfile, `docker-compose.yml`, CI paths, `alembic.ini`, `pyproject.toml`, `CLAUDE.md`, `.claude/` settings and skills, and every doc that cites `app/` or `tests/` paths. That is why it is its own ticket and happens before slice work.

**Alternatives considered:**
- *`frontend/` next to the current layout:* no move now, but a mixed root and a second restructure later. It only postpones #50.
- *Separate repository:* clean isolation, but the API contract, CI check for generated types (section 4) and docs would span two repos, which is too heavy for one developer.
- *Monorepo tooling (Nx, Turborepo, workspaces):* nothing is shared between a Python and a TypeScript project, so there is nothing to orchestrate.

**Backend organization (decided in planning):** the backend stays organized by layer (`routers/`, `services/`, `models.py`). It works at this size. Revisit if `draft.py` or `simulation.py` keep growing; the first split would be by feature (`draft/`, `simulation/`), not a rewrite.

## 2. Stack

**Choice:**

| Concern | Choice |
|---------|--------|
| Language and build | TypeScript (strict) on Vite, React 19 |
| Server state | TanStack Query |
| Routing | React Router (data router, `createBrowserRouter`) |
| Styling | Tailwind CSS (see section 8) |

**Why:** The app is a client-rendered SPA behind a login, with four screens and a REST API that already exists. Nothing needs SEO or server rendering. Vite gives a fast dev server and a plain static build. TanStack Query owns everything that comes from the server, so there is no global store to write. React Router covers the screen map with the game id in the URL.

**Alternatives considered:**
- *Next.js:* strong, but its value is server rendering, routing conventions and an edge/server runtime. We have a separate API and deliberately do not deploy. A second server (Node) would sit in front of FastAPI for no gain, and its caching and server-component model add concepts a learning project does not need.
- *Vue or Svelte:* both are good fits for this size. React lost on ecosystem depth for the chosen data layer (TanStack Query, `openapi-fetch`, MSW and Testing Library all have first-class React paths) and on hiring/industry relevance, which is a goal of this project.
- *Plain CSS or CSS Modules:* no new tooling, but state variants (turn highlighting, slot filled/open, tie/win) and responsive layout take more hand-written CSS than utility classes.
- *Redux or Zustand for server data:* duplicates what TanStack Query already caches and invalidates. Not used (section 3).
- *Remix / TanStack Start:* same reasoning as Next.js.

## 3. Data flow

**Choice:** The server is the source of truth. The browser holds no game logic: no snake order, slot fitting, scoring, standings or bracket math. The client renders what the API returns and sends intents (pick, reroll, simulate). Server data lives in the TanStack Query cache; local UI state (selected position filter, open dialog) stays in components.

**Query keys** (one factory in `frontend/src/api/keys.ts`):

| Key | Endpoint |
|-----|----------|
| `['games', { limit, offset }]` | `GET /games` |
| `['game', gameId]` | `GET /games/{id}` |
| `['game', gameId, 'pool', { position, limit, offset }]` | `GET /games/{id}/pool` |
| `['game', gameId, 'picks']` | `GET /games/{id}/picks` |
| `['game', gameId, 'team', teamId]` | `GET /games/{id}/teams/{team_id}` |
| `['game', gameId, 'results']` | `GET /games/{id}/results` |

Prefixing everything with `['game', gameId]` lets one call invalidate or remove a whole game.

**Mutations and what they invalidate:**

| Mutation | Endpoint | After success |
|----------|----------|---------------|
| Create game | `POST /games` | Navigate to `/games/{id}` (the redirect route sends it to the draft). Seed `['game', id]` is not needed: the draft screen fetches it |
| Pick | `POST /games/{id}/picks` | Invalidate `['game', id]` (current pick, status), `['game', id, 'pool']` (the round and its undrafted set change) and `['game', id, 'team', humanTeamId]`. The `['game', id]` prefix also covers `['game', id, 'picks']`, so the pick log refetches `GET /games/{id}/picks` (it includes the AI picks) rather than reading the POST response |
| Reroll | `POST /games/{id}/reroll` | Invalidate `['game', id]` (`rerolls_used`) and `['game', id, 'pool']` (new season). The response's `season` labels the pool until the refetch lands |
| Simulate | `POST /games/{id}/simulate` | Invalidate `['game', id]` and `['game', id, 'results']`, then navigate to results. Team rosters now carry weekly points, so invalidate `['game', id, 'team']` |

**Rules:**
- No optimistic updates. A pick can be rejected (slot full, player taken) and triggers AI picks; waiting for the server response is correct and cheap (the API is local and fast).
- Disable the pick, reroll and simulate buttons while their mutation is pending. Together with server-side status checks (409) this prevents double submits.
- `staleTime` is 0 for `['game', ...]` while status is `drafting` and `Infinity` for results once status is `complete`; the results of a finished game never change.
- Game status drives the screen. After loading `['game', id]`, the route guard sends the user to the screen that matches `drafting` or `regular_season` (draft) or `complete` (results). `regular_season` is not transient: the ninth pick sets it, and the game stays there until the user clicks Simulate, so the draft screen shows its "draft complete" mode with the Simulate action. Only `playoffs` is transient inside `POST /simulate`.
- Server errors surface the `{"detail": ...}` string (section 7).

**Alternatives considered:** *Redux/Zustand store of game state:* two sources of truth, manual invalidation. *Optimistic picks:* the client would need slot-fitting and AI logic to predict the result, which breaks the "no game logic in the browser" rule. *Polling or websockets:* solo play is request/response; revisit with multiplayer (#14).

## 4. API client and types

**Choice:** Generate TypeScript types from FastAPI's `/openapi.json` with `openapi-typescript`, and call the API with `openapi-fetch`. TanStack Query hooks wrap the client per feature.

- **Where:** the generated file is `frontend/src/api/schema.d.ts`, committed, never edited by hand. The client instance (base URL, auth header, error handling) is `frontend/src/api/client.ts`.
- **Regenerate:** `npm run gen:api` writes the OpenAPI document from the backend app without starting a server (`uv run python -c "import json, pathlib; from app.main import app; pathlib.Path('openapi.json').write_text(json.dumps(app.openapi()))"`, run in `backend/`; it needs the backend's Python environment, hence `uv run`), then runs `openapi-typescript` on it. It writes a file instead of printing because importing `app.main` runs logging setup, whose handler writes to stdout and would corrupt the JSON. The import also loads settings, which fail fast on missing values, so `SECRET_KEY` and `DATABASE_URL` must be set (the local `.env` or the CI job's env). The scaffold ticket adds `openapi.json` to `.gitignore`.
- **CI check:** a job regenerates the types and runs `git diff --exit-code frontend/src/api/schema.d.ts`. It fails when a backend schema change is not reflected in the committed types. It runs when `backend/**` or `frontend/**` changes (section 10).

**Why:** The backend already publishes the contract, so hand-written types would drift. `openapi-fetch` is a thin typed `fetch` wrapper (about 6 kB) that infers request and response types from paths, with no code generation of client functions.

**Alternatives considered:**
- *Hand-written types:* drift silently, the exact problem the CI check prevents.
- *`orval` or `openapi-generator`:* generate whole clients and hooks. More generated code to review, and it hides what the hooks do. Worth it only with many endpoints.
- *Zod schemas for runtime validation:* extra code on every endpoint to catch a mismatch the CI check already prevents. Revisit if the API becomes untrusted.
- *tRPC / GraphQL:* wrong fit for an existing REST backend.

**Note:** the backend types `status` as a `Literal` (#53), so the generated types carry the union `drafting | regular_season | playoffs | complete` and the frontend needs no hand-written union.

## 5. Auth

**Choice:** Store the bearer token in `localStorage`, attach it as `Authorization: Bearer` from the API client, and treat any 401 as "logged out".

- **Login flow:** `/login` posts the form-encoded `username` and `password` to `POST /auth/login` (OAuth2 password form) and receives `{access_token, token_type}`. The token is saved, the query cache cleared, and the user sent to where they came from (or `/games/new`). `/register` calls `POST /auth/register` then logs in.
- **401 handling:** one `openapi-fetch` middleware. On a 401 it removes the token, clears the query cache, and redirects to `/login?next=<current path>`. The token expires after one day (`access_token_expire_minutes`), so users will hit this normally and the redirect returns them to their game.
- **Route guards:** a layout route wraps every route except `/login` and `/register`. If there is no token it redirects to `/login`. The guard only checks that a token exists; the server decides validity (a stale token is caught by the first 401). A 403 or 404 on a game (someone else's game, or a missing one) renders the not-found state, not a redirect.

**Tradeoff (memory vs `localStorage` vs cookie):**

| Storage | XSS | Survives refresh | Notes |
|---------|-----|------------------|-------|
| In memory | Token not readable from storage, but an injected script can still call the API while the page is open | No: every refresh logs out | Needs a refresh token in an `httpOnly` cookie to be usable, which the backend does not have |
| `localStorage` | Any XSS can read and exfiltrate the token | Yes | Simple; matches "a refresh keeps the game" |
| `httpOnly` + `Secure` + `SameSite` cookie | Token unreadable by scripts | Yes | The usual production recommendation. Needs backend changes: set/clear cookie endpoints, CSRF protection for state-changing calls, and cookie-aware CORS (`allow_credentials`) |

**Decided:** `localStorage` for now. Moving to the `httpOnly` cookie is tracked as api-gap 4 and a post-v1 enhancement (section 11), so it is ticketed rather than forgotten.

**Why `localStorage` now:** the project is intentionally undeployed, the app has no user-generated HTML (React escapes by default, and we render only names and numbers), and a one-day token with no sensitive data limits the damage. The industry-preferred approach is the `httpOnly` cookie. If the project is ever deployed, switching is a backend api-gap plus a one-file change in `client.ts` (stop attaching the header, send `credentials: 'include'`, add the CSRF header); the rest of the app only sees "a request failed with 401".

**Alternatives considered:** in-memory token (breaks refresh), cookie auth now (needs backend work with no deployment to justify it; tracked as api-gap 4), a third-party auth provider (not in scope; the user table is local).

## 6. Screens and routes

The game id is in the URL, so a refresh or a bookmark keeps the game. The server holds all state (section 3).

| Route | Screen | Notes |
|-------|--------|-------|
| `/login` | Login | `?next=` return path |
| `/register` | Register | Then logs in |
| `/games/new` | New game | Choose `num_teams` (4-12) from a dropdown, `POST /games`, go to `/games/:gameId`. Server errors show inline |
| `/games/:gameId` | Redirect | Loads game state; sends `drafting` and `regular_season` to `/draft`, `complete` to `/results` |
| `/games/:gameId/draft` | Draft | Round and season, current pick, position filter, pool table, reroll (shows `rerolls_used` of `max_rerolls`), my roster by slot, teams list linking to each roster, pick log. When all 9 picks are in (status `regular_season`), the pool and reroll are hidden and a "Simulate season" action is shown |
| `/games/:gameId/results` | Results | Champion and trophy, standings, playoff and consolation brackets, week-by-week for my team |
| `/games/:gameId/teams/:teamId` | Team roster | Any team's players per slot with weekly points. Linked from standings and from the draft screen |
| `*` | Not found | Also used for 403/404 game responses |

Entering `/games/:gameId/draft` for a `complete` game redirects to results, and entering `/results` for any other status redirects to the draft. `/` redirects to `/games/new`.

**Where the nine slot names live:** `frontend/src/lib/slots.ts`, one ordered constant: `QB, RB1, RB2, WR1, WR2, TE, FLEX1, FLEX2, K`, with each slot's display label. The API returns slot names as strings (`slot` on picks and roster players) and the backend owns the rules about which positions fit; the frontend list exists only to order and label the roster display. Nothing checks it against the server's slot names yet, so a renamed slot would silently drop out of the roster panel.

**Alternatives considered:** *Game id in app state only:* a refresh would lose the game. *One mega-route with the screen decided by game status:* hides the URL, breaks back/forward and linking.

## 7. Conventions

**Folder layout (by feature, decided in planning):** one folder per screen with its components, hooks and API calls. Only code used by two or more features moves out.

```
frontend/
├── src/
│   ├── main.tsx            # Mount, QueryClientProvider, RouterProvider
│   ├── router.tsx          # Route table and guards
│   ├── api/                # client.ts, keys.ts, schema.d.ts (generated)
│   ├── features/
│   │   ├── auth/           # Login, Register, token storage, route guard
│   │   ├── new-game/       # NewGame screen and its mutation hook
│   │   ├── draft/          # Draft screen, pool table, roster panel, pick/reroll hooks
│   │   ├── results/        # Results screen, standings, brackets, week breakdown
│   │   └── team/           # Team roster screen
│   ├── components/         # Shared UI: Button, Table, Spinner, ErrorMessage, EmptyState
│   ├── lib/                # slots.ts, formatters
│   └── test/               # MSW handlers, test render helpers
├── e2e/                    # Playwright test
└── index.html, vite.config.ts, tsconfig.json, eslint config, package.json
```

**Naming:** components `PascalCase.tsx`, one exported component per file, file name equals component name. Hooks `useThing.ts`. Non-component modules `camelCase.ts`, matching hooks (ESLint `unicorn/filename-case` enforces it). Tests sit next to the code as `Thing.test.tsx`. Feature folders are `kebab-case`. No barrel `index.ts` files.

**Loading, error and empty states (one pattern):** every data-driven screen renders through one `QueryState` component that takes the query result and a render function:
- pending: a `Spinner` (no skeleton screens)
- error: an `ErrorMessage` with the server's `detail` text and a "Try again" button that refetches. A 401 never reaches this (the client middleware redirects first). Only shown when there is no data yet: a failed background refetch keeps the loaded data on screen
- empty: an `EmptyState` with a message, only where an empty list is a normal result (for example a pool filtered to a position with no players)
- success: the render function

Mutations show their error in an inline `ErrorMessage` beside the button that triggered them. A 409 (wrong turn, no rerolls left) or 400 (duplicate or unavailable player) is shown as the server's text, then the game query is invalidated so the screen catches up with the server.

**Alternatives considered:** *per-screen ad hoc handling:* inconsistent and repetitive. *React Suspense and error boundaries for queries:* fewer branches, but they make "retry this one query" and inline mutation errors harder to read for a first project.

## 8. Styling and components

**Choice:** Tailwind CSS with shadcn/ui. shadcn copies component source into `frontend/src/components/ui/`, so components are added **on demand**: the scaffold ticket runs `npx shadcn init` (config, `cn` helper, theme variables) and adds no components. A slice ticket adds the ones its screen needs with `npx shadcn add <name>` (expected: dialog to confirm simulate, tabs for results sections, table, select, button, input). Do not add a component before a screen uses it.

**Why:** Tailwind with shadcn/ui is the most common stack for new React projects today. Components are owned code, not a runtime dependency, they build on Radix primitives for keyboard and screen-reader behavior, and nothing is hidden behind a theme API. Other industry choices were weighed:
- *MUI, Ant Design, Chakra, Mantine:* complete component libraries with their own theming and design language. Common in enterprise dashboards. Faster to a "finished" look, but they bring a large dependency, a styling system to learn on top of Tailwind or instead of it, and an opinionated look that is harder to make distinctive.
- *Radix or Headless UI directly:* the same accessibility base as shadcn, but without the prewritten styles; we would write them ourselves.
- *Plain CSS / CSS Modules:* see section 2.

**Deliberately not built:** a design system, design tokens beyond Tailwind's config, a theme switcher or dark mode, an icon library beyond what shadcn needs, animations, i18n, and a mobile-specific layout (the layout is responsive but not tuned for phones). Components in `components/` are added when a second feature needs them.

## 9. Testing

**Choice:**
- **Unit and component:** Vitest with React Testing Library and `jsdom`. The network is faked with MSW (Mock Service Worker) at the `fetch` boundary, so hooks and components run against realistic responses. Handler fixtures are typed with the generated schema, so a backend change that breaks a fixture fails typecheck.
- **End to end:** one Playwright test against the real API and a real Postgres (the `docker compose` stack): register, log in, create a 4-team game, draft nine picks (reroll once), simulate, and assert the results screen shows a champion. It is the only test that proves the frontend and backend agree at runtime.
- Align with #29 for how the end-to-end test boots the stack and seeds nflverse data.

**What is tested where:** logic in the frontend (slot ordering, route guards, 401 handling, `QueryState` branches, query invalidation after pick/reroll/simulate) gets unit or component tests. Game rules are not tested in the frontend; the backend tests own them.

**Why:** Vitest shares Vite's config and is fast. Testing Library tests behavior the user sees. MSW avoids mocking `fetch` per test. One E2E test keeps the slow, flaky layer small.

**Alternatives considered:** *Jest:* needs separate transform config for Vite/TypeScript. *Cypress:* fine, but Playwright runs faster in CI, has built-in multi-browser, and its trace viewer is better. *Many E2E tests:* slow and brittle; the backend already covers the rules. *Mocking hooks instead of the network:* tests would not exercise the client or error paths.

## 10. Tooling and CI

| Item | Choice |
|------|--------|
| Node | 24 (LTS at the time of writing; confirm at scaffold time and update this row if it has moved), pinned in `frontend/.nvmrc` and `engines` in `package.json` |
| Package manager | npm, with `package-lock.json` committed. `npm ci` in CI. Comes with Node, so nothing else to install |
| Lint | ESLint (flat config, `typescript-eslint`, `react-hooks` rules, `eslint-plugin-unicorn` with `filename-case` set to PascalCase for components and camelCase for other files, enforcing the naming rule in section 7) |
| Format | Prettier, enforced in CI with `--check` |
| Typecheck | `tsc --noEmit` with `strict` |
| Build | `vite build` |

**CI:** a `frontend` job in its own workflow file, `.github/workflows/frontend-ci.yml`, runs `npm ci`, lint, format check, typecheck, Vitest, build and the generated-types check (section 4). It has no path filters, so required checks always report on docs-only PRs. The Playwright test runs in its own workflow file, `.github/workflows/e2e-ci.yml`, against the compose stack, on pushes to `main` and on PRs that touch `frontend/**`, `backend/**`, `docker-compose.yml` or the workflow itself. It covers the whole flow above: register, auth guard, log in, create a 4-team game, nine picks with one reroll, simulate, and the champion on the results screen. CI has no nflverse data, so the workflow downloads and ingests seasons 2022-2024 first; without them game creation returns 409. Backend CI is unfiltered too.

**Local dev with `docker compose`:** the frontend runs as a `web` service (`node:24`, `npm run dev`, source bind-mounted) on port 5173. The Vite dev server **proxies** `/api` to `http://api:8000`, so the browser makes same-origin requests and the API base URL is the relative `/api/v1`. The proxy is dev-only; the production build does not exist (not deployed).

**Why proxy instead of CORS:** with the proxy there is no cross-origin traffic in dev, so there is nothing to configure per developer, and the client uses the same relative URL everywhere. `CORS_ORIGINS` (already `http://localhost:5173` in `.env.example`) stays as a fallback for running the dev server outside Docker against a remote API, and for the Playwright run if it targets the API directly.

**Alternatives considered:** *pnpm or Yarn:* faster installs and stricter dependency trees, but one more tool to install for a single-package project. *Biome instead of ESLint + Prettier:* faster and one tool, but a smaller rule ecosystem for React hooks and Testing Library. *Frontend run on the host only, outside compose:* simpler, but then "one command local setup" (`docker compose up --build`) no longer starts the whole app.

## 11. API gaps process

Anything the frontend needs from the API that does not exist is an issue, never a silent workaround.

- **Label** `api-gap`, **milestone** "v0.6 - API gaps (frontend-driven)".
- **Issue body:** the screen that needs it, today's workaround, and the proposed change (endpoint or schema field).
- **Frontend PRs** that depend on a gap link its issue. A workaround in code carries a one-line comment naming the issue, and is removed when the gap closes.
- The change itself follows the backend rules in `CLAUDE.md` (router, service, test, migration if the schema changes).

**Gaps already known** (filed; #48, pick history for the draft board, is resolved: `GET /games/{id}/picks`, see its route docstring):
1. **List my games (#47).** There is no `GET /games`, so the app cannot offer "resume a game" once the URL is lost. Workaround: remember the last game id in `localStorage` and bookmark the URL.
2. **Current round's season in game state (#51).** Done: `current_pick` in `GET /games/{id}` now carries `season`, so the draft screen no longer reads it from the pool; see its route docstring.
3. **Typed `status` values (#53).** Done: `schemas.py` uses a `GameStatus` `Literal`, so the OpenAPI types list the four states.
4. **Cookie-based auth (#52, also an enhancement).** The token is stored in `localStorage` (section 5), which any XSS can read. Proposed backend change: `POST /auth/login` sets an `httpOnly`, `Secure`, `SameSite` cookie, a logout endpoint clears it, state-changing requests get CSRF protection, and CORS sets `allow_credentials` with explicit origins. Frontend change after that: stop storing and attaching the token, send `credentials: 'include'`, and add the CSRF header (all in `api/client.ts` and the auth feature). Not needed while the project is undeployed; do it before any deployment. Labels: `api-gap` and `enhancement`.
5. **Max rerolls in game state (#72).** Done: `GET /games/{id}` now returns `max_rerolls` (`MAX_REROLLS` in `services/draft.py`) next to `rerolls_used`, so the draft screen can disable Reroll or show "used of N" without hardcoding a game rule; see its route docstring.

**Filing gaps:** use the `/file-api-gap` skill, which creates the issue in the format above with the `api-gap` label and the milestone.

## 12. Out of scope (recorded)

- **Deployment.** The project is intentionally undeployed; there is no production build target, hosting, CDN or environment config beyond local dev.
- **Server-side rendering.** The app is a client-rendered SPA behind a login; there is no public content to index, and SSR would add a Node server (section 2).
- **Realtime for multiplayer.** Solo play is request/response. Websockets or polling, pick timers and turn locking are revisited with multiplayer (#14).

## 13. Follow-up tickets

Created from this doc, in order:
1. #50: restructure into `backend/` and `frontend/` (section 1). Open.
2. #43: scaffold. Vite + React + TypeScript, Tailwind, `shadcn init` (no components), ESLint/Prettier, Vitest, `npm run gen:api`, `docker compose` web service, CI job (sections 2, 4, 10). No screens.
3. Gap issues #47, #48, #51, #52 and #53. Filed.
4. Update the slice tickets (#43 to #46) to the routes, folders and query keys here. The team roster screen (section 6) is added to #46.
5. #49: Claude Code skills, agents and settings for the frontend.

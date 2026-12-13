---
name: add-screen
description: Add a new frontend screen with tests. Use when adding or changing a screen.
argument-hint: "<screen name> <route>"
---
Read `docs/design/frontend.md` sections 3, 6, 7 and the existing `frontend/src/features/auth/` as the template (ranges, not whole files).

1. Does the API already return what the screen needs? `schema.d.ts` is read-denied (grep too), so list paths with `grep -o '"/api/v1/[^"]*"' backend/openapi.json` (run `npm run gen:api` first if the file is missing or the backend changed) and read response fields in `backend/app/schemas.py`. If not, run `/file-api-gap` and stop; do not work around it.
2. Folder `frontend/src/features/<kebab-name>/` with the screen component `<ScreenName>.tsx` (PascalCase, like `Login.tsx`) and a `use<Action>.ts` TanStack Query hook per call (like `useLogin.ts`), using `frontend/src/api/client.ts` and the query keys in section 3. Types come from `schema.d.ts`; no game logic in the browser. If `src/api/keys.ts`, `components/` or `lib/` don't exist yet, this screen creates only what it needs.
3. Route in `frontend/src/router.tsx` per the section 6 table (behind the auth guard unless it is login/register).
4. Loading, error and empty states per section 7; mutations show the server `detail` inline and invalidate per section 3.
5. Test beside the code (`<ScreenName>.test.tsx`, Vitest + Testing Library + MSW handlers from `frontend/src/test/`): happy path and one error path.
6. shadcn components only on demand: `npx shadcn add <name>`.
7. Mocked tests can't prove the API contract: use `/verify-running-app`. A fresh compose database has no nflverse data, so creating a game returns 409 until `backend/scripts/ingest_nflverse.py` has run. `docker compose up --build` needs network; without it use `up --no-build` with the local images.

---
name: new-endpoint
description: Scaffold a new API endpoint following the project's router -> service -> model layering, with tests and docs. Use when adding or changing a route.
argument-hint: "<resource> <verb> <short description>"
---
Follow the nearest existing router in `backend/app/routers/` and its service in `backend/app/services/` as the template; read them first.

1. Schema(s) in `backend/app/schemas.py` (request + `response_model`).
2. Service function in `backend/app/services/<resource>.py`: takes `db` + plain args, raises `ServiceError` subclasses (`backend/app/services/errors.py`), returns ORM/domain objects.
3. Thin route in `backend/app/routers/<resource>.py`: auth via `get_current_user`/`require_admin`, pagination via `backend/app/pagination.py` for lists, correct status code (201 on create).
4. Model change? Run `/db-migration`.
5. Tests in `backend/tests/test_<resource>.py`: happy path, 401/403 auth, 404/409 error cases, validation 422.
6. Response shape changed? From `frontend/` run `npm run gen:api`, fix the code and MSW fixtures that fail `npm run typecheck`, and keep the regenerated `src/api/schema.d.ts` in the change. A field added to a response can also break existing backend tests that build that state without the data it needs: seed it, and rerun the touched test files.
7. Run `/check`, then `/sync-docs` (at least `docs/api.md`).
Keep it minimal: no extra layers, helpers, or options not requested.

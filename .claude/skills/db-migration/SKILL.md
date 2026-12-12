---
name: db-migration
description: Create and verify an Alembic migration after editing backend/app/models.py. Use whenever a model/column/constraint/index changes.
---
1. From `backend/`: `alembic upgrade head` to start from a clean current state.
2. `alembic revision --autogenerate -m "<imperative description>"`; name follows existing `000N_` ordering in `backend/migrations/versions/`.
3. Review the generated file by hand: remove unrelated drift, make NOT NULL additions safe on existing rows (server_default or backfill), give constraints explicit names, write a working `downgrade()`.
4. Verify: `alembic upgrade head && alembic check && alembic downgrade -1 && alembic upgrade head`, then `pytest -q`.
5. Update the migrations list in `docs/project-structure.md` (and `docs/architecture.md` if the data model changed).
Never edit an already-applied migration; add a new one. Do not commit.

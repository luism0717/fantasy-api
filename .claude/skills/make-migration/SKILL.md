---
name: make-migration
description: Make and test a database migration. Use after editing models.py.
---
1. From `backend/`: `alembic upgrade head` to start from a clean current state.
2. `alembic revision --autogenerate -m "<imperative description>"`; name follows existing `000N_` ordering in `backend/migrations/versions/`.
3. Review the generated file by hand: remove unrelated drift, make NOT NULL additions safe on existing rows (server_default or backfill), give constraints explicit names, write a working `downgrade()`.
4. Verify: `alembic upgrade head && alembic check && alembic downgrade -1 && alembic upgrade head`, then `pytest -q`.
Never edit an already-applied migration; add a new one. Do not commit.

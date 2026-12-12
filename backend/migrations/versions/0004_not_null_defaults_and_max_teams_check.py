"""NOT NULL on defaulted columns, server defaults, and max_teams check

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08

NULLs in the affected columns are backfilled with their defaults.
Fails if an existing league has max_teams outside 2-32; fix those rows first.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, column, type, SQL default; acquired_at/created_at already have now())
COLUMNS = [
    ('leagues', 'sport', sa.String(), "'nfl'"),
    ('leagues', 'max_teams', sa.Integer(), '10'),
    ('teams', 'total_points', sa.Float(), '0'),
    ('rosters', 'is_starter', sa.Boolean(), 'true'),
    ('rosters', 'acquired_at', sa.DateTime(timezone=True), 'now()'),
    ('users', 'created_at', sa.DateTime(timezone=True), 'now()'),
]


def upgrade() -> None:
    for table, column, type_, default in COLUMNS:
        op.execute(f"UPDATE {table} SET {column} = {default} WHERE {column} IS NULL")
        op.alter_column(
            table, column, existing_type=type_, nullable=False, server_default=sa.text(default)
        )
    op.create_check_constraint('ck_leagues_max_teams', 'leagues', 'max_teams BETWEEN 2 AND 32')


def downgrade() -> None:
    op.drop_constraint('ck_leagues_max_teams', 'leagues', type_='check')
    for table, column, type_, default in COLUMNS:
        keep_default = sa.text('now()') if default == 'now()' else None
        op.alter_column(
            table, column, existing_type=type_, nullable=True, server_default=keep_default
        )

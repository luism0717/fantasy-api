"""add roster uniqueness and NOT NULL on foreign keys

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08

Fails if existing rows have NULL foreign keys; fix or delete those rows first.
Duplicate (team_id, player_id) roster rows are collapsed, keeping the oldest.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOT_NULL = [
    ('leagues', 'commissioner_id'),
    ('teams', 'league_id'),
    ('teams', 'owner_id'),
    ('rosters', 'team_id'),
    ('rosters', 'player_id'),
]


def upgrade() -> None:
    op.execute(
        "DELETE FROM rosters r USING rosters k "
        "WHERE r.team_id = k.team_id AND r.player_id = k.player_id AND r.id > k.id"
    )
    for table, column in NOT_NULL:
        op.alter_column(table, column, existing_type=sa.Integer(), nullable=False)
    op.create_unique_constraint('uq_rosters_team_player', 'rosters', ['team_id', 'player_id'])


def downgrade() -> None:
    op.drop_constraint('uq_rosters_team_player', 'rosters', type_='unique')
    for table, column in NOT_NULL:
        op.alter_column(table, column, existing_type=sa.Integer(), nullable=True)

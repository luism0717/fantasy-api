"""add nfl players and player weeks

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-09 00:13:05.013104

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('nfl_players',
    sa.Column('gsis_id', sa.String(), nullable=False),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('position', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('gsis_id')
    )
    op.create_table('player_weeks',
    sa.Column('gsis_id', sa.String(), nullable=False),
    sa.Column('season', sa.Integer(), nullable=False),
    sa.Column('week', sa.Integer(), nullable=False),
    sa.Column('team', sa.String(), nullable=False),
    sa.Column('passing_yards', sa.Integer(), server_default='0', nullable=False),
    sa.Column('passing_tds', sa.Integer(), server_default='0', nullable=False),
    sa.Column('interceptions', sa.Integer(), server_default='0', nullable=False),
    sa.Column('rushing_yards', sa.Integer(), server_default='0', nullable=False),
    sa.Column('rushing_tds', sa.Integer(), server_default='0', nullable=False),
    sa.Column('receptions', sa.Integer(), server_default='0', nullable=False),
    sa.Column('receiving_yards', sa.Integer(), server_default='0', nullable=False),
    sa.Column('receiving_tds', sa.Integer(), server_default='0', nullable=False),
    sa.Column('special_teams_tds', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fumbles_lost', sa.Integer(), server_default='0', nullable=False),
    sa.Column('two_point_conversions', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fg_made_0_39', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fg_made_40_49', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fg_made_50_plus', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fg_missed', sa.Integer(), server_default='0', nullable=False),
    sa.Column('pat_made', sa.Integer(), server_default='0', nullable=False),
    sa.Column('pat_missed', sa.Integer(), server_default='0', nullable=False),
    sa.Column('fantasy_points', sa.Float(), server_default='0', nullable=False),
    sa.CheckConstraint('week BETWEEN 1 AND 18', name='ck_player_weeks_week'),
    sa.ForeignKeyConstraint(['gsis_id'], ['nfl_players.gsis_id'], ),
    sa.PrimaryKeyConstraint('gsis_id', 'season', 'week')
    )
    op.create_foreign_key('draft_picks_gsis_id_fkey', 'draft_picks', 'nfl_players', ['gsis_id'], ['gsis_id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('draft_picks_gsis_id_fkey', 'draft_picks', type_='foreignkey')
    op.drop_table('player_weeks')
    op.drop_table('nfl_players')

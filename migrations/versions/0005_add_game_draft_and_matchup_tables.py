"""add game draft and matchup tables

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08 23:52:27.498958

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('games',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(), server_default='drafting', nullable=False),
    sa.Column('num_teams', sa.Integer(), nullable=False),
    sa.Column('seed', sa.BigInteger(), nullable=False),
    sa.Column('rerolls_used', sa.Integer(), server_default='0', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('drafting', 'regular_season', 'playoffs', 'complete')", name='ck_games_status'),
    sa.CheckConstraint('num_teams BETWEEN 4 AND 12', name='ck_games_num_teams'),
    sa.CheckConstraint('rerolls_used BETWEEN 0 AND 2', name='ck_games_rerolls_used'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_games_id'), 'games', ['id'], unique=False)
    op.create_index(op.f('ix_games_user_id'), 'games', ['user_id'], unique=False)
    op.create_table('draft_spins',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('game_id', sa.Integer(), nullable=False),
    sa.Column('round', sa.Integer(), nullable=False),
    sa.Column('season', sa.Integer(), nullable=False),
    sa.Column('reroll_no', sa.Integer(), server_default='0', nullable=False),
    sa.CheckConstraint('reroll_no BETWEEN 0 AND 2', name='ck_draft_spins_reroll_no'),
    sa.ForeignKeyConstraint(['game_id'], ['games.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('game_id', 'round', 'reroll_no', name='uq_draft_spins_game_round_reroll')
    )
    op.create_table('game_teams',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('game_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('is_human', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('draft_slot', sa.Integer(), nullable=False),
    sa.Column('wins', sa.Integer(), server_default='0', nullable=False),
    sa.Column('losses', sa.Integer(), server_default='0', nullable=False),
    sa.Column('ties', sa.Integer(), server_default='0', nullable=False),
    sa.Column('points_for', sa.Float(), server_default='0', nullable=False),
    sa.ForeignKeyConstraint(['game_id'], ['games.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('game_id', 'draft_slot', name='uq_game_teams_game_slot')
    )
    op.create_index(op.f('ix_game_teams_game_id'), 'game_teams', ['game_id'], unique=False)
    op.create_index(op.f('ix_game_teams_id'), 'game_teams', ['id'], unique=False)
    op.create_table('draft_picks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('game_id', sa.Integer(), nullable=False),
    sa.Column('team_id', sa.Integer(), nullable=False),
    sa.Column('round', sa.Integer(), nullable=False),
    sa.Column('pick_no', sa.Integer(), nullable=False),
    sa.Column('season', sa.Integer(), nullable=False),
    sa.Column('gsis_id', sa.String(), nullable=False),
    sa.Column('slot', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['game_id'], ['games.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['team_id'], ['game_teams.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('game_id', 'gsis_id', name='uq_draft_picks_game_player'),
    sa.UniqueConstraint('game_id', 'pick_no', name='uq_draft_picks_game_pick_no'),
    sa.UniqueConstraint('team_id', 'slot', name='uq_draft_picks_team_slot'),
    sa.UniqueConstraint('team_id', 'round', name='uq_draft_picks_team_round'),
    sa.CheckConstraint('round BETWEEN 1 AND 9', name='ck_draft_picks_round'),
    sa.CheckConstraint("slot IN ('QB', 'RB1', 'RB2', 'WR1', 'WR2', 'TE', 'FLEX1', 'FLEX2', 'K')", name='ck_draft_picks_slot')
    )
    op.create_index(op.f('ix_draft_picks_id'), 'draft_picks', ['id'], unique=False)
    op.create_table('matchups',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('game_id', sa.Integer(), nullable=False),
    sa.Column('week', sa.Integer(), nullable=False),
    sa.Column('round_type', sa.String(), nullable=False),
    sa.Column('home_team_id', sa.Integer(), nullable=False),
    sa.Column('away_team_id', sa.Integer(), nullable=False),
    sa.Column('home_points', sa.Float(), nullable=True),
    sa.Column('away_points', sa.Float(), nullable=True),
    sa.CheckConstraint("round_type IN ('regular', 'playoff', 'consolation')", name='ck_matchups_round_type'),
    sa.CheckConstraint('week BETWEEN 1 AND 17', name='ck_matchups_week'),
    sa.CheckConstraint('home_team_id <> away_team_id', name='ck_matchups_distinct_teams'),
    sa.ForeignKeyConstraint(['away_team_id'], ['game_teams.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['game_id'], ['games.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['home_team_id'], ['game_teams.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_matchups_game_id'), 'matchups', ['game_id'], unique=False)
    op.create_index(op.f('ix_matchups_id'), 'matchups', ['id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_matchups_id'), table_name='matchups')
    op.drop_index(op.f('ix_matchups_game_id'), table_name='matchups')
    op.drop_table('matchups')
    op.drop_index(op.f('ix_draft_picks_id'), table_name='draft_picks')
    op.drop_table('draft_picks')
    op.drop_index(op.f('ix_game_teams_id'), table_name='game_teams')
    op.drop_index(op.f('ix_game_teams_game_id'), table_name='game_teams')
    op.drop_table('game_teams')
    op.drop_table('draft_spins')
    op.drop_index(op.f('ix_games_user_id'), table_name='games')
    op.drop_index(op.f('ix_games_id'), table_name='games')
    op.drop_table('games')

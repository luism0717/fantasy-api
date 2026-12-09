from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str]
    position: Mapped[str]
    nfl_team: Mapped[str]


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    username: Mapped[str] = mapped_column(unique=True)
    email: Mapped[str] = mapped_column(unique=True)
    hashed_password: Mapped[str]
    is_admin: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class League(Base):
    __tablename__ = "leagues"
    __table_args__ = (CheckConstraint("max_teams BETWEEN 2 AND 32", name="ck_leagues_max_teams"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str]
    invite_code: Mapped[str] = mapped_column(unique=True)
    sport: Mapped[str] = mapped_column(default="nfl", server_default="nfl")
    max_teams: Mapped[int] = mapped_column(default=10, server_default="10")
    commissioner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str]
    total_points: Mapped[float] = mapped_column(default=0.0, server_default="0")
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Roster(Base):
    __tablename__ = "rosters"
    __table_args__ = (UniqueConstraint("team_id", "player_id", name="uq_rosters_team_player"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    is_starter: Mapped[bool] = mapped_column(default=True, server_default=true())
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Game(Base):
    __tablename__ = "games"
    __table_args__ = (
        CheckConstraint("num_teams BETWEEN 4 AND 12", name="ck_games_num_teams"),
        CheckConstraint("rerolls_used BETWEEN 0 AND 2", name="ck_games_rerolls_used"),
        CheckConstraint(
            "status IN ('drafting', 'regular_season', 'playoffs', 'complete')",
            name="ck_games_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(default="drafting", server_default="drafting")
    num_teams: Mapped[int]
    seed: Mapped[int] = mapped_column(BigInteger)
    rerolls_used: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GameTeam(Base):
    __tablename__ = "game_teams"
    __table_args__ = (UniqueConstraint("game_id", "draft_slot", name="uq_game_teams_game_slot"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    is_human: Mapped[bool] = mapped_column(default=False, server_default=false())
    draft_slot: Mapped[int]
    wins: Mapped[int] = mapped_column(default=0, server_default="0")
    losses: Mapped[int] = mapped_column(default=0, server_default="0")
    ties: Mapped[int] = mapped_column(default=0, server_default="0")
    points_for: Mapped[float] = mapped_column(default=0.0, server_default="0")


class DraftPick(Base):
    __tablename__ = "draft_picks"
    __table_args__ = (
        UniqueConstraint("game_id", "gsis_id", name="uq_draft_picks_game_player"),
        UniqueConstraint("game_id", "pick_no", name="uq_draft_picks_game_pick_no"),
        UniqueConstraint("team_id", "slot", name="uq_draft_picks_team_slot"),
        UniqueConstraint("team_id", "round", name="uq_draft_picks_team_round"),
        CheckConstraint("round BETWEEN 1 AND 9", name="ck_draft_picks_round"),
        CheckConstraint(
            "slot IN ('QB', 'RB1', 'RB2', 'WR1', 'WR2', 'TE', 'FLEX1', 'FLEX2', 'K')",
            name="ck_draft_picks_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    team_id: Mapped[int] = mapped_column(ForeignKey("game_teams.id", ondelete="CASCADE"))
    round: Mapped[int]
    pick_no: Mapped[int]
    season: Mapped[int]
    gsis_id: Mapped[str] = mapped_column(ForeignKey("nfl_players.gsis_id"))
    slot: Mapped[str]


class DraftSpin(Base):
    __tablename__ = "draft_spins"
    __table_args__ = (
        UniqueConstraint("game_id", "round", "reroll_no", name="uq_draft_spins_game_round_reroll"),
        CheckConstraint("reroll_no BETWEEN 0 AND 2", name="ck_draft_spins_reroll_no"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    round: Mapped[int]
    season: Mapped[int]
    reroll_no: Mapped[int] = mapped_column(default=0, server_default="0")


class Matchup(Base):
    __tablename__ = "matchups"
    __table_args__ = (
        CheckConstraint(
            "round_type IN ('regular', 'playoff', 'consolation')", name="ck_matchups_round_type"
        ),
        CheckConstraint("week BETWEEN 1 AND 17", name="ck_matchups_week"),
        CheckConstraint("home_team_id <> away_team_id", name="ck_matchups_distinct_teams"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    week: Mapped[int]
    round_type: Mapped[str]
    home_team_id: Mapped[int] = mapped_column(ForeignKey("game_teams.id", ondelete="CASCADE"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("game_teams.id", ondelete="CASCADE"))
    home_points: Mapped[float | None]
    away_points: Mapped[float | None]


class NflPlayer(Base):
    __tablename__ = "nfl_players"

    gsis_id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    position: Mapped[str]


class PlayerWeek(Base):
    __tablename__ = "player_weeks"
    __table_args__ = (CheckConstraint("week BETWEEN 1 AND 18", name="ck_player_weeks_week"),)

    gsis_id: Mapped[str] = mapped_column(ForeignKey("nfl_players.gsis_id"), primary_key=True)
    season: Mapped[int] = mapped_column(primary_key=True)
    week: Mapped[int] = mapped_column(primary_key=True)
    team: Mapped[str]
    passing_yards: Mapped[int] = mapped_column(default=0, server_default="0")
    passing_tds: Mapped[int] = mapped_column(default=0, server_default="0")
    interceptions: Mapped[int] = mapped_column(default=0, server_default="0")
    rushing_yards: Mapped[int] = mapped_column(default=0, server_default="0")
    rushing_tds: Mapped[int] = mapped_column(default=0, server_default="0")
    receptions: Mapped[int] = mapped_column(default=0, server_default="0")
    receiving_yards: Mapped[int] = mapped_column(default=0, server_default="0")
    receiving_tds: Mapped[int] = mapped_column(default=0, server_default="0")
    special_teams_tds: Mapped[int] = mapped_column(default=0, server_default="0")
    fumbles_lost: Mapped[int] = mapped_column(default=0, server_default="0")
    two_point_conversions: Mapped[int] = mapped_column(default=0, server_default="0")
    fg_made_0_39: Mapped[int] = mapped_column(default=0, server_default="0")
    fg_made_40_49: Mapped[int] = mapped_column(default=0, server_default="0")
    fg_made_50_plus: Mapped[int] = mapped_column(default=0, server_default="0")
    fg_missed: Mapped[int] = mapped_column(default=0, server_default="0")
    pat_made: Mapped[int] = mapped_column(default=0, server_default="0")
    pat_missed: Mapped[int] = mapped_column(default=0, server_default="0")
    fantasy_points: Mapped[float] = mapped_column(default=0.0, server_default="0")

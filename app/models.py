from datetime import datetime

from sqlalchemy import (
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

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

GameStatus = Literal["drafting", "regular_season", "playoffs", "complete"]


# Pydantic models
class Player(BaseModel):
    name: str
    position: str
    nfl_team: str


class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt ignores bytes past 72


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str


class CreateLeague(BaseModel):
    name: str
    sport: str = "nfl"
    max_teams: int = Field(default=10, ge=2, le=32)


class CreateTeam(BaseModel):
    name: str
    invite_code: str


class RosterAdd(BaseModel):
    team_id: int
    player_id: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class PlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    position: str
    nfl_team: str


class LeagueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    invite_code: str
    sport: str
    max_teams: int
    commissioner_id: int


class TeamResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    total_points: float
    league_id: int
    owner_id: int


class RosterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    team_id: int
    player_id: int
    is_starter: bool
    acquired_at: datetime | None = None


class RerollResponse(BaseModel):
    season: int
    rerolls_used: int


class SimulateResponse(BaseModel):
    status: GameStatus
    champion_team_id: int
    trophy_team_id: int


class StandingsTeam(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_human: bool
    wins: int
    losses: int
    ties: int
    points_for: float


class MatchupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week: int
    round_type: str
    home_team_id: int
    away_team_id: int
    home_points: float | None
    away_points: float | None


class WeekPlayer(BaseModel):
    gsis_id: str
    name: str
    slot: str
    points: float


class WeekBreakdown(BaseModel):
    week: int
    round_type: str
    opponent_team_id: int
    points: float | None
    opponent_points: float | None
    players: list[WeekPlayer]


class ResultsResponse(BaseModel):
    champion_team_id: int
    trophy_team_id: int
    standings: list[StandingsTeam]
    matchups: list[MatchupResponse]
    weeks: list[WeekBreakdown]


class PoolPlayer(BaseModel):
    gsis_id: str
    name: str
    position: str
    season: int
    fantasy_points: float


class GameCreate(BaseModel):
    num_teams: int = Field(ge=4, le=12)


class GameSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: GameStatus
    num_teams: int
    created_at: datetime


class PickCreate(BaseModel):
    gsis_id: str


class PickResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pick_no: int
    round: int
    team_id: int
    season: int
    gsis_id: str
    slot: str


class PickDetail(PickResponse):
    name: str
    position: str


class DraftResponse(BaseModel):
    game_id: int
    status: GameStatus
    human_team_id: int
    draft_slot: int
    picks: list[PickResponse]


class GameTeamState(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_human: bool
    draft_slot: int
    wins: int
    losses: int
    ties: int


class CurrentPick(BaseModel):
    round: int
    pick_no: int
    team_id: int
    season: int


class GameState(BaseModel):
    game_id: int
    status: GameStatus
    rerolls_used: int
    max_rerolls: int
    human_team_id: int
    teams: list[GameTeamState]
    current_pick: CurrentPick | None


class RosterPlayer(BaseModel):
    gsis_id: str
    name: str
    slot: str
    season: int
    weeks: dict[int, float]


class TeamRoster(BaseModel):
    team_id: int
    name: str
    players: list[RosterPlayer]

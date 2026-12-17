from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.pagination import Pagination, pagination_params
from app.security import get_current_user
from app.services import draft as draft_service
from app.services import games as games_service
from app.services import simulation as simulation_service
from app.services.errors import (
    ConflictError,
    NotFoundError,
    StateConflictError,
    UnauthorizedError,
    responses_for,
)

router = APIRouter(prefix="/games", tags=["Games"], responses=responses_for(UnauthorizedError))


@router.post(
    "",
    response_model=schemas.DraftResponse,
    status_code=201,
    responses=responses_for(StateConflictError),
)
def create_game(
    body: schemas.GameCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Create a solo game. `num_teams` is 4-12. Teams take `draft_slot` 1..N with the human in a
    random slot; AI teams pick until the human's turn. Saved in one transaction, so a failure
    leaves no game behind."""
    return draft_service.create_game(db, current_user, body.num_teams)


@router.get("", response_model=list[schemas.GameSummary])
def list_games(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    page: Pagination = Depends(pagination_params),
):
    """The caller's games, newest first."""
    return games_service.list_games(db, current_user, page)


@router.get("/{game_id}", response_model=schemas.GameState, responses=responses_for(NotFoundError))
def get_game(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Game state (404 if not your game). `max_rerolls` is the reroll limit per game. While drafting,
    `current_pick.season` is the season being drafted (the human's rerolled one on their pick);
    otherwise `current_pick` is null."""
    return simulation_service.game_state(db, game_id, current_user)


@router.get(
    "/{game_id}/teams/{team_id}",
    response_model=schemas.TeamRoster,
    responses=responses_for(NotFoundError),
)
def get_team(
    game_id: int,
    team_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """A team's roster (404 if not your game or the team is not in it): each player's slot, season
    and fantasy points for weeks 1-17 (0.0 on a bye)."""
    return simulation_service.team_roster(db, game_id, team_id, current_user)


@router.post(
    "/{game_id}/picks",
    response_model=schemas.DraftResponse,
    responses=responses_for(NotFoundError, ConflictError, StateConflictError),
)
def make_pick(
    game_id: int,
    body: schemas.PickCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Draft a player-season from the current pick's season into the first open slot that fits
    (400 if unavailable or no open slot, 409 if not drafting or not your turn). AI teams then pick
    up to the next human turn; after the last pick `status` becomes `regular_season`."""
    return draft_service.submit_pick(db, game_id, current_user, body.gsis_id)


@router.get(
    "/{game_id}/picks",
    response_model=list[schemas.PickDetail],
    responses=responses_for(NotFoundError),
)
def get_picks(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Pick history for the draft board, in pick order, at any game status (404 if not your game).
    Not paginated: at most 108 picks."""
    return draft_service.pick_history(db, game_id, current_user)


@router.post(
    "/{game_id}/reroll",
    response_model=schemas.RerollResponse,
    responses=responses_for(NotFoundError, StateConflictError),
)
def reroll(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Reroll the season for the human's current pick (409 if not drafting, not your turn, or
    `max_rerolls` already used)."""
    season, rerolls_used = draft_service.reroll(db, game_id, current_user)
    return {"season": season, "rerolls_used": rerolls_used}


@router.get(
    "/{game_id}/pool",
    response_model=list[schemas.PoolPlayer],
    responses=responses_for(NotFoundError, StateConflictError),
)
def get_pool(
    game_id: int,
    position: Literal["QB", "RB", "WR", "TE", "K", "FLEX"] | None = None,
    q: str | None = Query(None, max_length=100, description="Case-insensitive name substring"),
    sort: Literal["name", "position", "fantasy_points"] = "fantasy_points",
    order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    page: Pagination = Depends(pagination_params),
):
    """Draftable players for the current pick's season, best season points first by default (404
    if not your game, 409 if not drafting). `position=FLEX` is RB, WR and TE together. Creates and
    stores the round's season spin on first access."""
    return draft_service.pool(db, game_id, current_user, position, q, sort, order, page)


@router.post(
    "/{game_id}/simulate",
    response_model=schemas.SimulateResponse,
    responses=responses_for(NotFoundError, StateConflictError),
)
def simulate(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Play the regular season, then the playoff and consolation brackets, in one transaction (409
    unless the game is in `regular_season`, so also on a second call)."""
    game, champion, trophy = simulation_service.simulate(db, game_id, current_user)
    return {"status": game.status, "champion_team_id": champion, "trophy_team_id": trophy}


@router.get(
    "/{game_id}/results",
    response_model=schemas.ResultsResponse,
    responses=responses_for(NotFoundError, StateConflictError),
)
def results(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Final results of a completed game (404 if not your game, 409 if not `complete`): standings in
    seed order, every matchup, and the human team's week-by-week scores."""
    return simulation_service.results(db, game_id, current_user)

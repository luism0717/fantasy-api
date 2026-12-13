from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.pagination import Pagination, pagination_params
from app.security import get_current_user
from app.services import leagues as league_service
from app.services.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    responses_for,
)

router = APIRouter(prefix="/leagues", tags=["Leagues"])


@router.post(
    "/",
    status_code=201,
    response_model=schemas.LeagueResponse,
    responses=responses_for(UnauthorizedError),
)
def create_league(
    league: schemas.CreateLeague,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The caller becomes commissioner and an invite code is generated."""
    return league_service.create_league(db, league, current_user)


@router.get("/", response_model=list[schemas.LeagueResponse])
def get_leagues(db: Session = Depends(get_db), page: Pagination = Depends(pagination_params)):
    return league_service.list_leagues(db, page)


@router.get(
    "/{league_id}", response_model=schemas.LeagueResponse, responses=responses_for(NotFoundError)
)
def get_league(league_id: int, db: Session = Depends(get_db)):
    return league_service.get_league(db, league_id)


@router.post(
    "/{league_id}/join",
    status_code=201,
    response_model=schemas.TeamResponse,
    responses=responses_for(UnauthorizedError, NotFoundError, ConflictError, ForbiddenError),
)
def join_league(
    team: schemas.CreateTeam,
    league_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Join with the invite code, creating a team (404 if the league is missing, 403 on a bad
    code, 400 if the league is full)."""
    return league_service.join_league(db, league_id, team, current_user)

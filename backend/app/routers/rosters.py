from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.pagination import Pagination, pagination_params
from app.security import get_current_user
from app.services import rosters as roster_service
from app.services.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    responses_for,
)

router = APIRouter(prefix="/rosters", tags=["Rosters"])


@router.post(
    "/",
    status_code=201,
    response_model=schemas.RosterResponse,
    responses=responses_for(UnauthorizedError, ForbiddenError, NotFoundError, ConflictError),
)
def add_to_roster(
    roster: schemas.RosterAdd,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Team owner only (403 otherwise; 404 if the team or player is missing; 400 if the player is
    already on the roster)."""
    return roster_service.add_to_roster(db, roster, current_user)


@router.get("/{team_id}", response_model=list[schemas.RosterResponse])
def get_team_roster(
    team_id: int,
    db: Session = Depends(get_db),
    page: Pagination = Depends(pagination_params),
):
    return roster_service.get_team_roster(db, team_id, page)


@router.delete(
    "/{roster_id}",
    response_model=schemas.RosterResponse,
    responses=responses_for(UnauthorizedError, ForbiddenError, NotFoundError),
)
def remove_from_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Team owner only (403 otherwise; 404 if the roster entry is missing)."""
    return roster_service.remove_from_roster(db, roster_id, current_user)

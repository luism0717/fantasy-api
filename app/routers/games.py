from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.pagination import Pagination, pagination_params
from app.security import get_current_user
from app.services import draft as draft_service
from app.services import simulation as simulation_service

router = APIRouter(prefix="/games", tags=["Games"])


@router.post("", response_model=schemas.DraftResponse, status_code=201)
def create_game(
    body: schemas.GameCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return draft_service.create_game(db, current_user, body.num_teams)


@router.post("/{game_id}/picks", response_model=schemas.DraftResponse)
def make_pick(
    game_id: int,
    body: schemas.PickCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return draft_service.submit_pick(db, game_id, current_user, body.gsis_id)


@router.post("/{game_id}/reroll", response_model=schemas.RerollResponse)
def reroll(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    season, rerolls_used = draft_service.reroll(db, game_id, current_user)
    return {"season": season, "rerolls_used": rerolls_used}


@router.get("/{game_id}/pool", response_model=list[schemas.PoolPlayer])
def get_pool(
    game_id: int,
    position: Literal["QB", "RB", "WR", "TE", "K"] | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    page: Pagination = Depends(pagination_params),
):
    return draft_service.pool(db, game_id, current_user, position, page)


@router.post("/{game_id}/simulate", response_model=schemas.SimulateResponse)
def simulate(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    game, champion, trophy = simulation_service.simulate(db, game_id, current_user)
    return {"status": game.status, "champion_team_id": champion, "trophy_team_id": trophy}


@router.get("/{game_id}/results", response_model=schemas.ResultsResponse)
def results(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return simulation_service.results(db, game_id, current_user)

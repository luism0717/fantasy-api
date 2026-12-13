from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.pagination import Pagination, pagination_params
from app.security import require_admin
from app.services import players as player_service

router = APIRouter(prefix="/players", tags=["Players"])


@router.get("/", response_model=list[schemas.PlayerResponse])
def get_players(db: Session = Depends(get_db), page: Pagination = Depends(pagination_params)):
    return player_service.list_players(db, page)


@router.get("/{player_id}", response_model=schemas.PlayerResponse)
def get_player(player_id: int, db: Session = Depends(get_db)):
    return player_service.get_player(db, player_id)


@router.post("/", status_code=201, response_model=schemas.PlayerResponse)
def create_player(
    player: schemas.Player,
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_admin),
):
    """Admin only."""
    return player_service.create_player(db, player)


@router.delete("/{player_id}", response_model=schemas.PlayerResponse)
def remove_player(
    player_id: int,
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_admin),
):
    """Admin only. Also drops the player from all rosters."""
    return player_service.remove_player(db, player_id)

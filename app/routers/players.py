from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.security import get_current_user
from app.services import players as player_service

router = APIRouter(prefix="/players", tags=["Players"])


@router.get("/", response_model=list[schemas.PlayerResponse])
def get_players(db: Session = Depends(get_db)):
    return player_service.list_players(db)


@router.get("/{player_id}", response_model=schemas.PlayerResponse)
def get_player(player_id: int, db: Session = Depends(get_db)):
    return player_service.get_player(db, player_id)


@router.post("/", status_code=201, response_model=schemas.PlayerResponse)
def create_player(
    player: schemas.Player,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return player_service.create_player(db, player)


@router.delete("/{player_id}", response_model=schemas.PlayerResponse)
def remove_player(
    player_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return player_service.remove_player(db, player_id, current_user)

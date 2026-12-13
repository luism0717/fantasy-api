from sqlalchemy.orm import Session

from app import models, schemas
from app.pagination import Pagination
from app.services.errors import NotFoundError


def list_players(db: Session, page: Pagination) -> list[models.Player]:
    return (
        db.query(models.Player)
        .order_by(models.Player.id)
        .offset(page.offset)
        .limit(page.limit)
        .all()
    )


def get_player(db: Session, player_id: int, detail: str = "Player not found") -> models.Player:
    player = db.query(models.Player).filter(models.Player.id == player_id).first()
    if player is None:
        raise NotFoundError(detail)
    return player


def create_player(db: Session, data: schemas.Player) -> models.Player:
    player = models.Player(name=data.name, position=data.position, nfl_team=data.nfl_team)
    db.add(player)
    db.commit()
    db.refresh(player)
    return player


def remove_player(db: Session, player_id: int) -> models.Player:
    player = get_player(db, player_id, detail="Player ID not found")

    db.query(models.Roster).filter(models.Roster.player_id == player_id).delete()
    db.delete(player)
    db.commit()
    return player

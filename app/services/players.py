from sqlalchemy.orm import Session

from app import models, schemas
from app.services.errors import ForbiddenError, NotFoundError


def list_players(db: Session) -> list[models.Player]:
    return db.query(models.Player).all()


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


def remove_player(db: Session, player_id: int, user: models.User) -> models.Player:
    player = get_player(db, player_id, detail="Player ID not found")

    rosters = db.query(models.Roster).filter(models.Roster.player_id == player_id).all()
    team_ids = {r.team_id for r in rosters}
    if team_ids:
        owned = (
            db.query(models.Team.id)
            .filter(
                models.Team.id.in_(team_ids),
                models.Team.owner_id == user.id,
            )
            .all()
        )
        if len(owned) != len(team_ids):
            raise ForbiddenError("Player is on a team you do not own")

    for r in rosters:
        db.delete(r)
    db.flush()  # roster rows must go before the player (no ORM relationship to order them)
    db.delete(player)
    db.commit()
    return player

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.pagination import Pagination
from app.services.errors import NotFoundError


def get_game(db: Session, game_id: int, user: models.User, lock: bool = False) -> models.Game:
    query = select(models.Game).where(models.Game.id == game_id, models.Game.user_id == user.id)
    if lock:  # populate_existing: refresh a row already in the session after waiting on the lock
        query = query.with_for_update().execution_options(populate_existing=True)
    game = db.scalars(query).first()
    if game is None:
        raise NotFoundError("Game not found")
    return game


def list_games(db: Session, user: models.User, page: Pagination) -> list[models.Game]:
    return list(
        db.scalars(
            select(models.Game)
            .where(models.Game.user_id == user.id)
            .order_by(models.Game.id.desc())
            .offset(page.offset)
            .limit(page.limit)
        )
    )

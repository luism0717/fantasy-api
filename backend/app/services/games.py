from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.pagination import Pagination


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

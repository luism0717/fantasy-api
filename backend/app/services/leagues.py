import secrets
import string

from sqlalchemy.orm import Session

from app import models, schemas
from app.pagination import Pagination
from app.services.errors import ConflictError, ForbiddenError, NotFoundError


def create_league(
    db: Session, data: schemas.CreateLeague, commissioner: models.User
) -> models.League:
    league = models.League(
        name=data.name,
        sport=data.sport,
        max_teams=data.max_teams,
        invite_code="".join(
            secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6)
        ),
        commissioner_id=commissioner.id,
    )
    db.add(league)
    db.commit()
    db.refresh(league)
    return league


def list_leagues(db: Session, page: Pagination) -> list[models.League]:
    return (
        db.query(models.League)
        .order_by(models.League.id)
        .offset(page.offset)
        .limit(page.limit)
        .all()
    )


def get_league(db: Session, league_id: int, detail: str = "League ID not found") -> models.League:
    league = db.query(models.League).filter(models.League.id == league_id).first()
    if league is None:
        raise NotFoundError(detail)
    return league


def join_league(
    db: Session, league_id: int, data: schemas.CreateTeam, user: models.User
) -> models.Team:
    league = get_league(db, league_id, detail="League not found")

    if league.invite_code != data.invite_code:
        raise ForbiddenError("Invalid invite code")

    team_count = db.query(models.Team).filter(models.Team.league_id == league_id).count()
    if team_count >= league.max_teams:
        raise ConflictError("League is full")

    team = models.Team(name=data.name, total_points=0, league_id=league_id, owner_id=user.id)
    db.add(team)
    db.commit()
    db.refresh(team)
    return team

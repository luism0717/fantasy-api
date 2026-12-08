from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.pagination import Pagination
from app.services.errors import ConflictError, ForbiddenError, NotFoundError
from app.services.players import get_player


def get_owned_team(db: Session, team_id: int, user: models.User) -> models.Team:
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    if team is None:
        raise NotFoundError("Team not found")
    if team.owner_id != user.id:
        raise ForbiddenError("You do not own this team")
    return team


def add_to_roster(db: Session, data: schemas.RosterAdd, user: models.User) -> models.Roster:
    get_owned_team(db, data.team_id, user)
    get_player(db, data.player_id)

    existing = (
        db.query(models.Roster)
        .filter(
            models.Roster.player_id == data.player_id,
            models.Roster.team_id == data.team_id,
        )
        .first()
    )
    if existing is not None:
        raise ConflictError("Player already on this roster")

    roster = models.Roster(team_id=data.team_id, player_id=data.player_id)
    db.add(roster)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent request inserted the same (team, player) after our check.
        db.rollback()
        raise ConflictError("Player already on this roster") from None
    db.refresh(roster)
    return roster


def get_team_roster(db: Session, team_id: int, page: Pagination) -> list[models.Roster]:
    return (
        db.query(models.Roster)
        .filter(models.Roster.team_id == team_id)
        .order_by(models.Roster.id)
        .offset(page.offset)
        .limit(page.limit)
        .all()
    )


def remove_from_roster(db: Session, roster_id: int, user: models.User) -> models.Roster:
    roster = db.query(models.Roster).filter(models.Roster.id == roster_id).first()
    if roster is None:
        raise NotFoundError("Roster entry not found")

    get_owned_team(db, roster.team_id, user)

    db.delete(roster)
    db.commit()
    return roster

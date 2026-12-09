import pytest
from sqlalchemy.exc import IntegrityError

from app import models
from tests.conftest import TestingSessionLocal


def _user(db) -> models.User:
    user = models.User(username="u", email="u@test.com", hashed_password="x")
    db.add(user)
    db.flush()
    return user


@pytest.mark.parametrize("max_teams", [1, 33])
def test_league_max_teams_check_constraint(max_teams):
    with TestingSessionLocal() as db:
        db.add(
            models.League(
                name="L", invite_code="abc", max_teams=max_teams, commissioner_id=_user(db).id
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


def test_column_defaults_applied():
    with TestingSessionLocal() as db:
        db.add(models.League(name="L", invite_code="abc", commissioner_id=_user(db).id))
        db.commit()
        league = db.query(models.League).one()
        assert (league.sport, league.max_teams) == ("nfl", 10)

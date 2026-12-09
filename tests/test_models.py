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


def _game(db, **kw) -> models.Game:
    game = models.Game(user_id=_user(db).id, num_teams=kw.pop("num_teams", 8), seed=1, **kw)
    db.add(game)
    db.flush()
    return game


def _team(db, game: models.Game, slot: int = 1) -> models.GameTeam:
    team = models.GameTeam(game_id=game.id, name="T", draft_slot=slot)
    db.add(team)
    db.flush()
    return team


@pytest.mark.parametrize("field,value", [("num_teams", 3), ("num_teams", 13), ("rerolls_used", 3)])
def test_game_check_constraints(field, value):
    with TestingSessionLocal() as db:
        with pytest.raises(IntegrityError):
            _game(db, **{field: value})


def test_game_defaults_applied():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.commit()
        assert (game.status, game.rerolls_used) == ("drafting", 0)


def test_player_drafted_once_per_game():
    with TestingSessionLocal() as db:
        game = _game(db)
        team = _team(db, game)
        for pick_no in (1, 2):
            db.add(
                models.DraftPick(
                    game_id=game.id,
                    team_id=team.id,
                    round=1,
                    pick_no=pick_no,
                    season=2020,
                    gsis_id="00-1",
                    slot="QB",
                )
            )
        with pytest.raises(IntegrityError):
            db.flush()


def test_pick_no_unique_per_game():
    with TestingSessionLocal() as db:
        game = _game(db)
        team = _team(db, game)
        for gsis_id in ("00-1", "00-2"):
            db.add(
                models.DraftPick(
                    game_id=game.id,
                    team_id=team.id,
                    round=1,
                    pick_no=1,
                    season=2020,
                    gsis_id=gsis_id,
                    slot="QB",
                )
            )
        with pytest.raises(IntegrityError):
            db.flush()


def test_draft_spin_reroll_unique_and_bounded():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.add_all([models.DraftSpin(game_id=game.id, round=1, season=2000) for _ in range(2)])
        with pytest.raises(IntegrityError):
            db.flush()


def test_matchup_round_type_check():
    with TestingSessionLocal() as db:
        game = _game(db)
        home, away = _team(db, game, 1), _team(db, game, 2)
        db.add(
            models.Matchup(
                game_id=game.id,
                week=1,
                round_type="bogus",
                home_team_id=home.id,
                away_team_id=away.id,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()

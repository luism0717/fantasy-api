import pytest
from sqlalchemy import delete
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


@pytest.mark.parametrize(
    "field,value",
    [("num_teams", 3), ("num_teams", 13), ("rerolls_used", 3), ("status", "bogus")],
)
def test_game_check_constraints(field, value):
    with TestingSessionLocal() as db:
        with pytest.raises(IntegrityError):
            _game(db, **{field: value})


def test_game_defaults_applied():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.commit()
        assert (game.status, game.rerolls_used) == ("drafting", 0)


def _pick(db, game, team, **kw) -> None:
    fields = {"round": 1, "pick_no": 1, "season": 2020, "gsis_id": "00-1", "slot": "QB"} | kw
    db.merge(models.NflPlayer(gsis_id=fields["gsis_id"], name="P", position="QB"))
    db.flush()
    db.add(models.DraftPick(game_id=game.id, team_id=team.id, **fields))
    db.flush()


def test_draft_pick_requires_known_player():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.add(
            models.DraftPick(
                game_id=game.id, team_id=_team(db, game).id, round=1, pick_no=1,
                season=2020, gsis_id="nobody", slot="QB",
            )
        )  # fmt: skip
        with pytest.raises(IntegrityError, match="draft_picks_gsis_id_fkey"):
            db.flush()


@pytest.mark.parametrize(
    "second,constraint",
    [
        ({"pick_no": 2, "round": 2, "slot": "RB1"}, "uq_draft_picks_game_player"),
        ({"gsis_id": "00-2", "round": 2, "slot": "RB1"}, "uq_draft_picks_game_pick_no"),
        ({"gsis_id": "00-2", "pick_no": 2, "round": 2}, "uq_draft_picks_team_slot"),
        ({"gsis_id": "00-2", "pick_no": 2, "slot": "RB1"}, "uq_draft_picks_team_round"),
        ({"gsis_id": "00-2", "pick_no": 2, "round": 10, "slot": "RB1"}, "ck_draft_picks_round"),
        ({"gsis_id": "00-2", "pick_no": 2, "round": 2, "slot": "DST"}, "ck_draft_picks_slot"),
    ],
)
def test_draft_pick_constraints(second, constraint):
    with TestingSessionLocal() as db:
        game = _game(db)
        team = _team(db, game)
        _pick(db, game, team)
        with pytest.raises(IntegrityError, match=constraint):
            _pick(db, game, team, **second)


def test_same_player_allowed_in_different_games():
    with TestingSessionLocal() as db:
        user = _user(db)
        for _ in range(2):
            game = models.Game(user_id=user.id, num_teams=8, seed=1)
            db.add(game)
            db.flush()
            _pick(db, game, _team(db, game))


def test_draft_spin_reroll_no_bounded():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.add(models.DraftSpin(game_id=game.id, round=1, season=2000, reroll_no=3))
        with pytest.raises(IntegrityError, match="ck_draft_spins_reroll_no"):
            db.flush()


def test_draft_spin_unique_per_round_and_reroll():
    with TestingSessionLocal() as db:
        game = _game(db)
        db.add_all([models.DraftSpin(game_id=game.id, round=1, season=2000) for _ in range(2)])
        with pytest.raises(IntegrityError):
            db.flush()


def _matchup(db, game, home, away, **kw) -> None:
    fields = {"week": 1, "round_type": "regular"}
    db.add(
        models.Matchup(game_id=game.id, home_team_id=home.id, away_team_id=away.id, **fields | kw)
    )
    db.flush()


@pytest.mark.parametrize("kw", [{"round_type": "bogus"}, {"week": 0}, {"week": 18}])
def test_matchup_check_constraints(kw):
    with TestingSessionLocal() as db:
        game = _game(db)
        with pytest.raises(IntegrityError):
            _matchup(db, game, _team(db, game, 1), _team(db, game, 2), **kw)


def test_matchup_teams_must_differ():
    with TestingSessionLocal() as db:
        game = _game(db)
        team = _team(db, game)
        with pytest.raises(IntegrityError, match="ck_matchups_distinct_teams"):
            _matchup(db, game, team, team)


def test_deleting_game_cascades():
    with TestingSessionLocal() as db:
        game = _game(db)
        home, away = _team(db, game, 1), _team(db, game, 2)
        _pick(db, game, home)
        _matchup(db, game, home, away)
        db.add(models.DraftSpin(game_id=game.id, round=1, season=2000))
        db.flush()
        db.execute(delete(models.Game).where(models.Game.id == game.id))
        for model in (models.GameTeam, models.DraftPick, models.DraftSpin, models.Matchup):
            assert db.query(model).count() == 0

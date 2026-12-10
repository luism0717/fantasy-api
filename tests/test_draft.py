import pytest
from sqlalchemy import select

from app import models
from app.services import draft
from tests.conftest import TestingSessionLocal

COUNTS = {"QB": 4, "RB": 12, "WR": 12, "TE": 8, "K": 4}


def _seed(db, seasons: list[int], skip: dict[int, str] | None = None) -> None:
    """Players for each season: 8 scoring weeks each. `skip` drops a position from a season."""
    skip = skip or {}
    for pos, n in COUNTS.items():
        for i in range(n):
            gsis = f"{pos}{i}"
            if db.get(models.NflPlayer, gsis) is None:
                db.add(models.NflPlayer(gsis_id=gsis, name=gsis, position=pos))
    db.flush()
    for season in seasons:
        for pos, n in COUNTS.items():
            if skip.get(season) == pos:
                continue
            for i in range(n):
                for week in range(1, 9):
                    db.add(
                        models.PlayerWeek(
                            gsis_id=f"{pos}{i}",
                            season=season,
                            week=week,
                            team="T",
                            fantasy_points=10 + i,
                        )
                    )
    db.commit()


def _headers(client, name: str = "luis") -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"username": name, "email": f"{name}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": name, "password": "test1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _game(db, username: str = "luis", seed: int = 1, **kw) -> models.Game:
    user = db.scalars(select(models.User).where(models.User.username == username)).one()
    game = models.Game(user_id=user.id, num_teams=4, seed=seed, **kw)
    db.add(game)
    db.flush()
    for slot in range(1, 5):
        db.add(
            models.GameTeam(game_id=game.id, name=f"T{slot}", draft_slot=slot, is_human=slot == 1)
        )
    db.commit()
    return game


def _pick(db, game: models.Game, slot: int, gsis_id: str, pick_no: int, slot_name: str) -> None:
    team = db.scalars(
        select(models.GameTeam).where(
            models.GameTeam.game_id == game.id, models.GameTeam.draft_slot == slot
        )
    ).one()
    db.add(
        models.DraftPick(
            game_id=game.id,
            team_id=team.id,
            round=draft.snake_pick(pick_no, game.num_teams)[0],
            pick_no=pick_no,
            season=2001,
            gsis_id=gsis_id,
            slot=slot_name,
        )
    )
    db.commit()


def _pool_season(client, headers, game_id: int) -> int:
    response = client.get(f"/api/v1/games/{game_id}/pool", headers=headers)
    assert response.status_code == 200
    return response.json()[0]["season"]


def test_snake_pick_reverses_each_round():
    order = [draft.snake_pick(n, 4) for n in range(1, 10)]
    assert order == [(1, 1), (1, 2), (1, 3), (1, 4), (2, 4), (2, 3), (2, 2), (2, 1), (3, 1)]


def test_open_slots_shrink_as_slots_fill():
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        db.add(models.User(username="luis", email="luis@test.com", hashed_password="x"))
        db.commit()
        game = _game(db)
        team = db.scalars(select(models.GameTeam).where(models.GameTeam.draft_slot == 1)).one()
        assert draft.open_slots(db, team.id) == set(draft.SLOT_POSITIONS)
        _pick(db, game, 1, "RB0", 1, "RB1")
        assert draft.open_slots(db, team.id) == set(draft.SLOT_POSITIONS) - {"RB1"}


def test_spin_is_deterministic_and_only_uses_ingested_seasons(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004, 2005])
        ids = [_game(db, seed=7).id for _ in range(2)]
    seasons = [_pool_season(client, headers, i) for i in ids]
    assert seasons[0] == seasons[1]
    assert seasons[0] in {2001, 2003, 2004, 2005}  # never 2002 or 2019: no rows there


def test_season_that_cannot_fill_a_team_is_skipped(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2002], skip={2002: "K"})
        ids = [_game(db, seed=s).id for s in range(10)]
    assert {_pool_season(client, headers, i) for i in ids} == {2001}


def test_reroll_changes_human_season_only_and_counts(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
    first = _pool_season(client, headers, game_id)

    response = client.post(f"/api/v1/games/{game_id}/reroll", headers=headers)
    assert response.status_code == 200
    assert response.json()["rerolls_used"] == 1
    assert response.json()["season"] != first
    assert _pool_season(client, headers, game_id) == response.json()["season"]

    with TestingSessionLocal() as db:
        game = db.get(models.Game, game_id)
        assert game is not None
        _pick(db, game, 1, "QB0", 1, "QB")
    assert _pool_season(client, headers, game_id) == first  # AI's turn: original season


def test_reroll_limit_and_turn_and_status(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004, 2005])
        game_id = _game(db).id
        done_id = _game(db, status="complete").id
    url = f"/api/v1/games/{game_id}/reroll"
    assert client.post(url, headers=headers).status_code == 200
    assert client.post(url, headers=headers).status_code == 200
    assert client.post(url, headers=headers).status_code == 409
    assert client.post(f"/api/v1/games/{done_id}/reroll", headers=headers).status_code == 409

    with TestingSessionLocal() as db:
        game = db.get(models.Game, game_id)
        assert game is not None
        _pick(db, game, 1, "QB0", 1, "QB")
    assert client.post(url, headers=headers).status_code == 409  # now an AI's turn


def test_forced_redo_does_not_use_a_reroll(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2002, 2003], skip={2002: "K"})
        game_id = _game(db).id
    first = _pool_season(client, headers, game_id)
    response = client.post(f"/api/v1/games/{game_id}/reroll", headers=headers)
    assert response.json() == {"season": ({2001, 2003} - {first}).pop(), "rerolls_used": 1}


def test_other_users_game_is_not_found(client):
    headers = _headers(client)
    other = _headers(client, "otto")
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003])
        game_id = _game(db).id
    assert client.get(f"/api/v1/games/{game_id}/pool", headers=other).status_code == 404
    assert client.post(f"/api/v1/games/{game_id}/reroll", headers=other).status_code == 404
    assert client.get(f"/api/v1/games/{game_id}/pool", headers=headers).status_code == 200


def test_pool_excludes_drafted_filters_position_and_sorts(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game = _game(db)
        game_id = game.id
        _pick(db, game, 1, "QB3", 1, "QB")
    url = f"/api/v1/games/{game_id}/pool"
    qbs = client.get(url, params={"position": "QB"}, headers=headers).json()
    assert [p["gsis_id"] for p in qbs] == ["QB2", "QB1", "QB0"]
    assert qbs[0]["fantasy_points"] == 12 * 8
    assert len(client.get(url, params={"limit": 5}, headers=headers).json()) == 5


@pytest.mark.parametrize("position", ["DST", "qb"])
def test_pool_rejects_unknown_position(client, position):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db).id
    response = client.get(
        f"/api/v1/games/{game_id}/pool", params={"position": position}, headers=headers
    )
    assert response.status_code == 422


def _fill_round_one(db, game: models.Game) -> None:
    for n, slot in enumerate([1, 2, 3, 4], start=1):
        _pick(db, game, slot, f"QB{n - 1}", n, "QB")


def test_round_spin_is_stored_once(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
    assert _pool_season(client, headers, game_id) == _pool_season(client, headers, game_id)
    with TestingSessionLocal() as db:
        rows = db.scalars(select(models.DraftSpin).where(models.DraftSpin.game_id == game_id)).all()
        assert [(r.round, r.reroll_no) for r in rows] == [(1, 0)]


def test_second_round_starts_with_last_slot_and_spins_once(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003])
        game = _game(db)
        game_id = game.id
        _fill_round_one(db, game)
        pick = draft.current_pick(db, game)
        assert (pick.round, pick.team.draft_slot) == (2, 4)
    assert _pool_season(client, headers, game_id) in {2001, 2003}
    with TestingSessionLocal() as db:
        spin = db.scalars(select(models.DraftSpin).where(models.DraftSpin.round == 2)).one()
        assert spin.reroll_no == 0


def test_complete_draft_returns_conflict(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game = _game(db)
        game_id = game.id
        players = list(
            db.scalars(select(models.NflPlayer.gsis_id).order_by(models.NflPlayer.gsis_id))
        )
        slots = list(draft.SLOT_POSITIONS)
        for n in range(1, 37):
            rnd, slot = draft.snake_pick(n, 4)
            _pick(db, game, slot, players[n - 1], n, slots[rnd - 1])
    assert client.get(f"/api/v1/games/{game_id}/pool", headers=headers).status_code == 409
    assert client.post(f"/api/v1/games/{game_id}/reroll", headers=headers).status_code == 409


def test_second_reroll_in_a_round_does_not_repeat_a_season(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
    first = _pool_season(client, headers, game_id)
    url = f"/api/v1/games/{game_id}/reroll"
    one = client.post(url, headers=headers).json()["season"]
    two = client.post(url, headers=headers).json()["season"]
    assert len({first, one, two}) == 3


def test_reroll_fails_when_no_other_season_can_fill(client):
    headers = _headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db).id
    assert client.post(f"/api/v1/games/{game_id}/reroll", headers=headers).status_code == 409


def test_locked_get_game_refreshes_a_stale_row():
    with TestingSessionLocal() as a, TestingSessionLocal() as b:
        _seed(a, [2001, 2003, 2004])
        a.add(models.User(username="luis", email="luis@test.com", hashed_password="x"))
        a.commit()
        game_id = _game(a).id
        user_a = a.scalars(select(models.User)).one()
        user_b = b.scalars(select(models.User)).one()
        stale = draft.get_game(a, game_id, user_a)
        assert stale.rerolls_used == 0
        draft.reroll(b, game_id, user_b)
        assert draft.get_game(a, game_id, user_a, lock=True).rerolls_used == 1

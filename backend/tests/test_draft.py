import random

import pytest
from sqlalchemy import delete, func, select

from app import models
from app.services import draft, games
from tests.conftest import TestingSessionLocal, login_headers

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
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004, 2005])
        ids = [_game(db, seed=7).id for _ in range(2)]
    seasons = [_pool_season(client, headers, i) for i in ids]
    assert seasons[0] == seasons[1]
    assert seasons[0] in {2001, 2003, 2004, 2005}  # never 2002 or 2019: no rows there


def test_season_that_cannot_fill_a_team_is_skipped(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2002], skip={2002: "K"})
        ids = [_game(db, seed=s).id for s in range(10)]
    assert {_pool_season(client, headers, i) for i in ids} == {2001}


def test_reroll_changes_human_season_only_and_counts(client):
    headers = login_headers(client)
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


def _state_season(client, headers, game_id: int) -> int:
    return client.get(f"/api/v1/games/{game_id}", headers=headers).json()["current_pick"]["season"]


def test_game_state_season_matches_pool_and_reroll(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
        assert db.scalars(select(models.DraftSpin)).first() is None  # not spun yet
    first = _state_season(client, headers, game_id)  # state spins the round if needed
    assert first == _pool_season(client, headers, game_id)
    assert _state_season(client, headers, game_id) == first  # refresh is stable

    rerolled = client.post(f"/api/v1/games/{game_id}/reroll", headers=headers).json()["season"]
    assert rerolled != first
    assert (
        _state_season(client, headers, game_id)
        == rerolled
        == _pool_season(client, headers, game_id)
    )

    with TestingSessionLocal() as db:
        game = db.get(models.Game, game_id)
        assert game is not None
        _pick(db, game, 1, "QB0", 1, "QB")
    assert _state_season(client, headers, game_id) == first  # AI's turn: the shared season


def test_game_state_has_no_current_pick_once_draft_is_over(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db, status="regular_season").id
    body = client.get(f"/api/v1/games/{game_id}", headers=headers).json()
    assert body["current_pick"] is None


def test_reroll_limit_and_turn_and_status(client):
    headers = login_headers(client)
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
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2002, 2003], skip={2002: "K"})
        game_id = _game(db).id
    first = _pool_season(client, headers, game_id)
    response = client.post(f"/api/v1/games/{game_id}/reroll", headers=headers)
    assert response.json() == {"season": ({2001, 2003} - {first}).pop(), "rerolls_used": 1}


def test_other_users_game_is_not_found(client):
    headers = login_headers(client)
    other = login_headers(client, "otto")
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003])
        game_id = _game(db).id
    assert client.get(f"/api/v1/games/{game_id}/pool", headers=other).status_code == 404
    assert client.post(f"/api/v1/games/{game_id}/reroll", headers=other).status_code == 404
    assert client.get(f"/api/v1/games/{game_id}/pool", headers=headers).status_code == 200


def test_pool_excludes_drafted_filters_position_and_sorts(client):
    headers = login_headers(client)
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


def _pool_ids(client, headers, game_id: int, **params) -> list[str]:
    response = client.get(f"/api/v1/games/{game_id}/pool", params=params, headers=headers)
    assert response.status_code == 200
    return [p["gsis_id"] for p in response.json()]


def test_pool_flex_search_and_sort(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db).id
    flex = client.get(
        f"/api/v1/games/{game_id}/pool", params={"position": "FLEX", "limit": 100}, headers=headers
    ).json()
    assert {p["position"] for p in flex} == {"RB", "WR", "TE"}
    assert _pool_ids(client, headers, game_id, q="qb1", position="QB") == ["QB1"]
    assert _pool_ids(client, headers, game_id, q="%") == []  # wildcards are literal
    by_name = _pool_ids(client, headers, game_id, position="QB", sort="name", order="asc")
    assert by_name == sorted(by_name, key=str.lower)
    worst_first = _pool_ids(client, headers, game_id, position="QB", order="asc")
    assert worst_first == ["QB0", "QB1", "QB2", "QB3"][: len(worst_first)]


@pytest.mark.parametrize("params", [{"sort": "season"}, {"order": "up"}])
def test_pool_rejects_unknown_sort(client, params):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db).id
    response = client.get(f"/api/v1/games/{game_id}/pool", params=params, headers=headers)
    assert response.status_code == 422


@pytest.mark.parametrize("position", ["DST", "qb"])
def test_pool_rejects_unknown_position(client, position):
    headers = login_headers(client)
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
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
    assert _pool_season(client, headers, game_id) == _pool_season(client, headers, game_id)
    with TestingSessionLocal() as db:
        rows = db.scalars(select(models.DraftSpin).where(models.DraftSpin.game_id == game_id)).all()
        assert [(r.round, r.reroll_no) for r in rows] == [(1, 0)]


def test_second_round_starts_with_last_slot_and_spins_once(client):
    headers = login_headers(client)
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
    headers = login_headers(client)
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
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
        game_id = _game(db).id
    first = _pool_season(client, headers, game_id)
    url = f"/api/v1/games/{game_id}/reroll"
    one = client.post(url, headers=headers).json()["season"]
    two = client.post(url, headers=headers).json()["season"]
    assert len({first, one, two}) == 3


def test_reroll_fails_when_no_other_season_can_fill(client):
    headers = login_headers(client)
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
        stale = games.get_game(a, game_id, user_a)
        assert stale.rerolls_used == 0
        draft.reroll(b, game_id, user_b)
        assert games.get_game(a, game_id, user_a, lock=True).rerolls_used == 1


def _create(client, headers, num_teams: int = 4):
    return client.post("/api/v1/games", json={"num_teams": num_teams}, headers=headers)


def _best_for(client, headers, game_id: int, position: str | None = None) -> str:
    url = f"/api/v1/games/{game_id}/pool" + (f"?position={position}" if position else "")
    return client.get(url, headers=headers).json()[0]["gsis_id"]


@pytest.mark.parametrize("num_teams", [3, 13])
def test_create_game_rejects_team_count_out_of_range(client, num_teams):
    headers = login_headers(client)
    assert _create(client, headers, num_teams).status_code == 422


def test_create_game_uses_slots_1_to_n_and_ai_picks_until_human_turn(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
    body = _create(client, headers, 4).json()
    with TestingSessionLocal() as db:
        teams = db.scalars(
            select(models.GameTeam).where(models.GameTeam.game_id == body["game_id"])
        )
        human_slots = {t.draft_slot for t in teams if t.is_human}
        slots = {t.draft_slot for t in db.scalars(select(models.GameTeam))}
    assert slots == {1, 2, 3, 4}
    (human_slot,) = human_slots
    assert body["draft_slot"] == human_slot
    assert [p["pick_no"] for p in body["picks"]] == list(range(1, human_slot))
    assert body["status"] == "drafting"
    if body["picks"]:  # best available: top score is RB11 (ties by id)
        assert (body["picks"][0]["gsis_id"], body["picks"][0]["slot"]) == ("RB11", "RB1")


def test_pick_history_lists_all_picks_in_order_for_owner_only(client):
    headers = login_headers(client)
    other = login_headers(client, "otto")
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
    created = _create(client, headers, 4).json()
    url = f"/api/v1/games/{created['game_id']}/picks"
    made = client.post(
        url, json={"gsis_id": _best_for(client, headers, created["game_id"])}, headers=headers
    )
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    picks = response.json()
    assert [p["pick_no"] for p in picks] == list(range(1, len(picks) + 1))
    assert len(picks) == len(created["picks"]) + len(made.json()["picks"])
    assert picks[0].keys() == {
        "pick_no",
        "round",
        "team_id",
        "season",
        "gsis_id",
        "slot",
        "name",
        "position",
    }
    with TestingSessionLocal() as db:
        name, position = db.execute(
            select(models.NflPlayer.name, models.NflPlayer.position).where(
                models.NflPlayer.gsis_id == picks[0]["gsis_id"]
            )
        ).one()
    assert (picks[0]["name"], picks[0]["position"]) == (name, position)
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url).status_code == 401


def test_pick_history_is_empty_when_the_human_picks_first(client, monkeypatch):
    headers = login_headers(client)
    seed = next(s for s in range(100) if random.Random(s).randint(1, 4) == 1)  # human first
    monkeypatch.setattr(draft.random, "getrandbits", lambda _: seed)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
    created = _create(client, headers, 4).json()
    assert created["draft_slot"] == 1  # precondition: the human picks first
    assert created["picks"] == []
    response = client.get(f"/api/v1/games/{created['game_id']}/picks", headers=headers)
    assert (response.status_code, response.json()) == (200, [])


def test_human_pick_validation(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004])
    game_id = _create(client, headers).json()["game_id"]
    url = f"/api/v1/games/{game_id}/picks"
    assert client.post(url, json={"gsis_id": "nobody"}, headers=headers).status_code == 400
    pick = {"gsis_id": _best_for(client, headers, game_id)}
    assert client.post(url, json=pick, headers=headers).status_code == 200
    # the AI picks through to the human's next turn, so the same player is simply gone
    assert client.post(url, json=pick, headers=headers).status_code == 400


def test_full_solo_draft_fills_every_slot_once(client, monkeypatch):
    monkeypatch.setitem(COUNTS, "QB", 8)
    monkeypatch.setitem(COUNTS, "RB", 24)
    monkeypatch.setitem(COUNTS, "WR", 24)
    monkeypatch.setitem(COUNTS, "TE", 16)
    monkeypatch.setitem(COUNTS, "K", 8)
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010])
    game_id = _create(client, headers).json()["game_id"]
    for position in ["QB", "RB", "RB", "WR", "WR", "TE", "RB", "WR", "K"]:
        response = client.post(
            f"/api/v1/games/{game_id}/picks",
            json={"gsis_id": _best_for(client, headers, game_id, position)},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        body = response.json()
    assert body["status"] == "regular_season"
    with TestingSessionLocal() as db:
        picks = db.scalars(
            select(models.DraftPick).where(models.DraftPick.game_id == game_id)
        ).all()
    assert sorted(p.pick_no for p in picks) == list(range(1, 37))
    assert len({p.gsis_id for p in picks}) == 36
    for team_id in {p.team_id for p in picks}:
        assert {p.slot for p in picks if p.team_id == team_id} == set(draft.SLOT_POSITIONS)
    assert (
        client.post(
            f"/api/v1/games/{game_id}/picks", json={"gsis_id": "QB0"}, headers=headers
        ).status_code
        == 409
    )


def test_position_without_open_slot_is_rejected(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game_id = _game(db).id  # human is slot 1
    url = f"/api/v1/games/{game_id}/picks"
    assert client.post(url, json={"gsis_id": "QB0"}, headers=headers).status_code == 200
    qbs = client.get(f"/api/v1/games/{game_id}/pool?position=QB", headers=headers).json()
    response = client.post(url, json={"gsis_id": qbs[0]["gsis_id"]}, headers=headers)
    assert response.status_code == 400
    assert "QB" in response.json()["detail"]


def test_pick_when_not_your_turn_conflicts(client):
    headers = login_headers(client)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        game = _game(db)
        game_id = game.id
        _pick(db, game, 1, "QB0", 1, "QB")  # slot 1 (human) drafted; now slot 2 is on the clock
    r = client.post(f"/api/v1/games/{game_id}/picks", json={"gsis_id": "QB1"}, headers=headers)
    assert r.status_code == 409


def test_failed_ai_pick_rolls_back_everything(client, monkeypatch):
    headers = login_headers(client)
    seed = next(s for s in range(100) if random.Random(s).randint(1, 4) == 2)  # AI picks first
    monkeypatch.setattr(draft.random, "getrandbits", lambda _: seed)
    monkeypatch.setattr(draft, "_can_fill", lambda *args: True)
    with TestingSessionLocal() as db:
        _seed(db, [2001])
        db.execute(delete(models.PlayerWeek).where(models.PlayerWeek.week == 8))  # empty pool
        db.commit()
    response = _create(client, headers)
    assert response.status_code == 409
    with TestingSessionLocal() as db:
        for table in (models.Game, models.GameTeam, models.DraftSpin, models.DraftPick):
            assert db.scalar(select(func.count()).select_from(table)) == 0


def test_openapi_status_is_typed(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    for name in ("GameState", "DraftResponse", "SimulateResponse"):
        assert schemas[name]["properties"]["status"]["enum"] == [
            "drafting",
            "regular_season",
            "playoffs",
            "complete",
        ]


def test_pick_in_missing_game_returns_404(client):
    response = client.post(
        "/api/v1/games/999/picks", json={"gsis_id": "QB1"}, headers=login_headers(client)
    )
    assert response.status_code == 404


def test_list_games_returns_only_callers_games_newest_first(client):
    headers = login_headers(client)
    other = login_headers(client, "otto")
    with TestingSessionLocal() as db:
        first = _game(db).id
        second = _game(db).id
        theirs = _game(db, "otto").id
    mine = client.get("/api/v1/games", headers=headers)
    assert mine.status_code == 200
    assert [g["id"] for g in mine.json()] == [second, first]
    assert set(mine.json()[0]) == {"id", "status", "num_teams", "created_at"}
    assert [g["id"] for g in client.get("/api/v1/games", headers=other).json()] == [theirs]


def test_list_games_paginates_and_is_empty_without_games(client):
    headers = login_headers(client)
    assert client.get("/api/v1/games", headers=headers).json() == []
    with TestingSessionLocal() as db:
        ids = [_game(db).id for _ in range(3)]
    page = client.get("/api/v1/games?limit=1&offset=1", headers=headers).json()
    assert [g["id"] for g in page] == [ids[1]]
    assert client.get("/api/v1/games?limit=0", headers=headers).status_code == 422


def test_list_games_requires_auth(client):
    assert client.get("/api/v1/games").status_code == 401

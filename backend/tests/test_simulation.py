import random
from collections import defaultdict

import pytest
from sqlalchemy import select

from app import models
from app.services import draft
from app.services.errors import StateConflictError
from app.services.simulation import (
    WEEKS,
    _schedule,
    final_results,
    play_playoffs,
    play_regular_season,
    standings_order,
    weekly_scores,
)
from tests.conftest import TestingSessionLocal


def _game(db) -> tuple[models.Game, list[models.GameTeam]]:
    user = models.User(username="u", email="u@test.com", hashed_password="x")
    db.add(user)
    db.flush()
    game = models.Game(user_id=user.id, num_teams=4, seed=1)
    db.add(game)
    db.flush()
    teams = [models.GameTeam(game_id=game.id, name=f"T{i}", draft_slot=i) for i in (1, 2)]
    db.add_all(teams)
    db.flush()
    return game, teams


def _player(db, gsis: str, position: str = "WR") -> None:
    if db.get(models.NflPlayer, gsis) is None:
        db.add(models.NflPlayer(gsis_id=gsis, name=gsis, position=position))
        db.flush()


def _weeks(db, gsis: str, season: int, points: dict[int, float]) -> None:
    _player(db, gsis)
    for week, pts in points.items():
        db.add(
            models.PlayerWeek(gsis_id=gsis, season=season, week=week, team="T", fantasy_points=pts)
        )


def _pick(db, game, team, gsis: str, season: int, n: int, slot: str) -> None:
    _player(db, gsis)
    db.add(
        models.DraftPick(
            game_id=game.id,
            team_id=team.id,
            round=n,
            pick_no=n,
            season=season,
            gsis_id=gsis,
            slot=slot,
        )
    )


def test_sums_picks_per_team_and_week() -> None:
    with TestingSessionLocal() as db:
        game, (t1, t2) = _game(db)
        _weeks(db, "A", 2020, {1: 10.5, 2: 3.0})
        _weeks(db, "B", 2020, {1: 4.25, 2: 1.0})
        _weeks(db, "C", 2020, {1: 7.0})
        _pick(db, game, t1, "A", 2020, 1, "WR1")
        _pick(db, game, t1, "B", 2020, 2, "WR2")
        _pick(db, game, t2, "C", 2020, 3, "WR1")
        db.commit()

        scores = weekly_scores(db, game.id)

        assert scores[t1.id][1] == 14.75
        assert scores[t1.id][2] == 4.0
        assert scores[t2.id][1] == 7.0
        assert scores[t2.id][2] == 0.0


def test_bye_week_scores_zero() -> None:
    with TestingSessionLocal() as db:
        game, (t1, _) = _game(db)
        _weeks(db, "A", 2020, {w: 5.0 for w in WEEKS if w != 7})
        _weeks(db, "B", 2020, {w: 2.0 for w in WEEKS})
        _pick(db, game, t1, "A", 2020, 1, "WR1")
        _pick(db, game, t1, "B", 2020, 2, "WR2")
        db.commit()

        scores = weekly_scores(db, game.id)

        assert scores[t1.id][7] == 2.0
        assert scores[t1.id][6] == 7.0


def test_each_pick_uses_its_own_season() -> None:
    with TestingSessionLocal() as db:
        game, (t1, _) = _game(db)
        _weeks(db, "A", 2019, {1: 100.0})
        _weeks(db, "A", 2020, {1: 10.0})
        _weeks(db, "B", 2015, {1: 1.0})
        _weeks(db, "B", 2020, {1: 50.0})
        _pick(db, game, t1, "A", 2020, 1, "WR1")
        _pick(db, game, t1, "B", 2015, 2, "WR2")
        db.commit()

        assert weekly_scores(db, game.id)[t1.id][1] == 11.0


def test_other_game_with_same_player_is_isolated() -> None:
    with TestingSessionLocal() as db:
        game, (t1, t2) = _game(db)
        other = models.Game(user_id=game.user_id, num_teams=4, seed=2)
        db.add(other)
        db.flush()
        other_team = models.GameTeam(game_id=other.id, name="X", draft_slot=1)
        db.add(other_team)
        db.flush()
        _weeks(db, "A", 2020, {1: 10.0})
        _weeks(db, "B", 2020, {1: 3.0})
        _pick(db, game, t1, "A", 2020, 1, "WR1")
        _pick(db, other, other_team, "A", 2020, 1, "WR1")
        _pick(db, other, other_team, "B", 2020, 2, "WR2")
        db.commit()

        scores = weekly_scores(db, game.id)

        assert set(scores) == {t1.id, t2.id}
        assert scores[t1.id][1] == 10.0


def test_team_without_picks_has_all_weeks_at_zero() -> None:
    with TestingSessionLocal() as db:
        game, (t1, t2) = _game(db)
        _weeks(db, "A", 2020, {1: 10.0})
        _pick(db, game, t1, "A", 2020, 1, "WR1")
        db.commit()

        assert weekly_scores(db, game.id)[t2.id] == {w: 0.0 for w in WEEKS}


def test_only_weeks_1_to_17_are_scored() -> None:
    with TestingSessionLocal() as db:
        game, (t1, _) = _game(db)
        _weeks(db, "A", 2021, {18: 30.0})
        _weeks(db, "B", 2021, {17: 4.0, 18: 20.0})
        _pick(db, game, t1, "A", 2021, 1, "WR1")
        _pick(db, game, t1, "B", 2021, 2, "WR2")
        db.commit()

        team = weekly_scores(db, game.id)[t1.id]

        assert list(team) == list(WEEKS)
        assert len(team) == 17
        assert team[17] == 4.0
        assert sum(team.values()) == 4.0


def test_equal_totals_compare_exactly_despite_float_order() -> None:
    with TestingSessionLocal() as db:
        game, (t1, t2) = _game(db)
        for gsis, pts in {"A": 0.1, "B": 0.2, "C": 0.3, "D": 0.3, "E": 0.2, "F": 0.1}.items():
            _weeks(db, gsis, 2020, {1: pts})
        for n, gsis in enumerate("ABC"):
            _pick(db, game, t1, gsis, 2020, n + 1, ("WR1", "WR2", "FLEX1")[n])
        for n, gsis in enumerate("DEF"):
            _pick(db, game, t2, gsis, 2020, n + 4, ("WR1", "WR2", "FLEX1")[n])
        db.commit()

        scores = weekly_scores(db, game.id)

        assert scores[t1.id][1] == scores[t2.id][1] == 0.6


def _league(db, n: int, points: list[float], seed: int = 1):
    """Game in regular_season; team i has one player scoring points[i] every week."""
    user = models.User(username="u", email="u@test.com", hashed_password="x")
    db.add(user)
    db.flush()
    game = models.Game(user_id=user.id, num_teams=max(n, 4), seed=seed, status="regular_season")
    db.add(game)
    db.flush()
    teams = [models.GameTeam(game_id=game.id, name=f"T{i}", draft_slot=i + 1) for i in range(n)]
    db.add_all(teams)
    db.flush()
    for i, (team, pts) in enumerate(zip(teams, points, strict=False)):
        _weeks(db, f"P{i}", 2020, {w: pts for w in WEEKS})
        db.add(
            models.DraftPick(
                game_id=game.id,
                team_id=team.id,
                round=1,
                pick_no=i + 1,
                season=2020,
                gsis_id=f"P{i}",
                slot="WR1",
            )
        )
    db.flush()
    return game, teams


@pytest.mark.parametrize("n", range(4, 13))
def test_schedule_properties(n: int) -> None:
    with TestingSessionLocal() as db:
        game, teams = _league(db, n, [float(i) for i in range(n)])
        play_regular_season(db, game, weekly_scores(db, game.id))
        db.flush()
        rows = db.scalars(select(models.Matchup).where(models.Matchup.game_id == game.id)).all()

        per_week = defaultdict(list)
        for m in rows:
            assert m.round_type == "regular"
            per_week[m.week].extend([m.home_team_id, m.away_team_id])
        assert sorted(per_week) == list(range(1, 15))
        for ids in per_week.values():
            assert len(ids) == len(set(ids))
            assert len(ids) == (n if n % 2 == 0 else n - 1)
        assert len(rows) == 14 * (n // 2)

        ids = [t.id for t in teams]
        assert _schedule(ids, game.seed) == _schedule(ids, game.seed)


def test_results_and_tie_counts_half_win() -> None:
    with TestingSessionLocal() as db:
        game, (a, b, c, d) = _league(db, 4, [10.0, 10.0, 5.0, 1.0])
        play_regular_season(db, game, weekly_scores(db, game.id))

        assert game.status == "playoffs"
        assert a.ties == b.ties > 0
        assert a.wins + a.ties == b.wins + b.ties == 14
        assert a.losses == b.losses == 0
        assert c.ties == 0
        assert c.wins > 0
        assert c.losses > 0
        assert (d.wins, d.ties, d.losses) == (0, 0, 14)
        assert a.points_for == 140.0
        assert d.points_for == 14.0
        assert standings_order([d, c, b, a]) == [a.id, b.id, c.id, d.id]


def test_odd_league_bye_adds_no_points() -> None:
    with TestingSessionLocal() as db:
        game, teams = _league(db, 5, [9.0, 8.0, 7.0, 6.0, 5.0])
        play_regular_season(db, game, weekly_scores(db, game.id))

        games = [t.wins + t.losses + t.ties for t in teams]
        assert sum(games) == 14 * 4
        assert all(g <= 14 for g in games)
        assert min(games) < 14
        for t, g, pts in zip(teams, games, [9.0, 8.0, 7.0, 6.0, 5.0], strict=False):
            assert t.points_for == pts * g
        assert standings_order(teams) == [t.id for t in teams]


def _stub(id: int, wins: int, losses: int, pf: float, slot: int) -> models.GameTeam:
    return models.GameTeam(id=id, draft_slot=slot, wins=wins, losses=losses, ties=0, points_for=pf)


def test_standings_win_pct_with_unequal_games() -> None:
    few = _stub(1, 5, 1, 100.0, 1)  # .833 in 6 games
    many = _stub(2, 8, 4, 900.0, 2)  # .667 in 12 games
    assert standings_order([many, few]) == [1, 2]


def test_standings_tiebreaks() -> None:
    hi_pf = _stub(1, 7, 7, 200.0, 3)
    lo_pf = _stub(2, 7, 7, 100.0, 1)
    tie_a = _stub(3, 7, 7, 200.0, 2)
    assert standings_order([lo_pf, hi_pf, tie_a]) == [3, 1, 2]


def test_second_call_conflicts() -> None:
    with TestingSessionLocal() as db:
        game, _ = _league(db, 4, [4.0, 3.0, 2.0, 1.0])
        play_regular_season(db, game, weekly_scores(db, game.id))
        with pytest.raises(StateConflictError):
            play_regular_season(db, game, weekly_scores(db, game.id))


def test_wrong_status_conflicts() -> None:
    with TestingSessionLocal() as db:
        game, _ = _league(db, 4, [4.0, 3.0, 2.0, 1.0])
        game.status = "drafting"
        with pytest.raises(StateConflictError):
            play_regular_season(db, game, weekly_scores(db, game.id))


def test_points_for_is_rounded_so_equal_totals_fall_to_draft_slot() -> None:
    with TestingSessionLocal() as db:
        game, (a, b, c, d) = _league(db, 4, [0.0] * 4)
        for gsis, pts in {"P0": (0.1, 0.2, 0.3), "P1": (0.3, 0.2, 0.1)}.items():
            for w, p in enumerate(pts, 1):
                row = db.scalars(
                    select(models.PlayerWeek).where(
                        models.PlayerWeek.gsis_id == gsis, models.PlayerWeek.week == w
                    )
                ).one()
                row.fantasy_points = p
        db.flush()
        play_regular_season(db, game, weekly_scores(db, game.id))

        assert a.points_for == b.points_for == 0.6
        a.wins, a.losses, a.ties = b.wins, b.losses, b.ties = 7, 7, 0
        assert standings_order([b, a]) == [a.id, b.id]


def _seeded(
    db, n: int, overrides: dict[tuple[int, int], float] | None = None, status: str = "playoffs"
):
    """Game in playoffs; seed r (1-based) scores 10*(n+1-r) in weeks 15-17 unless overridden."""
    overrides = overrides or {}
    user = db.scalars(select(models.User).where(models.User.username == "luis")).first()
    if user is None:
        user = models.User(username="luis", email="luis@test.com", hashed_password="x")
        db.add(user)
        db.flush()
    game = models.Game(user_id=user.id, num_teams=n, seed=1, status=status)
    db.add(game)
    db.flush()
    teams = [
        models.GameTeam(game_id=game.id, name=f"S{r}", draft_slot=r, wins=n - r, losses=r)
        for r in range(1, n + 1)
    ]
    db.add_all(teams)
    db.flush()
    for r, team in enumerate(teams, 1):
        points = {w: overrides.get((r, w), 10.0 * (n + 1 - r)) for w in (15, 16, 17)}
        _weeks(db, f"G{game.id}S{r}", 2020, points)
        db.add(
            models.DraftPick(
                game_id=game.id,
                team_id=team.id,
                round=1,
                pick_no=r,
                season=2020,
                gsis_id=f"G{game.id}S{r}",
                slot="WR1",
            )
        )
    db.flush()
    return game, teams


def _play(n: int, overrides: dict[tuple[int, int], float] | None = None):
    """Play the brackets; returns ((week, round_type, home seed, away seed) rows, champion seed,
    trophy seed, status)."""
    with TestingSessionLocal() as db:
        game, teams = _seeded(db, n, overrides)
        play_playoffs(db, game, weekly_scores(db, game.id))
        db.flush()
        seed = {t.id: r for r, t in enumerate(teams, 1)}
        rows = db.scalars(
            select(models.Matchup).where(
                models.Matchup.game_id == game.id, models.Matchup.round_type != "regular"
            )
        )
        games = sorted(
            (m.week, m.round_type, seed[m.home_team_id], seed[m.away_team_id]) for m in rows
        )
        champion, trophy = final_results(db, game.id)
        return games, seed[champion], seed[trophy], game.status


def test_twelve_team_design_example() -> None:
    games, champion, trophy, status = _play(12)
    assert games == [
        (15, "consolation", 9, 12),
        (15, "consolation", 10, 11),
        (15, "playoff", 3, 6),
        (15, "playoff", 4, 5),
        (16, "consolation", 7, 12),
        (16, "consolation", 8, 11),
        (16, "playoff", 1, 4),
        (16, "playoff", 2, 3),
        (17, "consolation", 11, 12),
        (17, "playoff", 1, 2),
    ]
    assert (champion, trophy, status) == (1, 12, "complete")


def test_eight_team_design_example() -> None:
    games, champion, trophy, _ = _play(8)
    assert games == [
        (16, "consolation", 5, 8),
        (16, "consolation", 6, 7),
        (16, "playoff", 1, 4),
        (16, "playoff", 2, 3),
        (17, "consolation", 7, 8),
        (17, "playoff", 1, 2),
    ]
    assert (champion, trophy) == (1, 8)


def test_brackets_start_in_different_weeks_for_odd_sizes() -> None:
    games, *_ = _play(5)  # playoff of 3, consolation of 2
    assert games == [
        (16, "playoff", 2, 3),
        (17, "consolation", 4, 5),
        (17, "playoff", 1, 2),
    ]
    games, *_ = _play(9)  # playoff of 5, consolation of 4
    assert min(w for w, rt, *_ in games if rt == "playoff") == 15
    assert min(w for w, rt, *_ in games if rt == "consolation") == 16


@pytest.mark.parametrize("n", range(4, 13))
def test_bracket_invariants(n: int) -> None:
    rng = random.Random(n)
    overrides = {(r, w): float(rng.randint(0, 3)) for r in range(1, n + 1) for w in (15, 16, 17)}
    games, *_ = _play(n, overrides)
    assert len(games) == n - 2

    cut = -(-n // 2)
    for round_type, size in (("playoff", cut), ("consolation", n - cut)):
        bracket = [g for g in games if g[1] == round_type]
        assert len(bracket) == size - 1
        assert [g[0] for g in bracket].count(17) == 1
        first = 17 if size == 2 else 16 if size <= 4 else 15
        assert min(g[0] for g in bracket) == first
        gone: set[int] = set()  # playoff: losers; consolation: winners
        for week in range(first, 18):
            played = [t for g in bracket if g[0] == week for t in g[2:]]
            assert len(played) == len(set(played))
            assert not gone & set(played)
            for _, _, home, away in (g for g in bracket if g[0] == week):
                home_wins = overrides[(home, week)] >= overrides[(away, week)]
                out_home = home_wins == (round_type == "consolation")
                gone.add(home if out_home else away)


@pytest.mark.parametrize("n", [9, 10, 11, 12])
def test_top_seeds_skip_week_15(n: int) -> None:
    games, *_ = _play(n)
    cut = -(-n // 2)
    for round_type, seeds in (
        ("playoff", range(1, cut + 1)),
        ("consolation", range(cut + 1, n + 1)),
    ):
        k = len(seeds)
        in_15 = {t for g in games if g[:2] == (15, round_type) for t in g[2:]}
        byes = {s for s in seeds if s not in in_15}
        if k in (5, 6):
            assert byes == set(list(seeds)[: 8 - k])
        else:
            assert not in_15


def test_upsets_reseed_next_round() -> None:
    # playoff: 6 beats 3. consolation: 12 beats 9 and 11 beats 10, so 9 and 10 (the losers) advance.
    games, champion, _, _ = _play(12, {(6, 15): 999.0, (12, 15): 999.0, (11, 15): 999.0})
    wk16 = [g for g in games if g[0] == 16]
    assert (16, "playoff", 1, 6) in wk16
    assert (16, "playoff", 2, 4) in wk16
    assert (16, "consolation", 7, 10) in wk16
    assert (16, "consolation", 8, 9) in wk16
    assert champion == 1


def test_upset_decides_champion_and_trophy() -> None:
    _, champion, trophy, _ = _play(4, {(2, 17): 999.0, (4, 17): 999.0})
    assert (champion, trophy) == (2, 3)


def test_playoff_tie_goes_to_higher_seed() -> None:
    games, champion, _, _ = _play(6, {(2, 16): 50.0, (3, 16): 50.0})  # 2 hosts 3
    assert (17, "playoff", 1, 2) in games
    _, champion, _, _ = _play(4, {(1, 17): 5.0, (2, 17): 5.0})
    assert champion == 1


def test_consolation_tie_sends_lower_seed_through() -> None:
    # 6 teams: consolation is 4 (bye), then 5 v 6 in week 16. A tie makes 5 the "winner", 6 advances.
    games, *_ = _play(6, {(5, 16): 7.0, (6, 16): 7.0})
    assert (17, "consolation", 4, 6) in games
    _, _, trophy, _ = _play(4, {(3, 17): 5.0, (4, 17): 5.0})  # tie: home 3 "wins", 4 gets trophy
    assert trophy == 4


def test_playoffs_wrong_status_conflicts() -> None:
    with TestingSessionLocal() as db:
        game, _ = _seeded(db, 4)
        game.status = "regular_season"
        with pytest.raises(StateConflictError):
            play_playoffs(db, game, weekly_scores(db, game.id))
        game.status = "playoffs"
        play_playoffs(db, game, weekly_scores(db, game.id))
        with pytest.raises(StateConflictError):
            play_playoffs(db, game, weekly_scores(db, game.id))


def _headers(client, name: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"username": name, "email": f"{name}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": name, "password": "test1234"})
    return {"Cookie": f"access_token={login.cookies['access_token']}"}


def _route_game(status: str) -> int:
    with TestingSessionLocal() as db:
        game, _ = _seeded(db, 4, status=status)
        db.commit()
        return game.id


def test_simulate_route_plays_whole_game_once(client) -> None:
    headers = _headers(client, "luis")
    game_id = _route_game("regular_season")
    response = client.post(f"/api/v1/games/{game_id}/simulate", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "complete"
    with TestingSessionLocal() as db:
        assert final_results(db, game_id) == (body["champion_team_id"], body["trophy_team_id"])
    assert client.post(f"/api/v1/games/{game_id}/simulate", headers=headers).status_code == 409


def test_simulate_route_rejects_other_users_and_drafting_games(client) -> None:
    owner = _headers(client, "luis")
    other = _headers(client, "other")
    ready = _route_game("regular_season")
    drafting = _route_game("drafting")
    assert client.post(f"/api/v1/games/{ready}/simulate", headers=other).status_code == 404
    assert client.post(f"/api/v1/games/{drafting}/simulate", headers=owner).status_code == 409


def test_results_route_breaks_down_human_weeks(client) -> None:
    headers = _headers(client, "luis")
    with TestingSessionLocal() as db:
        game, teams = _seeded(db, 4, status="complete")
        human, other, third, fourth = teams
        human.is_human = True
        _weeks(db, "EXTRA", 2020, {17: 7.0})  # no row in week 16: a bye
        db.add(
            models.DraftPick(
                game_id=game.id,
                team_id=human.id,
                round=2,
                pick_no=99,
                season=2020,
                gsis_id="EXTRA",
                slot="WR2",
            )
        )

        def matchup(week, round_type, home, away, hp, ap):
            return models.Matchup(
                game_id=game.id,
                week=week,
                round_type=round_type,
                home_team_id=home.id,
                away_team_id=away.id,
                home_points=hp,
                away_points=ap,
            )

        db.add_all(
            [
                matchup(16, "playoff", human, other, 20.0, 10.0),
                matchup(17, "playoff", other, human, 30.0, 25.0),
                matchup(17, "consolation", third, fourth, 5.0, 1.0),
            ]
        )
        db.commit()
        ids = (game.id, human.id, other.id, fourth.id)
    game_id, human_id, other_id, fourth_id = ids
    response = client.get(f"/api/v1/games/{game_id}/results", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["champion_team_id"] == other_id
    assert body["trophy_team_id"] == fourth_id
    assert [t["name"] for t in body["standings"]] == ["S1", "S2", "S3", "S4"]
    assert len(body["matchups"]) == 3
    home_week, away_week = body["weeks"]
    assert (home_week["week"], home_week["round_type"]) == (16, "playoff")
    assert (home_week["points"], home_week["opponent_points"]) == (20.0, 10.0)
    assert home_week["opponent_team_id"] == other_id
    assert (away_week["week"], away_week["round_type"]) == (17, "playoff")
    assert (away_week["points"], away_week["opponent_points"]) == (25.0, 30.0)
    assert away_week["opponent_team_id"] == other_id
    assert [p["points"] for p in home_week["players"]] == [40.0, 0.0]
    assert [p["points"] for p in away_week["players"]] == [40.0, 7.0]
    assert [p["slot"] for p in home_week["players"]] == ["WR1", "WR2"]


def test_results_route_rejects_incomplete_and_other_users(client) -> None:
    owner = _headers(client, "luis")
    other = _headers(client, "other")
    playing = _route_game("playoffs")
    assert client.get(f"/api/v1/games/{playing}/results", headers=owner).status_code == 409
    assert client.get(f"/api/v1/games/{playing}/results", headers=other).status_code == 404


def test_game_state_route_while_drafting_and_after(client) -> None:
    headers = _headers(client, "luis")
    with TestingSessionLocal() as db:
        game, teams = _seeded(db, 4, status="drafting")
        teams[1].is_human = True
        game.rerolls_used = 1
        db.query(models.DraftPick).delete()
        db.add(models.DraftSpin(game_id=game.id, round=1, season=2020, reroll_no=0))
        db.commit()
        game_id, human_id, first_id = game.id, teams[1].id, teams[0].id
    body = client.get(f"/api/v1/games/{game_id}", headers=headers).json()
    assert (body["status"], body["human_team_id"]) == ("drafting", human_id)
    assert body["rerolls_used"] == 1
    assert body["max_rerolls"] == draft.MAX_REROLLS
    assert [t["draft_slot"] for t in body["teams"]] == [1, 2, 3, 4]
    assert body["teams"][1]["is_human"] is True
    assert body["current_pick"] == {
        "round": 1,
        "pick_no": 1,
        "team_id": first_id,
        "season": 2020,
    }
    with TestingSessionLocal() as db:
        db.get(models.Game, game_id).status = "regular_season"
        db.commit()
    assert client.get(f"/api/v1/games/{game_id}", headers=headers).json()["current_pick"] is None


def test_game_state_and_team_routes_are_owner_only(client) -> None:
    _headers(client, "luis")
    other = _headers(client, "other")
    with TestingSessionLocal() as db:
        game, teams = _seeded(db, 4)
        teams[0].is_human = True
        db.commit()
        game_id, team_id = game.id, teams[0].id
    assert client.get(f"/api/v1/games/{game_id}", headers=other).status_code == 404
    assert client.get(f"/api/v1/games/{game_id}/teams/{team_id}", headers=other).status_code == 404


def test_team_route_lists_roster_with_weekly_points(client) -> None:
    headers = _headers(client, "luis")
    with TestingSessionLocal() as db:
        game, teams = _seeded(db, 4)
        teams[0].is_human = True
        db.commit()
        game_id, team_id, other_id = game.id, teams[0].id, teams[1].id
    response = client.get(f"/api/v1/games/{game_id}/teams/{team_id}", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert (body["team_id"], body["name"]) == (team_id, "S1")
    [player] = body["players"]
    assert (player["slot"], player["season"]) == ("WR1", 2020)
    assert len(player["weeks"]) == 17
    assert (player["weeks"]["14"], player["weeks"]["15"], player["weeks"]["17"]) == (
        0.0,
        40.0,
        40.0,
    )
    assert client.get(f"/api/v1/games/{game_id}/teams/9999", headers=headers).status_code == 404
    with TestingSessionLocal() as db:
        foreign, _ = _seeded(db, 4)
        db.commit()
        foreign_id = foreign.id
    url = f"/api/v1/games/{foreign_id}/teams/{other_id}"
    assert client.get(url, headers=headers).status_code == 404

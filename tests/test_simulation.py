from collections import defaultdict

import pytest
from sqlalchemy import select

from app import models
from app.services.errors import StateConflictError
from app.services.simulation import (
    WEEKS,
    _schedule,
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
        play_regular_season(db, game)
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
        play_regular_season(db, game)

        assert game.status == "playoffs"
        assert a.ties == b.ties > 0
        assert a.wins + a.ties == b.wins + b.ties == 14
        assert a.losses == b.losses == 0
        assert c.ties == 0 and c.wins > 0 and c.losses > 0
        assert (d.wins, d.ties, d.losses) == (0, 0, 14)
        assert a.points_for == 140.0 and d.points_for == 14.0
        assert standings_order([d, c, b, a]) == [a.id, b.id, c.id, d.id]


def test_odd_league_bye_adds_no_points() -> None:
    with TestingSessionLocal() as db:
        game, teams = _league(db, 5, [9.0, 8.0, 7.0, 6.0, 5.0])
        play_regular_season(db, game)

        games = [t.wins + t.losses + t.ties for t in teams]
        assert sum(games) == 14 * 4
        assert all(g <= 14 for g in games) and min(games) < 14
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
        play_regular_season(db, game)
        with pytest.raises(StateConflictError):
            play_regular_season(db, game)


def test_wrong_status_conflicts() -> None:
    with TestingSessionLocal() as db:
        game, _ = _league(db, 4, [4.0, 3.0, 2.0, 1.0])
        game.status = "drafting"
        with pytest.raises(StateConflictError):
            play_regular_season(db, game)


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
        play_regular_season(db, game)

        assert a.points_for == b.points_for == 0.6
        a.wins, a.losses, a.ties = b.wins, b.losses, b.ties = 7, 7, 0
        assert standings_order([b, a]) == [a.id, b.id]

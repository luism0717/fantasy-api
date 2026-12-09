import csv
from pathlib import Path

from app import models
from app.services import nflverse
from tests.conftest import TestingSessionLocal

HEADER = [
    "player_id", "player_display_name", "position", "season", "week", "season_type", "team",
    "passing_yards", "passing_tds", "passing_interceptions", "rushing_yards", "receptions",
    "receiving_yards", "rushing_fumbles_lost", "sack_fumbles_lost", "fg_made_20_29",
    "fg_made_40_49", "fg_made_60_", "fg_missed", "pat_made",
]  # fmt: skip


def _write(path: Path, rows: list[dict[str, object]]) -> Path:
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER, restval="")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(**kw: object) -> dict[str, object]:
    return {"season": 2004, "week": 1, "season_type": "REG", "team": "IND", **kw}


def test_missing_seasons_lists_gaps():
    files = [Path(f"stats_player_week_{y}.csv") for y in range(1999, 2025) if y not in (2002, 2019)]
    assert nflverse.missing_seasons(files) == [2002, 2019]
    assert nflverse.missing_seasons([]) == list(range(1999, 2025))


def test_read_weeks_filters_and_scores(tmp_path):
    path = _write(
        tmp_path / "stats_player_week_2004.csv",
        [
            _row(player_id="qb", player_display_name="Q B", position="QB", passing_yards=300,
                 passing_tds=2, passing_interceptions=1, rushing_yards=10, sack_fumbles_lost=1),
            _row(player_id="wr", player_display_name="W R", position="WR", receptions=5,
                 receiving_yards=100),
            _row(player_id="k", player_display_name="K K", position="K", fg_made_20_29=1,
                 fg_made_40_49=1, fg_made_60_=1, fg_missed=1, pat_made=2),
            _row(player_id="lb", player_display_name="L B", position="LB"),
            _row(player_id="qb", player_display_name="Q B", position="QB", season_type="POST"),
            _row(player_id="idle", player_display_name="I D", position="RB", rushing_yards=0),
            _row(player_id="fum", player_display_name="F U", position="RB", rushing_fumbles_lost=1),
        ],
    )  # fmt: skip

    weeks = {w["gsis_id"]: w for w in nflverse.read_weeks(path)}

    assert set(weeks) == {"qb", "wr", "k", "fum"}  # "idle" (all zeros) is skipped
    assert weeks["fum"]["fantasy_points"] == -2
    assert weeks["qb"]["fantasy_points"] == 12 + 8 - 1 + 1 - 2  # yds, TDs, INT, rush yds, fumble
    assert weeks["wr"]["fantasy_points"] == 5 + 10
    assert weeks["k"]["fantasy_points"] == 3 + 4 + 5 + 2 - 1


def test_load_weeks_is_idempotent_and_updates(tmp_path):
    rows = [
        _row(player_id="a", player_display_name="A", position="RB", rushing_yards=100),
        _row(player_id="a", player_display_name="A", position="RB", week=2, receptions=3),
    ]
    path = _write(tmp_path / "stats_player_week_2004.csv", rows)
    with TestingSessionLocal() as db:
        assert nflverse.load_weeks(db, nflverse.read_weeks(path)) == 2
        rows[0]["rushing_yards"] = 150
        path = _write(tmp_path / "stats_player_week_2004.csv", rows)
        assert nflverse.load_weeks(db, nflverse.read_weeks(path)) == 2

        assert db.query(models.NflPlayer).count() == 1
        weeks = db.query(models.PlayerWeek).order_by(models.PlayerWeek.week).all()
        assert [w.fantasy_points for w in weeks] == [15.0, 3.0]

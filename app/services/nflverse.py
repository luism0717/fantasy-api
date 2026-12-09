import csv
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import models

POSITIONS = {"QB", "RB", "WR", "TE", "K"}
BATCH_SIZE = 5000
FIRST_SEASON, LAST_SEASON = 1999, 2024

# Weekly stat -> the nflverse columns summed into it. The only code that knows nflverse
# column names; if the source file changes, only this mapping (and read_weeks) changes.
STAT_COLUMNS: dict[str, tuple[str, ...]] = {
    "passing_yards": ("passing_yards",),
    "passing_tds": ("passing_tds",),
    "interceptions": ("passing_interceptions",),
    "rushing_yards": ("rushing_yards",),
    "rushing_tds": ("rushing_tds",),
    "receptions": ("receptions",),
    "receiving_yards": ("receiving_yards",),
    "receiving_tds": ("receiving_tds",),
    "special_teams_tds": ("special_teams_tds",),
    "fumbles_lost": ("sack_fumbles_lost", "rushing_fumbles_lost", "receiving_fumbles_lost"),
    "two_point_conversions": (
        "passing_2pt_conversions",
        "rushing_2pt_conversions",
        "receiving_2pt_conversions",
    ),
    "fg_made_0_39": ("fg_made_0_19", "fg_made_20_29", "fg_made_30_39"),
    "fg_made_40_49": ("fg_made_40_49",),
    "fg_made_50_plus": ("fg_made_50_59", "fg_made_60_"),
    "fg_missed": ("fg_missed",),
    "pat_made": ("pat_made",),
    "pat_missed": ("pat_missed",),
}


def _num(row: dict[str, str], column: str) -> int:
    return int(float(row.get(column) or 0))


def fantasy_points(stats: dict[str, int]) -> float:
    """PPR scoring; kickers 3/4/5 per FG by distance, 1 per PAT, -1 per miss."""
    return round(
        stats["passing_yards"] * 0.04
        + stats["passing_tds"] * 4
        - stats["interceptions"]
        + stats["receptions"]
        + (stats["rushing_yards"] + stats["receiving_yards"]) * 0.1
        + (stats["rushing_tds"] + stats["receiving_tds"] + stats["special_teams_tds"]) * 6
        - stats["fumbles_lost"] * 2
        + stats["two_point_conversions"] * 2
        + stats["fg_made_0_39"] * 3
        + stats["fg_made_40_49"] * 4
        + stats["fg_made_50_plus"] * 5
        + stats["pat_made"]
        - stats["fg_missed"]
        - stats["pat_missed"],
        2,
    )


def missing_seasons(files: Iterable[Path]) -> list[int]:
    """Seasons in FIRST_SEASON..LAST_SEASON with no stats_player_week_{yr}.csv among files."""
    present = {int(f.stem.rsplit("_", 1)[1]) for f in files}
    return [y for y in range(FIRST_SEASON, LAST_SEASON + 1) if y not in present]


def read_weeks(path: Path) -> Iterator[dict[str, Any]]:
    """Yield regular-season QB/RB/WR/TE/K lines from a stats_player_week_{yr}.csv file.

    All-zero lines (inactive players) are skipped; an absent week already scores 0.
    """
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["season_type"] != "REG" or row["position"] not in POSITIONS:
                continue
            stats = {
                stat: sum(_num(row, column) for column in columns)
                for stat, columns in STAT_COLUMNS.items()
            }
            if not any(stats.values()):
                continue
            yield {
                "gsis_id": row["player_id"],
                "name": row["player_display_name"],
                "position": row["position"],
                "season": int(row["season"]),
                "week": int(row["week"]),
                "team": row["team"],
                **stats,
                "fantasy_points": fantasy_points(stats),
            }


def load_weeks(db: Session, weeks: Iterable[dict[str, Any]]) -> int:
    """Upsert players and weekly lines. Safe to re-run. Returns the weekly rows written."""
    count = 0
    batch: list[dict[str, Any]] = []
    for week in weeks:
        batch.append(week)
        if len(batch) == BATCH_SIZE:
            count += _upsert(db, batch)
            batch = []
    if batch:
        count += _upsert(db, batch)
    db.commit()
    return count


def _upsert(db: Session, batch: list[dict[str, Any]]) -> int:
    players = {
        w["gsis_id"]: {k: w[k] for k in ("gsis_id", "name", "position")}
        for w in sorted(batch, key=lambda w: (w["season"], w["week"]))
    }
    stmt = insert(models.NflPlayer).values(list(players.values()))
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=["gsis_id"],
            set_={"name": stmt.excluded.name, "position": stmt.excluded.position},
        )
    )
    rows = {(w["gsis_id"], w["season"], w["week"]): _week_row(w) for w in batch}
    stmt = insert(models.PlayerWeek).values(list(rows.values()))
    key = ("gsis_id", "season", "week")
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=list(key),
            set_={c: stmt.excluded[c] for c in next(iter(rows.values())) if c not in key},
        )
    )
    return len(rows)


def _week_row(week: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in week.items() if k not in ("name", "position")}

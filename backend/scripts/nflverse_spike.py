"""Spike for issue #9: validate nflverse weekly data for QB/RB/WR/TE/K (1999+).

Three things this script can show you:

  1. Coverage report (default): for every season, how many weekly lines and
     players each position has, and whether the pool is big enough for a
     12-team league.
         python scripts/nflverse_spike.py

  2. A player's game log, week by week, with fantasy points:
         python scripts/nflverse_spike.py "Peyton Manning:2004"
         python scripts/nflverse_spike.py "Adam Vinatieri:2004:k"   # ":k" = kicker

  3. The ranked player pool for one season:
         python scripts/nflverse_spike.py --pool 2004 [--top 25] [--min-games 8]

An optional first argument overrides the data folder (default data/nflverse).
Fill that folder first with: python scripts/download_nflverse.py

Data source: https://github.com/nflverse/nflverse-data/releases/tag/player_stats
  player_stats_{year}.csv          weekly QB/RB/WR/TE lines
  player_stats_kicking_{year}.csv  weekly K lines (kickers live in their own file)
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT_DATA_DIR = "data/nflverse"
FIRST_SEASON, LAST_SEASON = 1999, 2024

POSITIONS = ["QB", "RB", "WR", "TE", "K"]

# Starters per team in the planned game (the 2 FLEX slots are ignored here; fullbacks are not in POSITIONS, so they are excluded).
STARTER_SLOTS = {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1}
LEAGUE_TEAMS = 12


def expected_team_games(season):
    """Regular-season team-games the NFL actually played: teams x games per team.

    31 teams in 1999-2001, 32 from 2002; 16 games per team, 17 from 2021.
    """
    teams = 31 if season < 2002 else 32
    games = 17 if season >= 2021 else 16
    return teams * games


# A player needs this many regular-season games to count as part of the pool.
MIN_GAMES_DEFAULT = 8


# ---------------------------------------------------------------------------
# Reading the data
# ---------------------------------------------------------------------------


def num(row, column):
    """Return a CSV cell as a float. Blank or non-numeric cells count as 0."""
    try:
        return float(row.get(column) or 0)
    except ValueError:
        return 0.0


def read_csv(data_dir, file_prefix, season):
    """Read one season's file, e.g. player_stats_2004.csv, into a list of dict rows."""
    path = Path(data_dir) / f"{file_prefix}_{season}.csv"
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def load_season(data_dir, season):
    """All regular-season weekly lines for one season: QB/RB/WR/TE plus K.

    Kickers are tagged with position "K" and the "is_kicker" flag so scoring
    knows which formula to use. The offense file also contains a few stray
    "K" rows (e.g. a kicker on a fake field goal), so those are dropped and
    kickers come only from the kicking file.
    """
    rows = [
        r
        for r in read_csv(data_dir, "player_stats", season)
        if r["season_type"] == "REG" and r["position"] != "K"
    ]
    for r in read_csv(data_dir, "player_stats_kicking", season):
        if r["season_type"] == "REG":
            # The kicking file calls the team column "team"; offense uses "recent_team".
            rows.append(dict(r, position="K", recent_team=r["team"], is_kicker=True))
    return rows


# ---------------------------------------------------------------------------
# Fantasy scoring (the league's PPR rules)
# ---------------------------------------------------------------------------


def score_offense(row):
    """Fantasy points for one QB/RB/WR/TE game.

    Passing: 0.04 per yard, 4 per TD, -1 per interception.
    Rushing/receiving: 0.1 per yard, 6 per TD, 1 per reception (PPR).
    Special-teams TD: 6. Fumble lost: -2. Two-point conversion: 2.

    Not in the weekly data, so not scored: fumble-recovery TDs and special
    teams forced/recovered fumbles.
    """
    passing = (
        num(row, "passing_yards") * 0.04 + num(row, "passing_tds") * 4 - num(row, "interceptions")
    )
    receptions = num(row, "receptions")
    yards = (num(row, "rushing_yards") + num(row, "receiving_yards")) * 0.1
    touchdowns = (
        num(row, "rushing_tds") + num(row, "receiving_tds") + num(row, "special_teams_tds")
    ) * 6
    fumbles_lost = (
        num(row, "sack_fumbles_lost")
        + num(row, "rushing_fumbles_lost")
        + num(row, "receiving_fumbles_lost")
    ) * 2
    two_point = (
        num(row, "passing_2pt_conversions")
        + num(row, "rushing_2pt_conversions")
        + num(row, "receiving_2pt_conversions")
    ) * 2
    return passing + receptions + yards + touchdowns - fumbles_lost + two_point


def score_kicker(row):
    """Fantasy points for one kicker game.

    Field goals: 3 points under 40 yards, 4 for 40-49, 5 for 50+.
    Extra point: 1. Missed field goal or extra point: -1 each.
    """
    field_goals = (
        (num(row, "fg_made_0_19") + num(row, "fg_made_20_29") + num(row, "fg_made_30_39")) * 3
        + num(row, "fg_made_40_49") * 4
        + (num(row, "fg_made_50_59") + num(row, "fg_made_60_")) * 5
    )
    return field_goals + num(row, "pat_made") - num(row, "fg_missed") - num(row, "pat_missed")


def score(row):
    """Pick the right scoring formula for a row."""
    return score_kicker(row) if row.get("is_kicker") else score_offense(row)


# ---------------------------------------------------------------------------
# Report 1: coverage for every season
# ---------------------------------------------------------------------------


def coverage_report(data_dir):
    """Per season and position print: weekly lines / distinct players / pool size.

    "Pool size" = players with at least MIN_GAMES_DEFAULT games. We flag any
    season where that is under twice the starters needed across the league,
    since a draft needs spare players beyond the starting slots.
    """
    print(
        "season | "
        + " | ".join(f"{pos}: lines/players/pool(>={MIN_GAMES_DEFAULT}g)" for pos in POSITIONS)
    )

    starters_needed = {pos: STARTER_SLOTS[pos] * LEAGUE_TEAMS for pos in POSITIONS}
    thin_seasons = []  # (season, position, pool size, starters needed)
    score_differences = []  # our score vs nflverse's own, per offensive row
    missing_team_games = []  # (season, present, expected) where data has gaps

    for season in range(FIRST_SEASON, LAST_SEASON + 1):
        # game_scores[position][player_id] = list of that player's per-game scores
        game_scores = defaultdict(lambda: defaultdict(list))
        # Each (week, team) with at least one offensive line = one team-game present.
        team_games_present = set()

        for row in load_season(data_dir, season):
            if row["position"] not in POSITIONS:
                continue
            if not row.get("is_kicker"):
                team_games_present.add((row["week"], row["recent_team"]))
            points = score(row)
            game_scores[row["position"]][row["player_id"]].append(points)

            # Sanity check against nflverse's precomputed PPR column. Theirs
            # deducts 2 per interception and ours deducts 1, so add them back.
            if not row.get("is_kicker") and row.get("fantasy_points_ppr"):
                theirs = num(row, "fantasy_points_ppr") + num(row, "interceptions")
                score_differences.append(abs(points - theirs))

        cells = []
        for pos in POSITIONS:
            players = game_scores[pos]
            lines = sum(len(games) for games in players.values())
            pool_size = sum(1 for games in players.values() if len(games) >= MIN_GAMES_DEFAULT)
            cells.append(f"{pos} {lines}/{len(players)}/{pool_size}")
            if pool_size < starters_needed[pos] * 2:
                thin_seasons.append((season, pos, pool_size, starters_needed[pos]))
        print(season, "|", " | ".join(cells))

        expected = expected_team_games(season)
        if len(team_games_present) != expected:
            missing_team_games.append((season, len(team_games_present), expected))

    print(
        f"\nSeasons where pool(>={MIN_GAMES_DEFAULT}g) < 2x starters across {LEAGUE_TEAMS} teams:",
        thin_seasons or "none",
    )

    # Completeness: does every real team-game have at least one player line?
    # Also guards the check itself: a count above "expected" would mean the
    # expected-games rule in expected_team_games() is wrong for that season.
    seasons = LAST_SEASON - FIRST_SEASON + 1
    print(
        f"\nTeam-games with data vs expected: complete in {seasons - len(missing_team_games)} of {seasons} seasons"
    )
    for season, present, expected in missing_team_games:
        print(f"  {season}: {present}/{expected} ({present / expected:.1%})")

    if score_differences:
        n = len(score_differences)
        mean_diff = sum(score_differences) / n
        exact = sum(diff < 0.01 for diff in score_differences) / n
        print(
            f"\nOur PPR score vs nflverse fantasy_points_ppr (interception-adjusted): "
            f"n={n}, mean abs diff={mean_diff:.3f}, rows within 0.01={exact:.1%}"
        )


# ---------------------------------------------------------------------------
# Report 2: one player's game log
# ---------------------------------------------------------------------------


def game_log(data_dir, name, season, is_kicker=False):
    """Print a player's regular-season games, week by week, with fantasy points."""
    file_prefix = "player_stats_kicking" if is_kicker else "player_stats"
    rows = [
        r
        for r in read_csv(data_dir, file_prefix, season)
        if r["player_display_name"] == name and r["season_type"] == "REG"
    ]

    print(f"\n{name} {season}")
    total = 0.0
    for row in sorted(rows, key=lambda r: int(r["week"])):
        if is_kicker:
            points = score_kicker(row)
            team = row["team"]
            stats = f"fg {int(num(row, 'fg_made'))}/{int(num(row, 'fg_att'))} xp {int(num(row, 'pat_made'))}"
        else:
            points = score_offense(row)
            team = row["recent_team"]
            stats = (
                f"pass {int(num(row, 'passing_yards'))}y {int(num(row, 'passing_tds'))}td "
                f"{int(num(row, 'interceptions'))}int | "
                f"rush {int(num(row, 'rushing_yards'))}y {int(num(row, 'rushing_tds'))}td | "
                f"rec {int(num(row, 'receptions'))}/{int(num(row, 'receiving_yards'))}y "
                f"{int(num(row, 'receiving_tds'))}td"
            )
        total += points
        print(f"  wk{int(row['week']):>2} {team:>3} {points:6.1f}  {stats}")
    print(f"  games={len(rows)} total={total:.1f}")


# ---------------------------------------------------------------------------
# Report 3: ranked player pool for one season
# ---------------------------------------------------------------------------


def player_pool(data_dir, season, top=25, min_games=MIN_GAMES_DEFAULT):
    """Print each position's players for a season, best fantasy total first.

    Only players with at least `min_games` games are "eligible"; the heading
    shows eligible vs total so you can see how many were filtered out.
    """
    # One summary record per player, built up game by game.
    players = {}
    for row in load_season(data_dir, season):
        if row["position"] not in POSITIONS:
            continue
        week = int(row["week"])
        player = players.setdefault(
            row["player_id"],
            {
                "name": row["player_display_name"],
                "pos": row["position"],
                "team": row["recent_team"],
                "games": 0,
                "points": 0.0,
                "last_week": 0,
            },
        )
        player["games"] += 1
        player["points"] += score(row)
        # Show the team they finished the season with (matters for mid-season trades).
        if week >= player["last_week"]:
            player["last_week"], player["team"] = week, row["recent_team"]

    print(f"\n=== {season} player pool (REG season, PPR, >= {min_games} games) ===")
    for pos in POSITIONS:
        at_position = sorted(
            (p for p in players.values() if p["pos"] == pos), key=lambda p: -p["points"]
        )
        eligible = [p for p in at_position if p["games"] >= min_games]
        print(
            f"\n{pos}: {len(eligible)} eligible of {len(at_position)} total "
            f"(showing top {min(top, len(eligible))})"
        )
        print(f"  {'#':>3} {'player':<24} {'team':<4} {'gms':>3} {'pts':>7} {'avg':>6}")
        for rank, p in enumerate(eligible[:top], 1):
            print(
                f"  {rank:>3} {p['name']:<24} {p['team']:<4} {p['games']:>3} "
                f"{p['points']:7.1f} {p['points'] / p['games']:6.1f}"
            )


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def pop_int_option(args, flag):
    """Remove `flag VALUE` from args and return VALUE as an int, or None if absent."""
    if flag not in args:
        return None
    i = args.index(flag)
    value = int(args[i + 1])
    del args[i : i + 2]
    return value


def cli():
    args = sys.argv[1:]

    # The first argument is a data folder unless it looks like a flag or "Name:season".
    data_dir = DEFAULT_DATA_DIR
    if args and ":" not in args[0] and not args[0].startswith("--"):
        data_dir = args.pop(0)
    if not (Path(data_dir) / f"player_stats_{FIRST_SEASON}.csv").exists():
        sys.exit(
            f"{data_dir!r} has no player_stats_{FIRST_SEASON}.csv. Run scripts/download_nflverse.py first."
        )

    pool_season = pop_int_option(args, "--pool")
    top = pop_int_option(args, "--top") or 25
    min_games = pop_int_option(args, "--min-games") or MIN_GAMES_DEFAULT

    if pool_season is not None:
        player_pool(data_dir, pool_season, top, min_games)
        return

    coverage_report(data_dir)
    # Anything left is a "Name:season" or "Name:season:k" game-log request.
    for spec in args:
        name, season, *kicker_flag = spec.split(":")
        game_log(data_dir, name, int(season), is_kicker=bool(kicker_flag))


if __name__ == "__main__":
    cli()

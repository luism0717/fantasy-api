"""Spike for issue #9: validate nflverse weekly data for QB/RB/WR/TE/K (1999+).

Usage: python scripts/nflverse_spike.py [DATA_DIR] [Name:season[:k] ...]
       python scripts/nflverse_spike.py [DATA_DIR] --pool YEAR [--top N] [--min-games G]
DATA_DIR defaults to data/nflverse (fill it with scripts/download_nflverse.py); it holds player_stats_{yr}.csv and player_stats_kicking_{yr}.csv from
https://github.com/nflverse/nflverse-data/releases/tag/player_stats
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

POS = ["QB", "RB", "WR", "TE", "K"]
SLOTS = {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1}  # starters; FLEX ignored
TEAMS = 12


def f(r, k):
    try:
        return float(r.get(k) or 0)
    except ValueError:
        return 0.0


def score_off(r):
    """League scoring (PPR): 0.04/pass yd, 4/pass TD, -1 INT, 1/reception, 0.1/rush+rec yd,
    6/TD (incl. special-teams TD), -2 fumble lost, 2/2pt.
    Not available in nflverse weekly stats: fumble-recovery TD, ST forced/recovered fumbles."""
    return (
        f(r, "passing_yards") * 0.04 + f(r, "passing_tds") * 4 - f(r, "interceptions")
        + f(r, "receptions")
        + (f(r, "rushing_yards") + f(r, "receiving_yards")) * 0.1
        + (f(r, "rushing_tds") + f(r, "receiving_tds") + f(r, "special_teams_tds")) * 6
        - (f(r, "sack_fumbles_lost") + f(r, "rushing_fumbles_lost") + f(r, "receiving_fumbles_lost")) * 2
        + (f(r, "passing_2pt_conversions") + f(r, "rushing_2pt_conversions") + f(r, "receiving_2pt_conversions")) * 2
    )


def score_k(r):
    fg = (f(r, "fg_made_0_19") + f(r, "fg_made_20_29") + f(r, "fg_made_30_39")) * 3 \
        + f(r, "fg_made_40_49") * 4 + (f(r, "fg_made_50_59") + f(r, "fg_made_60_")) * 5
    return fg + f(r, "pat_made") - f(r, "fg_missed") - f(r, "pat_missed")


def load(d, prefix, yr):
    p = Path(d) / f"{prefix}_{yr}.csv"
    with p.open(newline="") as fh:
        return list(csv.DictReader(fh))


def main(d):
    print("season | " + " | ".join(f"{p}: rows/players/pool(>=8g)" for p in POS))
    need = {p: SLOTS[p] * TEAMS for p in POS}
    thin = []
    nfl_diff = []
    for yr in range(1999, 2025):
        rows = [r for r in load(d, "player_stats", yr)
                if r["season_type"] == "REG" and r["position"] != "K"]  # K only from the kicking file
        rows += [dict(r, position="K", _k=1) for r in load(d, "player_stats_kicking", yr) if r["season_type"] == "REG"]
        by = defaultdict(lambda: defaultdict(list))
        for r in rows:
            if r["position"] in POS:
                s = score_k(r) if r.get("_k") else score_off(r)
                by[r["position"]][r["player_id"]].append(s)
                if not r.get("_k") and r.get("fantasy_points"):
                    # nflverse fantasy_points_ppr is -2/INT; ours is -1/INT
                    nfl_diff.append(abs(s - (f(r, "fantasy_points_ppr") + f(r, "interceptions"))))
        cells = []
        for p in POS:
            pl = by[p]
            pool = sum(1 for g in pl.values() if len(g) >= 8)
            cells.append(f"{p} {sum(len(g) for g in pl.values())}/{len(pl)}/{pool}")
            if pool < need[p] * 2:  # want ~2x starters so draft isn't depleting the pool
                thin.append((yr, p, pool, need[p]))
        print(yr, "|", " | ".join(cells))
    print("\nSeasons where pool(>=8g) < 2x starters across 12 teams:", thin or "none")
    if nfl_diff:
        n = len(nfl_diff)
        print(f"\nOur PPR score vs nflverse fantasy_points_ppr (INT-adjusted): n={n}, mean abs diff={sum(nfl_diff)/n:.3f}, "
              f"rows within 0.01={sum(d_ < .01 for d_ in nfl_diff)/n:.1%}")


def log(d, name, yr, kicker=False):
    rows = load(d, "player_stats_kicking" if kicker else "player_stats", yr)
    rows = [r for r in rows if r["player_display_name"] == name and r["season_type"] == "REG"]
    tot = 0
    print(f"\n{name} {yr}")
    for r in sorted(rows, key=lambda r: int(r["week"])):
        s = score_k(r) if kicker else score_off(r)
        tot += s
        line = (f"fg {int(f(r,'fg_made'))}/{int(f(r,'fg_att'))} xp {int(f(r,'pat_made'))}" if kicker else
                f"pass {int(f(r,'passing_yards'))}y {int(f(r,'passing_tds'))}td {int(f(r,'interceptions'))}int | "
                f"rush {int(f(r,'rushing_yards'))}y {int(f(r,'rushing_tds'))}td | "
                f"rec {int(f(r,'receptions'))}/{int(f(r,'receiving_yards'))}y {int(f(r,'receiving_tds'))}td")
        print(f"  wk{int(r['week']):>2} {r['recent_team'] if not kicker else r['team']:>3} {s:6.1f}  {line}")
    print(f"  games={len(rows)} total={tot:.1f}")


def pool(d, yr, top=25, min_games=8):
    """Print each position's player pool for a season, ranked by PPR points."""
    rows = [r for r in load(d, "player_stats", yr)
                if r["season_type"] == "REG" and r["position"] != "K"]  # K only from the kicking file
    rows += [dict(r, position="K", recent_team=r["team"], _k=1)
             for r in load(d, "player_stats_kicking", yr) if r["season_type"] == "REG"]
    players = {}
    for r in rows:
        if r["position"] not in POS:
            continue
        p = players.setdefault(r["player_id"], {"name": r["player_display_name"], "pos": r["position"],
                                                "team": r["recent_team"], "g": 0, "pts": 0.0, "wk": 0})
        p["g"] += 1
        p["pts"] += score_k(r) if r.get("_k") else score_off(r)
        if int(r["week"]) >= p["wk"]:
            p["wk"], p["team"] = int(r["week"]), r["recent_team"]
    print(f"\n=== {yr} player pool (REG season, PPR, >= {min_games} games) ===")
    for pos in POS:
        pl = sorted((p for p in players.values() if p["pos"] == pos), key=lambda p: -p["pts"])
        elig = [p for p in pl if p["g"] >= min_games]
        print(f"\n{pos}: {len(elig)} eligible of {len(pl)} total (showing top {min(top, len(elig))})")
        print(f"  {'#':>3} {'player':<24} {'team':<4} {'gms':>3} {'pts':>7} {'avg':>6}")
        for i, p in enumerate(elig[:top], 1):
            print(f"  {i:>3} {p['name']:<24} {p['team']:<4} {p['g']:>3} {p['pts']:7.1f} {p['pts'] / p['g']:6.1f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    d = "data/nflverse"
    if args and ":" not in args[0] and not args[0].startswith("--"):
        d = args.pop(0)
    if not (Path(d) / "player_stats_1999.csv").exists():
        sys.exit(f"{d!r} has no player_stats_1999.csv. Run scripts/download_nflverse.py first.")
    opts = {}
    for flag in ("--pool", "--top", "--min-games"):
        if flag in args:
            i = args.index(flag)
            opts[flag] = int(args[i + 1])
            del args[i:i + 2]
    if "--pool" in opts:
        pool(d, opts["--pool"], opts.get("--top", 25), opts.get("--min-games", 8))
        sys.exit()
    main(d)
    for spec in args:
        n, y, *k = spec.split(":")
        log(d, n, int(y), bool(k))

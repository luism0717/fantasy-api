# Spike: nflverse weekly data (issue #9)

**Verdict: the data is sufficient. No design change needed.** Script: [scripts/nflverse_spike.py](../scripts/nflverse_spike.py)
(stdlib only). Run it against a folder of downloaded CSVs:
`python scripts/nflverse_spike.py DATA_DIR "Peyton Manning:2004"`.

## Source
Release tag `player_stats` of `nflverse/nflverse-data`, one file per season, 1999-2024 (26 seasons):

- `player_stats_{yr}.csv`: weekly QB/RB/WR/TE lines (~1.3 MB/yr). Keyed by `player_id` (GSIS id), `season`, `week`, `season_type` (`REG`/`POST`).
- `player_stats_kicking_{yr}.csv`: weekly K lines (FG made by distance band, XP). **Kickers are a separate file**; ingest has to join the two.
- Newer `stats_player_week_{yr}` files exist in the same release (not evaluated here); `player_stats_*` was used, so watch for its deprecation.

## 1. Coverage back to 1999
All five positions have weekly lines in every season 1999-2024. Regular-season team-games present vs expected: 100% in 23 of 26
seasons; 1999 (494/496), 2000 (492/496) and 2022 (542/544) each miss 2-4 team-games. Example: no LA/BAL/LAC rows in 1999 week 1,
and Marshall Faulk 1999 shows 15 games, 1267 rush yds / 976 rec yds vs 1381 / 1048 in reality. Treat as a small known gap (<0.5% of
team-games, 3 seasons), not a blocker. Ingest should not assume 16 rows per player-season.

## 2. Fantasy scores are sensible
Standard scoring (0.04/pass yd, 4/pass TD, -2 INT, 0.1/rush+rec yd, 6/TD, -2 fumble lost, 2/2pt) computed from raw columns:

- Matches nflverse's own `fantasy_points` on 99.6% of 122,410 offensive rows (mean abs diff 0.026). Scoring can be computed from raw stats; no need to trust a precomputed column.
- Peyton Manning 2004 (49 TD, 4557 yds): 360.1 pts over 16 games. Randy Moss 2007: 287.3. Tony Gonzalez 2004: 168.3. Adam Vinatieri 2004 (K): 152.0.
- Kicker scoring needs the distance bands (3/4/5 pts); `fg_made_0_19 ... fg_made_60_` cover it.

## 3. Pool size per position per season
Players with >= 8 regular-season games, minimum across all 26 seasons, vs starters needed in a 12-team league (1 QB, 2 RB, 2 WR, 1 TE, 1 K):

| Pos | Min pool (season) | Typical | Starters needed (12 teams) |
|-----|-------------------|---------|----------------------------|
| QB  | 31 (2016, 2017)   | 34-42   | 12 |
| RB  | 72 (2000)         | 80-92   | 24 |
| WR  | 104 (2003)        | 105-153 | 24 |
| TE  | 46 (2004, 2005)   | 50-73   | 12 |
| K   | 30 (2021)         | 31-34   | 12 |

Every season clears 2x the starter count, so the pool fills every slot with room for a bench. Tightest spots are **K** (30-34 total, so
a draft will take ~35-40% of them with 1 K per team) and **QB**/**TE** (~2.6-3x). Adding extra K or QB slots would deplete those pools quickly. Players with fewer than 8 games exist (e.g. 82 QBs in 1999, only 42 with 8+ games), so the
draftable pool should be filtered by games played.

## Implications for the design
- No change to scope: 1999+ for QB/RB/WR/TE/K is viable.
- Ingest: two sources, key on `player_id`, store `season_type` and keep REG only for the main game.
- Filter the draft pool (e.g. >= 8 games); keep K league settings at 1 starter.
- Handle missing team-games in 1999, 2000 and 2022 gracefully (player rows can be absent for a real game).
- Not covered here: DST (separate `player_stats_def_*` files exist), 2025 season, ID mapping across `player_id` changes.

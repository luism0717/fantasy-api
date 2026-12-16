# Spike: nflverse weekly data (issue #9)

**Verdict: the data is sufficient. No design change needed.** The throwaway script that produced these numbers was deleted once ingest replaced it; it read `player_stats_*` and `player_stats_kicking_*`, which `download_nflverse.py` no longer fetches.

## 1. Coverage back to 1999
All five positions have weekly lines in every season 1999-2024. The spike script printed
a "Team-games with data vs expected" section. A team-game counts as present if the team has at least one offensive line in that
week; expected is teams x games (31 teams 1999-2001, 32 from 2002; 16 games, 17 from 2021).

Result: complete in 23 of 26 seasons; 1999 (494/496), 2000 (492/496) and 2022 (542/544) each miss 2-4 team-games, under 0.5%.
Treat as a small known gap, not a blocker. Ingest should not assume 16 rows per player-season.

Not reproducible from the script (one-off checks, from memory of real stats, so treat as anecdotal): in 1999 week 1 no LA/BAL/LAC
rows appeared, and Marshall Faulk's 1999 line (15 games, 1267 rush / 976 rec yds) looked low against my recollection of his real
season (about 1381 / 1048). Which team-games are missing was not pinned down.

## 2. Fantasy scores are sensible
League scoring (PPR): 0.04/pass yd, 4/pass TD, -1 INT, 1/reception, 0.1/rush+rec yd, 6/TD (incl. special-teams TD), -2 fumble lost,
2/2pt. Kickers: 3 pts FG under 40 yds, 4 for 40-49, 5 for 50+, 1/PAT, -1 per missed FG or PAT.

- After adjusting for the INT difference (nflverse PPR uses -2), our calculation matches nflverse's `fantasy_points_ppr` on 100% of 122,365 offensive rows. Scoring can be computed from raw columns.
- Peyton Manning 2004 (49 TD, 4557 yds): 370.1 pts over 16 games. Randy Moss 2007: 385.3. Tony Gonzalez 2004: 270.3. Adam Vinatieri 2004 (K): 150.0.
- Not in the weekly data, so not scored: fumble-recovery TDs, special-teams (player) forced/recovered fumbles. Team defense scoring needs `player_stats_def_*` plus points allowed from team stats; not covered here.

## 3. Pool size per position per season
Players with >= 8 regular-season games, minimum across all 26 seasons, vs starters needed in a 12-team league (1 QB, 2 RB, 2 WR, 1 TE, 1 K):

| Pos | Min pool (season) | Typical | Starters needed (12 teams) |
|-----|-------------------|---------|----------------------------|
| QB  | 31 (2016, 2017)   | 34-42   | 12 |
| RB  | 72 (2000)         | 80-92   | 24 |
| WR  | 104 (2003)        | 105-153 | 24 |
| TE  | 46 (2004, 2005)   | 50-73   | 12 |
| K   | 30 (2021)         | 31-34   | 12 |

Note: the 2 FLEX slots per team (24 more starters across 12 teams, drawn from RB/WR/TE) are left out of "starters needed", so RB, WR and TE demand is understated.
Note: fullbacks (`FB`, ~240 weekly lines in 2004) are excluded from the pool; only QB/RB/WR/TE/K positions are counted, so FBs are not folded into RB.

Excluding FLEX, every season clears 2x the starter count. Counting FLEX, RB/WR/TE need 84 starters in total against a combined minimum pool of 222 (72+104+46, different seasons, so approximate), about 2.6x, but if the 24 FLEX slots all went to RBs the RB pool alone (72 vs 48) would drop to 1.5x. So the pool fills every slot with room for a bench. Tightest spots are **K** (30-34 total, so
a draft will take ~35-40% of them with 1 K per team) and **QB**/**TE** (~2.6-3x). Adding extra K or QB slots would deplete those pools quickly. Players with fewer than 8 games exist (e.g. 82 QBs in 1999, only 42 with 8+ games), so the
draftable pool should be filtered by games played.

## Implications for the design
- No change to scope: 1999+ for QB/RB/WR/TE/K is viable.
- Ingest: two sources, key on `player_id`, store `season_type` and keep REG only for the main game.
- Filter the draft pool (e.g. >= 8 games); keep K league settings at 1 starter.
- Handle missing team-games in 1999, 2000 and 2022 gracefully (player rows can be absent for a real game).
- Not covered here: DST (separate `player_stats_def_*` files exist), 2025 season, ID mapping across `player_id` changes.

# Design: Fantasy All-Time (issue #10)

Solo-mode fantasy football on nflverse data (multiplayer is a later milestone: it needs turn locking and concurrent picks). Each draft round spins one random NFL season, shared by every team; you pick one player-season from it.
Your team and AI teams then play a simulated 14-week season and a playoff. Data feasibility: [spike-nflverse-data.md](../spike-nflverse-data.md).

## 1. Locked rules

| Rule | Value |
|------|-------|
| Roster | 9 picks: 1 QB, 2 RB, 2 WR, 1 TE, 2 FLEX (RB/WR/TE), 1 K. All 9 start; no bench |
| Draft | Snake, 9 rounds. One season is spun per round and every team picks from it |
| Reroll | 2 per game, human only (a redo forced by an exhausted pool does not count) |
| Pool | Players of the spun season not yet drafted. A player can be drafted once per game, in any season |
| Regular season | 14 weeks |
| Playoffs | Top ⌈N/2⌉ teams, single elimination, ending week 17 |
| Consolation | Bottom ⌊N/2⌋ play a bracket where the loser advances; the last loser wins the poop bowl (section 6) |
| Teams | 4-12 (you + AI) |
| Scoring | PPR; kickers as in the spike. Computed from raw columns |

Seasons 1999-2024, positions QB/RB/WR/TE/K. The pool is filtered to >= 8 REG games (spike). The 2002 and 2019 files are missing upstream, so the spin only uses seasons that were ingested.

## 2. Domain model

Existing `Player`, `User`, `League`, `Team`, `Roster` stay for the manual league flow. New tables, added with Alembic migrations:

- `nfl_players(gsis_id PK, name, position)`: one row per real player. Distinct from the existing `players` table, which is hand-entered.
- `player_weeks(gsis_id, season, week, team, stats columns, fantasy_points)`: REG-season weekly lines. Points are computed at ingest. Unique on (gsis_id, season, week).
- `games(id, user_id, status, num_teams, seed, rerolls_used, created_at)`: one solo game. `seed` makes randomness reproducible; `rerolls_used` is 0-2. `status`: `drafting | regular_season | playoffs | complete`.
- `game_teams(id, game_id, name, is_human, draft_slot, wins, losses, ties, points_for)`.
- `draft_picks(id, game_id, team_id, round, pick_no, season, gsis_id, slot)`: unique on (game_id, gsis_id) enforces draft-once-per-game; unique on (game_id, pick_no) guards against duplicate picks. `slot` is the lineup slot filled (QB, RB1, ..., FLEX1, K).
- `draft_spins(game_id, round, season, reroll_no)`: `reroll_no` 0 is the round's shared season; 1-2 are the human's rerolls (own pick only). Unique on (game_id, round, reroll_no). Stored so a refresh does not re-roll.
- `matchups(id, game_id, week, round_type, home_team_id, away_team_id, home_points, away_points)`: `round_type` is `regular | playoff | consolation`.

A drafted player-season is fixed: the team scores that player's real stats from that season, weeks mapped one to one to real weeks (simulated weeks 1-17 read real weeks 1-17).

## 3. Data pipeline

1. `backend/scripts/download_nflverse.py` fetches `stats_player_week_{yr}.csv` (kickers included, so no join is needed).
2. An ingest script keeps `season_type == REG`, and computes `fantasy_points` from raw columns (PPR, INT -1, kickers per the spike).
3. Rows load into `nfl_players` and `player_weeks`. Ingest is idempotent (upsert on the unique key) and tolerates missing team-games (1999, 2000, 2022).
4. Ingest keeps all regular-season weeks. The simulation reads real weeks 1-17 (regular season 1-14, playoffs 15-17). Real week 18 (2021+) is ignored. A player with no row for a week scores 0 (bye or injured).

Ingest reads `stats_player_week_{yr}.csv` (one file, kickers included), not `player_stats_*`; see the spike doc. Only `read_weeks` and `STAT_COLUMNS` in `backend/app/services/nflverse.py` know the file's column names, so a swap is cheap.

## 4. Draft state machine

```
created -> round start (spin season) -> picks in snake order -> next round ... -> complete
                                           |
                       human turn: reroll (max 2 per game) swaps the season for the human's pick only
```

- Rounds 1-9, snake order. At the start of each round the server spins one season (seeded, uniform over 1999-2024). Every team picks from that season's undrafted players. A season is rejected and re-spun automatically if, for any team still to pick this round, it has no undrafted player in a slot that team still needs (K and TE are the tightest, per the spike).
- Human turn: `GET pool` shows the round's season. `POST reroll` replaces it with a new random season for the human's pick only, at most 2 per game. AI teams still pick from the round's original season.
- AI turn: the server resolves it instantly. Pick the best undrafted player-season (highest total fantasy points, ties by id) that fills an open slot. AI teams never reroll.
- Slot rules (human and AI): a pick must fit an open slot, so QB, QB, QB is rejected with one QB slot. FLEX accepts RB/WR/TE once the position's fixed slots are full.
- The state lives in the database (`games.status`, `draft_picks`, `draft_spins`), so the server is stateless between requests. Randomness is seeded per game and stored (`games.seed`) so a game is reproducible.

## 5. Season simulation

Weeks 1-14: the schedule cycles a round-robin over the N teams (fixed order from the seed) and truncates at week 14. With an odd N a dummy opponent is added, so one team sits out each week (no game, no result). Game counts can differ by a game or two, which is why standings use win percentage. A team's week score is the sum of its 9 players' real points for that week. Higher score wins. A regular-season tie is recorded in `ties` and counts as half a win; a bracket tie goes to the higher seed, who counts as the winner. In the consolation bracket, where the loser advances, that means the lower seed advances. No randomness: results are fully determined by the draft.

**Byes are intended.** Every real player has a bye week, and with no bench each team scores 0 from that slot once. It hits all teams and mirrors real fantasy football, so it is kept as is.

AI teams are drafted by the rule in section 4, so they are deterministic given the seed. Standings sort by win percentage ((wins + 1/2 ties) / games played), then points for, then lowest draft slot (seeding needs a total order).

## 6. Playoffs and consolation

Allowed sizes are 4-12 teams. The top ⌈N/2⌉ teams (by standings) play the playoff bracket; the bottom ⌊N/2⌋ play the consolation bracket. Both are single elimination with k teams and ⌈log₂k⌉ rounds, aligned to end in week 17 (a 2-team bracket is just the week-17 final; 3-4 teams start in week 16; 5-8 teams start in week 15). With fewer teams than a full bracket, the top seeds get byes in round 1 and later rounds reseed (highest remaining seed hosts the lowest). Home is always the higher seed and ties go to home. The playoff winner advances; in the consolation bracket the loser advances, so the last loser wins the trophy.

**12-team example** (seeds are regular-season standings):

| Week | Top bracket (seeds 1-6) | Bottom bracket (seeds 7-12) |
|------|-------------------------|-----------------------------|
| 15 | Seeds 1 and 2 on a bye. 3v6 and 4v5 | Seeds 7 and 8 on a bye. 9v12 and 10v11. The losers advance |
| 16 | Semifinals: 1 and 2 host the lowest and highest remaining seeds. Winners advance | 7 and 8 each play one of the week-15 losers (same reseeding). The losers advance |
| 17 | Final. The winner is champion | The two week-16 losers play. **The loser wins the trophy** |

A bye in the bottom bracket is a good thing: it skips a chance to lose. Playoff weeks use real weeks 15-17 of the drafted seasons; a player with no row scores 0.

**8-team example:** top bracket 1v4 and 2v3 in week 16, winners meet in week 17. Bottom bracket 5v8 and 6v7 in week 16, the two losers meet in week 17, and the loser of that game wins the trophy.

## 7. API surface (under `/api/v1`)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/games` | Create a solo game (`num_teams` 4-12); AI teams are created |
| GET | `/games` | The caller's games, newest first (`id`, `status`, `num_teams`, `created_at`); `limit`/`offset` |
| GET | `/games/{id}` | State: status, teams, current pick |
| POST | `/games/{id}/reroll` | Reroll the season for the human's current pick (max 2 per game) |
| GET | `/games/{id}/pool` | Draftable players for the current pick's season, filterable by position |
| GET | `/games/{id}/picks` | Every pick so far in pick order, with player name and position |
| POST | `/games/{id}/picks` | Draft a player-season; advances through AI picks to the next human turn |
| POST | `/games/{id}/simulate` | Play regular season, then playoffs; moves status to `complete` |
| GET | `/games/{id}/results` | Season, playoffs and per-week breakdown |
| GET | `/games/{id}/teams/{team_id}` | Roster with per-week points |

Routers stay thin. Draft, simulation and playoff logic go in `backend/app/services/` (`draft.py`, `simulation.py`), raising `ServiceError` subclasses (`StateConflictError`, 409, for a wrong status, wrong turn or no rerolls left; `ConflictError`, 400, for a duplicate or unavailable player).

## 8. Decisions

1. One season per round, shared by every team. The human can reroll their own pick's season twice per game; AI teams never reroll.
2. One player-season per pick, and a player can be drafted once per game across all seasons (unique on `(game_id, gsis_id)`).
3. Loser advances; the loser of the week-17 consolation final wins the "worst" trophy.
4. AI picks best available that fits an open slot, so a lineup can always be completed.
5. No DST.
6. Team counts are 4-12; odd counts get a schedule bye each week, and brackets follow the generic rule in section 6.
7. Solo only. Multiplayer is a later milestone (turn locking, concurrent picks, pick timer).

## 9. Implementation order (proposed issues)

1. Ingest: tables, migration, loader, tests.
2. Game and draft: `games`, `draft_picks`, reroll and pick endpoints, AI picks.
3. Simulation: schedule, scoring, standings.
4. Playoffs and consolation.
5. Read endpoints and docs update.
6. Multiplayer (later milestone): turn locking, concurrent picks, pick timer.

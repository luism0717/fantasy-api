# Design: Fantasy All-Time (issue #10)

Solo-mode fantasy football (multiplayer is out of scope: it needs turn locking and concurrent picks) on nflverse data. Each draft round spins a random NFL season; you pick one player-season from it.
Your team and AI teams then play a simulated 14-week season and a playoff. Data feasibility: [spike-nflverse-data.md](../spike-nflverse-data.md).

## 1. Locked rules

| Rule | Value |
|------|-------|
| Roster | 9 picks: 1 QB, 2 RB, 2 WR, 1 TE, 2 FLEX (RB/WR/TE), 1 K. All 9 start; no bench |
| Draft | Snake, 9 rounds. One season is spun per round |
| Reroll | 2 per game, human only (a redo forced by an exhausted pool does not count) |
| Pool | Players of the spun season not yet drafted. A player can be drafted once per game, in any season |
| Regular season | 14 weeks |
| Playoffs | 6 teams, weeks 15-17 |
| Consolation | Bottom 6 play a bracket where the loser advances; the last loser wins the poop bowl trophy (section 6) |
| Teams | Max 12 (you + AI) |
| Scoring | PPR; kickers as in the spike. Computed from raw columns |

Seasons 1999-2024, positions QB/RB/WR/TE/K. The pool is filtered to >= 8 REG games (spike).

## 2. Domain model

Existing `Player`, `User`, `League`, `Team`, `Roster` stay for the manual league flow. New tables, added with Alembic migrations:

- `nfl_players(gsis_id PK, name, position)`: one row per real player. Distinct from the existing `players` table, which is hand-entered.
- `player_weeks(gsis_id, season, week, team, stats columns, fantasy_points)`: REG-season weekly lines. Points are computed at ingest. Unique on (gsis_id, season, week).
- `games(id, user_id, status, num_teams, created_at)`: one solo game. `status`: `drafting | regular_season | playoffs | complete`.
- `game_teams(id, game_id, name, is_human, draft_slot, wins, losses, points_for)`.
- `draft_picks(id, game_id, team_id, round, pick_no, season, gsis_id, slot)`: unique on (game_id, gsis_id) enforces draft-once-per-game. `slot` is the lineup slot filled (QB, RB1, ..., FLEX1, K).
- `draft_spins(game_id, round, season, reroll_no)`: the spin history for the current round, so a refresh does not re-roll.
- `matchups(id, game_id, week, round_type, home_team_id, away_team_id, home_points, away_points)`: `round_type` is `regular | playoff | consolation`.

A drafted player-season is fixed: the team scores that player's real stats from that season, weeks 1-14 mapped one to one.

## 3. Data pipeline

1. `scripts/download_nflverse.py` fetches `player_stats_{yr}.csv` and `player_stats_kicking_{yr}.csv` (already exists).
2. An ingest script joins the two files on `player_id`, keeps `season_type == REG`, and computes `fantasy_points` from raw columns (PPR, INT -1, kickers per the spike).
3. Rows load into `nfl_players` and `player_weeks`. Ingest is idempotent (upsert on the unique key) and tolerates missing team-games (1999, 2000, 2022).
4. Weeks 15-17 of a real season are not used. Simulated weeks 1-14 map to real weeks 1-14. Real week 18 (2021+) is ignored. A player with no row for a week scores 0 (bye or injured).

Open issue carried from the spike: `player_stats_*` may be deprecated in favour of `stats_player_week_*`. Ingest is isolated in one script so a swap is cheap.

## 4. Draft state machine

```
created -> spinning -> picking -> (next pick) ... -> complete
              ^           |
              +-- reroll -+
```

- Rounds 1-9, snake order. On the human's turn: `POST spin` returns a season (random, uniform over 1999-2024) and the draftable pool. The human may reroll or pick.
- On an AI turn the server resolves the pick instantly: spin a season, pick the best undrafted player-season that fills an open slot (highest total fantasy points, ties by id). AI teams do not reroll.
- Slot rules: a pick must fit an open slot. FLEX accepts RB/WR/TE once the position's fixed slots are full. A pick that fits no open slot is rejected.
- Pool exhaustion: if a spun season has no undrafted player for any open slot, the spin is redone automatically (K and TE are the tightest, per the spike).
- The state lives in the database (`games.status`, `draft_picks`, `draft_spins`), so the server is stateless between requests. Randomness is seeded per game and stored (`games.seed`) so a game is reproducible.

## 5. Season simulation

Weeks 1-14: a round-robin schedule over the N teams (repeat or truncate to 14 games). A team's week score is the sum of its 9 players' real points for that week. Higher score wins; ties are broken by season points-for. No randomness: results are fully determined by the draft.

AI teams are drafted by the rule in section 4, so they are deterministic given the seed. Standings sort by wins, then points for.

## 6. Playoffs and consolation

12-team format (smaller games scale proportionally, see open question 3):

- Top 6 by standings play a 3-week single-elimination bracket. Weeks 15-17: seeds 1-2 get a week-15 bye; week 15 is 3v6 and 4v5; week 16 is the semifinals (reseeded: 1 and 2 host the lowest and highest remaining seeds); week 17 is the final.
- Bottom 6 (seeds 7-12) play the same shape of bracket, except the loser of each game advances. The loser of the week-17 consolation final wins the trophy for finishing last ("worst of the worst"). Byes go to seeds 7 and 8 (the better of the bottom six, mirroring the main bracket).
- Playoff weeks 15-17 use real weeks 15-17 of the drafted seasons. Players with no row score 0.

## 7. API surface (under `/api/v1`)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/games` | Create a solo game (`num_teams`, 2-12); AI teams are created |
| GET | `/games/{id}` | State: status, teams, current pick |
| POST | `/games/{id}/spin` | Spin (or reroll) a season for the human's current pick |
| GET | `/games/{id}/pool` | Draftable players for the current spin, filterable by position |
| POST | `/games/{id}/picks` | Draft a player-season; advances through AI picks to the next human turn |
| POST | `/games/{id}/simulate` | Play regular season, then playoffs; moves status to `complete` |
| GET | `/games/{id}/standings` | Standings |
| GET | `/games/{id}/matchups` | Schedule and results, filterable by week |
| GET | `/games/{id}/teams/{team_id}` | Roster with per-week points |

Routers stay thin. Draft, simulation and playoff logic go in `app/services/` (`games.py`, `draft.py`, `simulation.py`), raising `ServiceError` subclasses (for example `Conflict` for a wrong-status action or a duplicate player).

## 8. Decisions and open questions

Decided:
1. Rerolls: 2 per game, human only. AI teams never reroll.
2. One player-season per pick, and a player can be drafted once per game across all seasons (unique on `(game_id, gsis_id)`).
3. Loser advances; the loser of the week-17 consolation final wins the "worst" trophy.
4. AI picks best available *that fits an open slot*, so a lineup can always be completed (no QB, QB, QB with one QB slot).
5. No DST.

Open:
1. Does the whole round share one spun season (AI and human pick from it), or does each AI turn spin its own? Section 4 says the latter, which conflicts with "one season is spun per round".
2. Consolation shape for fewer than 12 teams (see the examples in the design discussion).

## 9. Implementation order (proposed issues)

1. Ingest: tables, migration, loader, tests.
2. Game and draft: `games`, `draft_picks`, spin and pick endpoints, AI picks.
3. Simulation: schedule, scoring, standings.
4. Playoffs and consolation.
5. Read endpoints and docs update.

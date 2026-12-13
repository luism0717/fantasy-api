# API reference

All resource routes are under `/api/v1`. Auth is a JWT bearer token from `/api/v1/auth/login`.
"Admin" means `users.is_admin` is true (see [docs/local-setup.md](docs/local-setup.md#admins)).

| Method | Route | Auth | Description |
|---|---|---|---|
| GET | `/` | No | Liveness message |
| GET | `/health` | No | Health check; verifies DB connectivity (503 if down) |
| POST | `/api/v1/auth/register` | No | Create account |
| POST | `/api/v1/auth/login` | No | Get JWT token (OAuth2 password form) |
| GET | `/api/v1/players/` | No | List players (paginated) |
| GET | `/api/v1/players/{id}` | No | Get one player |
| POST | `/api/v1/players/` | Admin | Add a player |
| DELETE | `/api/v1/players/{id}` | Admin | Remove a player (also drops it from all rosters) |
| GET | `/api/v1/leagues/` | No | List leagues (paginated) |
| GET | `/api/v1/leagues/{id}` | No | Get one league |
| POST | `/api/v1/leagues/` | Yes | Create a league (caller becomes commissioner; invite code is generated) |
| POST | `/api/v1/leagues/{id}/join` | Yes | Join with invite code, creating a team (403 on bad code, 400 if league is full) |
| POST | `/api/v1/rosters/` | Yes (team owner) | Add player to your team's roster (403 if you don't own the team, 400 if already on it) |
| GET | `/api/v1/rosters/{team_id}` | No | Get team roster (paginated) |
| DELETE | `/api/v1/rosters/{id}` | Yes (team owner) | Drop a player (403 if you don't own the team) |
| POST | `/api/v1/games` | Yes | Create a solo game (`num_teams` 4-12, else 422). Teams use `draft_slot` 1..N with the human in a random slot; AI teams pick (best available that fills an open slot) until the human's turn. Returns `game_id`, `status`, `human_team_id`, `draft_slot` and the AI `picks` made. Everything is saved in one transaction, so a failure leaves no game behind |
| GET | `/api/v1/games/{id}` | Yes (game owner) | Game state (404 if not your game): `status`, `rerolls_used`, `human_team_id`, `teams` (id, name, `is_human`, `draft_slot`, wins, losses, ties) in draft-slot order, and `current_pick` (`round`, `pick_no`, `team_id`, `season` being drafted, the human's rerolled one on their pick) while drafting, else `null` |
| GET | `/api/v1/games/{id}/teams/{team_id}` | Yes (game owner) | A team's roster (404 if not your game or the team is not in it): each player's `slot`, `season` and `weeks`, their fantasy points for weeks 1-17 (0.0 on a bye) |
| GET | `/api/v1/games/{id}/picks` | Yes (game owner) | Pick history for the draft board (404 if not your game; any status): every pick so far in `pick_no` order with `pick_no`, `round`, `team_id`, `season`, `gsis_id`, player `name`, `position` and `slot`. Not paginated (at most 108 picks) |
| POST | `/api/v1/games/{id}/picks` | Yes (game owner) | Draft a player-season (`gsis_id`) from the current pick's season into the first open slot that fits (400 if unavailable or no open slot, 409 if not drafting or not your turn). Then AI teams pick up to the next human turn; after the last pick `status` becomes `regular_season`. Returns the same shape as game creation, with the picks made |
| GET | `/api/v1/games/{id}/pool` | Yes (game owner) | Draftable players for the current pick's season (404 if not your game, 409 if not drafting); `?position=` (QB, RB, WR, TE or K), paginated, best season points first. Creates and stores the round's season spin on first access |
| POST | `/api/v1/games/{id}/reroll` | Yes (game owner) | Reroll the season for the human's current pick (409 if not drafting, not your turn, or 2 rerolls already used) |
| POST | `/api/v1/games/{id}/simulate` | Yes (game owner) | Play the regular season, then the playoff and consolation brackets, in one transaction (404 if not your game, 409 if the game is not in `regular_season`, so also on a second call). Returns `status` (`complete`), `champion_team_id` (week-17 playoff winner) and `trophy_team_id` (loser of the week-17 consolation game) |
| GET | `/api/v1/games/{id}/results` | Yes (game owner) | Final results of a completed game (404 if not your game, 409 if not `complete`). Returns `champion_team_id`, `trophy_team_id`, `standings` in seed order, every `matchups` row (regular, playoff, consolation), and `weeks`: the human team's matchup each week with both scores and its players' points |

List endpoints accept `?limit=` (1-100, default 50) and `?offset=` (default 0).

Interactive docs with request/response schemas are served at `/docs` (Swagger UI) and `/redoc` when the API is running.

import random
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.services import draft, games
from app.services.errors import NotFoundError, StateConflictError

WEEKS = range(1, 18)
REGULAR_WEEKS = 14


def weekly_scores(db: Session, game_id: int) -> dict[int, dict[int, float]]:
    """Points per team per week (1-17): `{team_id: {week: points}}`.

    Two queries: the game's team ids, then the picks joined to their own season's weeks.
    A pick with no row for a week (bye) adds 0. Totals are rounded to 2 decimals so that
    equal scores compare exactly regardless of float summation order.
    """
    team_ids = db.scalars(select(models.GameTeam.id).where(models.GameTeam.game_id == game_id))
    totals: dict[int, dict[int, float]] = {t: defaultdict(float) for t in team_ids}
    rows = db.execute(
        select(models.DraftPick.team_id, models.PlayerWeek.week, models.PlayerWeek.fantasy_points)
        .join(
            models.PlayerWeek,
            (models.PlayerWeek.gsis_id == models.DraftPick.gsis_id)
            & (models.PlayerWeek.season == models.DraftPick.season),
        )
        .where(models.DraftPick.game_id == game_id, models.PlayerWeek.week.in_(WEEKS))
    )
    for team_id, week, points in rows:
        totals[team_id][week] += points
    return {t: {w: round(week_pts[w], 2) for w in WEEKS} for t, week_pts in totals.items()}


def _schedule(team_ids: list[int], seed: int) -> list[list[tuple[int, int]]]:
    """Circle-method round-robin: one list of pairs per round; odd N gets a bye per round."""
    order: list[int | None] = list(team_ids)
    random.Random(f"{seed}:schedule").shuffle(order)  # noqa: S311  seeded so a game replays the same
    if len(order) % 2:
        order.append(None)
    n = len(order)
    rounds = []
    for r in range(n - 1):
        rest = order[1:]
        rest = rest[-r:] + rest[:-r] if r else rest
        ring = [order[0], *rest]
        pairs = [(ring[i], ring[n - 1 - i]) for i in range(n // 2)]
        rounds.append([(a, b) for a, b in pairs if a is not None and b is not None])
    return rounds


def standings_order(teams: Iterable[models.GameTeam]) -> list[int]:
    """Team ids in seed order: win pct, then points for, then lowest draft slot."""

    def key(t: models.GameTeam) -> tuple[float, float, int]:
        games = t.wins + t.losses + t.ties
        pct = (t.wins + t.ties / 2) / games if games else 0.0
        return (-pct, -t.points_for, t.draft_slot)

    return [t.id for t in sorted(teams, key=key)]


def play_regular_season(
    db: Session, game: models.Game, scores: dict[int, dict[int, float]]
) -> None:
    """Play weeks 1-14, record matchups and standings, move the game to playoffs.

    Does not commit; the caller owns the transaction.
    """
    if game.status != "regular_season":
        raise StateConflictError("Game is not in the regular season")
    teams = {
        t.id: t
        for t in db.scalars(select(models.GameTeam).where(models.GameTeam.game_id == game.id))
    }
    rounds = _schedule(sorted(teams), game.seed)
    for week in range(1, REGULAR_WEEKS + 1):
        for home, away in rounds[(week - 1) % len(rounds)]:
            hp, ap = scores[home][week], scores[away][week]
            db.add(
                models.Matchup(
                    game_id=game.id,
                    week=week,
                    round_type="regular",
                    home_team_id=home,
                    away_team_id=away,
                    home_points=hp,
                    away_points=ap,
                )
            )
            teams[home].points_for += hp
            teams[away].points_for += ap
            if hp == ap:
                teams[home].ties += 1
                teams[away].ties += 1
            else:
                win, lose = (home, away) if hp > ap else (away, home)
                teams[win].wins += 1
                teams[lose].losses += 1
    for t in teams.values():
        t.points_for = round(t.points_for, 2)
    game.status = "playoffs"


def _bracket(
    game_id: int,
    seeds: list[int],
    round_type: str,
    advance_loser: bool,
    scores: dict[int, dict[int, float]],
) -> list[models.Matchup]:
    """Single-elimination bracket over `seeds` (best first), ending in week 17.

    The top seeds take byes in round 1; every round pairs the highest remaining seed
    against the lowest. Home is always the higher seed and a tie goes to home.
    """
    rank = {t: i for i, t in enumerate(seeds)}
    rounds = (len(seeds) - 1).bit_length()
    byes = (1 << rounds) - len(seeds)
    waiting, alive = seeds[:byes], seeds[byes:]
    matchups = []
    for week in range(17 - rounds + 1, 18):
        advancing = waiting
        for i in range(len(alive) // 2):
            home, away = alive[i], alive[-1 - i]
            hp, ap = scores[home][week], scores[away][week]
            matchups.append(
                models.Matchup(
                    game_id=game_id,
                    week=week,
                    round_type=round_type,
                    home_team_id=home,
                    away_team_id=away,
                    home_points=hp,
                    away_points=ap,
                )
            )
            advancing = [*advancing, home if (hp >= ap) != advance_loser else away]
        waiting, alive = [], sorted(advancing, key=rank.__getitem__)
    return matchups


def play_playoffs(db: Session, game: models.Game, scores: dict[int, dict[int, float]]) -> None:
    """Play the playoff and consolation brackets (weeks 15-17) and complete the game.

    Does not commit; the caller owns the transaction.
    """
    if game.status != "playoffs":
        raise StateConflictError("Game is not in the playoffs")
    teams = db.scalars(select(models.GameTeam).where(models.GameTeam.game_id == game.id))
    order = standings_order(teams)
    cut = -(-len(order) // 2)
    db.add_all(_bracket(game.id, order[:cut], "playoff", False, scores))
    db.add_all(_bracket(game.id, order[cut:], "consolation", True, scores))
    game.status = "complete"


def final_results(db: Session, game_id: int) -> tuple[int, int]:
    """`(champion_team_id, trophy_team_id)`: the week-17 playoff winner and consolation loser."""
    finals = {
        m.round_type: m
        for m in db.scalars(
            select(models.Matchup).where(
                models.Matchup.game_id == game_id,
                models.Matchup.week == 17,
                models.Matchup.round_type.in_(["playoff", "consolation"]),
            )
        )
    }
    playoff, consolation = finals["playoff"], finals["consolation"]
    return _winner(playoff), _loser(consolation)


def _winner(m: models.Matchup) -> int:
    return m.home_team_id if (m.home_points or 0) >= (m.away_points or 0) else m.away_team_id


def _loser(m: models.Matchup) -> int:
    return m.away_team_id if _winner(m) == m.home_team_id else m.home_team_id


def simulate(db: Session, game_id: int, user: models.User) -> tuple[models.Game, int, int]:
    """Play the whole game for its owner and commit once."""
    game = games.get_game(db, game_id, user, lock=True)
    scores = weekly_scores(db, game.id)
    play_regular_season(db, game, scores)
    play_playoffs(db, game, scores)
    db.flush()
    champion, trophy = final_results(db, game.id)
    db.commit()
    return game, champion, trophy


def team_week_players(db: Session, team_id: int) -> dict[int, list[dict[str, Any]]]:
    """Every pick of a team with its points for each week 1-17; a missing row (bye) is 0.0."""
    picks = db.execute(
        select(
            models.DraftPick.gsis_id,
            models.DraftPick.season,
            models.DraftPick.slot,
            models.NflPlayer.name,
        )
        .join(models.NflPlayer, models.NflPlayer.gsis_id == models.DraftPick.gsis_id)
        .where(models.DraftPick.team_id == team_id)
        .order_by(models.DraftPick.pick_no)
    ).all()
    by_week = {
        (gsis_id, season, week): points
        for gsis_id, season, week, points in db.execute(
            select(
                models.PlayerWeek.gsis_id,
                models.PlayerWeek.season,
                models.PlayerWeek.week,
                models.PlayerWeek.fantasy_points,
            ).where(
                models.PlayerWeek.gsis_id.in_({p.gsis_id for p in picks}),
                models.PlayerWeek.week.in_(WEEKS),
            )
        )
    }
    return {
        week: [
            {
                "gsis_id": p.gsis_id,
                "name": p.name,
                "slot": p.slot,
                "season": p.season,
                "points": by_week.get((p.gsis_id, p.season, week), 0.0),
            }
            for p in picks
        ]
        for week in WEEKS
    }


def results(db: Session, game_id: int, user: models.User) -> dict[str, Any]:
    """Final standings, every matchup, and the human team's per-week player scores."""
    game = games.get_game(db, game_id, user)
    if game.status != "complete":
        raise StateConflictError("Game is not complete")
    teams = {
        t.id: t
        for t in db.scalars(select(models.GameTeam).where(models.GameTeam.game_id == game.id))
    }
    matchups = list(
        db.scalars(
            select(models.Matchup)
            .where(models.Matchup.game_id == game.id)
            .order_by(models.Matchup.week, models.Matchup.id)
        )
    )
    human = next(t.id for t in teams.values() if t.is_human)
    players = team_week_players(db, human)
    weeks = []
    for m in matchups:
        if human not in (m.home_team_id, m.away_team_id):
            continue
        mine = m.home_team_id == human
        pts, opp_pts = (m.home_points, m.away_points) if mine else (m.away_points, m.home_points)
        weeks.append(
            {
                "week": m.week,
                "round_type": m.round_type,
                "opponent_team_id": m.away_team_id if mine else m.home_team_id,
                "points": pts,
                "opponent_points": opp_pts,
                "players": players[m.week],
            }
        )
    champion, trophy = final_results(db, game.id)
    return {
        "champion_team_id": champion,
        "trophy_team_id": trophy,
        "standings": [teams[t] for t in standings_order(teams.values())],
        "matchups": matchups,
        "weeks": weeks,
    }


def game_state(db: Session, game_id: int, user: models.User) -> dict[str, Any]:
    """Status, teams with records, the human team, and the current pick while drafting."""
    game = games.get_game(db, game_id, user)
    teams = list(
        db.scalars(
            select(models.GameTeam)
            .where(models.GameTeam.game_id == game.id)
            .order_by(models.GameTeam.draft_slot)
        )
    )
    pick = draft.current_pick(db, game) if game.status == "drafting" else None
    season = draft.current_season(db, game, pick) if pick else None
    db.commit()  # persist the round's spin if it was just created
    return {
        "game_id": game.id,
        "status": game.status,
        "rerolls_used": game.rerolls_used,
        "max_rerolls": draft.MAX_REROLLS,
        "human_team_id": next(t.id for t in teams if t.is_human),
        "teams": teams,
        "current_pick": (
            {
                "round": pick.round,
                "pick_no": pick.pick_no,
                "team_id": pick.team.id,
                "season": season,
            }
            if pick
            else None
        ),
    }


def team_roster(db: Session, game_id: int, team_id: int, user: models.User) -> dict[str, Any]:
    """A team's drafted players with their points for each week 1-17."""
    game = games.get_game(db, game_id, user)
    team = db.scalars(
        select(models.GameTeam).where(
            models.GameTeam.id == team_id, models.GameTeam.game_id == game.id
        )
    ).first()
    if team is None:
        raise NotFoundError("Team not found")
    by_week = team_week_players(db, team.id)
    return {
        "team_id": team.id,
        "name": team.name,
        "players": [
            {
                "gsis_id": p["gsis_id"],
                "name": p["name"],
                "slot": p["slot"],
                "season": p["season"],
                "weeks": {w: by_week[w][i]["points"] for w in WEEKS},
            }
            for i, p in enumerate(by_week[WEEKS[0]])
        ],
    }

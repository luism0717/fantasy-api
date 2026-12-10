import random
from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.services.errors import StateConflictError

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
    random.Random(f"{seed}:schedule").shuffle(order)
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


def play_regular_season(db: Session, game: models.Game) -> None:
    """Play weeks 1-14, record matchups and standings, move the game to playoffs.

    Does not commit; the caller owns the transaction.
    """
    if game.status != "regular_season":
        raise StateConflictError("Game is not in the regular season")
    teams = {
        t.id: t
        for t in db.scalars(select(models.GameTeam).where(models.GameTeam.game_id == game.id))
    }
    scores = weekly_scores(db, game.id)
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

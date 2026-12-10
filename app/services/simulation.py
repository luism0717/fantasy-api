from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models

WEEKS = range(1, 18)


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

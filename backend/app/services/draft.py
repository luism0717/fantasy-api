import random
from collections import Counter
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import models
from app.pagination import Pagination
from app.services.errors import ConflictError, NotFoundError, StateConflictError

ROUNDS = 9
MAX_REROLLS = 2
MIN_GAMES = 8
SLOT_POSITIONS: dict[str, frozenset[str]] = {
    "QB": frozenset({"QB"}),
    "RB1": frozenset({"RB"}),
    "RB2": frozenset({"RB"}),
    "WR1": frozenset({"WR"}),
    "WR2": frozenset({"WR"}),
    "TE": frozenset({"TE"}),
    "FLEX1": frozenset({"RB", "WR", "TE"}),
    "FLEX2": frozenset({"RB", "WR", "TE"}),
    "K": frozenset({"K"}),
}


@dataclass
class CurrentPick:
    pick_no: int
    round: int
    team: models.GameTeam


def snake_pick(pick_no: int, num_teams: int) -> tuple[int, int]:
    """(round, draft_slot) for a 1-based overall pick number; draft_slot is 1..num_teams."""
    rnd, idx = divmod(pick_no - 1, num_teams)
    return rnd + 1, idx + 1 if rnd % 2 == 0 else num_teams - idx


def open_slots(db: Session, team_id: int) -> set[str]:
    filled = db.scalars(select(models.DraftPick.slot).where(models.DraftPick.team_id == team_id))
    return SLOT_POSITIONS.keys() - set(filled)


def get_game(db: Session, game_id: int, user: models.User, lock: bool = False) -> models.Game:
    query = select(models.Game).where(models.Game.id == game_id, models.Game.user_id == user.id)
    if lock:  # populate_existing: refresh a row already in the session after waiting on the lock
        query = query.with_for_update().execution_options(populate_existing=True)
    game = db.scalars(query).first()
    if game is None:
        raise NotFoundError("Game not found")
    return game


def list_games(db: Session, user: models.User, page: Pagination) -> list[models.Game]:
    return list(
        db.scalars(
            select(models.Game)
            .where(models.Game.user_id == user.id)
            .order_by(models.Game.id.desc())
            .offset(page.offset)
            .limit(page.limit)
        )
    )


def current_pick(db: Session, game: models.Game) -> CurrentPick:
    if game.status != "drafting":
        raise StateConflictError("Game is not drafting")
    count = db.scalar(select(func.count()).where(models.DraftPick.game_id == game.id)) or 0
    if count >= ROUNDS * game.num_teams:
        raise StateConflictError("Draft is complete")
    rnd, slot = snake_pick(count + 1, game.num_teams)
    team = db.scalars(
        select(models.GameTeam).where(
            models.GameTeam.game_id == game.id, models.GameTeam.draft_slot == slot
        )
    ).one()
    return CurrentPick(count + 1, rnd, team)


def _available(game_id: int, season: int) -> Any:
    """Undrafted player-seasons with at least MIN_GAMES scoring games, with season points."""
    drafted = select(models.DraftPick.gsis_id).where(models.DraftPick.game_id == game_id)
    return (
        select(
            models.NflPlayer.gsis_id,
            models.NflPlayer.name,
            models.NflPlayer.position,
            models.PlayerWeek.season,
            func.sum(models.PlayerWeek.fantasy_points).label("fantasy_points"),
        )
        .join(models.PlayerWeek, models.PlayerWeek.gsis_id == models.NflPlayer.gsis_id)
        .where(
            models.PlayerWeek.season == season,
            models.PlayerWeek.fantasy_points != 0,
            models.NflPlayer.gsis_id.not_in(drafted),
        )
        .group_by(models.NflPlayer.gsis_id, models.PlayerWeek.season)
        .having(func.count() >= MIN_GAMES)
    )


def _can_fill(db: Session, game_id: int, season: int, need: Counter[str]) -> bool:
    """Each position needs at least as many undrafted players as teams that can still use it."""
    pool = _available(game_id, season).subquery()
    rows = db.execute(select(pool.c.position, func.count()).group_by(pool.c.position))
    have: dict[str, int] = {pos: n for pos, n in rows.tuples()}  # noqa: C416  dict(rows) treats the Result as a mapping
    return all(have.get(pos, 0) >= n for pos, n in need.items())


def _spin(
    db: Session, game: models.Game, rnd: int, reroll_no: int, team_ids: list[int], exclude: set[int]
) -> int:
    """First season, in a shuffle seeded by (seed, round, reroll_no), that can fill the teams."""
    seasons = sorted(set(db.scalars(select(models.PlayerWeek.season).distinct())) - exclude)
    random.Random(f"{game.seed}:{rnd}:{reroll_no}").shuffle(seasons)  # noqa: S311  seeded so a game replays the same
    need: Counter[str] = Counter()
    for team_id in team_ids:
        need.update({p for s in open_slots(db, team_id) for p in SLOT_POSITIONS[s]})
    for season in seasons:
        if _can_fill(db, game.id, season, need):
            return season
    raise StateConflictError("No season can fill the open slots")


def _round_spins(db: Session, game_id: int, rnd: int) -> dict[int, int]:
    rows = db.execute(
        select(models.DraftSpin.reroll_no, models.DraftSpin.season).where(
            models.DraftSpin.game_id == game_id, models.DraftSpin.round == rnd
        )
    )
    return dict(rows.tuples().all())


def current_season(db: Session, game: models.Game, pick: CurrentPick) -> int:
    """The season for the current pick: the round's shared spin, or the human's latest reroll."""
    spins = _round_spins(db, game.id, pick.round)
    if 0 not in spins:
        slots = [
            snake_pick(p, game.num_teams)[1]
            for p in range(pick.pick_no, pick.round * game.num_teams + 1)
        ]
        team_ids = list(
            db.scalars(
                select(models.GameTeam.id).where(
                    models.GameTeam.game_id == game.id, models.GameTeam.draft_slot.in_(slots)
                )
            )
        )
        season = _spin(db, game, pick.round, 0, team_ids, set())
        db.execute(
            insert(models.DraftSpin)
            .values(game_id=game.id, round=pick.round, season=season, reroll_no=0)
            .on_conflict_do_nothing(index_elements=["game_id", "round", "reroll_no"])
        )
        db.flush()
        spins = _round_spins(db, game.id, pick.round)
    return spins[max(spins)] if pick.team.is_human else spins[0]


def reroll(db: Session, game_id: int, user: models.User) -> tuple[int, int]:
    """Swap the season for the human's current pick. Returns (season, rerolls_used)."""
    game = get_game(db, game_id, user, lock=True)
    pick = current_pick(db, game)
    if not pick.team.is_human:
        raise StateConflictError("Not your turn")
    current_season(db, game, pick)  # make sure the round's shared spin exists
    if game.rerolls_used >= MAX_REROLLS:
        raise StateConflictError("No rerolls left")
    spun = set(_round_spins(db, game.id, pick.round).values())
    reroll_no = game.rerolls_used + 1
    season = _spin(db, game, pick.round, reroll_no, [pick.team.id], spun)
    db.add(models.DraftSpin(game_id=game.id, round=pick.round, season=season, reroll_no=reroll_no))
    game.rerolls_used = reroll_no
    db.commit()
    return season, reroll_no


def pool(
    db: Session, game_id: int, user: models.User, position: str | None, page: Pagination
) -> list[dict[str, Any]]:
    game = get_game(db, game_id, user)
    season = current_season(db, game, current_pick(db, game))
    db.commit()  # persist the round's spin if it was just created
    query = _available(game.id, season).subquery()
    stmt = select(query)
    if position:
        stmt = stmt.where(query.c.position == position)
    stmt = (
        stmt.order_by(query.c.fantasy_points.desc(), query.c.gsis_id)
        .offset(page.offset)
        .limit(page.limit)
    )
    return [
        {**row, "fantasy_points": round(row["fantasy_points"], 2)}
        for row in db.execute(stmt).mappings()
    ]


def pick_history(db: Session, game_id: int, user: models.User) -> list[dict[str, Any]]:
    """Every pick made so far, in pick order, with the player's name and position."""
    game = get_game(db, game_id, user)
    rows = db.execute(
        select(
            models.DraftPick.pick_no,
            models.DraftPick.round,
            models.DraftPick.team_id,
            models.DraftPick.season,
            models.DraftPick.gsis_id,
            models.DraftPick.slot,
            models.NflPlayer.name,
            models.NflPlayer.position,
        )
        .join(models.NflPlayer, models.NflPlayer.gsis_id == models.DraftPick.gsis_id)
        .where(models.DraftPick.game_id == game.id)
        .order_by(models.DraftPick.pick_no)
    )
    return [dict(r._mapping) for r in rows]


def _slot_for(db: Session, team_id: int, position: str) -> str | None:
    """First open slot that accepts the position; fixed slots come before FLEX."""
    open_ = open_slots(db, team_id)
    return next((s for s, ps in SLOT_POSITIONS.items() if s in open_ and position in ps), None)


def _record(
    db: Session, game: models.Game, pick: CurrentPick, season: int, gsis_id: str, slot: str
) -> models.DraftPick:
    row = models.DraftPick(
        game_id=game.id,
        team_id=pick.team.id,
        round=pick.round,
        pick_no=pick.pick_no,
        season=season,
        gsis_id=gsis_id,
        slot=slot,
    )
    db.add(row)
    if pick.pick_no == ROUNDS * game.num_teams:
        game.status = "regular_season"
    db.flush()
    return row


def _advance_ai(db: Session, game: models.Game) -> list[models.DraftPick]:
    """Resolve AI picks (best available that fills an open slot) until a human turn or the end."""
    made: list[models.DraftPick] = []
    while game.status == "drafting":
        pick = current_pick(db, game)
        if pick.team.is_human:
            break
        season = current_season(db, game, pick)
        open_ = open_slots(db, pick.team.id)
        positions = set().union(*(SLOT_POSITIONS[s] for s in open_))
        avail = _available(game.id, season).subquery()
        best = db.execute(
            select(avail.c.gsis_id, avail.c.position)
            .where(avail.c.position.in_(positions))
            .order_by(avail.c.fantasy_points.desc(), avail.c.gsis_id)
            .limit(1)
        ).first()
        if best is None:
            raise StateConflictError("No player can fill the open slots")
        slot = _slot_for(db, pick.team.id, best.position)
        assert slot is not None  # noqa: S101  best.position came from the open slots' positions
        made.append(_record(db, game, pick, season, best.gsis_id, slot))
    return made


def _result(db: Session, game: models.Game, made: list[models.DraftPick]) -> dict[str, Any]:
    human = db.scalars(
        select(models.GameTeam).where(models.GameTeam.game_id == game.id, models.GameTeam.is_human)
    ).one()
    return {
        "game_id": game.id,
        "status": game.status,
        "human_team_id": human.id,
        "draft_slot": human.draft_slot,
        "picks": made,
    }


def create_game(db: Session, user: models.User, num_teams: int) -> dict[str, Any]:
    """Create a solo game with a random human slot (1..N); AI teams pick until the human's turn."""
    seed = random.getrandbits(62)
    human_slot = random.Random(seed).randint(1, num_teams)  # noqa: S311  game RNG, not security
    game = models.Game(user_id=user.id, num_teams=num_teams, seed=seed)
    db.add(game)
    db.flush()
    for slot in range(1, num_teams + 1):
        is_human = slot == human_slot
        name = "You" if is_human else f"AI Team {slot}"
        db.add(models.GameTeam(game_id=game.id, name=name, is_human=is_human, draft_slot=slot))
    db.flush()
    made = _advance_ai(db, game)
    db.commit()
    return _result(db, game, made)


def submit_pick(db: Session, game_id: int, user: models.User, gsis_id: str) -> dict[str, Any]:
    """Record the human's pick, then resolve AI picks up to the next human turn."""
    game = get_game(db, game_id, user, lock=True)
    pick = current_pick(db, game)
    if not pick.team.is_human:
        raise StateConflictError("Not your turn")
    season = current_season(db, game, pick)
    avail = _available(game.id, season).subquery()
    position = db.scalar(select(avail.c.position).where(avail.c.gsis_id == gsis_id))
    if position is None:
        raise ConflictError("Player is not available this pick")
    slot = _slot_for(db, pick.team.id, position)
    if slot is None:
        raise ConflictError(f"No open slot for {position}")
    made = [_record(db, game, pick, season, gsis_id, slot)]
    made += _advance_ai(db, game)
    db.commit()
    return _result(db, game, made)

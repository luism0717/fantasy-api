"""Load nflverse weekly stats into the database (issue #12).

Usage: python scripts/ingest_nflverse.py [DATA_DIR]
Default DATA_DIR: data/nflverse. Reads every stats_player_week_{yr}.csv in it. Safe to rerun.
Download the files first with scripts/download_nflverse.py.
"""

import sys
from itertools import chain
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal  # noqa: E402
from app.services import nflverse  # noqa: E402


def main(data_dir: str = "data/nflverse") -> None:
    files = sorted(Path(data_dir).glob("stats_player_week_*.csv"))
    if not files:
        sys.exit(f"no stats_player_week_*.csv files in {data_dir}")
    if missing := nflverse.missing_seasons(files):
        print(
            f"WARNING: no data for seasons {missing} "
            f"(expected {nflverse.FIRST_SEASON}-{nflverse.LAST_SEASON}); the game will have no such seasons to spin.",
            file=sys.stderr,
        )
    with SessionLocal() as db:
        count = nflverse.load_weeks(db, chain.from_iterable(nflverse.read_weeks(f) for f in files))
    print(f"loaded {count} weekly lines from {len(files)} files")


if __name__ == "__main__":
    main(*sys.argv[1:])

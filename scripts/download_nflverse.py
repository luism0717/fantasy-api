"""Download nflverse weekly player stats (offense + kicking) for the issue #9 spike.

Usage: python scripts/download_nflverse.py [DEST_DIR] [FIRST_YEAR] [LAST_YEAR]
Defaults: data/nflverse, 1999, 2024.

Safe to rerun: files that already exist (and aren't empty) are skipped, so a
rerun only fetches what is missing. The data/ folder is git-ignored.
"""

import sys
import urllib.request
from pathlib import Path

# nflverse publishes one CSV per season under this release tag.
BASE_URL = "https://github.com/nflverse/nflverse-data/releases/download/player_stats"

# Two files per season: QB/RB/WR/TE weekly lines, and kickers (a separate file).
FILE_PREFIXES = ("player_stats", "player_stats_kicking")


def download(dest="data/nflverse", first=1999, last=2024):
    out_dir = Path(dest)
    out_dir.mkdir(parents=True, exist_ok=True)

    failures = []
    for season in range(int(first), int(last) + 1):
        for prefix in FILE_PREFIXES:
            filename = f"{prefix}_{season}.csv"
            target = out_dir / filename

            if target.exists() and target.stat().st_size > 0:
                continue  # already downloaded

            try:
                with urllib.request.urlopen(f"{BASE_URL}/{filename}", timeout=60) as response:
                    content = response.read()
            except OSError as error:
                # Keep going so one bad file doesn't hide the others; report at the end.
                failures.append(f"{filename} ({error})")
                continue

            target.write_bytes(content)
            print(f"downloaded {filename} ({len(content) / 1e6:.1f} MB)")

    if failures:
        sys.exit("failed:\n  " + "\n  ".join(failures))
    print(f"done: {dest}")


if __name__ == "__main__":
    download(*sys.argv[1:])

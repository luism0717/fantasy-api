"""Download nflverse weekly player stats (offense + kicking) for the issue #9 spike.

Usage: python scripts/download_nflverse.py [DEST_DIR] [FIRST_YEAR] [LAST_YEAR]
Defaults: data/nflverse, 1999, 2024. Existing non-empty files are skipped.
"""
import sys
import urllib.request
from pathlib import Path

BASE = "https://github.com/nflverse/nflverse-data/releases/download/player_stats"
PREFIXES = ("player_stats", "player_stats_kicking")


def main(dest="data/nflverse", first=1999, last=2024):
    out = Path(dest)
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for yr in range(int(first), int(last) + 1):
        for prefix in PREFIXES:
            name = f"{prefix}_{yr}.csv"
            path = out / name
            if path.exists() and path.stat().st_size > 0:
                continue
            try:
                with urllib.request.urlopen(f"{BASE}/{name}", timeout=60) as resp:
                    data = resp.read()
            except OSError as e:
                failed.append(f"{name} ({e})")
                continue
            path.write_bytes(data)
            print(f"downloaded {name} ({len(data) / 1e6:.1f} MB)")
    if failed:
        sys.exit("failed:\n  " + "\n  ".join(failed))
    print(f"done: {dest}")


if __name__ == "__main__":
    main(*sys.argv[1:])

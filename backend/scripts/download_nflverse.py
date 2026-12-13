"""Download nflverse weekly player stats (offense + kicking) for the issue #9 spike.

Usage: python scripts/download_nflverse.py [DEST_DIR] [FIRST_YEAR] [LAST_YEAR]
Defaults: data/nflverse, 1999, 2024.

Safe to rerun: files that already exist (and aren't empty) are skipped, so a
rerun only fetches what is missing. The data/ folder is git-ignored.
"""

import http.client
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# nflverse publishes one CSV per season under this release tag.
BASE_URL = "https://github.com/nflverse/nflverse-data/releases/download/player_stats"

# stats_player_week is what ingest reads (all positions, kickers included). The other two are the spike's older sources.
FILE_PREFIXES = ("stats_player_week", "player_stats", "player_stats_kicking")

# A dropped connection is retried this many times, waiting 2s, 4s, 8s... between tries.
MAX_ATTEMPTS = 4


def fetch(url):
    """Return the bytes at url, retrying if the connection drops or the server hiccups.

    Client errors such as 404 (no such file) are not retried: asking again won't help.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310  url is built from the https BASE_URL
                return response.read()
        except urllib.error.HTTPError as error:
            # 429 means "slow down"; 5xx are server-side. Anything else is permanent.
            if error.code != 429 and error.code < 500:
                raise
            last_error = error
        except (OSError, http.client.HTTPException) as error:
            # OSError covers timeouts and resets; IncompleteRead (connection dropped
            # mid-body) is an HTTPException, not an OSError, so it is listed separately.
            last_error = error
        if attempt < MAX_ATTEMPTS:
            wait = 2**attempt
            print(f"  retry {attempt}/{MAX_ATTEMPTS - 1} in {wait}s ({last_error})")
            time.sleep(wait)
    raise last_error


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
                content = fetch(f"{BASE_URL}/{filename}")
            except (OSError, http.client.HTTPException) as error:
                # Keep going so one bad file doesn't hide the others; report at the end.
                failures.append(f"{filename} ({error})")
                continue

            # Write to a temp name, then rename. A crash mid-write can then never
            # leave a half-written file that the "already downloaded" check would trust.
            partial = target.with_name(target.name + ".part")
            partial.write_bytes(content)
            partial.replace(target)
            print(f"downloaded {filename} ({len(content) / 1e6:.1f} MB)")

    if failures:
        sys.exit("failed:\n  " + "\n  ".join(failures))
    print(f"done: {dest}")


if __name__ == "__main__":
    download(*sys.argv[1:])

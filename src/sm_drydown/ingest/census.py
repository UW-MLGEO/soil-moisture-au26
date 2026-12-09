"""Download the US Census cartographic state boundaries used as the base of station maps.

    python scripts/ingest/fetch_us_states.py [--cache-dir $SM_DRYDOWN_DATA/reference (default output/reference)]

Source and expected SHA-256 are in config/us_states_boundary.json. A cached file whose
SHA-256 matches is kept; a missing or different file is downloaded again and checked.
Standard library only. Prints the path of the verified ZIP (a shapefile geopandas reads
directly).
"""

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from sm_drydown.utils.paths import DATA_ROOT, REPO

CONFIG = REPO / "config" / "us_states_boundary.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(cache_dir: Path, config: dict) -> Path:
    """Return the verified boundary file in cache_dir, downloading it if needed."""
    path = cache_dir / config["file"]
    if path.exists() and sha256(path) == config["sha256"]:
        return path
    cache_dir.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(config["url"], headers={"User-Agent": "sm-drydown-research-client"})
    with urllib.request.urlopen(request, timeout=120) as response, open(part, "wb") as out:
        out.write(response.read())
    digest = sha256(part)
    if digest != config["sha256"]:
        part.unlink()
        raise SystemExit(f"{config['url']}: SHA-256 {digest} differs from {config['sha256']} in {CONFIG.name}")
    part.replace(path)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache-dir", type=Path, default=DATA_ROOT / "reference")
    args = parser.parse_args()
    print(fetch(args.cache_dir, json.loads(CONFIG.read_text())))


if __name__ == "__main__":
    sys.exit(main())

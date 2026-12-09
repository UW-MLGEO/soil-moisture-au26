"""Station elevations of one ISMN network, from the header line of its .stm files.

    python scripts/ingest/fetch_ismn_elevation.py --network SNOTEL --out output/reference/ismn_elevation_SNOTEL.csv \
        [--ismn-dir DIR | --prefix S3PREFIX --profile kopah --endpoint-url URL] [--cache-dir DIR]

Every ISMN .stm file (header-values format) starts with a line
`CSE network station latitude longitude elevation_m depth_from depth_to sensor`; this reads
it from the first soil moisture file of each station directory. The source is either an
unpacked ISMN archive (--ismn-dir, e.g. $ISMN_DIR on Klone, layout <network>/<station>/*.stm)
or the extracted copy on Kopah (--prefix, layout <prefix>/<network>/<network>/<station>/*.stm),
read with ranged GETs through the AWS CLI (needs `aws` and the Kopah profile). Header
lines are cached in --cache-dir, one file per station; a cached line that parses is
reused. Output CSV: network, station (as in the header), latitude, longitude,
elevation_m, source (the file read). Standard library only.
"""

import argparse
import csv
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sm_drydown.utils.paths import DATA_ROOT

DEFAULT_PREFIX = "s3://gaia/scratch/ml4geo_sm_drydown/ismn/2002-07-04_2025-12-31_dd688518cd8a/extracted"
HEADER_BYTES = 512
WORKERS = 16


def parse(line: str) -> dict:
    """Fields of an ISMN header line; raises ValueError if it does not parse."""
    parts = line.split()
    if len(parts) < 6:
        raise ValueError(f"not an ISMN header line: {line!r}")
    return {"network": parts[1], "station": parts[2], "latitude": float(parts[3]),
            "longitude": float(parts[4]), "elevation_m": float(parts[5])}


def first_sm_files_local(ismn_dir: Path, network: str) -> dict:
    out = {}
    for station in sorted(p for p in (ismn_dir / network).iterdir() if p.is_dir()):
        files = sorted(station.glob("*_sm_*.stm"))
        if files:
            out[station.name] = str(files[0])
    return out


def first_sm_files_s3(prefix: str, network: str, aws: list) -> dict:
    root = f"{prefix.rstrip('/')}/{network}/{network}/"
    listing = subprocess.run(aws + ["s3", "ls", "--recursive", root], check=True, capture_output=True, text=True).stdout
    bucket = prefix.removeprefix("s3://").split("/", 1)[0]
    out = {}
    for key in sorted(line.split(maxsplit=3)[3] for line in listing.splitlines() if "_sm_" in line):
        station = key.split("/")[-2]
        out.setdefault(station, f"s3://{bucket}/{key}")
    return out


def read_header(source: str, aws: list) -> str:
    if not source.startswith("s3://"):
        with open(source) as f:
            return f.readline().strip()
    bucket, key = source.removeprefix("s3://").split("/", 1)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "head"
        subprocess.run(aws + ["s3api", "get-object", "--bucket", bucket, "--key", key, "--range",
                              f"bytes=0-{HEADER_BYTES - 1}", str(target)], check=True, capture_output=True)
        return target.read_text(errors="replace").splitlines()[0].strip()


def cached_header(station: str, source: str, cache_dir: Path, aws: list) -> str:
    path = cache_dir / f"{station}.txt"
    if path.exists():
        line = path.read_text().strip()
        try:
            parse(line)
            return line
        except ValueError:
            pass
    line = read_header(source, aws)
    parse(line)
    path.write_text(line + "\n")
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--network", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--ismn-dir", type=Path, help="unpacked ISMN archive; otherwise read from --prefix")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--profile", default="kopah")
    parser.add_argument("--endpoint-url", default="https://s3.kopah.uw.edu")
    parser.add_argument("--cache-dir", type=Path, default=DATA_ROOT / "reference" / "ismn_headers")
    args = parser.parse_args()

    aws = ["aws", "--profile", args.profile, "--endpoint-url", args.endpoint_url]
    files = first_sm_files_local(args.ismn_dir, args.network) if args.ismn_dir else \
        first_sm_files_s3(args.prefix, args.network, aws)
    cache = args.cache_dir / args.network
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        lines = list(pool.map(lambda item: cached_header(item[0], item[1], cache, aws), files.items()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, ["network", "station", "latitude", "longitude", "elevation_m", "source"])
        writer.writeheader()
        for (station, source), line in zip(files.items(), lines):
            writer.writerow({**parse(line), "source": source})
    print(f"{len(files)} {args.network} stations -> {args.out}")


if __name__ == "__main__":
    main()

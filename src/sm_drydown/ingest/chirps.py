"""Download CHIRPS v2.0 global daily 0.05 deg yearly netCDF files, the files drydown-q's
prepare reads (paths.chirps_dir, ``chirps-v2.0.<year>.days_p05.nc``, variable ``precip``
in mm/day).

    pixi run python scripts/ingest/fetch_chirps.py --out-dir DIR --first-year 2002 --last-year 2025

A year is skipped when its file is listed in DIR/SHA256SUMS with a matching SHA-256.
Otherwise the file is downloaded (a partial ``.part`` file is resumed), checked against
the server's Content-Length, hashed, and recorded in SHA256SUMS (``sha256sum`` format)
and provenance.tsv (file, bytes, sha256, provider Last-Modified, URL, retrieval time UTC).
The CHC server answers HTTP 429 (Too Many Requests) after a few large downloads, so
429 and 5xx responses and dropped connections are retried after the server's
Retry-After or doubling waits. Standard library only; no credentials needed.
"""

import argparse
import hashlib
import shutil
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_daily/netcdf/p05"
RETRY_STATUS = {429, 500, 502, 503, 504}
PROVENANCE_HEADER = "file\tbytes\tsha256\tlast_modified\turl\tretrieved_at\n"


def file_name(year: int) -> str:
    return f"chirps-v2.0.{year}.days_p05.nc"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_sums(out_dir: Path) -> dict:
    sums = out_dir / "SHA256SUMS"
    if not sums.exists():
        return {}
    return {name: digest for digest, name in (line.split() for line in sums.read_text().splitlines() if line)}


def request(url, *, method="GET", headers=None, tries=12, first_wait=60, max_wait=1800):
    """urlopen with retries on 429/5xx (Retry-After, else doubling waits) and dropped connections."""
    wait = first_wait
    for attempt in range(1, tries + 1):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, method=method, headers=headers or {}),
                                          timeout=300)
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUS or attempt == tries:
                raise
            delay = int(error.headers.get("Retry-After") or wait)
            reason = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt == tries:
                raise
            delay, reason = wait, type(error).__name__
        print(f"{datetime.now(timezone.utc):%H:%M:%S} {url.rsplit('/', 1)[-1]}: {reason}; "
              f"retrying in {delay}s (attempt {attempt})", flush=True)
        time.sleep(delay)
        wait = min(wait * 2, max_wait)


def download(url: str, target: Path, **retry) -> tuple[int, str]:
    """Download url to target via target.part (resumed with an HTTP Range request).
    Returns (bytes, provider Last-Modified)."""
    with request(url, method="HEAD", **retry) as head:
        length = int(head.headers["Content-Length"])
        modified = head.headers.get("Last-Modified", "")
    part = target.with_name(target.name + ".part")
    for attempt in range(1, 6):
        have = part.stat().st_size if part.exists() else 0
        if have > length:          # not a prefix of this file: start over
            part.unlink()
            have = 0
        if have < length:
            try:
                with request(url, headers={"Range": f"bytes={have}-"} if have else {}, **retry) as response:
                    resumed = have and response.status == 206
                    with open(part, "ab" if resumed else "wb") as out:
                        shutil.copyfileobj(response, out, 1 << 20)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                print(f"{target.name}: transfer interrupted ({type(error).__name__}), resuming", flush=True)
                continue
        if part.stat().st_size == length:
            part.replace(target)
            return length, modified
    raise RuntimeError(f"{target.name}: size never matched Content-Length {length}")


def fetch(out_dir: Path, years, base_url=BASE_URL, pause=60, **retry) -> dict:
    """Ensure every year's file is in out_dir and verified; returns counts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provenance = out_dir / "provenance.tsv"
    if not provenance.exists():
        provenance.write_text(PROVENANCE_HEADER)
    counts = {"verified": 0, "downloaded": 0}
    for year in years:
        name, sums = file_name(year), read_sums(out_dir)
        target = out_dir / name
        if name in sums and target.exists() and sha256(target) == sums[name]:
            counts["verified"] += 1
            print(f"{name}: verified against SHA256SUMS", flush=True)
            continue
        if counts["downloaded"]:
            time.sleep(pause)      # be gentle with the provider between large files
        url = f"{base_url}/{name}"
        length, modified = download(url, target, **retry)
        digest = sha256(target)
        sums[name] = digest
        (out_dir / "SHA256SUMS").write_text("".join(f"{d}  {n}\n" for n, d in sorted(sums.items())))
        with open(provenance, "a") as f:
            f.write(f"{name}\t{length}\t{digest}\t{modified}\t{url}\t"
                    f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}\n")
        counts["downloaded"] += 1
        print(f"{name}: downloaded and verified ({length} bytes)", flush=True)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--first-year", required=True, type=int)
    parser.add_argument("--last-year", required=True, type=int)
    parser.add_argument("--base-url", default=BASE_URL)
    args = parser.parse_args()
    counts = fetch(args.out_dir, range(args.first_year, args.last_year + 1), args.base_url)
    print(f"CHIRPS ready in {args.out_dir}: {counts}")


if __name__ == "__main__":
    main()

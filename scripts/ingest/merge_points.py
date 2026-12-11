"""Join one product's daily station table from points dirs that cover adjacent date ranges.

Used when a product was fetched in pieces (for example NLDAS 2015-01-01..03-31 after
2015-04-01..2025-12-31) and a single table is wanted without re-requesting the whole range
(the NLDAS cache is keyed by station and date range). Parts must have the same columns and no
overlapping (station_id, date) rows; output rows are sorted by station_id, date. The output
directory gets <product>_daily.csv.gz and fetch_<product>.json listing each part's provenance.

    pixi run python scripts/ingest/merge_points.py --product nldas \
        --parts output/gridded_points/2015-01-01_2015-03-31 output/gridded_points/2015-04-01_2025-12-31 \
        --out-dir output/gridded_points/2015-2025
    # (how 2015-2025/nldas_daily.csv.gz was built; each part's rows, dates, sha256 and fetch record are in
    #  2015-2025/fetch_nldas.json, so the table stays traceable if the part folders are deleted)

Prerequisites: each part dir holds <product>_daily.csv.gz and fetch_<product>.json from
scripts/ingest/extract_gridded_points.py fetch.
"""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd


def merge(tables: list[pd.DataFrame]) -> pd.DataFrame:
    """Concatenate daily tables; refuse mismatched columns or overlapping (station_id, date) rows."""
    cols = list(tables[0].columns)
    for t in tables[1:]:
        if list(t.columns) != cols:
            raise ValueError(f"column mismatch: {list(t.columns)} vs {cols}")
    out = pd.concat(tables, ignore_index=True)
    dup = out.duplicated(["station_id", "date"])
    if dup.any():
        raise ValueError(f"{int(dup.sum())} overlapping (station_id, date) rows")
    return out.sort_values(["station_id", "date"]).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--product", required=True, help="table prefix, e.g. nldas or l4")
    ap.add_argument("--parts", nargs="+", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    a = ap.parse_args()
    name = f"{a.product}_daily.csv.gz"
    tables, parts = [], []
    for d in a.parts:
        t = pd.read_csv(d / name, dtype={"station_id": str})
        meta_path = d / f"fetch_{a.product}.json"
        parts.append({"dir": str(d), "rows": len(t), "first_date": t.date.min(), "last_date": t.date.max(),
                      "sha256": hashlib.sha256((d / name).read_bytes()).hexdigest(),
                      "fetch": json.loads(meta_path.read_text()) if meta_path.exists() else None})
        tables.append(t)
    out = merge(tables)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.out_dir / name, index=False)
    sources = {p["fetch"]["source"] for p in parts if p["fetch"]}
    meta = {"source": sources.pop() if len(sources) == 1 else sorted(sources),
            "rows": len(out), "stations": int(out.station_id.nunique()),
            "first_date": out.date.min(), "last_date": out.date.max(),
            "merged_from": parts, "merged_local": datetime.now().astimezone().isoformat(timespec="seconds")}
    (a.out_dir / f"fetch_{a.product}.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{len(out)} rows, {meta['stations']} stations, {meta['first_date']} to {meta['last_date']}; "
          f"wrote {a.out_dir / name}")


if __name__ == "__main__":
    main()

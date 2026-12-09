"""MODIS LAI, land cover and tree cover at ISMN stations from Google Earth Engine, written
in the format drydown-q's prepare reads (paths.appeears_dir), which drydown-q otherwise
expects from the non-public appeears_pipeline package (NASA AppEEARS). At two test
stations the values equal AppEEARS output exactly. ~1 minute for 1,388 stations.

    pixi run python scripts/ingest/fetch_modis_ee.py --stations S --out-dir OUT [--project P --workers 24]

S: CSV or Parquet with station_id ("network/station", as in drydown-q), lat_deg, lon_deg.
Needs Earth Engine credentials (`earthengine authenticate`) and a Cloud project.

Each station is sampled at the MODIS pixel containing it, in the product's native
sinusoidal grid (ImageCollection.getRegion with the native projection), once per image
from --start to --end. Earth Engine serves the stored integers, so values are decoded
here to match the AppEEARS-style files drydown-q expects:
  MOD15A2H Lai_500m      stored 0-100 (x 0.1 m2/m2); 248-255 are fill/class codes.
                         Lai_500m = scaled valid values, else NaN; Lai_500m_raw = scaled
                         valid values, codes left unscaled (drydown-q keeps raw < 248).
  MCD12Q1 LC_Type1       IGBP class 1-17; anything else (255 fill) -> missing.
  MOD44B Percent_Tree_Cover  0-100 %; 200 (water) and 253 (fill) -> missing.
Station keys are sha1("network/station")[:10] with di = dj = 0 (the station pixel).
"""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import ee
import numpy as np
import pandas as pd

# (output group, product label, Earth Engine collection, band, valid range of stored values)
PRODUCTS = [
    ("lai_terra", "MOD15A2H.061", "MODIS/061/MOD15A2H", "Lai_500m", (0, 100)),
    ("annual", "MCD12Q1.061", "MODIS/061/MCD12Q1", "LC_Type1", (1, 17)),
    ("annual", "MOD44B.061", "MODIS/061/MOD44B", "Percent_Tree_Cover", (0, 100)),
]
LAI_SCALE = 0.1


def station_key(station_id: str) -> str:
    """drydown-q's key for "network/station" (as in drydown-q modis.appeears_sid)."""
    return hashlib.sha1(station_id.encode()).hexdigest()[:10]


def read_stations(path: Path) -> pd.DataFrame:
    table = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    stations = table[["station_id", "lat_deg", "lon_deg"]].drop_duplicates("station_id")
    if stations[["lat_deg", "lon_deg"]].isna().any().any():
        raise ValueError("stations need finite lat/lon")
    return stations.sort_values("station_id").reset_index(drop=True)


def sample(collection_id, band, start, end, lat, lon):
    """[(date, stored value or None)] at the native pixel containing (lat, lon)."""
    coll = ee.ImageCollection(collection_id).filterDate(start, end).select(band)
    proj = coll.first().projection()
    rows = coll.getRegion(ee.Geometry.Point([lon, lat]), crs=proj).getInfo()
    header, body = rows[0], rows[1:]
    t, v = header.index("time"), header.index(band)
    return [(r[t], r[v]) for r in body]


def decode(product, band, valid, raw):
    raw = raw.astype(float)
    ok = raw.between(*valid)
    if product == "MOD15A2H.061":
        scaled = (raw * LAI_SCALE).round(1)    # 0.1 m2/m2 steps, identical to AppEEARS output
        return {band: scaled.where(ok), f"{band}_raw": scaled.where(ok, raw)}
    value = raw.where(ok)
    return {band: value.astype("Int64") if product == "MCD12Q1.061" else value}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stations", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--start", default="2002-01-01")
    parser.add_argument("--end", default="2026-01-01", help="exclusive")
    parser.add_argument("--project", default="soil-moisture-drydown-au26")
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()

    ee.Initialize(project=args.project)
    stations = read_stations(Path(args.stations))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(p, s) for p in PRODUCTS for s in stations.itertuples(index=False)]
    results, failures = {p[1]: [] for p in PRODUCTS}, []
    with ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(sample, p[2], p[3], args.start, args.end, s.lat_deg, s.lon_deg): (p, s)
                   for p, s in jobs}
        for i, future in enumerate(as_completed(futures), 1):
            (group, product, _, band, valid), s = futures[future]
            try:
                rows = future.result()
            except Exception as error:   # recorded and reported; the station is retried on rerun
                failures.append({"product": product, "station_id": s.station_id, "error": str(error)[:300]})
                continue
            results[product].append(pd.DataFrame({"sid": station_key(s.station_id),
                                                  "time_ms": [r[0] for r in rows],
                                                  "raw": [r[1] for r in rows]}))
            if i % 500 == 0:
                print(f"{i}/{len(jobs)} station-product requests done", flush=True)

    summary = {"source": "Google Earth Engine", "project": args.project, "start": args.start,
               "end_exclusive": args.end, "stations_requested": len(stations),
               "retrieved_at": datetime.now(timezone.utc).isoformat(), "failures": failures, "products": {}}
    for group, product, collection_id, band, valid in PRODUCTS:
        frame = pd.concat(results[product], ignore_index=True) if results[product] else pd.DataFrame(
            columns=["sid", "time_ms", "raw"])
        date = pd.to_datetime(frame["time_ms"], unit="ms", utc=True).dt.tz_localize(None).dt.normalize()
        raw = pd.to_numeric(frame["raw"], errors="coerce")
        table = pd.DataFrame({"sid": frame["sid"].astype(str), "di": 0, "dj": 0, "date": date,
                              **decode(product, band, valid, raw)})
        table = table.sort_values(["sid", "date"]).reset_index(drop=True)
        if table.duplicated(["sid", "date"]).any():
            raise ValueError(f"{product}: duplicate (sid, date) rows")
        target = out / f"{group}__{product}.parquet"
        table.to_parquet(target, index=False)
        summary["products"][product] = {
            "collection": collection_id, "band": band, "valid_stored_range": list(valid),
            "file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "rows": len(table), "stations": int(table["sid"].nunique()),
            "first_date": str(table["date"].min().date()) if len(table) else None,
            "last_date": str(table["date"].max().date()) if len(table) else None,
            "missing_or_masked": int(raw.isna().sum()),
            "outside_valid_range": int((~raw.between(*valid) & raw.notna()).sum())}
        p = summary["products"][product]
        print(f"{target.name}: {p['rows']} rows, {p['stations']}/{len(stations)} stations, "
              f"{p['outside_valid_range']} codes outside valid range, {p['missing_or_masked']} masked")
    (out / "modis_ee_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(f"{len(failures)} failed station-product requests")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()

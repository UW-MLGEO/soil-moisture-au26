"""Daily reference evapotranspiration (gridMET ``eto``) at ISMN stations from Google Earth
Engine, written as the yearly files drydown-q reads as dPET (paths.dpet_dir:
``<year>_daily_pet.nc``, variable ``pet`` in mm/day).

    pixi run python scripts/ingest/fetch_gridmet_pet.py --stations S --out-dir DIR \
        --first-year 2002 --last-year 2025 [--project P --workers 24]

S: CSV or Parquet with station_id ("network/station", as in drydown-q), lat_deg, lon_deg.

Source: gridMET (Abatzoglou 2013; Earth Engine ``IDAHO_EPSCOR/GRIDMET``, band ``eto``),
daily ASCE Penman-Monteith grass reference ET [mm/day] on a 1/24 deg (~4 km) CONUS grid.
dPET (Singer et al. 2021), which drydown-q was built for, is FAO-56 Penman-Monteith grass
reference ET from ERA5-Land; the equation family is the same, the forcing differs.
Each gridMET day is stamped 06:00 UTC; values are dated by that calendar day.

Each station is sampled at the gridMET cell containing it. The output grid is gridMET's
own lattice (cell centres), with values only in the stations' cells and NaN elsewhere,
so drydown-q's nearest-cell rule selects exactly those cells. Files are zlib-compressed.
DIR also gets SHA256SUMS and gridmet_pet_summary.json (source, grid, retrieval time,
per-station failures).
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
import xarray as xr

COLLECTION, BAND = "IDAHO_EPSCOR/GRIDMET", "eto"
CHUNK_CELLS = 16           # spatial chunk edge of the output files [cells]


def read_stations(path: Path) -> pd.DataFrame:
    table = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    stations = table[["station_id", "lat_deg", "lon_deg"]].drop_duplicates("station_id")
    if stations[["lat_deg", "lon_deg"]].isna().any().any():
        raise ValueError("stations need finite lat/lon")
    return stations.sort_values("station_id").reset_index(drop=True)


def grid_axes(transform, shape):
    """Cell-centre longitudes and latitudes of a north-up grid with an affine transform
    [dx, 0, x0, 0, dy, y0] (x0, y0 = outer corner) and shape (columns, rows)."""
    dx, _, x0, _, dy, y0 = transform
    cols, rows = shape
    return x0 + (np.arange(cols) + 0.5) * dx, y0 + (np.arange(rows) + 0.5) * dy


def station_cells(stations: pd.DataFrame, transform) -> pd.DataFrame:
    """Row and column of the grid cell containing each station."""
    dx, _, x0, _, dy, y0 = transform
    return stations.assign(col=np.floor((stations["lon_deg"] - x0) / dx).astype(int),
                           row=np.floor((stations["lat_deg"] - y0) / dy).astype(int))


def sample(lat, lon, start, end, proj):
    """[(time_ms, eto)] at the gridMET cell containing (lat, lon)."""
    coll = ee.ImageCollection(COLLECTION).filterDate(start, end).select(BAND)
    rows = coll.getRegion(ee.Geometry.Point([lon, lat]), crs=proj).getInfo()
    header = rows[0]
    t, v = header.index("time"), header.index(BAND)
    return [(r[t], r[v]) for r in rows[1:]]


def write_year(path: Path, year: int, values: pd.DataFrame, lons, lats) -> None:
    """One year's file: pet(time, lat, lon) [mm/day], NaN outside the station cells.
    ``values`` has row, col, date, pet."""
    dates = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    cube = np.full((len(dates), len(lats), len(lons)), np.nan, dtype=np.float32)
    v = values[values["date"].dt.year == year]
    cube[dates.get_indexer(v["date"]), v["row"].to_numpy(), v["col"].to_numpy()] = v["pet"].to_numpy()
    ds = xr.Dataset({"pet": (("time", "lat", "lon"), cube, {"units": "mm/day", "long_name":
                     "reference evapotranspiration (gridMET eto, ASCE Penman-Monteith grass)"})},
                    coords={"time": dates, "lat": lats, "lon": lons},
                    attrs={"source": f"Earth Engine {COLLECTION} band {BAND}; values only in station cells"})
    encoding = {"pet": {"zlib": True, "complevel": 4, "_FillValue": np.float32(np.nan),
                        "chunksizes": (len(dates), CHUNK_CELLS, CHUNK_CELLS)}}
    tmp = path.with_name(path.name + ".part")
    ds.to_netcdf(tmp, engine="netcdf4", encoding=encoding)
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stations", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--first-year", required=True, type=int)
    parser.add_argument("--last-year", required=True, type=int)
    parser.add_argument("--project", default="soil-moisture-drydown-au26")
    parser.add_argument("--workers", type=int, default=24)
    args = parser.parse_args()

    ee.Initialize(project=args.project)
    first = ee.ImageCollection(COLLECTION).first().select(BAND)
    proj_info = first.projection().getInfo()
    transform, shape = proj_info["transform"], first.getInfo()["bands"][0]["dimensions"]
    proj = first.projection()
    lons, lats = grid_axes(transform, shape)
    stations = station_cells(read_stations(args.stations), transform)
    start, end = f"{args.first_year}-01-01", f"{args.last_year + 1}-01-01"

    parts, failures = [], []
    with ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(sample, s.lat_deg, s.lon_deg, start, end, proj): s for s in stations.itertuples()}
        for i, future in enumerate(as_completed(futures), 1):
            s = futures[future]
            try:
                rows = future.result()
            except ee.EEException as error:     # recorded and reported; rerun retries the station
                failures.append({"station_id": s.station_id, "error": str(error)[:300]})
                continue
            parts.append(pd.DataFrame({"row": s.row, "col": s.col,
                                       "date": pd.to_datetime([r[0] for r in rows], unit="ms").normalize(),
                                       "pet": pd.to_numeric(pd.Series([r[1] for r in rows]), errors="coerce")}))
            if i % 250 == 0:
                print(f"{i}/{len(stations)} stations sampled", flush=True)
    values = pd.concat(parts, ignore_index=True).drop_duplicates(["row", "col", "date"])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    sums = {}
    for year in range(args.first_year, args.last_year + 1):
        path = args.out_dir / f"{year}_daily_pet.nc"
        write_year(path, year, values, lons, lats)
        sums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"{path.name}: written", flush=True)
    (args.out_dir / "SHA256SUMS").write_text("".join(f"{d}  {n}\n" for n, d in sorted(sums.items())))
    summary = {"source": f"Earth Engine {COLLECTION} band {BAND}", "units": "mm/day",
               "citation": "Abatzoglou, J. T. (2013), Int. J. Climatol. 33, 121-131, doi:10.1002/joc.3413",
               "project": args.project, "years": [args.first_year, args.last_year], "grid_transform": transform,
               "grid_shape_cols_rows": shape, "day_stamp": "06:00 UTC, dated by calendar day",
               "stations_requested": len(stations), "station_cells": int(values[["row", "col"]].drop_duplicates().shape[0]),
               "values": int(values["pet"].notna().sum()), "missing": int(values["pet"].isna().sum()),
               "retrieved_at": datetime.now(timezone.utc).isoformat(), "failures": failures}
    (args.out_dir / "gridmet_pet_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{len(failures)} failed stations; {summary['values']} values, {summary['missing']} missing")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()

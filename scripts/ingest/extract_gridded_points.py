"""Daily SMAP L4 and NLDAS-2 Noah soil moisture at ISMN stations, for comparing products with probes by depth.

Every step runs in this repository's pixi environment, from the repository root. The product
readers are this repository's own (src/sm_drydown/ingest: earthdata, ease2, dmrpp, l4,
l4_constants, nldas). `select` chooses stations, `fetch` reads the products at them, `partial`
builds a points dir from whatever L4 granules are cached so far, and `land-constants` writes the
static SPL4SMLM model constants (porosity, wilting point, ...) at each station's cell:

    OUT=output/gridded_points/2015-2017_apr-oct
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-04-01 --stop 2017-10-31 \
        --out-dir $OUT [--min-days 150] [--nldas-stations 120] [--nldas-networks COSMOS] [--nldas-all-surface] \
        [--months 4-10] [--stations-from OTHER_OUT] [--prepared-dir output/drydown_q_prepared]
    pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir $OUT \
        [--cache-dir output/gridded_points/cache] [--l4-workers 16] [--nldas-workers 8] [--skip-l4] [--skip-nldas] \
        [--nldas-variables SoilM_0_10cm SoilM_40_100cm SWE]
    # while a long fetch runs: a points dir for the days whose L4 granules are all cached so far
    pixi run python scripts/ingest/extract_gridded_points.py partial --out-dir $OUT --partial-dir $OUT/partial \
        [--cache-dir ...]
    pixi run python scripts/ingest/extract_gridded_points.py land-constants --out-dir $OUT \
        [--cache-dir output/smap_l4_land_constants]

    # The full-year 2015-2025 extract (output/gridded_points/2015-2025), exactly as built. NLDAS was fetched
    # in two parts and merged, so its table starts on 2015-01-01; L4 starts on 2015-03-31 (the SMAP record).
    # 1. NLDAS April 2015-2025 (0-10 cm and SWE, every station with a surface probe). This select defines
    #    the 1,210 stations:
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-04-01 --stop 2025-12-31 \
        --out-dir output/gridded_points/2015-04-01_2025-12-31 --nldas-networks COSMOS --nldas-all-surface
    pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir output/gridded_points/2015-04-01_2025-12-31 \
        --skip-l4 --nldas-workers 8
    # 2. NLDAS January-March 2015, same stations:
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-01-01 --stop 2015-03-31 \
        --out-dir output/gridded_points/2015-01-01_2015-03-31 --stations-from output/gridded_points/2015-04-01_2025-12-31
    pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir output/gridded_points/2015-01-01_2015-03-31 \
        --skip-l4 --nldas-variables SoilM_0_10cm SWE
    # 3. The full-year folder: L4, the merged NLDAS table (scripts/ingest/merge_points.py) and the L4 land constants:
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-03-31 --stop 2025-12-31 \
        --out-dir output/gridded_points/2015-2025 --stations-from output/gridded_points/2015-04-01_2025-12-31
    pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir output/gridded_points/2015-2025 \
        --cache-dir output/gridded_points/cache --skip-nldas --l4-workers 16
    pixi run python scripts/ingest/merge_points.py --product nldas --out-dir output/gridded_points/2015-2025 \
        --parts output/gridded_points/2015-01-01_2015-03-31 output/gridded_points/2015-04-01_2025-12-31
    pixi run python scripts/ingest/extract_gridded_points.py land-constants --out-dir output/gridded_points/2015-2025
    # A one-pass select (--start 2015-03-31 --stop 2025-12-31 --nldas-networks COSMOS --nldas-all-surface) gives
    # the same 1,210 stations, but its NLDAS fetch would start on 2015-03-31 and miss January-March 2015.
    # 4. NLDAS rainfall (Rainf, 2015-2025, same stations), in a folder of its own so nldas_daily.csv.gz of the
    #    soil-moisture extract is not replaced; the Giovanni CSVs go to the shared cache:
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-01-01 --stop 2025-12-31 \
        --out-dir output/gridded_points/2015-2025_nldas_rainf --stations-from output/gridded_points/2015-2025
    pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir output/gridded_points/2015-2025_nldas_rainf \
        --cache-dir output/gridded_points/cache --skip-l4 --nldas-variables Rainf --nldas-workers 8

    # The earlier April-October 2015-2017 extract, on the same stations:
    pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-04-01 --stop 2017-10-31 --months 4-10 \
        --out-dir output/gridded_points/2015-2017_apr-oct --stations-from output/gridded_points/2015-2025

Prerequisites: for `select`, output/drydown_q_prepared/{sensors,station_day}.parquet (drydown-q's
prepared tables, copied from s3://gaia/ml4geo_sm_drydown/drydown-q/morgan2025-pet_gridmet/0e8d3040787f/prepared/);
for `fetch` and `land-constants`, network access and an Earthdata Login account: EARTHDATA_TOKEN,
or EARTHDATA_USER/EARTHDATA_PASS, or a urs.earthdata.nasa.gov entry in ~/.netrc, or USER=/PASS=
lines in ~/.earthdata/config (see sm_drydown.ingest.earthdata; credentials are never printed or
written). `partial`, and `fetch` when every granule and Giovanni CSV is already cached, need no
network for the reads themselves (`fetch` still asks CMR which L4 granules exist).
The output/ root can be moved with SM_DRYDOWN_DATA (sm_drydown.utils.paths).

Stations: every station with a sensor holding >= --min-days valid daily values in the window, or
(--stations-from) another out-dir's list, so windows share L4 cells and therefore cached granules.
--months limits the L4 granules read to those calendar months (e.g. 4-10, April-October: 94% of the
post-2015 training events start in those months); NLDAS is not limited.
NLDAS (one Giovanni request per station and variable) is fetched only for --nldas-stations of the
stations with >= 3 sensor depths from <= 0.1 m to >= 0.5 m, chosen round-robin across networks
(seeded, so the choice is reproducible).

Products (UTC days; a day needs >= 6 of 8 L4 3-hourly means, >= 20 of 24 NLDAS hours):
- SMAP L4 SPL4SMGP v008 (DOI 10.5067/T5RUATAQREF8), 9 km EASE-Grid 2.0 cell containing the station:
  sm_surface (0-5 cm) and sm_rootzone (0-100 cm), m3/m3; snow_mass, kg m-2; L4's precipitation
  forcing precipitation_total_surface_flux (kg m-2 s-1), as the daily mean of the 3-hourly means
  times 86400 in l4_precip_mm (mm per UTC day; with 6 or 7 of 8 values it assumes the missing ones
  equal the mean). Read through each granule's DMR++ index as HTTP byte ranges (no HDF5 download).
- NLDAS-2 Noah NLDAS_NOAH0125_H v2.0 (DOI 10.5067/T4OW83T8EXDO), nearest 0.125 deg cell, via
  Harmony's Giovanni time-series service: SoilM_0_10cm, SoilM_40_100cm (kg m-2 divided by layer
  depth in mm, giving m3/m3) and SWE (kg m-2); on request (--nldas-variables Rainf, not fetched by
  default) Rainf, the liquid part of the NLDAS-2 forcing precipitation (kg m-2 per hour), as the UTC-day
  total in nldas_rainf_mm (mm/day; the mean of the >= 20 valid hours times 24).
- SMAP L4 land-model constants SPL4SMLM v008 (DOI 10.5067/PXQIBL2ALDZD), same 9 km cell: porosity
  and wilting point (m3/m3), surface/root-zone/profile layer thickness (m), sand and clay
  fraction, elevation (m), land fraction. Static; one 53 MB file, MD5-checked against CMR.

Outputs in --out-dir: stations.csv and select.json (select); l4_daily.csv.gz, nldas_daily.csv.gz and
fetch_<product>.json (fetch); l4_land_constants.csv and fetch_l4_land_constants.json (land-constants).
Per-granule L4 point values are cached in <cache-dir>/SPL4SMGP_008/points/ and Giovanni CSVs in
<cache-dir>/NLDAS_NOAH0125_H_2.0/ (--cache-dir defaults to <out-dir>/cache); a cached granule is valid
when it holds every requested cell and variable, a Giovanni CSV when its request.json matches the
request and records success, and a rerun reads only what is missing or invalid.
A granule that still fails after 6 attempts is skipped and reported (a day keeps needing >= 6 of 8).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from sm_drydown.ingest import earthdata, l4, l4_constants, nldas
from sm_drydown.utils import paths

L4_VARIABLES = l4.L4_VARIABLES
NLDAS_LAYERS_MM = {"SoilM_0_10cm": 100.0, "SoilM_40_100cm": 600.0}  # 10-40 cm is not offered by Giovanni (HTTP 404)
NLDAS_VARIABLES = (*NLDAS_LAYERS_MM, "SWE")  # the default request
NLDAS_TOTALS = ("Rainf",)  # hourly accumulations, summed per day; requested only by name
BATCH = 64
SURFACE_MAX_M = 0.105  # probe centre depth paired with surface layers (docs/project_summary.md P2)


def select_stations(prepared: Path, start, stop, min_days: int, n_nldas: int, seed: int = 0,
                    nldas_networks: tuple = (), nldas_all_surface: bool = False):
    """Stations with a well-covered sensor in [start, stop]; the NLDAS subset is multi-depth, spread over networks,
    plus every selected station of nldas_networks (e.g. COSMOS, whatever its depths), plus (nldas_all_surface)
    every station with a well-covered sensor centred <= SURFACE_MAX_M, the probes paired with NLDAS 0-10 cm."""
    sensors = pd.read_parquet(prepared / "sensors.parquet")
    day = pd.read_parquet(prepared / "station_day.parquet", columns=["sensor_id", "date", "theta_m3m3"],
                          filters=[("date", ">=", pd.Timestamp(start)), ("date", "<=", pd.Timestamp(stop))])
    valid = day.dropna(subset=["theta_m3m3"]).groupby("sensor_id").size().rename("n_days")
    good = sensors.join(valid, on="sensor_id")
    good = good[good["n_days"] >= min_days]
    st = good.groupby("station_id").agg(network=("network", "first"), lat_deg=("lat_deg", "first"),
                                        lon_deg=("lon_deg", "first"), n_depths=("depth_top_m", "nunique"),
                                        min_depth_m=("depth_top_m", "min"), max_depth_m=("depth_top_m", "max"))
    profile = st[(st.n_depths >= 3) & (st.min_depth_m <= 0.1) & (st.max_depth_m >= 0.5)]
    rng = np.random.default_rng(seed)
    queues = {net: list(rng.permutation(g.index)) for net, g in profile.groupby("network")}
    chosen = []
    while len(chosen) < n_nldas and any(queues.values()):
        for net in sorted(queues):
            if queues[net] and len(chosen) < n_nldas:
                chosen.append(queues[net].pop())
    st["nldas"] = st.index.isin(chosen) | st.network.isin(nldas_networks)
    if nldas_all_surface:
        centre = (good.depth_top_m + good.depth_bottom_m) / 2
        st["nldas"] |= st.index.isin(good.loc[centre <= SURFACE_MAX_M, "station_id"])
    return st.reset_index()


def parse_months(text: str | None) -> list[int]:
    """'4-10' -> [4, ..., 10]; '6,7,8' -> [6, 7, 8]; None -> all twelve."""
    if not text:
        return list(range(1, 13))
    out = []
    for part in str(text).split(","):
        lo, _, hi = part.partition("-")
        out += list(range(int(lo), int(hi or lo) + 1))
    return sorted(set(out))


def cached(path: Path, cells: set) -> bool:
    """A cached granule table is valid when it holds every requested cell and every L4 variable column."""
    return l4.cached(path, cells)


def fetch_l4(cache: Path, stations: pd.DataFrame, start, stop, workers: int, months=None) -> pd.DataFrame:
    """Daily L4 values at each station's containing 9 km cell, from per-granule cached point reads."""
    cell_of = l4.cell_of_stations(stations)
    cells = sorted(set(cell_of.values()))
    folder = l4.points_dir(cache)
    folder.mkdir(parents=True, exist_ok=True)
    items = l4.granules(datetime.fromisoformat(start), datetime.fromisoformat(f"{stop}T23:59:59"))
    keep_months = set(parse_months(months))
    items = [it for it in items if l4.center_time(it.id).month in keep_months]
    todo = [it for it in items if not cached(folder / f"{it.id}.csv", set(cells))]
    print(f"L4: {len(items)} granules, {len(todo)} to read, {len(cells)} cells", flush=True)
    if todo:
        earthdata.token()  # a clear error before any read

    failed = []

    def read_one(item):
        for attempt in range(6):
            try:
                table = l4.read_cells(item.url, cells)
                break
            except Exception as error:  # transient HTTP failures; after the last, skip (a rerun retries it)
                if attempt == 5:
                    print(f"L4: FAILED {item.id}: {error}", flush=True)
                    failed.append(item.id)
                    return
                print(f"L4: retry {item.id}: {error}", flush=True)
                time.sleep(10 * (attempt + 1))
        l4.write_cache(table, folder / f"{item.id}.csv")

    t0 = time.time()
    for k in range(0, len(todo), BATCH):
        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(read_one, todo[k:k + BATCH]))
        done = min(k + BATCH, len(todo))
        print(f"L4: {done}/{len(todo)} granules, {(time.time() - t0) / 60:.1f} min", flush=True)

    if failed:
        print(f"L4: {len(failed)} granules failed after retries; rerun fetch to fill them", flush=True)
    present = [it.id for it in items if (folder / f"{it.id}.csv").exists()]
    return l4_daily_from_cache(folder, present, cell_of)


def l4_daily_from_cache(folder: Path, ids, cell_of: dict) -> pd.DataFrame:
    """Daily means (>= 6 of 8 3-hourly values) at each station's cell from cached per-granule point tables."""
    return l4.daily_from_cache(folder, ids, cell_of)


def fetch_nldas(cache: Path, stations: pd.DataFrame, start, stop, workers: int, months=None,
                variables=NLDAS_VARIABLES) -> pd.DataFrame:
    """Daily NLDAS Noah layer soil moisture (m3/m3), SWE (mm) and, when requested, rainfall (mm/day) at the
    NLDAS subset, via Giovanni."""
    t0, t1 = datetime.fromisoformat(start), datetime.fromisoformat(f"{stop}T23:59:59")
    jobs = [(r.station_id, r.lat_deg, r.lon_deg, v) for r in stations[stations.nldas].itertuples() for v in variables]
    print(f"NLDAS: {len(jobs)} Giovanni requests", flush=True)

    def one(job):
        sid, lat, lon, variable = job
        for attempt in range(4):
            try:
                path = nldas.fetch_site(cache, sid.replace("/", "_"), lat, lon, t0, t1, variable)
                break
            except Exception as error:
                if attempt == 3:
                    print(f"NLDAS: failed {sid} {variable}: {error}", flush=True)
                    return None
                time.sleep(10 * (attempt + 1))
        meta, frame = nldas.read_csv(path)
        unit = meta.get("unit", "").strip()
        if unit != "kg m-2":
            raise ValueError(f"{sid} {variable}: unexpected unit {unit!r}")
        values = frame.set_index("time_utc")["value"]
        if variable in NLDAS_LAYERS_MM:
            values = values / NLDAS_LAYERS_MM[variable]
        out = nldas.daily_total(values) if variable in NLDAS_TOTALS else nldas.daily_mean(values)
        return pd.DataFrame({"station_id": sid, "date": out.index, "variable": variable, "value": out.values})

    frames, done = [], 0
    with ThreadPoolExecutor(workers) as pool:
        for frame in pool.map(one, jobs):
            done += 1
            if frame is not None:
                frames.append(frame)
            if done % 40 == 0:
                print(f"NLDAS: {done}/{len(jobs)}", flush=True)
    long = pd.concat(frames, ignore_index=True)
    wide = long.pivot_table(index=["station_id", "date"], columns="variable", values="value").reset_index()
    return wide.rename(columns={"SoilM_0_10cm": "nldas_sm_0_10", "SoilM_40_100cm": "nldas_sm_40_100",
                                "SWE": "nldas_swe", "Rainf": "nldas_rainf_mm"})


def write_partial(out_dir: Path, partial: Path, meta: dict, stations: pd.DataFrame, cache: Path):
    """Points dir for [start, last day whose 8 granules are all cached]: select.json, stations.csv, l4_daily;
    nldas_daily is copied (or written empty) so the analysis scripts run unchanged."""
    folder = l4.points_dir(cache)
    window = pd.date_range(meta["start"], meta["stop"])
    window = window[window.month.isin(parse_months(meta.get("months")))]
    ids = sorted(p.stem for p in folder.glob("*.csv"))
    days = pd.Series([l4.center_time(g).tz_convert(None).normalize() for g in ids], dtype="datetime64[ns]")
    ids = [g for g, d in zip(ids, days) if d in window]
    days = days[days.isin(window)].reset_index(drop=True)
    per_day = days.value_counts().sort_index()
    full = per_day[per_day == 8].index
    gaps = window[window <= full.max()].difference(full) if len(full) else []
    stop = (gaps[0] - pd.Timedelta(days=1)) if len(gaps) else full.max()
    keep = [g for g, d in zip(ids, days) if d <= stop]
    cell_of = l4.cell_of_stations(stations)
    partial.mkdir(parents=True, exist_ok=True)
    daily = l4_daily_from_cache(folder, keep, cell_of)
    daily.to_csv(partial / "l4_daily.csv.gz", index=False)
    stations.to_csv(partial / "stations.csv", index=False)
    (partial / "select.json").write_text(json.dumps({**meta, "stop": f"{stop:%Y-%m-%d}", "partial_of": str(out_dir)},
                                                    indent=2))
    nldas_path = out_dir / "nldas_daily.csv.gz"
    if nldas_path.exists():
        partial.joinpath("nldas_daily.csv.gz").write_bytes(nldas_path.read_bytes())
    else:
        pd.DataFrame(columns=["station_id", "date", "nldas_sm_0_10", "nldas_sm_40_100", "nldas_swe"]).to_csv(
            partial / "nldas_daily.csv.gz", index=False)
    print(f"partial: {meta['start']} to {stop:%Y-%m-%d}, {len(keep)} granules, {len(daily)} station-days -> {partial}")


def write_land_constants(out_dir: Path, stations: pd.DataFrame, cache: Path):
    """l4_land_constants.csv: SPL4SMLM v008 static constants at each station's 9 km cell, and its provenance."""
    path = l4_constants.fetch(cache)
    cell_of = l4.cell_of_stations(stations)
    table = l4_constants.read_cells(path, sorted(set(cell_of.values())))
    cells = pd.DataFrame([(s, *c) for s, c in cell_of.items()], columns=["station_id", "l4_row", "l4_column"])
    out = cells.merge(table.rename(columns={"row": "l4_row", "column": "l4_column"}), on=["l4_row", "l4_column"])
    out.to_csv(out_dir / "l4_land_constants.csv", index=False)
    provenance = json.loads((cache / l4_constants.PROVENANCE).read_text())
    (out_dir / "fetch_l4_land_constants.json").write_text(json.dumps({
        **provenance, "rows": len(out), "cache_dir": str(cache),
        "units": {col: units for col, units in l4_constants.CONSTANTS.values()}}, indent=2))
    print(f"wrote {out_dir / 'l4_land_constants.csv'} ({len(out)} stations)", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="step", required=True)
    sel = sub.add_parser("select", help="choose stations")
    sel.add_argument("--start", required=True)
    sel.add_argument("--stop", required=True, help="last UTC day, inclusive")
    sel.add_argument("--out-dir", required=True, type=Path)
    sel.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    sel.add_argument("--min-days", type=int, default=150)
    sel.add_argument("--nldas-stations", type=int, default=120)
    sel.add_argument("--nldas-networks", nargs="*", default=[],
                     help="networks whose selected stations all get NLDAS too (e.g. COSMOS)")
    sel.add_argument("--nldas-all-surface", action="store_true",
                     help="also give NLDAS to every station with a sensor centred <= 0.105 m (the NLDAS surface model's probes)")
    sel.add_argument("--months", help="calendar months of L4 granules to read, e.g. 4-10 (default: all)")
    sel.add_argument("--stations-from", type=Path, help="reuse this out-dir's stations.csv instead of selecting")
    fet = sub.add_parser("fetch", help="read L4 and NLDAS at the stations")
    fet.add_argument("--out-dir", required=True, type=Path)
    fet.add_argument("--l4-workers", type=int, default=16)
    fet.add_argument("--nldas-workers", type=int, default=8)
    fet.add_argument("--skip-l4", action="store_true")
    fet.add_argument("--skip-nldas", action="store_true")
    fet.add_argument("--nldas-variables", nargs="*", default=list(NLDAS_VARIABLES), choices=[*NLDAS_VARIABLES, *NLDAS_TOTALS],
                     help="Giovanni variables to request (e.g. SoilM_0_10cm SWE for the surface model only; "
                          "Rainf for rainfall)")
    fet.add_argument("--cache-dir", type=Path, help="default <out-dir>/cache; share one across windows")
    par = sub.add_parser("partial", help="while fetch runs: L4 daily from cached granules up to the last complete day, "
                                         "as a points dir of its own")
    par.add_argument("--out-dir", required=True, type=Path, help="the fetch's --out-dir")
    par.add_argument("--partial-dir", required=True, type=Path)
    par.add_argument("--cache-dir", type=Path, help="default <out-dir>/cache")
    lmc = sub.add_parser("land-constants", help="SMAP L4 land-model constants (SPL4SMLM v008) at each station's cell")
    lmc.add_argument("--out-dir", required=True, type=Path, help="an out-dir holding stations.csv")
    lmc.add_argument("--cache-dir", type=Path, default=paths.L4_LAND_CONSTANTS,
                     help="where the SPL4SMLM file is kept (default output/smap_l4_land_constants)")
    a = p.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)

    if a.step == "select":
        if a.stations_from:
            stations = pd.read_csv(a.stations_from / "stations.csv")
        else:
            stations = select_stations(a.prepared_dir, a.start, a.stop, a.min_days, a.nldas_stations,
                                       nldas_networks=tuple(a.nldas_networks), nldas_all_surface=a.nldas_all_surface)
        stations.to_csv(a.out_dir / "stations.csv", index=False)
        (a.out_dir / "select.json").write_text(json.dumps({
            "start": a.start, "stop": a.stop, "min_days": a.min_days, "stations": len(stations),
            "nldas_networks": a.nldas_networks, "nldas_all_surface": bool(getattr(a, "nldas_all_surface", False)),
            "months": a.months,
            "stations_from": str(a.stations_from) if a.stations_from else None,
            "nldas_stations": int(stations.nldas.sum()), "prepared_dir": str(a.prepared_dir)}, indent=2))
        print(f"{len(stations)} stations, {int(stations.nldas.sum())} for NLDAS")
        return

    stations = pd.read_csv(a.out_dir / "stations.csv")
    if a.step == "land-constants":
        write_land_constants(a.out_dir, stations, a.cache_dir)
        return
    meta = json.loads((a.out_dir / "select.json").read_text())
    cache = a.cache_dir or a.out_dir / "cache"
    if a.step == "partial":
        write_partial(a.out_dir, a.partial_dir, meta, stations, cache)
        return
    for name, skip, fetch, workers, source in (
            ("nldas", a.skip_nldas, fetch_nldas, a.nldas_workers,
             f"NLDAS_NOAH0125_H v2.0 via Giovanni, DOI {nldas.DOI}"),
            ("l4", a.skip_l4, fetch_l4, a.l4_workers, f"SPL4SMGP v008, DOI {l4.DOI}")):
        if skip:
            continue
        extra = {"variables": a.nldas_variables} if name == "nldas" else {}
        table = fetch(cache, stations, meta["start"], meta["stop"], workers, meta.get("months"), **extra)
        table.to_csv(a.out_dir / f"{name}_daily.csv.gz", index=False)
        (a.out_dir / f"fetch_{name}.json").write_text(json.dumps({
            "source": source, "rows": len(table), **extra, "stations": int(table.station_id.nunique()),
            "months": meta.get("months"), "cache_dir": str(cache),
            "retrieved_utc": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2))
        print(f"wrote {a.out_dir / f'{name}_daily.csv.gz'}", flush=True)


if __name__ == "__main__":
    main()

"""Build probe-guided drydown windows (probe vs SMAP L4, own normalized units) for one gridded-points extract.

    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2017_apr-oct \
        [--prepared-dir output/drydown_q_prepared] [--selection config/ismn_conus_sm_temperature.json] \
        [--protocol config/drydown_correction.json] [--out-dir <points-dir>/windows]

Implements the protocol in docs/project_summary.md through src/sm_drydown/prepare/windows.py (rules and parameters
there). Prerequisites: scripts/ingest/extract_gridded_points.py select + fetch for the extract, with L4's
precipitation forcing (l4_precip_mm); drydown-q's prepared sensors/station_day tables (CHIRPS rain,
gridMET PET, MODIS LAI and tree cover, IGBP class, texture); the ISMN selection config, from which
sm_drydown.prepare.stations derives the numeric ISMN station IDs that key config/spatial_partitions.json.

Outputs in --out-dir:
  windows.parquet      one row per probe series x window: ids, layer (surface | rootzone), probe depth,
                       start/end/n_days (UTC days), coverage, rain totals, region, and covariates at
                       day 0 (sand/silt/clay, IGBP class, tree cover %, LAI, 60-day P/PET, window PET sum).
                       network, lat_deg and lon_deg are for reporting and maps only, never model inputs.
  window_days.parquet  one row per window day: t (days since day 0), date, valid, theta (m3/m3) and
                       normalized s of probe and product, and Δs = s(t) - s(0).
  pairs.csv            one row per probe series x L4 layer: normalization constants or why it was dropped.
  manifest.json        protocol parameters used, inputs, counts.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path


from sm_drydown.prepare import stations as S, windows as W
from sm_drydown.utils import paths


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--points-dir", required=True, type=Path)
    p.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    p.add_argument("--selection", type=Path, default=S.SELECTION)
    p.add_argument("--protocol", type=Path, default=W.PROTOCOL)
    p.add_argument("--out-dir", type=Path)
    a = p.parse_args()
    out = a.out_dir or a.points_dir / "windows"
    out.mkdir(parents=True, exist_ok=True)
    proto = W.load_protocol(a.protocol)

    x = W.load_extract(a.points_dir, a.prepared_dir, proto)
    meta, months, l4 = x["meta"], x["meta"].get("months"), x["l4"]
    print(f"{len(x['stations'])} stations, {len(x['sensors'])} sensors, L4 {l4.date.min():%Y-%m-%d} to "
          f"{l4.date.max():%Y-%m-%d}{f' (months {months})' if months else ''}", flush=True)
    probe = W.probe_series(x["day"][["sensor_id", "date", "theta_m3m3"]], x["sensors"], proto)
    windows, days, pairs = W.build(probe, l4, x["chirps"], proto)
    if windows.empty:
        raise SystemExit("no windows")
    ids = S.match_stations(x["sensors"], S.load_selection(a.selection)).set_index("station_id").ismn_station_id
    parts = json.loads((paths.REPO / proto["split"]["partitions"]).read_text())
    windows = W.add_covariates(windows, x, parts, ids)

    windows.to_parquet(out / "windows.parquet", index=False)
    days.to_parquet(out / "window_days.parquet", index=False)
    pairs.to_csv(out / "pairs.csv", index=False)
    counts = {"windows": len(windows), "window_days": len(days), "stations": int(windows.station_id.nunique()),
              "by_layer": windows.groupby("layer").size().to_dict(),
              "stations_by_layer": windows.groupby("layer").station_id.nunique().to_dict(),
              "by_region": {str(k): int(v) for k, v in windows.groupby("region", dropna=False).size().items()}}
    counts["pairs"] = {f"{k[0]}: {k[1]}" if isinstance(k, tuple) else k: int(v)
                       for k, v in pairs.groupby(["layer", "status"]).size().items()}
    (out / "manifest.json").write_text(json.dumps({
        "protocol": proto, "points_dir": str(a.points_dir), "window": [meta["start"], meta["stop"]],
        "months": months, "counts": counts,
        "created": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2, default=str))
    print(json.dumps(counts, indent=1, default=str))
    print(f"median window length {windows.n_days.median():.0f} d; wrote {out}")


if __name__ == "__main__":
    main()

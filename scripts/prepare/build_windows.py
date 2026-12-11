"""Build drydown windows (probe vs SMAP L4 or NLDAS-2 Noah, own normalized units) for one gridded-points extract.

    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2017_apr-oct \
        [--product l4|nldas] [--product-file <another extract's daily table>] \
        [--prepared-dir output/drydown_q_prepared] \
        [--protocol config/drydown_correction.json] [--start 2015-01-01] [--norm-end 2023-12-31] \
        [--window-method probe_decline|product_decline|rain_event] [--antecedent-rain-mm 20 [--antecedent-days 2]] \
        [--rain-source chirps|product [--rain-file <table with the product's rain_column>]] \
        [--rain-start-mm 10] [--rain-end-mm 2] \
        [--out-dir <points-dir>/windows/<product>[_productwin|_rainwin<start>e<end>[_ownrain]][_rain<mm>][_norm<norm-end>]]

    # windows chosen from the product series instead of the probe (under investigation since 2026-12-09;
    # config window.product_decline); the run dir gets a _productwin suffix
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --start 2015-01-01 --window-method product_decline

    # ... and kept only after >= 20 mm of CHIRPS on day -1 or -2 (config window.antecedent_rain; under
    # investigation since 2026-12-09); the run dir gets a _rain20 suffix
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --start 2015-01-01 --window-method product_decline --antecedent-rain-mm 20 [--norm-end 2023-12-31]

    # rain-event windows, not drydown-based: rain alone sets them (day 0 = the day after >= 10 mm, if day 0
    # has < 2 mm; the window ends before the next >= 2 mm or missing day, or after 30 days; config
    # window.rain_event; under investigation since 2026-12-10); the run dir gets a _rainwin10e2 suffix
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --start 2015-01-01 --window-method rain_event

    # ... selected by the product's own rain instead of CHIRPS (L4 l4_precip_mm is in its daily table; NLDAS
    # Rainf is in its own extract); suffix _rainwin10e2_ownrain. Their model rain inputs use the same rain
    # (build_features.py follows this manifest).
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product l4 --window-method rain_event --rain-source product
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --start 2015-01-01 --window-method rain_event --rain-source product \
        --rain-file output/gridded_points/2015-2025_nldas_rainf/nldas_daily.csv.gz

    # v1 rain-event windows (2026-12-10: 20 mm starts and ends a window, CHIRPS)
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --start 2015-01-01 --window-method rain_event --rain-start-mm 20 --rain-end-mm 20 \
        --out-dir output/gridded_points/2015-2025/windows/nldas_rainwin

    # NLDAS windows for the 2015-2017 April-October extract, from the 2015-2025 NLDAS table:
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2017_apr-oct \
        --product nldas --product-file output/gridded_points/2015-2025/nldas_daily.csv.gz

    # temporal check (config split.temporal): normalization from days up to 2023-12-31 only
    pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2025 \
        --product nldas --norm-end 2023-12-31

Implements the protocol in docs/project_summary.md through src/sm_drydown/prepare/windows.py (rules and parameters
there). Product columns and snow mask come from the config's products block; CHIRPS is the only rain
(window selection and covariates) for every product, except rain_event windows built with --rain-source product. With the protocol's probe_decline method the
probe series and candidate windows do not depend on the product, and each product's own masks, coverage
and normalization decide which windows it keeps; with product_decline the candidates come from the
product series, and with rain_event from daily rain alone, CHIRPS or the product's own (the manifest's protocol.window
records which). Prerequisites: scripts/ingest/extract_gridded_points.py
select + fetch for the extract; drydown-q's prepared sensors/station_day tables (CHIRPS rain, gridMET
PET, MODIS LAI and tree cover, IGBP class, sensor texture class for field capacity); the frozen split assignment
(config/split_assignment.csv, config split.assignment), which gives each window's region (station role).

Outputs in --out-dir:
  windows.parquet      one row per probe series x window: ids, product, layer (surface | rootzone; NLDAS
                       surface only), probe depth, start/end/n_days (UTC days), coverage, CHIRPS rain
                       total, region (split role), and covariates at
                       day 0 (IGBP class, tree cover %, LAI, 60-day P/PET, window PET sum; soil fractions come from GLDAS in
                       build_features.py).
                       network, lat_deg and lon_deg are for reporting and maps only, never model inputs.
  window_days.parquet  one row per window day: t (days since day 0), date, valid, theta (m3/m3) and
                       normalized s of probe and product, and Δs = s(t) - s(0).
  pairs.csv            one row per probe series x product layer: normalization constants or why it was dropped.
  manifest.json        protocol parameters used, inputs, counts.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path

import pandas as pd

from sm_drydown.prepare import windows as W
from sm_drydown.utils import paths


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--points-dir", required=True, type=Path)
    p.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    p.add_argument("--protocol", type=Path, default=W.PROTOCOL)
    p.add_argument("--product", default="l4", help="a key of the config's products block (l4, nldas)")
    p.add_argument("--product-file", type=Path, help="default <points-dir>/<products.<product>.file>")
    p.add_argument("--start", help="first date, overriding the extract's select.json start (NLDAS: 2015-01-01)")
    p.add_argument("--norm-end", help="last date (inclusive) of the days that set the normalization percentiles "
                                      "(temporal check; default all days)")
    p.add_argument("--window-method", choices=["probe_decline", "product_decline", "rain_event"],
                   help="default: the protocol's window.method (probe_decline)")
    p.add_argument("--antecedent-rain-mm", type=float,
                   help="keep a window only if CHIRPS >= this on one of the --antecedent-days days before day 0 "
                        "(default: the protocol's window.antecedent_rain.min_mm, off)")
    p.add_argument("--antecedent-days", type=int, help="default: the protocol's window.antecedent_rain.days_before (2)")
    p.add_argument("--rain-source", choices=["chirps", "product"],
                   help="rain_event only: the rain that selects windows (default: the protocol's window.rain_event.source)")
    p.add_argument("--rain-file", type=Path, help="rain_event with --rain-source product: a daily table with the "
                                                  "product's rain_column (default: the product table)")
    p.add_argument("--rain-start-mm", type=float, help="rain_event: default the protocol's window.rain_event.start_mm")
    p.add_argument("--rain-end-mm", type=float, help="rain_event: default the protocol's window.rain_event.end_mm")
    p.add_argument("--out-dir", type=Path)
    a = p.parse_args()
    proto = W.load_protocol(a.protocol)
    if a.product not in proto["products"]:
        raise SystemExit(f"--product must be one of {sorted(proto['products'])}")
    if a.window_method:
        proto["window"]["method"] = a.window_method
    ante = proto["window"].setdefault("antecedent_rain", {})
    if a.antecedent_rain_mm is not None:
        ante["min_mm"] = a.antecedent_rain_mm
    if a.antecedent_days is not None:
        ante["days_before"] = a.antecedent_days
    ev = proto["window"]["rain_event"]
    for key, val in (("source", a.rain_source), ("start_mm", a.rain_start_mm), ("end_mm", a.rain_end_mm)):
        if val is not None:
            ev[key] = val
    is_rain = proto["window"]["method"] == "rain_event"
    if is_rain and ev["source"] == "product" and "rain_column" not in proto["products"][a.product]:
        raise SystemExit(f"products.{a.product} has no rain_column")
    rain_tag = f"_rain{ante['min_mm']:g}" if ante.get("min_mm") is not None else ""
    if rain_tag and ante.get("days_before", 2) != 2:
        rain_tag += f"d{ante['days_before']}"
    method_tag = {"product_decline": "_productwin",
                  "rain_event": f"_rainwin{ev['start_mm']:g}e{ev['end_mm']:g}" + ("_ownrain" if ev["source"] == "product" else "")}
    tag = method_tag.get(proto["window"]["method"], "") + rain_tag + \
        (f"_norm{a.norm_end.replace('-', '')}" if a.norm_end else "")
    out = a.out_dir or a.points_dir / "windows" / f"{a.product}{tag}"
    out.mkdir(parents=True, exist_ok=True)

    x = W.load_extract(a.points_dir, a.prepared_dir, proto, a.product, a.product_file, a.start)
    meta, months, prod = x["meta"], x["meta"].get("months"), x["product"]
    print(f"{len(x['stations'])} stations, {len(x['sensors'])} sensors, {a.product} {prod.date.min():%Y-%m-%d} to "
          f"{prod.date.max():%Y-%m-%d}{f' (months {months})' if months else ''}", flush=True)
    probe = W.probe_series(x["day"][["sensor_id", "date", "theta_m3m3"]], x["sensors"], proto)
    select_rain = W.rain_table(proto, a.product, prod, a.rain_file) if is_rain and ev["source"] == "product" else None
    if select_rain is not None:
        print(f"selection rain: {proto['products'][a.product]['rain_column']} from {a.rain_file or x['product_file']} "
              f"({len(select_rain)} station-days)", flush=True)
    windows, days, pairs = W.build(probe, prod, x["chirps"], proto, a.product, a.norm_end, select_rain)
    if windows.empty:
        raise SystemExit("no windows")
    split = pd.read_csv(paths.REPO / proto["split"]["assignment"])
    windows = W.add_covariates(windows, x, split)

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
        "protocol": proto, "points_dir": str(a.points_dir), "product": a.product,
        "product_file": x["product_file"],
        "rain_file": str(a.rain_file) if select_rain is not None and a.rain_file else None, "window": [a.start or meta["start"], meta["stop"]], "start": a.start or meta["start"], "norm_end": a.norm_end,
        "months": months, "counts": counts,
        "created": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2, default=str))
    print(json.dumps(counts, indent=1, default=str))
    print(f"median window length {windows.n_days.median():.0f} d; wrote {out}")


if __name__ == "__main__":
    main()

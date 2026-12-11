"""Build the window-level model inputs for one product's drydown windows.

    pixi run python scripts/prepare/build_features.py --points-dir output/gridded_points/2015-2017_apr-oct \
        [--product l4|nldas] [--product-file <another extract's daily table>] \
        [--windows-dir <points-dir>/windows/<product>] \
        [--climate output/reference/terraclimate_1991_2020_stations.csv] \
        [--prepared-dir output/drydown_q_prepared] [--protocol config/drydown_correction.json] \
        [--features-config config/features.json] \
        [--gldas-texture output/reference/gldas_texture_stations.csv] [--out <windows-dir>/features.parquet] \
        [--rain-source auto|chirps|product [--rain-file <table with the product's rain_column>]] \
        [--forcing-out <windows-dir>/window_forcing.parquet]

    # the same windows' inputs with the other rain (e.g. to score own-rain models on CHIRPS-selected windows),
    # written beside the default tables
    pixi run python scripts/prepare/build_features.py --points-dir output/gridded_points/2015-2025 --product l4 \
        --windows-dir output/gridded_points/2015-2025/windows/l4_rainwin10e2 --rain-source product \
        --out output/gridded_points/2015-2025/windows/l4_rainwin10e2/features_rain-product.parquet \
        --forcing-out output/gridded_points/2015-2025/windows/l4_rainwin10e2/window_forcing_rain-product.parquet

Rain inputs (antecedent and in-window rain totals, and the daily rain in window_forcing.parquet) come from
the rain that selected the windows (decided 2026-12-10, user): CHIRPS, except for rain-event windows built
with --rain-source product, whose inputs use the product's own rain (L4 l4_precip_mm; NLDAS Noah Rainf from the
rain file their manifest records). --rain-source auto (default) follows the windows' manifest. The columns keep
generic names (rain_prior_<d>d_mm, rain_0_<H>d_mm; day_rain_mm, day_rain_cum_mm; named chirps_* before 2026-12-10);
features_manifest.json records rain_source and rain_file.

Inputs and rules: sm_drydown.prepare.features (allowed inputs per docs/project_summary.md P5 rule 3; the
antecedent windows in config/features.json). Prerequisites: scripts/prepare/build_windows.py for the same
extract and product; the extract's product daily table (or --product-file); drydown-q's prepared tables
(CHIRPS and gridMET PET at the stations); scripts/ingest/fetch_gldas_texture.py for the soil fractions
(required); optionally scripts/ingest/fetch_terraclimate.py for the
climatological aridity index (skipped with a note if its file is absent).

Outputs: features.parquet (one row per window: window_id, series_id, station_id, product, layer, region,
network, cell_id, start, end, weight = 1 / the windows in the same product cell and layer, then the inputs;
for windows built with --window-method product_decline, as their manifest records, also the window_extent
group: window_n_days and window_product_s_end),
features_manifest.json (configs, inputs, column groups, missing-value counts) and, in the windows dir,
window_forcing.parquet (per window day: CHIRPS, PET, their running totals; for L4 root-zone windows the
normalized SWI of the L4 surface series for each config swi_T_days; sm_drydown.prepare.features.window_forcing),
used by the sequence model and the SWI baseline.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path

import pandas as pd

from sm_drydown.prepare import features as F, windows as W
from sm_drydown.utils import paths


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--points-dir", required=True, type=Path)
    p.add_argument("--product", default="l4")
    p.add_argument("--product-file", type=Path)
    p.add_argument("--windows-dir", type=Path)
    p.add_argument("--climate", type=Path, default=paths.DATA_ROOT / "reference" / "terraclimate_1991_2020_stations.csv")
    p.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    p.add_argument("--protocol", type=Path, default=W.PROTOCOL)
    p.add_argument("--features-config", type=Path, default=F.FEATURES_CONFIG)
    p.add_argument("--gldas-texture", type=Path, default=paths.DATA_ROOT / "reference" / "gldas_texture_stations.csv")
    p.add_argument("--out", type=Path)
    p.add_argument("--rain-source", choices=["auto", "chirps", "product"], default="auto",
                   help="rain for the rain inputs; auto: the rain that selected the windows (their manifest)")
    p.add_argument("--forcing-out", type=Path, help="default <windows-dir>/window_forcing.parquet")
    p.add_argument("--rain-file", type=Path, help="with product rain: default the windows' manifest rain_file, "
                                                  "else the product table")
    a = p.parse_args()
    proto, cfg = W.load_protocol(a.protocol), F.load_config(a.features_config)
    wdir = a.windows_dir or a.points_dir / "windows" / a.product
    out = a.out or wdir / "features.parquet"
    if not a.gldas_texture.exists():
        raise SystemExit(f"no GLDAS texture table at {a.gldas_texture}: run scripts/ingest/fetch_gldas_texture.py")

    windows = pd.read_parquet(wdir / "windows.parquet")
    days = pd.read_parquet(wdir / "window_days.parquet")
    pairs = pd.read_csv(wdir / "pairs.csv")
    if windows["product"].iat[0] != a.product:
        raise SystemExit(f"{wdir} holds {windows['product'].iat[0]} windows, not {a.product}")
    built = json.loads((wdir / "manifest.json").read_text()) if (wdir / "manifest.json").exists() else {}
    # the windows' own selection method decides whether the window-extent inputs exist
    proto["window"]["method"] = built.get("protocol", {}).get("window", {}).get("method", "probe_decline")
    x = W.load_extract(a.points_dir, a.prepared_dir, proto, a.product, a.product_file, built.get("start"))
    climate = pd.read_csv(a.climate) if a.climate.exists() else None
    if climate is None:
        print(f"note: no TerraClimate table at {a.climate}; ai_clim left out", flush=True)
    sd = x["station_day"][["station_id", "date", "precip_mm", "pet_mm"]]
    ev = built.get("protocol", {}).get("window", {}).get("rain_event", {})
    rain_source = a.rain_source if a.rain_source != "auto" else (
        ev.get("source", "chirps") if proto["window"]["method"] == "rain_event" else "chirps")
    rain_file = a.rain_file or (Path(built["rain_file"]) if built.get("rain_file") else None)
    if rain_source == "product":
        sd = F.replace_rain(sd, W.rain_table(proto, a.product, x["product"], rain_file))
        print(f"rain inputs: {proto['products'][a.product]['rain_column']} from {rain_file or x['product_file']}",
              flush=True)
    else:
        rain_file = None
    feats = F.build_features(windows, days, pairs, x["product"], sd, proto, cfg, climate, pd.read_csv(a.gldas_texture))
    feats.to_parquet(out, index=False)
    forcing = F.window_forcing(windows, days, sd, x["product"], proto["products"][a.product],
                               cfg.get("swi_T_days", []), built.get("norm_end"))
    forcing_out = a.forcing_out or wdir / "window_forcing.parquet"
    forcing.to_parquet(forcing_out, index=False)

    groups = {g: F.feature_columns(feats, (g,)) for g in F.GROUPS}
    manifest = {"product": a.product, "points_dir": str(a.points_dir), "windows_dir": str(wdir),
                "product_file": x["product_file"],
                "climate": str(a.climate) if climate is not None else None,
                "gldas_texture": str(a.gldas_texture),
                "window_method": proto["window"]["method"], "rain_source": rain_source,
                "rain_column": proto["products"][a.product]["rain_column"] if rain_source == "product" else "CHIRPS precip_mm",
                "rain_file": str(rain_file) if rain_file else None, "features_config": cfg, "rows": len(feats), "window_forcing": str(forcing_out),
                "window_forcing_columns": list(forcing.columns), "stations": int(feats.station_id.nunique()),
                "groups": groups, "missing": {c: int(feats[c].isna().sum()) for c in F.feature_columns(feats)},
                "created": datetime.now().astimezone().isoformat(timespec="seconds")}
    (out.parent / f"{out.stem}_manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    print(f"{len(feats)} windows, {feats.station_id.nunique()} stations, "
          f"{len(F.feature_columns(feats))} inputs; wrote {out}")


if __name__ == "__main__":
    main()

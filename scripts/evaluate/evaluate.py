"""Score one training run's cross-validated Δs(t) predictions against the probe.

    pixi run python scripts/evaluate/evaluate.py --run-dir output/models/2015-2025_l4_rainwin10e2_cv_layer-surface \
        [--refs ...] [--strata aridity season] [--n-boot 1000] [--jobs 8] [--no-tau]

Metrics and conventions: sm_drydown.evaluate.trajectory (cell-equal trajectory RMSE and MAE, D4 and
D_end errors, late-rate error, skill against each reference with paired 95% intervals from resampling
cells and, separately, the 300 km CV blocks, day-level RMSE split into within- and between-cell parts,
and cell / station / window counts per stratum). Default references: the primary references (the
uncorrected product and the pooled climatology, config evaluation block), then global_rescale,
global_rescale_t, boosting, parametric_end_to_end, sequence_lstm and boosting_no_covariates, so every pair of
reported models gets a skill row (e.g. skill of boosting vs global_rescale, and for RQ3 boosting vs
boosting_no_covariates), then the LSTM ablations (LSTM_ABLATIONS: sequence_lstm vs the LSTM without
covariates, without the daily forcing series, and with the daily forcing series as its only covariates);
site_climatology is added in temporal runs. Only references present in the run are used.

Secondary metric (sm_drydown.evaluate.tau, unless --no-tau): τ error, the cell-equal median of τ_model −
τ_probe in days on windows where the probe's exponential fit is valid, for the reported models and the
references (TAU_MODELS present in the run), with cell and block intervals, the probe-valid window count
and the shares of model fits that fail or are not valid.

Product cells come from the run's features table (cell_id); each cell's block is the most common block_id
(split file) of its stations. Strata (default: aridity and season, the RQ2 strata): UNEP aridity class of
the climatological P/PET (TerraClimate 1991-2020, features ai_clim; Humid >= 0.65, Dry subhumid 0.5-0.65,
Semi-arid 0.2-0.5, Arid < 0.2, left-closed; sm_drydown.evaluate.variability.aridity_class, shared with RQ1)
and season of the window start (day 0; DJF, MAM, JJA, SON). In a stratum group, a model's metrics, skill
and τ error are reported only from >= MIN_GROUP_CELLS (10) cells; smaller groups keep their count rows.
Also available with --strata: region (NOAA NCEI climate region of the station, state from the run's split
file, the four eastern regions merged as East; variability.climate_region), network, landcover,
aridity_60d (60-day P/PET bins, as in sm_drydown.evaluate.drydowns), chirps_rain (CHIRPS rain inside the
window), depth (binned 0-3, 4-6, 7-10.5 cm; root-zone profile), month, test_region (the station's held-out
region from the split file's role: Southwest, Southeast, North; stations of other roles are left out of it).

Test regions (a train.py --mode final_test run; scored once, after the final models were reviewed): the
test_region stratum is added to the strata, so "all" is the pooled result over the three regions and each region
is also scored on its own; block intervals resample the test stations' 300 km blocks (split block_id).
Prerequisite: scripts/models/train.py for the run (its manifest names the windows and the split). A run on
random station folds is a development dry run; its scores are not the project's results.

Outputs in --run-dir: window_scores.csv (one row per model x window), metrics.csv (long: model, product,
layer, fold, stratum, metric, weighting, component, value, ci_lo, ci_hi, block_ci_lo, block_ci_hi; the
τ rows included), tau_fits.parquet (one exponential fit per window and series: probe and each τ model),
metrics_manifest.json.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D, tau as TAU, trajectory as T, variability as V
from sm_drydown.prepare import windows as W
from sm_drydown.utils import paths

STRATA = ["aridity", "season"]
ALL_STRATA = [*STRATA, "region", "network", "landcover", "aridity_60d", "chirps_rain", "depth", "month",
              "test_region"]
MIN_GROUP_CELLS = 10   # stratum groups: metrics only from >= 10 cells (as RQ1's groups)
LSTM_ABLATIONS = ["sequence_lstm_no_covariates", "sequence_lstm_no_daily_forcing", "sequence_lstm_daily_forcing_only"]
EXTRA_REFS = ["global_rescale", "global_rescale_t", "boosting", "parametric_end_to_end", "sequence_lstm",
              "boosting_no_covariates", *LSTM_ABLATIONS]
TAU_MODELS = ["uncorrected", "climatology", "global_rescale", "boosting", "boosting_no_covariates",
              "parametric_end_to_end", "sequence_lstm", "sequence_lstm_no_covariates"]
TEST_REGIONS = {"test_region_southwest": "Southwest", "test_region_southeast": "Southeast",
                "test_region_north": "North"}
DEPTH_LABELS = ["0-3 cm", "4-6 cm", "7-10.5 cm"]


def strata_columns(windows: pd.DataFrame) -> pd.DataFrame:
    w = windows.copy()
    w["landcover"] = w.igbp_class.map(D.LANDCOVER).fillna("Other")
    w["aridity_60d"] = pd.cut(w.ai_60d, [-np.inf, 0.5, 1, np.inf], labels=["P/PET < 0.5", "0.5-1", "> 1"]).astype(str)
    w["chirps_rain"] = (pd.cut(w.chirps_window_mm, [-np.inf, 2, 10, np.inf], labels=["< 2 mm", "2-10 mm", "> 10 mm"])
                        .astype(str).replace("nan", np.nan))
    # probe centre depth binned (single-depth levels hold too few cells; ISMN lists a few sensors at 0 cm)
    w["depth"] = np.where(w.layer == "rootzone", "profile 0-1 m",
                          pd.cut(w.depth_m * 100, [-np.inf, 3.5, 6.5, np.inf], labels=DEPTH_LABELS).astype(str))
    w["month"] = w.start.dt.month
    w["season"] = w.month.map(D.SEASONS)
    return w


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--run-dir", required=True, type=Path)
    p.add_argument("--refs", nargs="+", help="skill references (default: the protocol's primary references, "
                                             "uncorrected and climatology, then " + " ".join(EXTRA_REFS) +
                                             ", plus the main oracle, site_climatology, in temporal runs)")
    p.add_argument("--strata", nargs="*", default=STRATA, choices=ALL_STRATA)
    p.add_argument("--n-boot", type=int, default=1000)
    p.add_argument("--jobs", type=int, default=1, help="worker processes for the τ fits")
    p.add_argument("--no-tau", action="store_true", help="skip the τ error (secondary metric)")
    a = p.parse_args()
    run = json.loads((a.run_dir / "manifest.json").read_text())
    proto = W.load_protocol()
    primary = proto["evaluation"]["primary_skill_refs"]
    if not a.refs:
        a.refs = [*primary, *[r for r in EXTRA_REFS if r not in primary]]
        if run.get("mode") == "temporal":
            a.refs.append(proto["split"]["temporal"]["main_oracle"])
    wdir = paths.local_data_path(run["windows_dir"])
    run_features = paths.local_data_path(run["features"])
    windows = strata_columns(pd.read_parquet(wdir / "windows.parquet"))
    fcols = pd.read_parquet(run_features).columns
    cells = pd.read_parquet(run_features, columns=["window_id", "cell_id", *(["ai_clim"] if "ai_clim" in fcols else [])])
    windows = windows.drop(columns=["cell_id", "ai_clim"], errors="ignore").merge(cells, on="window_id", how="left")
    split_path = Path(run.get("split") or "config/split_assignment.csv")
    cell_block = None
    if split_path.exists():
        split = pd.read_csv(split_path).set_index("station_id")
        if "state" in split:
            windows["region"] = windows.station_id.map(split.state).map(V.climate_region)
        if "role" in split:
            windows["test_region"] = windows.station_id.map(split.role).map(TEST_REGIONS)
        if "block_id" in split:
            cell_block = T.cell_blocks(windows.dropna(subset=["cell_id"]), split.block_id)
    if "ai_clim" in windows:
        windows["aridity"] = V.aridity_class(windows.ai_clim)
    days = pd.read_parquet(wdir / "window_days.parquet")
    pred = pd.read_parquet(a.run_dir / "predictions.parquet")
    if run.get("mode") == "final_test" and "test_region" not in a.strata:
        a.strata = [*a.strata, "test_region"]

    scored = T.score_days(pred, days, windows)
    T.window_scores(scored).to_csv(a.run_dir / "window_scores.csv", index=False)
    refs = [r for r in a.refs if r in set(pred.model)]
    strata = [s for s in a.strata if s in windows]
    m = T.summarize(scored, refs, strata, windows, a.n_boot, cell_block, MIN_GROUP_CELLS)
    tau_models = [] if a.no_tau else [x for x in TAU_MODELS if x in set(pred.model)]
    if tau_models:
        taus = TAU.window_taus(pred, days, windows, pd.read_csv(wdir / "pairs.csv"), tau_models, a.jobs)
        taus.to_parquet(a.run_dir / "tau_fits.parquet", index=False)
        m = pd.concat([m, TAU.summarize(TAU.errors(taus), windows, strata, cell_block, a.n_boot, MIN_GROUP_CELLS)], ignore_index=True)
    m.to_csv(a.run_dir / "metrics.csv", index=False)
    (a.run_dir / "metrics_manifest.json").write_text(json.dumps({
        "run": run, "refs": refs, "primary_skill_refs": primary, "strata": a.strata, "min_group_cells": MIN_GROUP_CELLS, "n_boot": a.n_boot, "rows": len(m),
        "tau_models": tau_models, "block_intervals": cell_block is not None,
        "n_blocks": int(cell_block[cell_block.index.isin(set(scored.cell_id))].nunique()) if cell_block is not None else 0,
        "created": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2, default=str))
    head = m[(m.stratum == "all") & (m.weighting.isin(["cell", "none"])) & m.metric.isin(["n_cells", "traj_rmse", *[f"skill_vs_{r}" for r in refs]])]
    print(head.pivot_table(index=["layer", "model"], columns="metric", values="value").round(4).to_string())
    print(f"wrote {a.run_dir / 'metrics.csv'}")


if __name__ == "__main__":
    main()

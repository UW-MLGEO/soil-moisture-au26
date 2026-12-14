"""Drydown timescale error before and after correction in the held-out test regions, in days and as a percentage of
the probe's timescale (report Table tab:testtau).

For each product and series (the uncorrected product, boosting, the LSTM): windows where both the probe's and the
series' exponential fits are valid (tau_fits.parquet of scripts/evaluate/evaluate.py; the models' τ is fitted only
on windows where the probe's fit is valid). Per cell, the median (or mean) of τ_series − τ_probe and of τ_probe;
then across cells, cell-equal:
- median row: median over cells of the cell medians of the difference, in days, and as a percentage of the
  median over cells of the cell medians of τ_probe;
- mean row: the same with means.
Intervals: 95%, the ratio recomputed on each of N_BOOT resamples of cells (cell_lo, cell_hi) and of 300 km blocks
(block_lo, block_hi; a cell's block is the most common block_id of its stations in the split file); fixed seed.
The days match the τ error of evaluate.py's metrics.csv (tau_err_days_valid, cell median).

    pixi run python scripts/evaluate/test_tau_table.py [--out output/reports/2015-2025/test_tau_percent.csv]

Prerequisites: the three final_test run dirs (output/models/2015-2025_*_final_test*) with manifest.json and
tau_fits.parquet, each run's windows.parquet and features.parquet (manifest windows_dir and features), and
config/split_assignment.csv.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.utils import paths

RUNS = [("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_test"),
        ("L4 surface", "2015-2025_l4_rainwin10e2_final_test_layer-surface"),
        ("L4 root zone", "2015-2025_l4_rainwin10e2_final_test_layer-rootzone")]
SERIES = ["uncorrected", "boosting", "sequence_lstm"]
N_BOOT = 1000


def boot(cells: pd.DataFrame, blocks: pd.Series, f, rng: np.random.Generator) -> tuple:
    a = cells.to_numpy()
    by_cell = [f(a[rng.integers(0, len(a), len(a))]) for _ in range(N_BOOT)]
    byb = [cells[blocks == b].to_numpy() for b in blocks.unique()]
    by_block = [f(np.concatenate([byb[i] for i in rng.integers(0, len(byb), len(byb))])) for _ in range(N_BOOT)]
    return (*np.quantile(by_cell, [0.025, 0.975]), *np.quantile(by_block, [0.025, 0.975]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models-dir", type=Path, default=Path("output/models"))
    ap.add_argument("--split", type=Path, default=Path("config/split_assignment.csv"))
    ap.add_argument("--out", type=Path, default=Path("output/reports/2015-2025/test_tau_percent.csv"))
    a = ap.parse_args()
    block_of = pd.read_csv(a.split).set_index("station_id").block_id
    rng = np.random.default_rng(0)
    rows = []
    for lab, run in RUNS:
        d = a.models_dir / run
        man = json.loads((d / "manifest.json").read_text())
        t = pd.read_parquet(d / "tau_fits.parquet").pivot(index="window_id", columns="model", values="tau_days_valid")
        cell = pd.read_parquet(paths.local_data_path(man["features"]), columns=["window_id", "cell_id"])
        sta = pd.read_parquet(paths.local_data_path(man["windows_dir"]) / "windows.parquet",
                              columns=["window_id", "station_id"])
        t = t.join(cell.set_index("window_id")).join(sta.set_index("window_id"))
        t["block"] = t.station_id.map(block_of)
        if t[["cell_id", "block"]].isna().any().any():
            raise SystemExit(f"{run}: windows without a cell or block")
        for s in SERIES:
            x = t[t.probe.notna() & t[s].notna()]
            x = x.assign(diff=x[s] - x.probe)
            g = x.groupby("cell_id")
            blocks = g.block.agg(lambda b: b.mode().iloc[0])
            for stat_name, stat in (("median", np.median), ("mean", np.mean)):
                cells = pd.DataFrame({"diff": g["diff"].agg(stat_name), "probe": g.probe.agg(stat_name)})
                pct = lambda m: 100 * stat(m[:, 0]) / stat(m[:, 1])
                clo, chi, blo, bhi = boot(cells, blocks, pct, rng)
                rows.append({"dataset": lab, "series": s, "stat": stat_name, "diff_days": stat(cells["diff"]),
                             "probe_days": stat(cells.probe), "pct": pct(cells.to_numpy()), "cell_lo": clo,
                             "cell_hi": chi, "block_lo": blo, "block_hi": bhi, "cells": len(cells), "windows": len(x)})
    out = pd.DataFrame(rows)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    out.round(3).to_csv(a.out, index=False)
    pd.set_option("display.width", 200)
    print(out.round(1).to_string(index=False))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

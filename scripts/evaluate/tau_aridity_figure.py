"""Drydown timescale by aridity class in the held-out test regions, for the talk: the cell-equal median (median over
cells of each cell's median) of the exponential drydown timescale τ in days, for the probe, the uncorrected product,
boosting and the LSTM, by UNEP aridity class of the climatological P/PET (Humid >= 0.65, Dry subhumid 0.5-0.65,
Semi-arid 0.2-0.5, Arid < 0.2; sm_drydown.evaluate.variability.aridity_class). Each series uses its own valid fits
(R² >= 0.7) on the windows where the probe's fit is valid (the windows the models' τ is fitted on, tau_fits.parquet
of scripts/evaluate/evaluate.py). One panel per product (NLDAS surface, L4 surface, L4 root zone; shared y-axis).
Drawn in the style of the report's Figure 2 (scripts/evaluate/rq1.py, fig_aridity_season): probe open markers with
dashed lines, the other series filled markers with solid lines; bars are 95% intervals from resampling cells (N_BOOT
resamples, fixed seed), as in Figure 2. Classes with fewer than MIN_CELLS cells are left empty and labelled. Figure 2
is drawn on the development stations; this figure is on the test stations (the only ones with corrections), so its
probe and uncorrected values differ from Figure 2's.

    pixi run python scripts/evaluate/tau_aridity_figure.py [--out output/reports/2015-2025/figures/test_tau_aridity.png]

Prerequisites: the three final_test run dirs (output/models/2015-2025_*_final_test*) with manifest.json and
tau_fits.parquet (scripts/evaluate/evaluate.py without --no-tau), and each run's windows.parquet and features.parquet
(manifest windows_dir and features).
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_skill_figure import DATASETS, MIN_CELLS  # noqa: E402

from sm_drydown.evaluate import variability as V  # noqa: E402
from sm_drydown.utils import maps as M  # noqa: E402
from sm_drydown.utils import paths  # noqa: E402

# (series in tau_fits.parquet, label, colour); boosting and LSTM colours as in scripts/evaluate/test_skill_figure.py
SERIES = [("probe", "Probe", M.INK), ("uncorrected", "Uncorrected product", M.MUTED),
          ("boosting", "Boosting", "#257de0"), ("sequence_lstm", "LSTM", "#f47230")]
CLASSES = [("Humid", "Humid"), ("Dry subhumid", "Dry\nsubhumid"), ("Semi-arid", "Semi-arid"), ("Arid", "Arid")]
OFFSET = 0.12  # horizontal spacing of the series within a class
N_BOOT = 1000


def windows(run_dir: Path) -> pd.DataFrame:
    """One row per probe-valid window: valid τ of each SERIES, cell_id and aridity class."""
    man = json.loads((run_dir / "manifest.json").read_text())
    t = pd.read_parquet(run_dir / "tau_fits.parquet").pivot(index="window_id", columns="model", values="tau_days_valid")
    t = t[t.probe.notna()]
    f = pd.read_parquet(paths.local_data_path(man["features"]), columns=["window_id", "cell_id", "ai_clim"])
    w = pd.read_parquet(paths.local_data_path(man["windows_dir"]) / "windows.parquet", columns=["window_id", "station_id"])
    t = t.join(f.set_index("window_id")).join(w.set_index("window_id"))
    if t[["cell_id", "ai_clim", "station_id"]].isna().any().any():
        raise SystemExit(f"{run_dir}: windows without a cell, P/PET or station")
    t["aridity"] = V.aridity_class(t.ai_clim)
    return t


def summarise(t: pd.DataFrame, series: str, rng: np.random.Generator) -> dict:
    """Cell-equal median of one series' valid τ, its 95% cell-bootstrap interval and its cell count."""
    x = t[t[series].notna()]
    g = x.groupby("cell_id")
    cells = g[series].median()
    if len(cells) < MIN_CELLS:
        return {"value": np.nan, "lo": np.nan, "hi": np.nan, "n_cells": len(cells)}
    v = cells.to_numpy()
    boot = [np.median(v[rng.integers(0, len(v), len(v))]) for _ in range(N_BOOT)]
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return {"value": float(cells.median()), "lo": lo, "hi": hi, "n_cells": len(cells)}


def figure(data: dict) -> plt.Figure:
    """data: dataset label -> {(series, class): summarise() result}."""
    from matplotlib.lines import Line2D
    fig, axes = plt.subplots(1, len(DATASETS), figsize=(8.0, 3.4), sharey=True, facecolor=M.SURFACE)
    for j, (lab, _) in enumerate(DATASETS):
        ax, d = axes[j], data[lab]
        for k, (s, _, color) in enumerate(SERIES):
            ls, fc = ("--", M.SURFACE) if s == "probe" else ("-", color)
            x = np.arange(len(CLASSES)) + OFFSET * (k - (len(SERIES) - 1) / 2)
            g = pd.DataFrame([d[(s, c)] for c, _ in CLASSES])
            ax.plot(x, g.value, color=color, lw=1.1, ls=ls, alpha=0.6, zorder=1)
            ax.vlines(x, g.lo, g.hi, color=color, lw=2.0, zorder=2)
            ax.scatter(x, g.value, s=26, facecolor=fc, edgecolor=color, linewidth=1.3, zorder=3)
        for x, (c, _) in enumerate(CLASSES):
            if all(np.isnan(d[(s, c)]["value"]) for s, _, _ in SERIES):
                ax.text(x, 0.5, f"fewer than\n{MIN_CELLS} cells", transform=ax.get_xaxis_transform(),
                        ha="center", va="center", fontsize=6.5, color=M.MUTED)
        ax.set_facecolor(M.SURFACE)
        ax.grid(axis="y", color="#e4e3dc", linewidth=0.8)   # Figure 2's grid colour
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(M.OUTLINE)
        ax.set_xticks(range(len(CLASSES)), [c for _, c in CLASSES])
        ax.set_xlim(-0.5, len(CLASSES) - 0.5)
        ax.tick_params(colors=M.INK2, labelsize=8)
        ax.set_title(lab, loc="left", fontsize=9, color=M.INK)
    top = max(r["hi"] for d in data.values() for r in d.values() if not np.isnan(r["value"]))
    axes[0].set_ylim(0, 1.04 * top)
    axes[0].set_ylabel("Drydown timescale (days)", fontsize=8.5, color=M.INK)
    hs = [Line2D([], [], marker="o", ls="--" if s == "probe" else "-", color=c,
                 markerfacecolor=M.SURFACE if s == "probe" else c, label=lab) for s, lab, c in SERIES]
    fig.legend(handles=hs, loc="lower center", ncol=4, frameon=False, fontsize=8, labelcolor=M.INK2)
    fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=1.0)
    return fig


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models-dir", type=Path, default=Path("output/models"))
    ap.add_argument("--out", type=Path, default=Path("output/reports/2015-2025/figures/test_tau_aridity.png"))
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    data = {}
    for lab, run in DATASETS:
        t = windows(a.models_dir / run)
        data[lab] = {(s, c): summarise(t[t.aridity == c], s, rng) for s, _, _ in SERIES for c, _ in CLASSES}
        print(lab, "; ".join(f"{c}: " + ", ".join(f"{s} {data[lab][(s, c)]['value']:.1f}" for s, _, _ in SERIES)
                             for c, _ in CLASSES))
    fig = figure(data)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=250, facecolor=M.SURFACE)
    plt.close(fig)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

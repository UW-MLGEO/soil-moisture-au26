"""Train/test composition of the final_test runs (train: every window at the development stations; test: every
window in the three held-out test regions), for the talk and report Appendix B: two PNGs and one table.

- split_climate_season.png: for each product, one bar for the training windows and one for the test windows,
  stacked to 100% by UNEP aridity class of the climatological P/PET (left panel; Humid >= 0.65, Dry subhumid
  0.5-0.65, Semi-arid 0.2-0.5, Arid < 0.2; sm_drydown.evaluate.variability.aridity_class) and by season of day 0
  (right panel). Each segment is labelled with its share of the bar's windows; a segment too narrow for its label
  is labelled just past the end of the bar (classes are ordered so that only the last segment can be that narrow).
- stations_per_cell.png: histogram of the number of product cells holding each number of stations, train and test
  together (no cell holds both), one panel per product, log count axis, each bar labelled with its count.
- split_counts.csv: per product and set, drydown windows, unique stations, unique product cells, and the mean
  and largest number of stations per cell.

    pixi run python scripts/evaluate/split_figures.py [--out-dir output/reports/2015-2025/figures]

Prerequisites: the three final_test run dirs (output/models/2015-2025_*_final_test*, scripts/models/train.py
--mode final_test) with manifest.json and folds.csv, and each run's windows.parquet and features.parquet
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
from evaluate import strata_columns  # noqa: E402  (season of day 0, as in the scored strata)

from sm_drydown.evaluate import variability as V  # noqa: E402
from sm_drydown.utils import maps as M  # noqa: E402
from sm_drydown.utils import paths  # noqa: E402

DATASETS = [("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_test", "surface"),
            ("L4 surface", "2015-2025_l4_rainwin10e2_final_test_layer-surface", "surface"),
            ("L4 root zone", "2015-2025_l4_rainwin10e2_final_test_layer-rootzone", "rootzone")]
SETS = [("train", "Train"), ("test", "Test")]
# (column, panel title, [(level, label, fill, label colour)]); aridity an ordinal blue ramp, wet (dark) to dry
# (light); seasons the reports' categorical slots green, yellow, red, blue (validated adjacent pairs with the dataviz
# palette checker), winter last
PANELS = [("aridity", "Aridity class",
           [("Humid", "Humid", "#0f4a96", M.SURFACE), ("Dry subhumid", "Dry subhumid", "#2370cd", M.SURFACE),
            ("Semi-arid", "Semi-arid", "#519ced", M.INK), ("Arid", "Arid", "#84b9f3", M.INK)]),
          ("season", "Season of day 0",
           [("MAM", "Spring", "#008a17", M.SURFACE), ("JJA", "Summer", "#f2a600", M.INK),
            ("SON", "Autumn", "#ec4647", M.INK), ("DJF", "Winter", "#257de0", M.SURFACE)])]
MIN_INSIDE = 5.0   # % of the bar below which a segment's label goes outside


def load(models_dir: Path) -> pd.DataFrame:
    """One row per window: dataset, set (train / test), station_id, cell_id, aridity, season."""
    out = []
    for lab, run, layer in DATASETS:
        d = models_dir / run
        man = json.loads((d / "manifest.json").read_text())
        w = strata_columns(pd.read_parquet(paths.local_data_path(man["windows_dir"]) / "windows.parquet"))
        f = pd.read_parquet(paths.local_data_path(man["features"]), columns=["window_id", "cell_id", "ai_clim"])
        w = w[w.layer == layer].drop(columns=["cell_id", "ai_clim"], errors="ignore").merge(f, on="window_id")
        w["aridity"] = V.aridity_class(w.ai_clim)
        w["set"] = w.station_id.map(pd.read_csv(d / "folds.csv").set_index("station_id").fold)
        w = w[w.set.isin([s for s, _ in SETS])]
        n = w.set.value_counts()
        if n.get("train", 0) != man["train_windows"] or n.get("test", 0) != man["test_windows"]:
            raise ValueError(f"{run}: window counts {n.to_dict()} differ from the manifest's")
        out.append(w.assign(dataset=lab)[["dataset", "set", "station_id", "cell_id", "aridity", "season"]])
    return pd.concat(out, ignore_index=True)


def composition_figure(w: pd.DataFrame) -> plt.Figure:
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), facecolor=M.SURFACE, sharey=True)
    ys, labels, y = [], [], 0.0
    for i, (lab, _, _) in enumerate(DATASETS):
        y += 0.5 if i else 0
        for s, slab in SETS:
            ys.append((lab, s, y))
            labels.append(slab)
            y += 1
    for ax, (col, title, levels) in zip(axes, PANELS):
        ax.set_facecolor(M.SURFACE)
        for lab, s, y in ys:
            g = w[(w.dataset == lab) & (w.set == s)]
            share = 100 * g[col].value_counts(normalize=True)
            if g[col].isna().any():
                raise ValueError(f"{lab} {s}: windows without a {col} class")
            left = 0.0
            for k, (lev, _, fill, ink) in enumerate(levels):
                p = float(share.get(lev, 0.0))
                ax.barh(y, p, left=left, height=0.78, color=fill, edgecolor=M.SURFACE, linewidth=1.5)
                if p >= MIN_INSIDE:
                    ax.text(left + p / 2, y, f"{p:.0f}%", ha="center", va="center", fontsize=8, color=ink)
                elif p > 0:
                    if k != len(levels) - 1:
                        raise ValueError(f"{lab} {s}: {lev} is {p:.1f}%, too narrow for an inside label")
                    ax.text(101, y, f"{p:.0f}%", ha="left", va="center", fontsize=8, color=M.INK)
                left += p
        ax.set_xlim(0, 100)
        ax.set_xticks([])
        for side in ax.spines.values():
            side.set_visible(False)
        ax.tick_params(length=0, labelsize=8.5, colors=M.INK2)
        ax.set_title(title, fontsize=10, color=M.INK, loc="left", pad=22)
        handles = [plt.Rectangle((0, 0), 1, 1, color=fill) for _, _, fill, _ in levels]
        ax.legend(handles, [l for _, l, _, _ in levels], loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4,
                  frameon=False, fontsize=8, handlelength=1, handleheight=1, columnspacing=1.0, handletextpad=0.4,
                  borderaxespad=0.1)
    axes[0].set_yticks([y for _, _, y in ys], labels)
    axes[0].invert_yaxis()
    for lab in dict.fromkeys(l for l, _, _ in ys):
        yy = np.mean([y for l, _, y in ys if l == lab])
        axes[0].text(-0.09, yy, lab, transform=axes[0].get_yaxis_transform(), ha="right", va="center", fontsize=9,
                     color=M.INK)
    fig.subplots_adjust(left=0.15, right=0.97, top=0.8, bottom=0.04, wspace=0.08)
    return fig


def stations_figure(w: pd.DataFrame) -> plt.Figure:
    counts = {lab: w[w.dataset == lab].groupby("cell_id").station_id.nunique().value_counts().sort_index()
              for lab, _, _ in DATASETS}
    xs = sorted(set().union(*[c.index for c in counts.values()]))
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.0), facecolor=M.SURFACE, sharey=True)
    for ax, (lab, c) in zip(axes, counts.items()):
        ax.set_facecolor(M.SURFACE)
        v = [int(c.get(x, 0)) for x in xs]
        pos = np.arange(len(xs))
        ax.bar(pos, v, width=0.72, color=M.BLUE)
        for p_, n in zip(pos, v):
            if n:
                ax.text(p_, n * 1.15, f"{n:,}", ha="center", va="bottom", fontsize=7, color=M.INK)
        ax.set_yscale("log")
        ax.set_ylim(0.7, 2500)
        ax.set_xticks(pos, [str(x) for x in xs], fontsize=7.5, color=M.INK2)
        ax.tick_params(axis="y", labelsize=7.5, colors=M.INK2, length=2)
        ax.tick_params(axis="x", length=0)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(M.OUTLINE)
        ax.set_title(f"{lab}: {int(c.sum()):,} cells, {w[w.dataset == lab].station_id.nunique():,} stations",
                     fontsize=9, color=M.INK, loc="left")
        ax.set_xlabel("Stations in the cell", fontsize=8, color=M.INK2)
    axes[0].set_ylabel("Cells", fontsize=8, color=M.INK2)
    axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:g}"))
    fig.tight_layout(w_pad=1.0)
    return fig


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--models-dir", type=Path, default=Path("output/models"))
    p.add_argument("--out-dir", type=Path, default=Path("output/reports/2015-2025/figures"))
    a = p.parse_args()
    w = load(a.models_dir)
    if (w.groupby(["dataset", "cell_id"]).set.nunique() > 1).any():
        raise ValueError("a cell holds both train and test stations")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    for name, fig in (("split_climate_season.png", composition_figure(w)), ("stations_per_cell.png", stations_figure(w))):
        fig.savefig(a.out_dir / name, dpi=300, facecolor=M.SURFACE)
        print(f"wrote {a.out_dir / name}")
    rows = []
    for (lab, s), g in w.groupby(["dataset", "set"], sort=False):
        spc = g.groupby("cell_id").station_id.nunique()
        rows.append({"dataset": lab, "set": s, "windows": len(g), "stations": g.station_id.nunique(),
                     "cells": len(spc), "mean_stations_per_cell": round(spc.mean(), 3),
                     "max_stations_per_cell": int(spc.max())})
    counts = pd.DataFrame(rows)
    counts.to_csv(a.out_dir / "split_counts.csv", index=False)
    print(counts.to_string(index=False))
    print(f"wrote {a.out_dir / 'split_counts.csv'}")


if __name__ == "__main__":
    main()

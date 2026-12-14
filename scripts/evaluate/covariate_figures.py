"""RQ3 figures for the talk, from the held-out test regions (pooled, cell-equal), two PNGs:

- covariate_gain.png: per product, the skill of boosting and the LSTM against the uncorrected product without
  covariates (hollow dot) and with them (filled dot), each with its 95% block interval (resampling 300 km blocks).
  The label is the gain from covariates, the skill of each model against the same model without covariates
  (1 - RMSE_model / RMSE_no_covariates) with its block interval, as in the report's RQ3 table. It is measured
  directly, so it need not equal the gap between the two dots.
- covariate_importance.png: grouped permutation importance, the relative rise in cell-equal trajectory RMSE when one
  group of window-level inputs is shuffled across the test windows (mean of three repeats), as a heatmap of input
  group by product and model. Values below zero are drawn at the light end of the scale and labelled.

    pixi run python scripts/evaluate/covariate_figures.py [--out-dir output/reports/2015-2025/figures]

Prerequisites: metrics.csv and importance_summary.csv in the three final_test run dirs
(output/models/2015-2025_*_final_test*, written by scripts/evaluate/evaluate.py and scripts/evaluate/interpret.py).
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from sm_drydown.utils import maps as M

DATASETS = [("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_test"),
            ("L4 surface", "2015-2025_l4_rainwin10e2_final_test_layer-surface"),
            ("L4 root zone", "2015-2025_l4_rainwin10e2_final_test_layer-rootzone")]
# (model, its no-covariates ablation, label, colour); colours as in scripts/evaluate/test_skill_figure.py
MODELS = [("boosting", "boosting_no_covariates", "Boosting", "#257de0"),
          ("sequence_lstm", "sequence_lstm_no_covariates", "LSTM", "#f47230")]
GROUPS = [("product", "Product trajectory"), ("rain_antecedent", "Rain before the window"),
          ("rain_window", "Rain in the window"), ("pet", "Reference ET"), ("aridity", "Aridity"),
          ("vegetation", "Vegetation"), ("climate_vegetation", "Aridity + vegetation"), ("soil", "Soil")]
CMAP = LinearSegmentedColormap.from_list("blue0", [M.SURFACE] + M.RAMP)


def skill(m: pd.DataFrame, model: str, ref: str) -> pd.Series:
    q = m[(m.model == model) & (m.metric == f"skill_vs_{ref}") & (m.fold == "all") & (m.stratum == "all")
          & (m.weighting == "cell") & (m.component == "overall")]
    if len(q) != 1:
        raise ValueError(f"expected one pooled row for {model} skill_vs_{ref}, found {len(q)}")
    return q.iloc[0]


def num(x: float, d: int = 3) -> str:
    """x to d decimals, with a minus sign and no negative zero."""
    t = f"{x:.{d}f}"
    return t.lstrip("-") if float(t) == 0 else t.replace("-", "\u2212")


def style(ax):
    ax.set_facecolor(M.SURFACE)
    ax.tick_params(labelsize=8, colors=M.INK2, length=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(M.OUTLINE)


def gain_figure(rows: list) -> plt.Figure:
    """rows: (dataset label, model label, colour, no-cov skill row, with-cov skill row, gain row), top to bottom."""
    fig, ax = plt.subplots(figsize=(5.6, 3.4), facecolor=M.SURFACE)
    style(ax)
    ys, ticks, y = [], [], 0.0
    for i, r in enumerate(rows):
        if i and r[0] != rows[i - 1][0]:
            y += 0.6   # gap between products
        ys.append(y)
        y += 1.0
    for y, (_, mlab, color, nc, wc, g) in zip(ys, rows):
        for r, filled, dy in ((nc, False, 0.12), (wc, True, -0.12)):
            ax.plot([r.block_ci_lo, r.block_ci_hi], [y + dy, y + dy], color=color, lw=1.2, alpha=0.55,
                    solid_capstyle="round")
            ax.plot(r.value, y + dy, "o", ms=6.5, color=color, mfc=color if filled else M.SURFACE, mew=1.6,
                    zorder=3)
        ax.annotate("", xy=(wc.value, y - 0.12), xytext=(nc.value, y + 0.12),
                    arrowprops=dict(arrowstyle="-|>", color=M.INK2, lw=0.9, shrinkA=4, shrinkB=4))
        ax.text(1.01, y, f"+{g.value:.3f} [{num(g.block_ci_lo)}, {num(g.block_ci_hi)}]", transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=7.5, color=M.INK)
        ticks.append(mlab)
    ax.set_yticks(ys, ticks)
    ax.invert_yaxis()
    for lab in dict.fromkeys(r[0] for r in rows):   # product labels, left of the model ticks
        yy = [y for y, r in zip(ys, rows) if r[0] == lab]
        ax.text(-0.2, np.mean(yy), lab, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=8.5,
                color=M.INK)
    ax.axvline(0, color=M.OUTLINE, lw=0.8, zorder=0)
    ax.set_xlabel("Skill against the uncorrected product", fontsize=8.5, color=M.INK2)
    ax.text(1.01, 1.0, "Gain from covariates\n[95% block interval]", transform=ax.transAxes, ha="left",
            va="bottom", fontsize=7.5, color=M.INK2)
    h = [plt.Line2D([], [], ls="", marker="o", ms=6.5, color=M.INK2, mfc=M.SURFACE, mew=1.6),
         plt.Line2D([], [], ls="", marker="o", ms=6.5, color=M.INK2)]
    fig.legend(h, ["Without covariates", "With covariates"], loc="upper left", bbox_to_anchor=(0.01, 0.99), ncol=2, columnspacing=0.8, handletextpad=0.1,
              frameon=False, fontsize=8)
    fig.subplots_adjust(left=0.33, right=0.74, top=0.9, bottom=0.14)
    return fig


def importance_figure(imp: np.ndarray, cols: list) -> plt.Figure:
    """imp: groups x columns of relative RMSE rise (fraction); cols: (dataset label, model label)."""
    fig, ax = plt.subplots(figsize=(5.6, 3.4), facecolor=M.SURFACE)
    vmax = np.nanmax(imp)
    ax.imshow(np.clip(imp, 0, None), cmap=CMAP, vmin=0, vmax=vmax, aspect="auto")
    for i in range(imp.shape[0]):
        for j in range(imp.shape[1]):
            v = imp[i, j]
            ax.text(j, i, f"{num(100 * v, 1)}%", ha="center", va="center", fontsize=7.5,
                    color=M.SURFACE if v > 0.5 * vmax else M.INK)
    ax.set_yticks(range(len(GROUPS)), [g for _, g in GROUPS], fontsize=8, color=M.INK)
    ax.set_xticks(range(len(cols)), [m for _, m in cols], fontsize=8, color=M.INK2)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for j in range(0, len(cols), 2):   # product headers above each pair of model columns
        ax.text(j + 0.5, -1.25, cols[j][0], ha="center", va="bottom", fontsize=8.5, color=M.INK)
    for j in range(2, len(cols), 2):
        ax.axvline(j - 0.5, color=M.SURFACE, lw=3)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_xlim(-0.5, len(cols) - 0.5)
    ax.set_ylim(len(GROUPS) - 0.5, -0.5)
    fig.text(0.5, 0.02, "Rise in trajectory RMSE when the group is shuffled", ha="center", fontsize=8, color=M.INK2)
    fig.subplots_adjust(left=0.27, right=0.98, top=0.84, bottom=0.08)
    return fig


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--models-dir", type=Path, default=Path("output/models"))
    p.add_argument("--out-dir", type=Path, default=Path("output/reports/2015-2025/figures"))
    a = p.parse_args()
    rows, cols, imp = [], [], []
    for lab, run in DATASETS:
        d = a.models_dir / run
        m = pd.read_csv(d / "metrics.csv")
        s = pd.read_csv(d / "importance_summary.csv").set_index(["model", "group"]).relative_rise
        for model, abl, mlab, color in MODELS:
            rows.append((lab, mlab, color, skill(m, abl, "uncorrected"), skill(m, model, "uncorrected"),
                         skill(m, model, abl)))
            cols.append((lab, mlab))
            imp.append([s.get((model, g), np.nan) for g, _ in GROUPS])
            print(f"{lab} {mlab}: gain {rows[-1][5].value:.3f}, importance "
                  + ", ".join(f"{g} {100 * v:.1f}%" for (g, _), v in zip(GROUPS, imp[-1])))
    a.out_dir.mkdir(parents=True, exist_ok=True)
    for name, fig in (("covariate_gain.png", gain_figure(rows)),
                      ("covariate_importance.png", importance_figure(np.array(imp).T, cols))):
        fig.savefig(a.out_dir / name, dpi=200, facecolor=M.SURFACE)
        print(f"wrote {a.out_dir / name}")


if __name__ == "__main__":
    main()

"""Test-region skill breakdown figure for the paper: skill of boosting and the LSTM against the uncorrected product in
the held-out test regions, pooled and by test region, UNEP aridity class and season of day 0. Columns: NLDAS surface,
L4 surface, L4 root zone (shared x-axis); rows: the groups. Dots are cell-equal skill, bars 95% intervals from resampling 300 km blocks
(the block_ci columns of metrics.csv). Groups with fewer than MIN_CELLS cells are left empty and labelled. No title or
footnote (the caption carries them).

    pixi run python scripts/evaluate/test_skill_figure.py \
        [--out output/reports/2015-2025/figures/paper/test_skill_groups.png]

Prerequisites: metrics.csv in the three final_test run dirs (output/models/2015-2025_*_final_test*, written by
scripts/evaluate/evaluate.py with the test_region stratum; rows fold "all", weighting "cell", component "overall").
The same numbers are tabulated in docs/test_results.md (scripts/evaluate/test_summary.py).
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from sm_drydown.utils import maps as M

DATASETS = [("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_test"),
            ("L4 surface", "2015-2025_l4_rainwin10e2_final_test_layer-surface"),
            ("L4 root zone", "2015-2025_l4_rainwin10e2_final_test_layer-rootzone")]
# first two slots of the reports' categorical palette (validated with the dataviz palette checker), as in
# scripts/evaluate/learning_curve_figure.py
MODELS = [("boosting", "Boosting", "#257de0"), ("sequence_lstm", "LSTM", "#f47230")]
# (stratum in metrics.csv, label); None starts a new block
GROUPS = [("all", "All test regions"), None,
          ("test_region=Southwest", "Southwest"), ("test_region=Southeast", "Southeast"),
          ("test_region=North", "North"), None,
          ("aridity=Humid", "Humid"), ("aridity=Dry subhumid", "Dry subhumid"),
          ("aridity=Semi-arid", "Semi-arid"), ("aridity=Arid", "Arid"), None,
          ("season=DJF", "Winter (DJF)"), ("season=MAM", "Spring (MAM)"),
          ("season=JJA", "Summer (JJA)"), ("season=SON", "Autumn (SON)")]
MIN_CELLS = 10
GAP = 0.6  # extra space between blocks
OFFSET = 0.17  # vertical offset of the two models within a group


def rows(metrics: pd.DataFrame) -> pd.DataFrame:
    """Skill vs uncorrected (cell-equal, block CI) and n_cells per model and stratum."""
    m = metrics[(metrics.fold == "all") & (metrics.component == "overall")]
    sk = m[(m.metric == "skill_vs_uncorrected") & (m.weighting == "cell")]
    sk = sk.set_index(["model", "stratum"])[["value", "block_ci_lo", "block_ci_hi"]]
    n = m[m.metric == "n_cells"].set_index(["model", "stratum"])["value"].rename("n_cells")
    return sk.join(n, how="outer")


def positions():
    """y position of each group (top to bottom) and the y of the separators between blocks."""
    ys, seps, y = [], [], 0.0
    for g in GROUPS:
        if g is None:
            seps.append(y + 0.5 - GAP / 2)
            y -= GAP
            continue
        ys.append((g, y))
        y -= 1
    return ys, seps


def figure(data: dict) -> plt.Figure:
    """data: dataset label -> rows() of its metrics.csv."""
    ys, seps = positions()
    fig, axes = plt.subplots(1, len(DATASETS), figsize=(6.5, 4.4), sharey=True, sharex=True, facecolor=M.SURFACE)
    for j, (lab, _) in enumerate(DATASETS):
        ax, d = axes[j], data[lab]
        for (stratum, glab), y in ys:
            for k, (m, mlab, color) in enumerate(MODELS):
                yy = y + OFFSET * (1 - 2 * k)
                if (m, stratum) not in d.index:
                    raise SystemExit(f"{lab}: no {m} row for {stratum} in metrics.csv")
                r = d.loc[(m, stratum)]
                if pd.isna(r.value) or r.n_cells < MIN_CELLS:
                    if k == 0:
                        ax.text(0.0, y, f" fewer than {MIN_CELLS} cells", va="center", ha="left", fontsize=6.5,
                                color=M.MUTED)
                    continue
                ax.plot([r.block_ci_lo, r.block_ci_hi], [yy, yy], color=color, linewidth=1.4,
                        solid_capstyle="round")
                ax.plot([r.value], [yy], "o", ms=4.5, mfc=color, mec=M.SURFACE, mew=0.8, zorder=3,
                        label=mlab if (j == 0 and stratum == "all") else None)
        for s in seps:
            ax.axhline(s, color=M.OUTLINE, linewidth=0.6)
        ax.axvline(0, color=M.INK2, linewidth=0.8, zorder=1)
        ax.set_facecolor(M.SURFACE)
        ax.grid(axis="x", color=M.OUTLINE, linewidth=0.5, alpha=0.6)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(M.OUTLINE)
        ax.tick_params(colors=M.INK2, labelsize=7.5, length=0, axis="y")
        ax.tick_params(colors=M.INK2, labelsize=7.5, axis="x")
        ax.set_title(lab, fontsize=9, color=M.INK)
        ax.set_xlabel("Skill vs uncorrected", fontsize=8, color=M.INK2)
    axes[0].set_yticks([y for _, y in ys], [g[1] for g, _ in ys])
    axes[0].set_ylim(ys[-1][1] - 0.6, ys[0][1] + 0.6)
    h, labs = axes[0].get_legend_handles_labels()
    fig.legend(h, labs, loc="lower center", ncol=2, frameon=False, fontsize=8, labelcolor=M.INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=1.0)
    return fig


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models-dir", type=Path, default=Path("output/models"))
    ap.add_argument("--out", type=Path, default=Path("output/reports/2015-2025/figures/paper/test_skill_groups.png"))
    a = ap.parse_args()
    data = {lab: rows(pd.read_csv(a.models_dir / d / "metrics.csv")) for lab, d in DATASETS}
    fig = figure(data)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=300, facecolor=M.SURFACE)
    plt.close(fig)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

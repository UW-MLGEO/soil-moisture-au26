"""Learning-curve figure for the paper: the final MLP and LSTM settings trained on each of the 5 CV folds, training
and held-out loss after every epoch. Rows: End-to-end MLP, LSTM; columns: NLDAS surface, L4 surface, L4 root zone.
Each line is the mean over the 5 folds, with a light band for the range over folds; the open circle marks the epoch
with the lowest mean held-out loss. The panels of a column share the y-axis, so the MLP and the LSTM of a dataset
compare directly; loss levels compare within a dataset only. No title or footnote (the caption carries them).

    pixi run python scripts/evaluate/learning_curve_figure.py \
        [--out output/reports/2015-2025/figures/paper/learning_curves.png]

Prerequisites: learning_curves.csv in the three final run dirs (output/models/2015-2025_*_final_fit*, written by
scripts/evaluate/learning_curves.py; columns model, fold, epoch, train_loss, valid_loss). No test-region data.

Loss: the models' training loss, the day-weighted mean squared error of the daily change Δs on scored days
(normalized units, squared). Training loss: on the fold's training windows; held-out loss: on the held-out fold's
windows (CV stations only; the buffer stations are excluded). The epoch with the lowest held-out loss here is that of
the fold-mean curve; docs/final_tuning.md §4 gives the median over folds of each fold's lowest epoch instead.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from sm_drydown.utils import maps as M

DATASETS = [("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_fit"),
            ("L4 surface", "2015-2025_l4_rainwin10e2_final_fit_layer-surface"),
            ("L4 root zone", "2015-2025_l4_rainwin10e2_final_fit_layer-rootzone")]
MODELS = [("parametric_end_to_end", "End-to-end MLP"), ("sequence_lstm", "LSTM")]
# first two slots of the reports' categorical palette (validated with the dataviz palette checker)
SERIES = [("train_loss", "Training", "#257de0"), ("valid_loss", "Held-out", "#f47230")]


def summary(c: pd.DataFrame) -> pd.DataFrame:
    """Per epoch: mean, min and max over folds of the training and held-out loss."""
    g = c.groupby("epoch")[["train_loss", "valid_loss"]]
    return pd.concat({"mean": g.mean(), "lo": g.min(), "hi": g.max()}, axis=1)


def figure(curves: dict) -> plt.Figure:
    """curves: dataset label -> learning_curves.csv rows of that dataset."""
    fig, axes = plt.subplots(len(MODELS), len(DATASETS), figsize=(10, 5.6), sharey="col", facecolor=M.SURFACE)
    for j, (lab, _) in enumerate(DATASETS):
        for i, (m, mlab) in enumerate(MODELS):
            ax = axes[i, j]
            c = curves[lab]
            c = c[c.model == m]
            if c.empty:
                raise SystemExit(f"{lab}: no {m} rows in learning_curves.csv")
            s = summary(c)
            for col, name, color in SERIES:
                ax.fill_between(s.index, s["lo", col], s["hi", col], color=color, alpha=0.18, linewidth=0)
                ax.plot(s.index, s["mean", col], color=color, linewidth=1.6, label=f"{name} loss (mean of 5 folds)")
            best = s["mean", "valid_loss"].idxmin()
            ax.plot([best], [s.loc[best, ("mean", "valid_loss")]], "o", ms=7, mfc=M.SURFACE, mec=M.INK,
                    mew=1.4, zorder=4, clip_on=False, label="Lowest held-out loss (mean of 5 folds)")
            ax.text(0.98, 0.96, f"lowest held-out: epoch {best}", transform=ax.transAxes, ha="right", va="top",
                    fontsize=8, color=M.INK2)
            ax.set_facecolor(M.SURFACE)
            ax.grid(color=M.OUTLINE, linewidth=0.5, alpha=0.6)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            for sp in ("left", "bottom"):
                ax.spines[sp].set_color(M.OUTLINE)
            ax.tick_params(colors=M.INK2, labelsize=8)
            ax.set_xlim(1, int(c.epoch.max()))
            if i == 0:
                ax.set_title(lab, fontsize=10, color=M.INK)
            if i == len(MODELS) - 1:
                ax.set_xlabel("Epoch", fontsize=9, color=M.INK2)
            if j == 0:
                ax.set_ylabel(f"{mlab}\nloss (normalized units²)", fontsize=9, color=M.INK2)
    h, lab = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, frameon=False, fontsize=8.5, labelcolor=M.INK2)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models-dir", type=Path, default=Path("output/models"))
    ap.add_argument("--out", type=Path, default=Path("output/reports/2015-2025/figures/paper/learning_curves.png"))
    a = ap.parse_args()
    curves = {lab: pd.read_csv(a.models_dir / d / "learning_curves.csv") for lab, d in DATASETS}
    fig = figure(curves)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=300, facecolor=M.SURFACE)
    plt.close(fig)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

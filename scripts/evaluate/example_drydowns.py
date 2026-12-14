"""Example corrected drydowns for the talk: nine held-out L4 surface test windows where the LSTM's correction lands
close to the probe although the uncorrected product is far from it. A window qualifies if the LSTM's trajectory
RMSE (RMSE of its Δs(t) against the probe's on the window's scored days, in normalized units) is at or below the
LOW_Q quantile of the LSTM's RMSE over all test windows; among those, the windows with the largest uncorrected
trajectory RMSE are taken, one per station and one per start date (neighbouring stations share a storm). With
--failures, the counterpart: windows whose LSTM RMSE is at or above the HIGH_Q quantile (corrections that stay far
from the probe), again those with the largest uncorrected RMSE. Each panel shows the probe's Δs(t), the uncorrected
product's and the LSTM's on the scored days (valid, t >= 1, with day 0 at 0), titled with the station's land cover (the window's MODIS
IGBP class, grouped as in sm_drydown.evaluate.drydowns.LANDCOVER; for a window in a year without a class, the
station's most common class in its other windows), test region and season of day 0, and the two RMSEs (uncorrected →
LSTM).

Windows are ranked as windows, not cells, among test windows with at least MIN_DAYS scored days (so each curve
is readable).

    pixi run python scripts/evaluate/example_drydowns.py [--out output/reports/2015-2025/figures/example_drydowns.png]
    pixi run python scripts/evaluate/example_drydowns.py --failures \
        [--out output/reports/2015-2025/figures/example_drydowns_failures.png]

Prerequisites: the L4 surface final_test run dir (output/models/2015-2025_l4_rainwin10e2_final_test_layer-surface)
with predictions.parquet and window_scores.csv (scripts/evaluate/evaluate.py), its split file (manifest split), and
the windows.parquet and window_days.parquet of its windows_dir (manifest.json).
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D
from sm_drydown.utils import maps as M
from sm_drydown.utils import paths

RUN = "2015-2025_l4_rainwin10e2_final_test_layer-surface"
MODEL = "sequence_lstm"
N_PICKS, NCOL = 9, 3
LOW_Q = 0.25   # LSTM RMSE at or below this quantile of all test windows counts as a low-RMSE correction
HIGH_Q = 0.75  # and at or above this one as a high-RMSE correction (--failures)
MIN_DAYS = 7
# series: (name in the data, legend label, colour, line style); LSTM orange as in the report figures
SERIES = [("probe", "Probe", M.INK, "-"), ("uncorrected", "Uncorrected product", M.MUTED, "--"),
          (MODEL, "LSTM correction", "#f47230", "-")]
SEASON_NAME = {"DJF": "Winter", "MAM": "Spring", "JJA": "Summer", "SON": "Autumn"}
TEST_REGIONS = {"test_region_southwest": "Southwest", "test_region_southeast": "Southeast",
                "test_region_north": "North"}


def pick_windows(scores: pd.DataFrame, meta: pd.DataFrame, failures: bool = False) -> pd.DataFrame:
    """N_PICKS windows (index window_id; columns lstm, uncorrected RMSE), one per station and per start date, largest
    uncorrected RMSE first, among windows whose LSTM RMSE is at or below the LOW_Q quantile (failures: at or above
    the HIGH_Q quantile)."""
    s = scores[scores.model.isin([MODEL, "uncorrected"]) & (scores.n_scored >= MIN_DAYS)]
    s = s.pivot(index="window_id", columns="model", values="traj_rmse").dropna().rename(columns={MODEL: "lstm"})
    q = HIGH_Q if failures else LOW_Q
    cut = s.lstm.quantile(q)
    pool = s[s.lstm >= cut if failures else s.lstm <= cut].join(meta[["station_id", "start"]])
    n_pool = len(pool)
    pool = pool.sort_values("uncorrected", ascending=False).drop_duplicates("station_id").drop_duplicates("start")
    picks = pool.head(N_PICKS)
    unc_rank = s.uncorrected.rank(pct=True)
    print(f"LSTM RMSE cut (q={q}): {cut:.3f}; pool {n_pool} of {len(s)} windows; picks' uncorrected RMSE "
          f"percentile among all windows: {', '.join(f'{100 * unc_rank[w]:.0f}' for w in picks.index)}")
    return picks


def curves(run_dir: Path, wids: list[str]) -> dict[str, pd.DataFrame]:
    """window_id -> table of t and the three SERIES on scored days, with day 0 at 0."""
    run = json.loads((run_dir / "manifest.json").read_text())
    days = pd.read_parquet(paths.local_data_path(run["windows_dir"]) / "window_days.parquet",
                           columns=["window_id", "t", "valid", "probe_ds"])
    days = days[days.window_id.isin(wids) & days.valid & (days.t >= 1)]
    pred = pd.read_parquet(run_dir / "predictions.parquet")
    pred = pred[pred.window_id.isin(wids) & pred.model.isin([MODEL, "uncorrected"])]
    wide = pred.pivot_table(index=["window_id", "t"], columns="model", values="ds_hat").reset_index()
    tab = days.merge(wide, on=["window_id", "t"], how="inner").rename(columns={"probe_ds": "probe"})
    zero = pd.DataFrame({"t": [0], "probe": [0.0], "uncorrected": [0.0], MODEL: [0.0]})
    return {w: pd.concat([zero, g.drop(columns=["window_id", "valid"])]).sort_values("t") for w, g in tab.groupby("window_id")}


def figure(picks: pd.DataFrame, labels: dict, tabs: dict) -> plt.Figure:
    """picks: pick_windows() result; labels: window_id -> panel label; tabs: curves() result."""
    nrow = int(np.ceil(len(picks) / NCOL))
    fig, axes = plt.subplots(nrow, NCOL, figsize=(6.6, 5.6), facecolor=M.SURFACE, squeeze=False)
    for ax, (wid, r) in zip(axes.flat, picks.iterrows()):
        tab = tabs[wid]
        for name, slab, color, ls in SERIES:
            ax.plot(tab.t, tab[name], color=color, ls=ls, lw=1.6 if name != "uncorrected" else 1.3, label=slab)
        ax.axhline(0, color=M.OUTLINE, lw=0.6, zorder=0)
        ax.set_facecolor(M.SURFACE)
        ax.tick_params(labelsize=7, colors=M.INK2, length=2)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(M.OUTLINE)
        ax.set_title(f"{labels[wid]}\nRMSE {r.uncorrected:.2f} → {r.lstm:.2f}", fontsize=7.5, color=M.INK, pad=3,
                     linespacing=1.3)
    for ax in axes.flat[len(picks):]:
        ax.set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Δs", fontsize=8.5, color=M.INK)
    for ax in axes[-1, :]:
        ax.set_xlabel("Days since rain", fontsize=8, color=M.INK2)
    handles, labs = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labs, loc="lower center", ncol=3, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.045, 1, 1), h_pad=0.9, w_pad=0.8)
    return fig


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--models-dir", type=Path, default=Path("output/models"))
    p.add_argument("--failures", action="store_true", help="high-RMSE corrections instead of low-RMSE ones")
    p.add_argument("--out", type=Path, help="default: output/reports/2015-2025/figures/example_drydowns.png "
                                              "(example_drydowns_failures.png with --failures)")
    a = p.parse_args()
    a.out = a.out or Path("output/reports/2015-2025/figures") / (
        "example_drydowns_failures.png" if a.failures else "example_drydowns.png")
    run_dir = a.models_dir / RUN
    man = json.loads((run_dir / "manifest.json").read_text())
    w = pd.read_parquet(paths.local_data_path(man["windows_dir"]) / "windows.parquet",
                        columns=["window_id", "station_id", "igbp_class", "start"]).set_index("window_id")
    role = pd.read_csv(man.get("split") or "config/split_assignment.csv").set_index("station_id").role
    picks = pick_windows(pd.read_csv(run_dir / "window_scores.csv"), w, a.failures)
    known = w[w.igbp_class.fillna("") != ""]
    station_class = known.groupby("station_id").igbp_class.agg(lambda c: c.mode().iloc[0])
    labels = {}
    for wid in picks.index:
        r = w.loc[wid]
        igbp = r.igbp_class if isinstance(r.igbp_class, str) and r.igbp_class else station_class.get(r.station_id, "unknown")
        labels[wid] = " · ".join([D.LANDCOVER.get(igbp, igbp), TEST_REGIONS[role[r.station_id]],
                                  SEASON_NAME[D.SEASONS[r.start.month]]])
        print(f"{wid}: {labels[wid]}, RMSE {picks.uncorrected[wid]:.3f} -> {picks.lstm[wid]:.3f}")
    tabs = curves(run_dir, list(picks.index))
    fig = figure(picks, labels, tabs)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=200, facecolor=M.SURFACE)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

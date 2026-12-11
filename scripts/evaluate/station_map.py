"""Station map for the paper: CV stations coloured by spatial fold, the held-out test regions and the
buffer stations, with no title or footnote (the caption carries them).

    pixi run python scripts/evaluate/station_map.py [--out output/reports/2015-2025/figures/paper/F1_stations.png]

Prerequisites: config/split_assignment.csv (role, fold), the 2015-2025 station list
(output/gridded_points/2015-2025/stations.csv from scripts/ingest/extract_gridded_points.py) and the Census
state outlines (output/reference/cb_2023_us_state_20m.zip, scripts/ingest/fetch_us_states.py). No network
access. Map projection: CONUS Albers equal area (EPSG:5070). One marker per station.

The fold colours are the first five slots of the categorical palette used in the reports, checked for
colour-vision-deficiency separation with the dataviz palette validator; the legend names every fold.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from sm_drydown.utils import maps as M, paths

FOLD_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("output/reports/2015-2025/figures/paper/F1_stations.png"))
    ap.add_argument("--split", type=Path, default=paths.REPO / "config" / "split_assignment.csv")
    ap.add_argument("--stations", type=Path, default=paths.GRIDDED_POINTS / "2015-2025" / "stations.csv")
    ap.add_argument("--states", type=Path, default=paths.DATA_ROOT / "reference" / "cb_2023_us_state_20m.zip")
    a = ap.parse_args()

    split = pd.read_csv(a.split)
    st = pd.read_csv(a.stations)
    xy = M.station_xy(st[["station_id", "lat_deg", "lon_deg"]]).merge(split[["station_id", "role", "fold"]], on="station_id")
    missing = set(split.station_id) - set(xy.station_id)
    if missing:
        raise SystemExit(f"{len(missing)} split stations have no coordinates in {a.stations}")
    states = M.conus_states(a.states)

    fig, ax = plt.subplots(figsize=(9, 5.4), facecolor=M.SURFACE)
    states.plot(ax=ax, color=M.SURFACE, edgecolor=M.OUTLINE, linewidth=0.6)
    cv = xy[xy.role == "train_cv"]
    for k, fold in enumerate(sorted(cv.fold.dropna().unique())):
        g = cv[cv.fold == fold]
        ax.scatter(g.x, g.y, s=13, color=FOLD_COLORS[k], edgecolors=M.SURFACE, linewidths=0.4, zorder=3,
                   label=f"CV fold {int(fold)}: {len(g)}")
    test = xy[xy.role.str.startswith("test_region")]
    ax.scatter(test.x, test.y, s=14, facecolors="none", edgecolors=M.INK2, linewidths=0.9, zorder=3,
               label=f"Test regions (held out): {len(test)}")
    buf = xy[xy.role == "buffer_excluded"]
    ax.scatter(buf.x, buf.y, s=14, marker="x", color=M.MUTED, linewidths=0.9, zorder=3,
               label=f"Buffer (never used): {len(buf)}")
    ax.set_axis_off()
    ax.legend(loc="lower left", frameon=False, fontsize=8.5, labelcolor=M.INK2, handletextpad=0.3)
    fig.tight_layout()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, dpi=200, facecolor=M.SURFACE)
    plt.close(fig)
    print(f"wrote {a.out} ({len(cv)} CV, {len(test)} test, {len(buf)} buffer stations)")


if __name__ == "__main__":
    main()

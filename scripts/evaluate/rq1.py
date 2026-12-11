"""RQ1: does each product dry differently from its colocated probe? Computed on three window regimes.

    pixi run python scripts/evaluate/rq1.py \
        [--windows-root output/gridded_points/2015-2025/windows] [--split config/split_assignment.csv] \
        [--out-dir output/reports/2015-2025_rq1] [--n-boot 1000] [--jobs 8] [--skip-fits]

Prerequisites: the window sets of scripts/prepare/build_windows.py under --windows-root, for each
product (nldas, l4):
  <product>                probe-guided   (drydown detection on the probe)
  <product>_productwin     product-guided (the same detection on the product)
  <product>_rainwin10e2    rain v2 CHIRPS (day 0 after >= 10 mm of CHIRPS; ends before the next
                           >= 2 mm day or after 30 days)
Each needs windows.parquet, window_days.parquet, window_forcing.parquet (daily PET for the fits) and
pairs.csv. No model run is used, so the result does not depend on any training. No network access.

Scope: development (CV) stations only (role train_cv in --split). Test-region and buffer stations are
left out. Each series is in its own normalized units (1st-99th percentiles, docs/project_summary.md P4).
Δs(t) = s(t) - s(0).

Statistics, per regime and dataset (NLDAS surface, L4 surface, L4 root zone):
- Drying curves: the cell-equal mean Δs(t) of the probe, of the product and of their difference
  (product - probe), with 95% cell-bootstrap bands. Two window sets: windows lasting >= 8 days (t <= 7,
  the same windows on every day), and every window reaching day 4 (t <= 4).
- Paired tests (sm_drydown.evaluate.drydowns.paired): product - probe per window, as cell-equal medians
  (the median over cells of each cell's median) with a 95% cell-bootstrap interval, a 95% interval from
  resampling whole 300 km CV blocks (the conservative check), the share of cells where the product's value
  is lower, and a Wilcoxon signed-rank test on the cell medians. Metrics:
    d4_s (normalized drop by day 4; all windows reaching day 4), d4_s_8d (the same, windows of >= 8 days),
    drop_s (drop to the window's last valid day), rate_late_s (mean daily decline from day 3 on),
    tau_days_all / tau_days_valid and q_all / q_valid (drydown-q fits on each window's valid days; tau and
    q from every converged fit and from valid fits only, sm_drydown.evaluate.drydowns).
  Drops and rates are positive for a decline, so product - probe > 0 means the product drops more.
- Variability (sm_drydown.evaluate.variability; needs the fits): per series (probe, product) and for
  product - probe, for tau and q (valid and all fits) and the model-free day-4 drop (a check on fit noise):
    the cell-equal median and spread per NOAA NCEI climate region (eastern regions merged) and per season of
    the window start, with the typical within-station spread (T3);
    variance shares from the mixed model x ~ region + season + (1 | station): region, season, station
    beyond region, and within station (T4; tau and q in log10, product - probe as log10(product / probe));
    product - probe per region and season, as in T2 (T5; groups with >= 10 cells);
    Kruskal-Wallis across regions and Friedman across seasons on cell medians of product - probe (T6).
  T5 and T6 also group by UNEP aridity class of the station's climatological P/PET (TerraClimate 1991-2020,
  features ai_clim; Arid < 0.2, Semi-arid 0.2-0.5, Dry subhumid 0.5-0.65, Humid >= 0.65; Kruskal-Wallis).
  Levels (T8): each series on its own valid fits, cell-equal median with a 95% cell-bootstrap interval, for
  tau and q by aridity class, season and region. Spread (T9): within- vs between-station spread of the probe,
  the product and product - probe (tau valid fits, d4_s; stations with >= 5 windows): the median over
  stations of each station's IQR, the IQR of the station medians, and the share of stations whose median is
  < 0. T4 (mixed-model variance shares) and F4 are kept but not used in the report (user, 2026-12-10).

Selection: probe-guided windows start on the probe's decline and favour the probe's drop.
Product-guided windows favour the product's drop. Rain-guided windows depend on neither series. The two
detection-based regimes are the selection-biased brackets; rain v2 CHIRPS is the main RQ1 set (user,
2026-12-10).

Outputs in --out-dir:
  tables/T1_drying_curves.csv   regime, dataset, window_set, series, t, mean, ci_lo, ci_hi, cells, windows
  tables/T2_paired.csv          regime, dataset, metric, cells, stations, windows, blocks, probe, product,
                                difference, ci_lo, ci_hi, block_ci_lo, block_ci_hi,
                                share_cells_product_lower, wilcoxon_p, probe_has, product_has
  tables/T0_counts.csv          windows, cells, stations and median length per regime and dataset
  tables.md                     the tables above as markdown (rounded)
  figures/F1_drying_curves.png  probe vs product mean Δs(t) with bands (windows >= 8 days)
  figures/F2_differences.png    product - probe for the day-4 drop, late rate, tau and q, with both intervals
  tables/T3_distribution_by_group.csv  probe and product tau, q and day-4 drop by region and season (cell-equal median, IQR)
  tables/T4_variance_shares.csv  shares of variance (region, season, station, within station) of probe, product and
                                product - probe (sm_drydown.evaluate.variability.variance_shares)
  tables/T5_difference_by_group.csv  product - probe per region and season (as T2)
  tables/T6_heterogeneity.csv   Kruskal-Wallis (regions) and Friedman (seasons) tests of the difference across groups
  tables_variability.md         T3-T6 as markdown (valid fits and the day-4 drop)
  figures/F3_probe_distribution.png  probe tau and q by region and season (rain v2 CHIRPS)
  figures/F4_variance_shares.png     variance shares of probe, product and product - probe (rain v2 CHIRPS)
  figures/F5_difference_by_group.png product - probe tau and q by region and season (rain v2 CHIRPS)
  figures/F6_difference_by_group_regimes.png  the same on all three regimes
  tables/T8_levels_by_group.csv  probe and product tau and q by aridity class, season and region (T8)
  tables/T9_within_between.csv   within- vs between-station spread (T9)
  figures/F7_aridity_season.png  1 x 2 (rain v2 CHIRPS): probe (open, dashed) and product (filled, solid) tau by
                                 aridity class (wet to dry) and q by season of day 0, with 95% cell intervals (T8)
  figures/paper/F*.png          the same figures without the title and footnote (for a paper, where the caption holds them);
                                F4 there shows tau and q only, in a narrower layout
  cache/                        per-window drydown fits, reused while a window set is unchanged
  manifest.json                 inputs, settings, date
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import hashlib
import json
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D
from sm_drydown.evaluate import trajectory as TR
from sm_drydown.evaluate import variability as V
from sm_drydown.evaluate.variability import ARIDITY_BINS, ARIDITY_ORDER, aridity_class  # noqa: F401 (shared with evaluate.py)
from sm_drydown.evaluate.metrics import boot_group_median, group_median
from sm_drydown.utils import maps as M

REGIMES = {"probe": ("Probe-guided", ""), "product": ("Product-guided", "_productwin"),
           "rain": ("Rain v2 CHIRPS", "_rainwin10e2")}
DATASETS = {("nldas", "surface"): "NLDAS surface", ("l4", "surface"): "L4 surface", ("l4", "rootzone"): "L4 root zone"}
METRICS = ["d4_s", "d4_s_8d", "drop_s", "rate_late_s", "tau_days_all", "tau_days_valid", "q_all", "q_valid"]
METRIC_LABEL = {"d4_s": "Drop by day 4 (all windows reaching day 4)", "d4_s_8d": "Drop by day 4 (windows >= 8 days)",
                "drop_s": "Drop to the window's end", "rate_late_s": "Late drying rate (day 3 on), per day",
                "tau_days_all": "tau (days), all converged fits", "tau_days_valid": "tau (days), valid fits",
                "q_all": "q, all converged fits", "q_valid": "q, valid fits"}
REGIME_COLOR = {"probe": "#257de0", "product": "#f47230", "rain": "#f2a600"}   # as in the window-regimes report
SERIES_COLOR = {"probe": M.INK, "product": "#f47230"}
GRID = "#e4e3dc"
MIN_DAYS = 8


def _fit_chunk(args):
    windows, days, pairs, pet = args
    return D.window_fits(windows, days, pairs, pet)


def fits_for(wdir: Path, windows: pd.DataFrame, cache_dir: Path, jobs: int) -> pd.DataFrame:
    """Per-window probe and product drydown fits (D.window_fits, drydown-q defaults) on each window's
    valid days, cached by the window set's ids."""
    key = hashlib.sha256("\n".join(sorted(windows.window_id)).encode()).hexdigest()[:16]
    cache = cache_dir / f"fits_{wdir.name}_{key}.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    ids = set(windows.window_id)
    days = pd.read_parquet(wdir / "window_days.parquet", columns=["window_id", "t", "valid", "probe_theta", "product_theta"])
    days = days[days.window_id.isin(ids)]
    pet = pd.read_parquet(wdir / "window_forcing.parquet", columns=["window_id", "t", "day_pet_mm"])
    pet = pet[pet.window_id.isin(ids)].rename(columns={"day_pet_mm": "pet_mm"})
    pairs = pd.read_csv(wdir / "pairs.csv")
    w = windows[["window_id", "series_id", "layer", "depth_m"]]
    chunks = np.array_split(np.sort(w.window_id.to_numpy()), max(jobs * 4, 1))
    tasks = []
    for c in chunks:
        c = set(c)
        tasks.append((w[w.window_id.isin(c)], days[days.window_id.isin(c)], pairs, pet[pet.window_id.isin(c)]))
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        out = pd.concat(list(ex.map(_fit_chunk, tasks)), ignore_index=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cache, index=False)
    return out


def load_regime(wdir: Path, split: pd.DataFrame, cache_dir: Path, jobs: int, skip_fits: bool):
    """Window table (model-free metrics plus fits) and valid window days, CV stations only."""
    windows = pd.read_parquet(wdir / "windows.parquet")
    cv = split[split.role == "train_cv"].set_index("station_id")
    unknown = set(windows.station_id) - set(split.station_id)
    if unknown:
        raise SystemExit(f"{wdir}: {len(unknown)} stations not in the split file, e.g. {sorted(unknown)[:3]}")
    windows = windows[windows.station_id.isin(cv.index)]
    days = pd.read_parquet(wdir / "window_days.parquet",
                           columns=["window_id", "t", "valid", "probe_theta", "product_theta", "probe_s", "product_s",
                                    "probe_ds", "product_ds"])
    days = days[days.window_id.isin(set(windows.window_id))]
    table = D.window_table(windows, days, pd.read_csv(wdir / "pairs.csv"), fits=False)
    if not skip_fits:
        f = fits_for(wdir, windows, cache_dir, jobs)
        table = table.merge(f.drop(columns=["n_valid"]), on="window_id", how="left")
    table["block_id"] = table.station_id.map(cv.block_id)
    table["region"] = table.station_id.map(cv.state).map(V.climate_region)
    if (wdir / "features.parquet").exists():
        ai = pd.read_parquet(wdir / "features.parquet", columns=["window_id", "ai_clim"]).set_index("window_id").ai_clim
        table["aridity"] = aridity_class(table.window_id.map(ai))
    table["probe_d4_s_8d"] = table.probe_d4_s.where(table.n_days >= MIN_DAYS)
    table["product_d4_s_8d"] = table.product_d4_s.where(table.n_days >= MIN_DAYS)
    vd = days[days.valid].merge(table[["window_id", "cell_id", "layer", "n_days"]], on="window_id")
    return table, vd


VAR_METRICS = ["tau_days_valid", "tau_days_all", "q_valid", "q_all", "d4_s"]   # d4_s: the model-free comparison
MIN_GROUP_CELLS = 10
LEVELS = [("tau_days_valid", "aridity"), ("q_valid", "season"), ("tau_days_valid", "season"), ("q_valid", "aridity"),
          ("tau_days_valid", "region"), ("q_valid", "region")]   # T8: metric x grouping
SPREAD_METRICS = ["tau_days_valid", "d4_s"]                       # T9
MIN_STATION_WINDOWS = 5


def levels(m: pd.DataFrame, key: dict, n_boot: int) -> list:
    """T8 rows: each series' own value (valid fits) per group, the cell-equal median (metrics.group_median) with a
    95% cell-bootstrap interval (metrics.boot_group_median); groups with >= MIN_GROUP_CELLS cells."""
    rows = []
    for metric, factor in LEVELS:
        if factor not in m:
            continue
        for g, sub in m.groupby(factor):
            for series in ("probe", "product"):
                v = sub[f"{series}_{metric}"]
                ok = v.notna()
                cells = sub.cell_id[ok]
                if cells.nunique() < MIN_GROUP_CELLS:
                    continue
                lo, hi = boot_group_median(v[ok], cells, n=n_boot)
                rows.append({**key, "metric": metric, "factor": factor, "group": g, "series": series,
                             "cells": int(cells.nunique()), "stations": int(sub.station_id[ok].nunique()),
                             "windows": int(ok.sum()), "median": group_median(v[ok], cells), "ci_lo": lo, "ci_hi": hi})
    return rows


def spread(m: pd.DataFrame, key: dict) -> list:
    """T9 rows: within- vs between-station spread for the probe, the product and product - probe (windows where both
    are present), stations with >= MIN_STATION_WINDOWS values. within = median over stations of each station's IQR;
    between = IQR of the station medians; share_stations_median_below0 = share of stations whose median is < 0."""
    rows = []
    for metric in SPREAD_METRICS:
        p, q = m[f"probe_{metric}"], m[f"product_{metric}"]
        for series, v in (("probe", p), ("product", q), ("difference", q - p)):
            d = pd.DataFrame({"st": m.station_id, "v": v}).dropna()
            d = d[d.groupby("st").v.transform("size") >= MIN_STATION_WINDOWS]
            if d.empty:
                continue
            g = d.groupby("st").v
            med = g.median()
            rows.append({**key, "metric": metric, "series": series, "stations": len(med), "windows": len(d),
                         "median": float(d.v.median()),
                         "within_station_iqr": float((g.quantile(0.75) - g.quantile(0.25)).median()),
                         "between_station_iqr": float(med.quantile(0.75) - med.quantile(0.25)),
                         "share_stations_median_below0": float((med < 0).mean())})
    return rows


def _scale(v: pd.Series, metric: str) -> pd.Series:
    """log10 for the fitted parameters (positive, right-skewed), unchanged for the model-free drop."""
    return np.log10(v.where(v > 0)) if metric in D.FIT_METRICS else v


def variability(m: pd.DataFrame, regime: str, dataset: str, n_boot: int):
    """T3-T6 rows for one regime and dataset: the distribution of each series' value by region and season,
    the variance shares of probe, product and product - probe, the paired difference per region, season and
    aridity class, the heterogeneity tests (T3-T6), each series' level per group (T8) and the within- vs
    between-station spread (T9)."""
    t3, t4, t5, t6 = [], [], [], []
    key = {"regime": regime, "dataset": dataset}
    for metric in VAR_METRICS:
        p, q = m[f"probe_{metric}"], m[f"product_{metric}"]
        for series, v in (("probe", p), ("product", q)):
            for factor in ("region", "season"):
                g = V.group_summary(v, m.cell_id, m.station_id, m[factor])
                t3.append(g.assign(**key, metric=metric, series=series, factor=factor))
            t4.append({**key, "metric": metric, "series": series,
                       **V.variance_shares(_scale(v, metric), m.station_id, m.region, m.season)})
        both = p.notna() & q.notna()
        diff = _scale(q, metric) - _scale(p, metric)     # log10(product / probe) for fits, product - probe for d4_s
        t4.append({**key, "metric": metric, "series": "difference",
                   **V.variance_shares(diff.where(both), m.station_id, m.region, m.season)})
        for factor in [f for f in ("region", "season", "aridity") if f in m]:
            for g, sub in m.groupby(factor):
                r = D.paired(sub, metric, n_boot=n_boot, block_col="block_id")
                if r and r["cells"] >= MIN_GROUP_CELLS:
                    t5.append({**key, "factor": factor, "group": g, **r})
            t6.append({**key, "metric": metric, **V.heterogeneity((q - p).where(both), m.cell_id, m[factor], factor,
                                                                min_cells=MIN_GROUP_CELLS)})
    return t3, t4, t5, t6, levels(m, key, n_boot), spread(m, key)


def counts(table: pd.DataFrame) -> dict:
    return {"windows": len(table), "cells": table.cell_id.nunique(), "stations": table.station_id.nunique(),
            "blocks": table.block_id.nunique(), "median_days": float(table.n_days.median()),
            "windows_8d": int((table.n_days >= MIN_DAYS).sum())}


def _finish(fig, out: Path, rect, **pad):
    fig.tight_layout(rect=rect, **pad)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=M.SURFACE)
    plt.close(fig)


def fig_curves(curves: pd.DataFrame, out: Path, paper: bool = False):
    c8 = curves[curves.window_set == "8+ days"]
    regs, sets = list(REGIMES), list(DATASETS.values())
    fig, axes = plt.subplots(len(sets), len(regs), figsize=(11.5, 9.6), facecolor=M.SURFACE, sharex=True, squeeze=False)
    for i, ds in enumerate(sets):
        lo = c8[(c8.dataset == ds) & (c8.series != "difference")].ci_lo.min()
        for j, reg in enumerate(regs):
            ax = axes[i][j]
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            for sp in ("left", "bottom"):
                ax.spines[sp].set_color(M.OUTLINE)
            ax.tick_params(colors=M.INK2, labelsize=8.5)
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            ax.set_facecolor(M.SURFACE)
            g = c8[(c8.dataset == ds) & (c8.regime == REGIMES[reg][0])]
            if g.empty:
                ax.set_visible(False)
                continue
            for series, mk in (("probe", "o"), ("product", "s")):
                s = g[g.series == series]
                ax.fill_between(s.t, s.ci_lo, s.ci_hi, color=SERIES_COLOR[series], alpha=0.15, linewidth=0)
                ax.plot(s.t, s["mean"], color=SERIES_COLOR[series], lw=2, marker=mk, ms=4, mec=M.SURFACE, mew=1)
                ax.text(s.t.iat[-1] + 0.2, s["mean"].iat[-1], "Probe" if series == "probe" else "Product",
                        color=M.INK2, fontsize=8, va="center")
            ax.set_ylim(min(lo * 1.08, -0.02), 0.02)
            ax.set_xlim(-0.3, MIN_DAYS + 0.6)
            n = g[g.series == "probe"]
            ax.set_title(f"{REGIMES[reg][0]} · {ds}\n{int(n.cells.max())} cells, {int(n.windows.max()):,} windows",
                         loc="left", color=M.INK, fontsize=9)
            if j == 0:
                ax.set_ylabel("Mean Δs (normalized units)", color=M.INK2, fontsize=8.5)
            if i == len(sets) - 1:
                ax.set_xlabel("Day of window, t", color=M.INK2, fontsize=8.5)
    if paper:   # the caption carries the title and the note
        _finish(fig, out, (0, 0, 1, 1), h_pad=1.6)
        return
    fig.suptitle("RQ1: probe vs product drying on three window regimes (CV stations, windows of 8+ days)",
                 x=0.01, ha="left", color=M.INK, fontsize=11.5)
    note = ("Cell-equal means of Δs(t) = s(t) - s(0), each series in its own normalized units (1st-99th percentiles); "
            "bands are 95% cell-bootstrap intervals. Probe-guided windows favour the probe's drop and product-guided "
            "windows the product's; rain v2 CHIRPS windows depend on neither series.")
    fig.text(0.01, 0.01, note, color=M.MUTED, fontsize=8, va="bottom", wrap=True)
    fig.tight_layout(rect=(0, 0.05, 1, 0.96), h_pad=1.6)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=M.SURFACE)
    plt.close(fig)


def fig_differences(t2: pd.DataFrame, out: Path, paper: bool = False):
    panels = ["d4_s", "rate_late_s", "tau_days_valid", "q_valid"]
    titles = {"d4_s": "Drop by day 4", "rate_late_s": "Late drying rate (per day)",
              "tau_days_valid": "tau (days), valid fits", "q_valid": "q, valid fits"}
    regs, sets = list(REGIMES), list(DATASETS.values())
    fig, axes = plt.subplots(1, len(panels), figsize=(13, 4.8), facecolor=M.SURFACE, sharey=True)
    ylabels, ys = [], []
    y = 0
    pos = {}
    for ds in sets:
        for reg in regs:
            pos[(ds, reg)] = y
            ylabels.append(f"{ds} · {REGIMES[reg][0]}")
            ys.append(y)
            y -= 1
        y -= 0.6
    for ax, metric in zip(axes, panels):
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(M.OUTLINE)
        ax.tick_params(colors=M.INK2, labelsize=8)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.set_facecolor(M.SURFACE)
        ax.axvline(0, color=M.MUTED, lw=1)
        for (ds, reg), yy in pos.items():
            r = t2[(t2.dataset == ds) & (t2.regime == REGIMES[reg][0]) & (t2.metric == metric)]
            if r.empty or pd.isna(r.difference.iat[0]):
                continue
            r = r.iloc[0]
            ax.plot([r.block_ci_lo, r.block_ci_hi], [yy, yy], color=REGIME_COLOR[reg], lw=1.2, alpha=0.6,
                    solid_capstyle="round")
            ax.plot([r.ci_lo, r.ci_hi], [yy, yy], color=REGIME_COLOR[reg], lw=3.2, solid_capstyle="round")
            ax.plot([r.difference], [yy], "o", color=REGIME_COLOR[reg], ms=6.5, mec=M.SURFACE, mew=1.5)
        ax.set_title(titles[metric], loc="left", color=M.INK, fontsize=9.5)
        ax.set_xlabel("Product - probe (cell-equal median)", color=M.INK2, fontsize=8)
    axes[0].set_yticks(ys)
    axes[0].set_yticklabels(ylabels, fontsize=8, color=M.INK2)
    axes[0].tick_params(axis="y", length=0)
    if paper:
        _finish(fig, out, (0, 0, 1, 1), w_pad=1.2)
        return
    fig.suptitle("RQ1: product minus probe on three window regimes (CV stations)", x=0.01, ha="left", color=M.INK,
                 fontsize=11.5)
    note = ("Dot: median over cells of each cell's median product - probe difference. Thick bar: 95% cell-bootstrap "
            "interval; thin bar: 95% interval from resampling whole 300 km CV blocks. Drops and rates are positive for a "
            "decline, so > 0 means the product drops more (or faster); for tau, > 0 means the product decays more slowly.")
    fig.text(0.01, 0.01, note, color=M.MUTED, fontsize=8, va="bottom", wrap=True)
    fig.tight_layout(rect=(0, 0.09, 1, 0.94), w_pad=1.2)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=M.SURFACE)
    plt.close(fig)


DATASET_COLOR = {"NLDAS surface": "#257de0", "L4 surface": "#f47230", "L4 root zone": "#00b894"}  # validated (dataviz)
SHARE_PARTS = [("share_region", "Region", "#257de0"), ("share_season", "Season", "#f47230"),
               ("share_station", "Station (beyond region)", "#00b894"),
               ("share_residual", "Within station (window to window)", "#d9d8d1")]
VAR_LABEL = {"tau_days_valid": "tau (days), valid fits", "tau_days_all": "tau (days), all fits",
             "q_valid": "q, valid fits", "q_all": "q, all fits", "d4_s": "Drop by day 4"}


def _axes_style(ax, grid="x"):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(M.OUTLINE)
    ax.tick_params(colors=M.INK2, labelsize=8)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_facecolor(M.SURFACE)


def _group_rows(groups_present):
    """y positions: All, then regions, then seasons, with gaps between the blocks."""
    rows, y = [], 0.0
    for block in (["all"], V.REGION_ORDER, V.SEASON_ORDER):
        b = [g for g in block if g in groups_present]
        for g in b:
            rows.append((g, y))
            y -= 1
        if b:
            y -= 0.5
    return rows


def _titles(fig, out, paper, title, note, rect_paper=(0, 0, 1, 1), rect=(0, 0.07, 1, 0.94), **pad):
    if paper:
        _finish(fig, out, rect_paper, **pad)
        return
    fig.suptitle(title, x=0.01, ha="left", color=M.INK, fontsize=11.5)
    fig.text(0.01, 0.01, note, color=M.MUTED, fontsize=8, va="bottom", wrap=True)
    _finish(fig, out, rect, **pad)


def fig_distribution(t3: pd.DataFrame, out: Path, paper: bool):
    """Probe tau and q (valid fits) by region and season on the rain v2 CHIRPS windows."""
    d = t3[(t3.regime == REGIMES["rain"][0]) & (t3.series == "probe") & (t3.cells >= MIN_GROUP_CELLS)]
    metrics = ["tau_days_valid", "q_valid"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), facecolor=M.SURFACE, sharey=True)
    rows = _group_rows(set(d.group))
    dodge = {ds: o for ds, o in zip(DATASETS.values(), (0.22, 0, -0.22))}
    for ax, metric in zip(axes, metrics):
        _axes_style(ax)
        for ds in DATASETS.values():
            g = d[(d.metric == metric) & (d.dataset == ds)]
            g = g[~((g.factor == "season") & (g.group == "all"))]
            for grp, y in rows:
                r = g[g.group == grp]
                if r.empty:
                    continue
                r = r.iloc[0]
                yy = y + dodge[ds]
                ax.plot([r.q25, r.q75], [yy, yy], color=DATASET_COLOR[ds], lw=2.4, solid_capstyle="round", alpha=0.55)
                ax.plot([r["median"]], [yy], "o", color=DATASET_COLOR[ds], ms=6, mec=M.SURFACE, mew=1.2,
                        label=ds if grp == "all" else None)
        ax.set_xscale("log")
        ticks = [3, 5, 10, 20, 40] if metric.startswith("tau") else [0.5, 1, 2, 5, 10, 20]
        ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FixedFormatter([f"{t:g}" for t in ticks]))
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_title(VAR_LABEL[metric] + ", probe", loc="left", color=M.INK, fontsize=9.5)
        ax.set_xlabel("Cell median (dot) and 25th-75th percentile over cells (bar), log scale", color=M.INK2, fontsize=8)
    axes[0].set_yticks([y for _, y in rows])
    axes[0].set_yticklabels(["All" if g == "all" else g for g, _ in rows], fontsize=8, color=M.INK2)
    axes[0].tick_params(axis="y", length=0)
    axes[1].legend(frameon=False, fontsize=8, loc="lower right", labelcolor=M.INK2)
    _titles(fig, out, paper, "RQ1: probe drydown parameters by region and season (rain v2 CHIRPS windows, CV stations)",
            "Each window's probe tau and q from drydown-q fits (valid fits only); groups with >= 10 cells. Regions: NOAA NCEI "
            "climate regions, the four eastern ones merged as East. Season of the window start.")


def fig_shares(t4: pd.DataFrame, out: Path, paper: bool):
    """Variance shares (region, season, station, within station) of probe, product and product - probe on the
    rain v2 CHIRPS windows."""
    d = t4[t4.regime == REGIMES["rain"][0]]
    # paper: tau and q only, narrower and with larger labels (the day-4 drop check is quoted in the text)
    metrics = ["tau_days_valid", "q_valid"] if paper else ["tau_days_valid", "q_valid", "d4_s"]
    fs = 9.5 if paper else 8
    series_label = {"probe": "Probe", "product": "Product", "difference": "Product - probe"}
    rows = [(ds, se) for ds in DATASETS.values() for se in ("probe", "product", "difference")]
    ys = {}
    y = 0.0
    for i, (ds, se) in enumerate(rows):
        ys[(ds, se)] = y
        y -= 1
        if se == "difference":
            y -= 0.6
    fig, axes = plt.subplots(1, len(metrics), figsize=(8.6, 6.0) if paper else (13, 5.8), facecolor=M.SURFACE,
                             sharey=True)
    for ax, metric in zip(axes, metrics):
        _axes_style(ax)
        ax.tick_params(labelsize=fs)
        for (ds, se), yy in ys.items():
            r = d[(d.dataset == ds) & (d.series == se) & (d.metric == metric)]
            if r.empty or pd.isna(r.get("share_residual", pd.Series([np.nan])).iat[0]):
                continue
            r = r.iloc[0]
            left = 0.0
            for col, lab, colr in SHARE_PARTS:
                w = max(float(r[col]), 0.0)
                ax.barh(yy, w, left=left, height=0.72, color=colr, edgecolor=M.SURFACE, linewidth=2,
                        label=lab if (ds, se) == rows[0] else None)
                if w >= 0.07:
                    ax.text(left + w / 2, yy, f"{w:.0%}", ha="center", va="center", fontsize=fs - 0.5,
                            color=M.INK if col == "share_residual" else "white")
                left += w
        ax.set_xlim(0, 1.0)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
        ax.set_xticklabels(["0", "25%", "50%", "75%", "100%"])
        ax.set_title(VAR_LABEL[metric] + (" (log10)" if metric in D.FIT_METRICS else ""), loc="left", color=M.INK,
                     fontsize=fs + 1.5)
    axes[0].set_yticks(list(ys.values()))
    axes[0].set_yticklabels([f"{ds} · {series_label[se]}" for ds, se in ys], fontsize=fs, color=M.INK2)
    axes[0].tick_params(axis="y", length=0)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=2 if paper else 4, frameon=False,
               fontsize=fs, labelcolor=M.INK2, bbox_to_anchor=(0.99, 0.995 if paper else 0.955))
    _titles(fig, out, paper, "RQ1: where the variability sits (rain v2 CHIRPS windows, CV stations)",
            "Shares of variance from the mixed model x ~ region + season + (1 | station), window level, stations with >= 5 "
            "values. tau and q in log10; product - probe as log10(product / probe). Drop by day 4 needs no fit, as a "
            "check on fit noise. Region and season are coarse trends; station is a site's systematic offset beyond "
            "its region; within station is window-to-window variation plus fit error.",
            rect_paper=(0, 0, 1, 0.9), rect=(0, 0.1, 1, 0.9), w_pad=1.0)


def fig_group_differences(t5: pd.DataFrame, t2: pd.DataFrame, out: Path, paper: bool, regimes: list):
    """Product - probe tau and q (valid fits) by region and season. One regime: datasets side by side.
    Several regimes: one row per dataset, regimes side by side."""
    metrics = ["tau_days_valid", "q_valid"]
    labels = [REGIMES[r][0] for r in regimes]
    allrows = t2[t2.metric.isin(metrics)].assign(factor="all", group="all")
    d = pd.concat([allrows, t5[t5.metric.isin(metrics) & t5.factor.isin(["region", "season"])]], ignore_index=True)
    d = d[d.regime.isin(labels)]
    rows = _group_rows(set(d.group))
    single = len(regimes) == 1
    panels = [(None, m) for m in metrics] if single else [(ds, m) for ds in DATASETS.values() for m in metrics]
    ncol = 2
    nrow = len(panels) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(11, 5.6 * nrow if single else 4.6 * nrow), facecolor=M.SURFACE,
                             sharey=True, squeeze=False)
    keys = list(DATASETS.values()) if single else labels
    color = DATASET_COLOR if single else {REGIMES[r][0]: REGIME_COLOR[r] for r in regimes}
    dodge = {k: o for k, o in zip(keys, (0.22, 0, -0.22))}
    for ax, (ds, metric) in zip(axes.flat, panels):
        _axes_style(ax)
        ax.axvline(0, color=M.MUTED, lw=1)
        for k in keys:
            g = d[(d.metric == metric) & ((d.dataset == k) if single else ((d.dataset == ds) & (d.regime == k)))]
            for grp, y in rows:
                r = g[g.group == grp]
                if r.empty:
                    continue
                r = r.iloc[0]
                yy = y + dodge[k]
                ax.plot([r.block_ci_lo, r.block_ci_hi], [yy, yy], color=color[k], lw=1.1, alpha=0.6)
                ax.plot([r.ci_lo, r.ci_hi], [yy, yy], color=color[k], lw=3, solid_capstyle="round")
                ax.plot([r.difference], [yy], "o", color=color[k], ms=5.5, mec=M.SURFACE, mew=1.2,
                        label=k if grp == "all" else None)
        ax.set_title((f"{ds} · " if ds else "") + "product - probe " + VAR_LABEL[metric], loc="left", color=M.INK,
                     fontsize=9.5)
    for row in axes:
        row[0].set_yticks([y for _, y in rows])
        row[0].set_yticklabels(["All" if g == "all" else g for g, _ in rows], fontsize=8, color=M.INK2)
        row[0].tick_params(axis="y", length=0)
    axes.flat[1].legend(frameon=False, fontsize=8, loc="lower right", labelcolor=M.INK2)
    for ax in axes[-1]:
        ax.set_xlabel("Product - probe (cell-equal median)", color=M.INK2, fontsize=8)
    title = ("RQ1: product - probe by region and season (rain v2 CHIRPS windows, CV stations)" if single else
             "RQ1: product - probe by region and season, on three window regimes (CV stations)")
    _titles(fig, out, paper, title,
            "Dot: median over cells of each cell's median product - probe difference (valid fits). Thick bar: 95% "
            "cell-bootstrap interval; thin bar: 95% interval from resampling 300 km CV blocks. Groups with >= 10 cells. "
            "tau < 0: the product's fitted decay time is shorter.",
            rect=(0, 0.05 if not single else 0.07, 1, 0.95 if not single else 0.94))


def fig_aridity_season(t8: pd.DataFrame, out: Path, paper: bool):
    """1 x 2 on the rain v2 CHIRPS windows, probe (open marker, dashed) and product (filled, solid) on their own valid
    fits: (a) tau by aridity class, wet to dry; (b) q by season of day 0. Cell-equal medians with 95% cell-bootstrap
    intervals (T8), colour by dataset. The product - probe differences per group are in T5 (not drawn; user
    2026-12-10)."""
    from matplotlib.lines import Line2D
    reg = REGIMES["rain"][0]
    dsets = list(DATASETS.values())
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 3.0 if paper else 3.9), facecolor=M.SURFACE)
    for axx, (metric, factor, order, ylab, title) in zip(ax, (
            ("tau_days_valid", "aridity", ARIDITY_ORDER, "τ (days)", "(a) τ by aridity class (wet → dry)"),
            ("q_valid", "season", V.SEASON_ORDER, "q", "(b) q by season of day 0"))):
        _axes_style(axx, grid="y")
        d = t8[(t8.regime == reg) & (t8.metric == metric) & (t8.factor == factor)]
        for i, ds in enumerate(dsets):
            c = DATASET_COLOR[ds]
            for k, (series, ls, fc) in enumerate((("probe", "--", "white"), ("product", "-", c))):
                g = d[(d.dataset == ds) & (d.series == series)].set_index("group").reindex(order)
                x = np.arange(len(order)) + (i - 1) * 0.2 + (k - 0.5) * 0.07
                axx.plot(x, g["median"], color=c, lw=1.1, ls=ls, alpha=0.6, zorder=1)
                axx.vlines(x, g.ci_lo, g.ci_hi, color=c, lw=2.0, zorder=2)
                axx.scatter(x, g["median"], s=26, facecolor=fc, edgecolor=c, linewidth=1.3, zorder=3)
        axx.set_ylim(0, None)
        axx.set_xticks(range(len(order)), [o.replace(" ", "\n") for o in order])
        axx.set_ylabel(ylab, color=M.INK, fontsize=8.5)
        axx.set_title(title, loc="left", fontsize=9, color=M.INK)
    hs = [Line2D([], [], marker="o", ls="", color=DATASET_COLOR[d], markersize=6, label=d) for d in dsets]
    hs += [Line2D([], [], marker="o", ls="--", color=M.INK2, markerfacecolor="white", label="probe"),
           Line2D([], [], marker="o", ls="-", color=M.INK2, label="product")]
    fig.legend(handles=hs, loc="lower center", ncol=5, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, 0.0 if paper else 0.15))
    _titles(fig, out, paper, "RQ1: τ by aridity class and q by season (CHIRPS rain windows)",
            "Valid fits (R² ≥ 0.7), CV stations; each series' cell-equal median on its own valid fits with a 95% cell-bootstrap "
            "interval; groups with ≥ 10 cells. Aridity: UNEP classes of the station's 1991-2020 TerraClimate P/PET.",
            rect_paper=(0, 0.11, 1, 1), rect=(0, 0.24, 1, 0.93))


def write_variability_md(t3, t4, t5, t6, out: Path, t8: pd.DataFrame | None = None, t9: pd.DataFrame | None = None):
    """T3-T6 as markdown, valid fits and the drop by day 4 (the CSVs also hold all-fit values)."""
    f = lambda v, n=2: "-" if pd.isna(v) else f"{v:.{n}f}"
    lines = ["# RQ1 variability tables (scripts/evaluate/rq1.py)", "",
             "Valid fits and the model-free drop by day 4 shown; all-fit tau and q are in the CSVs.", "",
             "**T4. Variance shares** (mixed model x ~ region + season + (1 | station); log10 for tau and q; product - "
             "probe as log10 ratio for tau and q, as a difference for the day-4 drop)", "",
             "| Regime | Dataset | Quantity | Series | Windows | Stations | Region | Season | Station | Within station |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in t4[t4.metric.isin(["tau_days_valid", "q_valid", "d4_s"])].itertuples():
        lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.series} | {r.windows:,} | {r.stations} | "
                     f"{r.share_region:.0%} | {r.share_season:.0%} | {r.share_station:.0%} | {r.share_residual:.0%} |")
    lines += ["", "**T3. Probe and product values by group** (cell-equal median [25th, 75th percentile over cells]; "
                  "within-station IQR = median over stations of each station's interquartile range)", "",
              "| Regime | Dataset | Quantity | Series | Factor | Group | Cells | Median [IQR over cells] | Within-station IQR |",
              "|---|---|---|---|---|---|---|---|---|"]
    keep = t3[t3.metric.isin(["tau_days_valid", "q_valid"]) & (t3.cells >= MIN_GROUP_CELLS) &
              ~((t3.factor == "season") & (t3.group == "all"))]
    for r in keep.itertuples():
        lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.series} | {r.factor if r.group != 'all' else '-'} | "
                     f"{r.group} | {r.cells} | {f(r.median)} [{f(r.q25)}, {f(r.q75)}] | {f(r.within_station_iqr)} |")
    lines += ["", "**T5. Product - probe by group** (cell-equal median; 95% cell and block bootstrap intervals; Wilcoxon on "
                  "cell medians; groups with >= 10 cells)", "",
              "| Regime | Dataset | Quantity | Factor | Group | Cells | Probe | Product | Product - probe | Cell CI | Block CI | Wilcoxon p |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in t5[t5.metric.isin(["tau_days_valid", "q_valid", "d4_s"])].itertuples():
        n = 3 if r.metric == "d4_s" else 2
        lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.factor} | {r.group} | {r.cells} | {f(r.probe, n)} | "
                     f"{f(r.product, n)} | {r.difference:+.{n}f} | [{f(r.ci_lo, n)}, {f(r.ci_hi, n)}] | "
                     f"[{f(r.block_ci_lo, n)}, {f(r.block_ci_hi, n)}] | {_p(r.wilcoxon_p)} |")
    lines += ["", "**T6. Does product - probe differ across groups?** (Kruskal-Wallis on cell medians across regions; "
                  "Friedman on cells with windows in all four seasons)", "",
              "| Regime | Dataset | Quantity | Factor | Test | Groups | Cells | Statistic | p |", "|---|---|---|---|---|---|---|---|---|"]
    for r in t6[t6.metric.isin(["tau_days_valid", "q_valid", "d4_s"])].itertuples():
        lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.factor} | {r.test} | {f(r.groups, 0)} | "
                     f"{f(r.cells, 0)} | {f(r.statistic, 1)} | {_p(r.p) if pd.notna(r.p) else '-'} |")
    if t8 is not None and len(t8):
        lines += ["", "**T8. Probe and product levels by group** (each series on its own valid fits; cell-equal median "
                      "[95% cell-bootstrap interval]; groups with >= 10 cells)", "",
                  "| Regime | Dataset | Quantity | Factor | Group | Series | Cells | Median [95% CI] |", "|---|---|---|---|---|---|---|---|"]
        for r in t8.itertuples():
            lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.factor} | {r.group} | {r.series} | "
                         f"{r.cells} | {f(r.median)} [{f(r.ci_lo)}, {f(r.ci_hi)}] |")
    if t9 is not None and len(t9):
        lines += ["", "**T9. Within- vs between-station spread** (stations with >= 5 values; within = median over stations "
                      "of each station's IQR; between = IQR of the station medians)", "",
                  "| Regime | Dataset | Quantity | Series | Stations | Windows | Median | Within-station IQR | "
                  "Between-station IQR | Stations with median < 0 |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in t9.itertuples():
            n = 3 if r.metric == "d4_s" else 2
            lines.append(f"| {r.regime} | {r.dataset} | {VAR_LABEL[r.metric]} | {r.series} | {r.stations} | {r.windows:,} | "
                         f"{f(r.median, n)} | {f(r.within_station_iqr, n)} | {f(r.between_station_iqr, n)} | "
                         f"{r.share_stations_median_below0:.0%} |")
    out.write_text("\n".join(lines) + "\n")


def _p(p):
    return "< 0.001" if p < 0.001 else f"{p:.3f}" if pd.notna(p) else "-"


def write_offset_md(t7: pd.DataFrame, out: Path):
    """T7 as markdown: the uncorrected Δs error split into per-cell offsets and the rest (CHIRPS windows)."""
    lines = ["### T7. Uncorrected product error: between-cell offsets and within-cell remainder (CHIRPS windows, "
             "CV stations, cell-equal)", "",
             "e = product Δs − probe Δs on scored days (t ≥ 1). Offsets: each cell's mean e on each day t (cell × day) "
             "or over all days (cell), computed in sample, so the ceiling is an upper reference for a correction that "
             "learns only per-cell offsets. Ceiling (skill) = 1 − cell-equal mean trajectory RMSE after removing the "
             "offsets / before, as skill vs uncorrected [95% cell bootstrap]; day ceiling = 1 − RMSE_within / RMSE.", "",
             "| Dataset | Offsets | Cells / windows | RMSE | Between cells | Within cells | Ceiling (skill) | Day ceiling |",
             "|---|---|---|---|---|---|---|---|"]
    for _, r in t7.iterrows():
        lines.append(f"| {r.dataset} | {r.offsets} | {r.cells} / {r.windows:,} | {r.rmse:.3f} | {r.rmse_between:.3f} | "
                     f"{r.rmse_within:.3f} | {r.ceiling_traj:.3f} [{r.ci_lo:.3f}, {r.ci_hi:.3f}] | {r.ceiling_day:.3f} |")
    out.write_text("\n".join(lines) + "\n")


def write_tables_md(t0: pd.DataFrame, t1: pd.DataFrame, t2: pd.DataFrame, out: Path):
    """The CSV tables as markdown (rounded for reading; the CSVs keep full precision)."""
    lines = ["# RQ1 tables (scripts/evaluate/rq1.py)", "",
             "**T0. Windows per regime and dataset** (CV stations; '8+ d' = windows lasting >= 8 days)", "",
             "| Regime | Dataset | Windows | 8+ d | Cells | Stations | Blocks | Median length (d) |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r.regime} | {r.dataset} | {r.windows:,} | {r.windows_8d:,} | {r.cells} | {r.stations} | {r.blocks} | "
              f"{r.median_days:g} |" for r in t0.itertuples()]
    d4 = t1[(t1.window_set == "reaching day 4") & (t1.t == 4)].pivot_table(
        index=["regime", "dataset"], columns="series", values=["mean", "ci_lo", "ci_hi"], sort=False)
    lines += ["", "**T1 (day 4). Cell-equal mean Δs at day 4**, every window reaching day 4 [95% cell-bootstrap interval]", "",
              "| Regime | Dataset | Probe | Product | Product - probe |", "|---|---|---|---|---|"]
    for (reg, ds), r in d4.iterrows():
        cell = {s: f"{r[('mean', s)]:.3f} [{r[('ci_lo', s)]:.3f}, {r[('ci_hi', s)]:.3f}]" for s in ("probe", "product", "difference")}
        lines.append(f"| {reg} | {ds} | {cell['probe']} | {cell['product']} | {cell['difference']} |")
    for metric in METRICS:
        g = t2[t2.metric == metric]
        if g.empty:
            continue
        dec = 4 if metric == "rate_late_s" else 2 if metric.startswith("tau") else 3
        lines += ["", f"**T2 ({metric}). {METRIC_LABEL[metric]}: product - probe** (cell-equal medians; cell and block "
                      "95% bootstrap intervals; Wilcoxon on cell medians)", "",
                  "| Regime | Dataset | Windows | Cells | Probe | Product | Product - probe | Cell CI | Block CI | "
                  "Cells product lower | Wilcoxon p | Probe / product fits |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in g.itertuples():
            fits = f"{r.probe_has:,} / {r.product_has:,}" if metric in D.FIT_METRICS else "-"
            lines.append(f"| {r.regime} | {r.dataset} | {r.windows:,} | {r.cells} | {r.probe:.{dec}f} | {r.product:.{dec}f} | "
                         f"{r.difference:+.{dec}f} | [{r.ci_lo:.{dec}f}, {r.ci_hi:.{dec}f}] | "
                         f"[{r.block_ci_lo:.{dec}f}, {r.block_ci_hi:.{dec}f}] | {r.share_cells_product_lower:.0%} | "
                         f"{_p(r.wilcoxon_p)} | {fits} |")
    out.write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--windows-root", type=Path, default=Path("output/gridded_points/2015-2025/windows"))
    ap.add_argument("--split", type=Path, default=Path("config/split_assignment.csv"))
    ap.add_argument("--out-dir", type=Path, default=Path("output/reports/2015-2025_rq1"))
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--skip-fits", action="store_true", help="leave out tau and q (much faster)")
    a = ap.parse_args()

    split = pd.read_csv(a.split)
    curves, paired, count_rows, inputs = [], [], [], {}
    t3, t4, t5, t6, t7, t8, t9 = [], [], [], [], [], [], []
    for reg, (reg_label, suffix) in REGIMES.items():
        for product in ("nldas", "l4"):
            wdir = a.windows_root / f"{product}{suffix}"
            if not (wdir / "windows.parquet").exists():
                raise SystemExit(f"missing window set {wdir} (scripts/prepare/build_windows.py)")
            inputs[f"{reg}/{product}"] = str(wdir)
            table, vd = load_regime(wdir, split, a.out_dir / "cache", a.jobs, a.skip_fits)
            print(f"{reg_label} {product}: {len(table):,} CV windows", flush=True)
            for (prod, layer), ds in DATASETS.items():
                if prod != product:
                    continue
                m, d = table[table.layer == layer], vd[vd.layer == layer]
                if m.empty:
                    continue
                count_rows.append({"regime": reg_label, "dataset": ds, **counts(m)})
                for name, sub, max_t in (("8+ days", d[d.n_days >= MIN_DAYS], MIN_DAYS - 1), ("reaching day 4", d, 4)):
                    if name == "reaching day 4":   # windows with a valid day 4, as d4_s uses
                        sub = sub[sub.window_id.isin(set(m.window_id[m.probe_d4_s.notna()]))]
                    curves.append(D.mean_curves(sub, max_t, n_boot=a.n_boot).assign(regime=reg_label, dataset=ds,
                                                                                    window_set=name))
                for metric in METRICS:
                    r = D.paired(m, metric, n_boot=a.n_boot, block_col="block_id")
                    if r:
                        paired.append({"regime": reg_label, "dataset": ds, **r,
                                       "probe_has": int(m[f"probe_{metric}"].notna().sum()),
                                       "product_has": int(m[f"product_{metric}"].notna().sum())})
                if reg == "rain":   # how much of the uncorrected error is a per-cell (and per-day) offset
                    for grouping, by in (("cell x day", ("cell_id", "t")), ("cell", ("cell_id",))):
                        t7.append({"regime": reg_label, "dataset": ds, "offsets": grouping,
                                   **TR.offset_ceiling(d, by, n_boot=a.n_boot)})
                if not a.skip_fits:
                    for acc, rows in zip((t3, t4, t5, t6, t8, t9), variability(m, reg_label, ds, a.n_boot)):
                        acc += rows
    tdir = a.out_dir / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    t1 = pd.concat(curves, ignore_index=True)[["regime", "dataset", "window_set", "series", "t", "mean", "ci_lo", "ci_hi",
                                               "cells", "windows"]]
    t2 = pd.DataFrame(paired)
    t2 = t2[["regime", "dataset", "metric", "cells", "stations", "windows", "blocks", "probe", "product", "difference",
             "ci_lo", "ci_hi", "block_ci_lo", "block_ci_hi", "share_cells_product_lower", "wilcoxon_p",
             "probe_has", "product_has"]]
    t1.to_csv(tdir / "T1_drying_curves.csv", index=False)
    t2.to_csv(tdir / "T2_paired.csv", index=False)
    pd.DataFrame(count_rows).to_csv(tdir / "T0_counts.csv", index=False)
    t7 = pd.DataFrame(t7)
    t7.to_csv(tdir / "T7_offset_ceiling.csv", index=False)
    write_offset_md(t7, a.out_dir / "tables_offsets.md")
    write_tables_md(pd.DataFrame(count_rows), t1, t2, a.out_dir / "tables.md")
    if not a.skip_fits:
        t3 = pd.concat(t3, ignore_index=True)[["regime", "dataset", "metric", "series", "factor", "group", "cells",
                                               "stations", "windows", "median", "q25", "q75", "within_station_iqr"]]
        t4, t5, t6 = pd.DataFrame(t4), pd.DataFrame(t5), pd.DataFrame(t6)
        t3.to_csv(tdir / "T3_distribution_by_group.csv", index=False)
        t4.to_csv(tdir / "T4_variance_shares.csv", index=False)
        t5.to_csv(tdir / "T5_difference_by_group.csv", index=False)
        t6.to_csv(tdir / "T6_heterogeneity.csv", index=False)
        t8, t9 = pd.DataFrame(t8), pd.DataFrame(t9)
        t8.to_csv(tdir / "T8_levels_by_group.csv", index=False)
        t9.to_csv(tdir / "T9_within_between.csv", index=False)
        write_variability_md(t3, t4, t5, t6, a.out_dir / "tables_variability.md", t8, t9)
    for paper, fdir in ((False, a.out_dir / "figures"), (True, a.out_dir / "figures" / "paper")):
        fig_curves(t1, fdir / "F1_drying_curves.png", paper)
        fig_differences(t2, fdir / "F2_differences.png", paper)
        if not a.skip_fits:
            fig_distribution(t3, fdir / "F3_probe_distribution.png", paper)
            fig_shares(t4, fdir / "F4_variance_shares.png", paper)
            fig_group_differences(t5, t2, fdir / "F5_difference_by_group.png", paper, regimes=["rain"])
            fig_group_differences(t5, t2, fdir / "F6_difference_by_group_regimes.png", paper, regimes=list(REGIMES))
            fig_aridity_season(t8, fdir / "F7_aridity_season.png", paper)
    (a.out_dir / "manifest.json").write_text(json.dumps(
        {"created": datetime.now().isoformat(timespec="seconds"), "script": "scripts/evaluate/rq1.py",
         "inputs": inputs, "split": str(a.split), "stations": "role train_cv only", "n_boot": a.n_boot,
         "min_days_curves": MIN_DAYS, "fits": not a.skip_fits, "metrics": METRICS}, indent=2))
    print(f"wrote {a.out_dir}")


if __name__ == "__main__":
    main()

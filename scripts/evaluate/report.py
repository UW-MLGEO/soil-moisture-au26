"""Figures and tables for the results report across products, layers, models, climates, inputs and seasons.

    pixi run python scripts/evaluate/report.py \
        --cv output/models/2015-2025_nldas_cv output/models/2015-2025_l4_cv_layer-surface \
             output/models/2015-2025_l4_cv_layer-rootzone \
        --temporal output/models/2015-2025_nldas_norm20231231_temporal \
             output/models/2015-2025_l4_norm20231231_temporal_layer-surface \
             output/models/2015-2025_l4_norm20231231_temporal_layer-rootzone \
        [--oracles <temporal run with extra oracles>] [--previous <saved runs>] [--depth-runs <saved runs>] \
        [--layer-runs <per-layer L4 CV runs, with a joint L4 CV run in --cv>] [--out-dir output/reports/2015-2025]

Reads each run's evaluate.py outputs (metrics.csv, window_scores.csv, metrics_manifest.json), its
train.py outputs (manifest.json, predictions.parquet, tuning.csv) and, for CV runs, interpret.py outputs
(importance.csv). Runs of --mode final_test are refused: the held-out test
regions are reported once, at the end, by a separate decision. Conventions follow
sm_drydown.evaluate.trajectory: normalized units, cell-equal weighting, 95% intervals from 1,000 cell
bootstrap resamples (seed 0); skill = 1 - RMSE_model / RMSE_ref against the two primary references
(the uncorrected product and the pooled climatology, config evaluation block). Intervals are drawn only
for strata with >= MIN_CELLS cells. CV and the temporal check never share an axis.

Outputs in --out-dir: figures/*.png, tables/*.csv and tables.md (every table as markdown), manifest.json,
and cache/ (per-window drydown fits behind T12, reused while the window set is unchanged; the first run
fits every window of 8+ days, a few minutes). T12 needs drydown-q (external/drydown-q submodule).
F10 / T14 (example windows): per dataset, three CV windows drawn at random (seeded) from the lowest 5%, the
middle 5% and the highest 5% of the uncorrected product's trajectory RMSE among windows with >= EXAMPLE_MIN_DAYS
scored days, one per station, drawn with the probe, the uncorrected product and the CV held-out prediction of the best
overall learned model (highest skill vs pooled climatology averaged over the three datasets, T2), above the
window's daily CHIRPS rain (window_forcing.parquet).
Prerequisites: scripts/models/train.py, scripts/evaluate/evaluate.py and (CV) scripts/evaluate/interpret.py
for every run; the Census state outlines (scripts/ingest/fetch_us_states.py) for the map.
"""

import argparse
import hashlib
import textwrap
from datetime import datetime
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.evaluate import variability as V
from sm_drydown.prepare import features as F
from sm_drydown.utils import maps as M, paths

plt = M.plt
MIN_CELLS = 30
DATASETS = [("nldas", "surface"), ("l4", "surface"), ("l4", "rootzone")]
DATASET_LABEL = {("nldas", "surface"): "NLDAS surface (0-10 cm)", ("l4", "surface"): "L4 surface (0-5 cm)",
                 ("l4", "rootzone"): "L4 root zone (0-100 cm)"}
MODEL_LABEL = {
    "persistence": "Persistence", "climatology": "Climatology (pooled)", "uncorrected": "Uncorrected product",
    "global_rescale": "Global rescale", "global_rescale_t": "Global rescale + t",
    "swi": "Exponential filter (gain)", "swi_unscaled": "Exponential filter (gain 1)",
    "boosting": "Boosting", "boosting_no_covariates": "Boosting, no covariates",
    "parametric_two_stage": "Parametric two-stage (all fits)", "parametric_two_stage_valid": "Parametric two-stage (valid fits)",
    "parametric_end_to_end": "Parametric end-to-end", "sequence_lstm": "LSTM",
    "site_climatology": "Site climatology (oracle)"}
LEARNED = ["boosting", "boosting_no_covariates", "parametric_two_stage", "parametric_two_stage_valid",
           "parametric_end_to_end", "sequence_lstm"]
# swi_unscaled was dropped on 2026-12-09, and CDF matching (global_cdf, site_cdf) and the fitted-curve oracles
# (site_curve, site_curve_all) removed on 2026-12-10: none is reported even when an older run holds it
BASELINES = ["persistence", "climatology", "uncorrected", "global_rescale", "global_rescale_t", "swi"]
ORACLES = ["site_climatology"]
ORDER = BASELINES + LEARNED + ORACLES
# colour roles (dataviz reference palette, light): learned blue, uncorrected orange, oracle aqua, baselines gray
C_LEARNED, C_UNCORR, C_ORACLE, C_BASE = "#257de0", "#f47230", "#00b894", "#898781"
CATEGORICAL = ["#257de0", "#f47230", "#00b894"]
GRID = "#e4e3dc"
STRATA = {"season": ["DJF", "MAM", "JJA", "SON"],
          "aridity": V.ARIDITY_ORDER,   # UNEP classes (evaluate.py; RQ1 and RQ2 grouping), wet to dry
          "landcover": ["Cropland", "Grassland", "Shrubland", "Savanna", "Forest", "Other"],
          "depth": ["0-3 cm", "4-6 cm", "7-10.5 cm", "profile 0-1 m"]}
STRATUM_LABEL = {"season": "Season (window start)", "aridity": "Aridity class (P/PET 1991-2020)",
                 "landcover": "Land cover", "depth": "Probe centre depth"}
GROUP_LABEL = {"product": "Product trajectory", "rain_antecedent": "CHIRPS rain before day 0",
               "rain_window": "CHIRPS rain, days 0-7", "pet": "gridMET PET", "aridity": "TerraClimate aridity",
               "vegetation": "Vegetation", "soil": "Soil texture",
               # groups of runs before 2026-12-09 (design: probe depth and layer)
               "design": "Probe depth (design)", "rain": "CHIRPS rain", "demand": "PET and aridity",
               "l4_constants": "L4 soil constants"}


def save(fig, out: Path, note: str, top_in: float = 0.45):
    """Write the figure with its footnote wrapped to the figure width and room kept for it."""
    text = textwrap.fill(note, width=int(fig.get_figwidth() * 15))
    lines = text.count("\n") + 1
    bottom = (0.12 + 0.17 * lines) / fig.get_figheight()
    fig.text(0.01, 0.01, text, color=M.MUTED, fontsize=8, va="bottom")
    fig.tight_layout(rect=(0, bottom, 1, 1 - top_in / fig.get_figheight()), h_pad=2.0)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=M.SURFACE)
    plt.close(fig)


def style(ax, grid_axis="x"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(M.OUTLINE)
    ax.tick_params(colors=M.INK2, labelsize=8.5)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_facecolor(M.SURFACE)


def colour(model):
    return (C_UNCORR if model == "uncorrected" else C_ORACLE if model in ORACLES else
            C_LEARNED if model in LEARNED else C_BASE)


class Run:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.manifest = json.loads((self.path / "manifest.json").read_text())
        if self.manifest.get("mode") == "final_test":
            raise SystemExit(f"{path}: final_test runs are reported only by a separate, explicit decision")
        self.metrics = pd.read_csv(self.path / "metrics.csv")
        self.scores = pd.read_csv(self.path / "window_scores.csv")
        self.mode = self.manifest["mode"]

    def metric(self, name, stratum="all", weighting="cell"):
        m = self.metrics
        m = m[(m.metric == name) & (m.stratum == stratum) & (m.weighting == weighting)]
        if "component" in m and m.component.notna().any():
            m = m[m.component.isna() | (m.component == "overall")]
        return m

    def count(self, name="n_cells", stratum="all"):
        return self.metrics[(self.metrics.metric == name) & (self.metrics.stratum == stratum)]


def load(paths_):
    return [Run(p) for p in paths_ or [] if (Path(p) / "metrics.csv").exists()]


def by_dataset(runs):
    out = {}
    for r in runs:
        for (product, layer) in r.metrics[["product", "layer"]].drop_duplicates().itertuples(index=False):
            out[(product, layer)] = r
    return {k: out[k] for k in DATASETS if k in out}


# ---------------------------------------------------------------- tables

def headline(runs: dict) -> pd.DataFrame:
    rows = []
    for (product, layer), r in runs.items():
        sel = lambda m: m[(m["product"] == product) & (m.layer == layer)].set_index("model")
        rm, n = sel(r.metric("traj_rmse")), sel(r.count())
        nw = sel(r.count("n_windows"))
        for model in [m for m in ORDER if m in rm.index]:
            row = {"dataset": DATASET_LABEL[(product, layer)], "model": model, "cells": int(n.value.get(model, np.nan)),
                   "windows": int(nw.value.get(model, np.nan)), "traj_rmse": rm.value[model],
                   "traj_rmse_ci": f"[{rm.ci_lo[model]:.3f}, {rm.ci_hi[model]:.3f}]"}
            for ref in ("climatology", "uncorrected", "global_rescale_t", "site_climatology"):
                s = sel(r.metric(f"skill_vs_{ref}"))
                if model in s.index and model != ref:
                    row[f"skill_vs_{ref}"] = s.value[model]
                    row[f"skill_vs_{ref}_ci"] = f"[{s.ci_lo[model]:.3f}, {s.ci_hi[model]:.3f}]"
            for m in ("d4_abs_err", "dend_abs_err"):
                v = sel(r.metric(m))
                row[m] = v.value.get(model, np.nan)
            for comp in ("within", "between"):
                d = r.metrics[(r.metrics.metric == "day_rmse") & (r.metrics.component == comp) & (r.metrics.stratum == "all")
                              & (r.metrics["product"] == product) & (r.metrics.layer == layer)].set_index("model")
                row[f"day_rmse_{comp}"] = d.value.get(model, np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


def per_fold(runs: dict) -> pd.DataFrame:
    """Skill vs the pooled climatology per CV fold (cell-equal RMSE within the fold's cells)."""
    rows = []
    for (product, layer), r in runs.items():
        s = r.scores[(r.scores["product"] == product) & (r.scores.layer == layer)]
        cell = s.groupby(["model", "fold", "cell_id"]).traj_rmse.mean().groupby(["model", "fold"]).mean().unstack("model")
        for model in [m for m in ORDER if m in cell and m != "climatology"]:
            for fold, v in (1 - cell[model] / cell["climatology"]).items():
                rows.append({"dataset": DATASET_LABEL[(product, layer)], "model": model, "fold": fold,
                             "skill_vs_climatology": v})
    return pd.DataFrame(rows)


def strata(runs: dict, models) -> pd.DataFrame:
    rows = []
    for (product, layer), r in runs.items():
        m = r.metrics[(r.metrics["product"] == product) & (r.metrics.layer == layer)]
        for key in STRATA:
            for st in [s for s in m.stratum.unique() if s.startswith(f"{key}=")]:
                for model in models:
                    sk = m[(m.metric == "skill_vs_climatology") & (m.stratum == st) & (m.model == model) & (m.weighting == "cell")]
                    rm = m[(m.metric == "traj_rmse") & (m.stratum == st) & (m.model == model) & (m.weighting == "cell")]
                    n = m[(m.metric == "n_cells") & (m.stratum == st) & (m.model == model)]
                    nw = m[(m.metric == "n_windows") & (m.stratum == st) & (m.model == model)]
                    if sk.empty:
                        continue
                    rows.append({"dataset": DATASET_LABEL[(product, layer)], "stratum": key, "level": st.split("=", 1)[1],
                                 "model": model, "cells": int(n.value.iat[0]), "windows": int(nw.value.iat[0]),
                                 "traj_rmse": rm.value.iat[0], "skill_vs_climatology": sk.value.iat[0],
                                 "ci_lo": sk.ci_lo.iat[0], "ci_hi": sk.ci_hi.iat[0]})
    return pd.DataFrame(rows)


def rmse_by_day(run: Run, product, layer, models, max_t=10) -> pd.DataFrame:
    """Cell-equal RMSE of Δs at each day t (per cell: root mean square over its windows' day-t errors)."""
    pred = pd.read_parquet(run.path / "predictions.parquet")
    wdir = Path(run.manifest["windows_dir"])
    days = pd.read_parquet(wdir / "window_days.parquet", columns=["window_id", "t", "valid", "probe_ds"])
    cells = pd.read_parquet(run.manifest["features"], columns=["window_id", "cell_id", "product", "layer"])
    cells = cells[(cells["product"] == product) & (cells.layer == layer)]
    d = pred[pred.model.isin(models) & (pred.t <= max_t)].merge(days[days.valid], on=["window_id", "t"]).merge(cells, on="window_id")
    d["e2"] = (d.ds_hat - d.probe_ds) ** 2
    per_cell = d.groupby(["model", "t", "cell_id"]).e2.mean() ** 0.5
    out = per_cell.groupby(["model", "t"]).agg(["mean", "size"]).reset_index().rename(columns={"mean": "rmse", "size": "cells"})
    return out.assign(dataset=DATASET_LABEL[(product, layer)])


def window_table(run: Run, feature_cols) -> pd.DataFrame:
    """Feature columns of a run's windows plus the window length n_days, which comes from windows.parquet
    (window length is not a model input since 2026-12-09, so features no longer carry it)."""
    f = pd.read_parquet(run.manifest["features"], columns=feature_cols)
    n = pd.read_parquet(Path(run.manifest["windows_dir"]) / "windows.parquet", columns=["window_id", "n_days"])
    return f.merge(n, on="window_id", how="left")


def drying_curves(run: Run, product, layer, min_days=8) -> pd.DataFrame:
    """Cell-equal mean Δs(t) of the probe and the uncorrected product over windows lasting >= min_days days (so
    every day t < min_days averages the same windows), from a CV run's train_cv windows only."""
    pred = pd.read_parquet(run.path / "predictions.parquet", filters=[("model", "==", "uncorrected")])
    days = pd.read_parquet(Path(run.manifest["windows_dir"]) / "window_days.parquet", columns=["window_id", "t", "valid", "probe_ds"])
    f = window_table(run, ["window_id", "cell_id", "product", "layer"])
    f = f[(f["product"] == product) & (f.layer == layer) & (f.n_days >= min_days)]
    d = pred[pred.t < min_days].merge(days[days.valid], on=["window_id", "t"]).merge(f, on="window_id")
    rows = []
    for series, col in (("probe", "probe_ds"), ("product", "ds_hat")):
        cell = d.groupby(["t", "cell_id"])[col].mean()
        g = cell.groupby("t").agg(["mean", "size"])
        rows += [{"dataset": DATASET_LABEL[(product, layer)], "series": series, "t": int(k), "mean_ds": v["mean"],
                  "cells": int(v["size"]), "windows": int(d.window_id.nunique())} for k, v in g.iterrows()]
    out = pd.DataFrame(rows)
    zero = out.drop_duplicates(["dataset", "series"]).assign(t=0, mean_ds=0.0)
    return pd.concat([zero, out], ignore_index=True).sort_values(["dataset", "series", "t"])


def drydown_fits(run: Run, product, layer, cache_dir: Path, min_days=8) -> pd.DataFrame:
    """Per-window exponential (tau) and q_stage2 (q) fits of the probe and the uncorrected product
    (sm_drydown.evaluate.drydowns.window_fits, drydown-q's default settings) on the windows of
    drying_curves (train_cv, lasting >= min_days days), each fitted on its full set of valid days. Cached in
    cache_dir and reused while the window set is unchanged."""
    from sm_drydown.evaluate import drydowns as D
    wdir = Path(run.manifest["windows_dir"])
    ids = set(pd.read_parquet(run.path / "predictions.parquet", columns=["window_id"],
                              filters=[("model", "==", "uncorrected")]).window_id)
    f = window_table(run, ["window_id", "cell_id", "station_id", "product", "layer"])
    f = f[(f["product"] == product) & (f.layer == layer) & (f.n_days >= min_days) & f.window_id.isin(ids)]
    key = hashlib.sha256("\n".join(sorted(f.window_id)).encode()).hexdigest()[:16]
    cache = cache_dir / f"drydown_fits_{product}_{layer}_{key}.parquet"
    if cache.exists():
        fits = pd.read_parquet(cache)
    else:
        windows = pd.read_parquet(wdir / "windows.parquet", columns=["window_id", "series_id", "layer", "depth_m"])
        days = pd.read_parquet(wdir / "window_days.parquet",
                               columns=["window_id", "t", "valid", "probe_theta", "product_theta"])
        pet = pd.read_parquet(wdir / "window_forcing.parquet", columns=["window_id", "t", "day_pet_mm"])
        fits = D.window_fits(windows[windows.window_id.isin(set(f.window_id))], days, pd.read_csv(wdir / "pairs.csv"),
                             pet.rename(columns={"day_pet_mm": "pet_mm"}))
        cache_dir.mkdir(parents=True, exist_ok=True)
        fits.to_parquet(cache, index=False)
    return fits.merge(f[["window_id", "cell_id", "station_id"]], on="window_id")


FIT_LABEL = {"tau_days_all": "tau (days), all converged fits", "tau_days_valid": "tau (days), valid fits",
             "q_all": "q, all converged fits", "q_valid": "q, valid fits"}


def drydown_fit_table(fits: dict) -> pd.DataFrame:
    """Cell-equal medians of probe and product tau and q (all and valid fits) on windows where both
    sides have the value, the product - probe difference with a 95% cell-bootstrap interval, and how many
    windows each side's fit gives the value on."""
    from sm_drydown.evaluate import drydowns as D
    rows = []
    for ds, m in fits.items():
        for metric in D.FIT_METRICS:
            r = D.paired(m, metric)
            rows.append({"dataset": ds, "quantity": FIT_LABEL[metric], "windows_total": len(m),
                         "probe_has": int(m[f"probe_{metric}"].notna().sum()),
                         "product_has": int(m[f"product_{metric}"].notna().sum()),
                         **{k: r.get(k) for k in ("windows", "cells", "probe", "product", "difference", "ci_lo", "ci_hi",
                                                  "share_cells_product_lower", "wilcoxon_p")}})
    return pd.DataFrame(rows)


def fig_drying(curves: pd.DataFrame, out: Path):
    sets = list(dict.fromkeys(curves.dataset))
    fig, axes = plt.subplots(1, len(sets), figsize=(4.0 * len(sets), 3.6), facecolor=M.SURFACE, sharey=True, squeeze=False)
    for ax, ds in zip(axes[0], sets):
        style(ax, "y")
        c = curves[curves.dataset == ds]
        for series, col, lab in (("probe", M.INK, "Probe"), ("product", C_UNCORR, "Product")):
            g = c[c.series == series]
            ax.plot(g.t, g.mean_ds, color=col, linewidth=2, marker="o", markersize=4)
            # the probe ends lower: put its label below its line end and the product's above, so they never collide
            ax.text(g.t.iat[-1] + 0.15, g.mean_ds.iat[-1], lab, color=M.INK2, fontsize=8,
                    va="top" if series == "probe" else "bottom")
        n = c.windows.max()
        ax.set_title(f"{ds}\n{int(c.cells.max())} cells, {n} windows", loc="left", color=M.INK, fontsize=9.5)
        ax.set_xlabel("Day of window, t", color=M.INK2, fontsize=9)
        ax.set_xlim(-0.3, c.t.max() + 1.6)
    axes[0][0].set_ylabel("Mean Δs (normalized units)", color=M.INK2, fontsize=9)
    fig.suptitle("Probe vs product drying (CV stations, windows of 8+ days)", x=0.01, ha="left",
                 color=M.INK, fontsize=11.5)
    save(fig, out, "Cell-equal means; each series in its own normalized units (1st-99th percentiles). Windows are chosen on the "
                   "probe's decline, so the probe's drop is favoured (an upper bound on the gap).")


def paired_delta(a: pd.DataFrame, b: pd.DataFrame, clim: pd.Series, rng, n_boot=1000) -> dict | None:
    """b minus a: per-window trajectory RMSE (window_id, cell_id, traj_rmse) paired on shared windows, averaged
    per cell, then over cells, with a cell-bootstrap 95% interval. Skill of each vs the pooled climatology
    (clim: window_id -> its RMSE) from the same cells' mean RMSE. None when nothing is shared."""
    j = a[["window_id", "cell_id", "traj_rmse"]].merge(b[["window_id", "traj_rmse"]], on="window_id", suffixes=("_a", "_b"))
    j = j.assign(clim=j.window_id.map(clim))
    if j.empty:
        return None
    cell = j.groupby("cell_id")[["traj_rmse_a", "traj_rmse_b", "clim"]].mean()
    diff = (cell.traj_rmse_b - cell.traj_rmse_a).to_numpy()
    boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(n_boot)]
    return {"cells": len(cell), "windows": len(j), "rmse_a": cell.traj_rmse_a.mean(), "rmse_b": cell.traj_rmse_b.mean(),
            "skill_a": 1 - cell.traj_rmse_a.mean() / cell.clim.mean(), "skill_b": 1 - cell.traj_rmse_b.mean() / cell.clim.mean(),
            "delta_b_minus_a": diff.mean(), "ci_lo": float(np.percentile(boots, 2.5)), "ci_hi": float(np.percentile(boots, 97.5))}


def _dataset_scores(run: Run, product: str, layer: str) -> pd.DataFrame:
    s = run.scores
    return s[(s["product"] == product) & (s.layer == layer)]


def input_change_comparison(previous: dict, current: dict, models, n_boot=1000, seed=0,
                            names=("previous", "current")) -> pd.DataFrame:
    """Per dataset ((product, layer) -> Run in both): the current run (b) minus an earlier run (a), per model,
    paired on the windows both scored (windows dropped since, e.g. the COSMOS and PBO_H2O surface series, are
    left out). Skill of both vs the current run's pooled climatology on those windows. names: the column
    suffixes of a and b."""
    rows, rng = [], np.random.default_rng(seed)
    for key in [k for k in DATASETS if k in previous and k in current]:
        old, new = _dataset_scores(previous[key], *key), _dataset_scores(current[key], *key)
        clim = new[new.model == "climatology"].set_index("window_id").traj_rmse
        for model in models:
            r = paired_delta(old[old.model == model], new[new.model == model], clim, rng, n_boot)
            if r:
                rows.append({"dataset": DATASET_LABEL[key], "model": model, **r})
    a, b = names
    return pd.DataFrame(rows).rename(columns={"rmse_a": f"rmse_{a}", "rmse_b": f"rmse_{b}", "skill_a": f"skill_{a}",
                                              "skill_b": f"skill_{b}", "delta_b_minus_a": f"delta_{b}_minus_{a}"})


def covariate_comparison(runs: dict, split: str, n_boot=1000, seed=0) -> pd.DataFrame:
    """Boosting minus boosting without covariates (same run, same windows), per dataset: what the covariates add."""
    rows, rng = [], np.random.default_rng(seed)
    for key, run in runs.items():
        s = _dataset_scores(run, *key)
        clim = s[s.model == "climatology"].set_index("window_id").traj_rmse
        r = paired_delta(s[s.model == "boosting_no_covariates"], s[s.model == "boosting"], clim, rng, n_boot)
        if r:
            rows.append({"split": split, "dataset": DATASET_LABEL[key], **r})
    return pd.DataFrame(rows).rename(columns={"rmse_a": "rmse_no_covariates", "rmse_b": "rmse_boosting",
                                              "skill_a": "skill_no_covariates", "skill_b": "skill_boosting",
                                              "delta_b_minus_a": "delta_boosting_minus_no_covariates"})


def layer_comparison(joint: Run, separate: dict, models, n_boot=1000, seed=0) -> pd.DataFrame:
    """Each L4 layer's CV scores: the model trained on that layer alone (separate[layer]) vs the joint model
    (both layers, layer as an input), paired per window, averaged per cell, then over cells. Skill vs the pooled
    climatology from the same cells' mean RMSE (climatology is fitted per layer, so it is the same in both runs)."""
    rows = []
    rng = np.random.default_rng(seed)
    for layer, sep in separate.items():
        a_all = joint.scores[joint.scores.layer == layer]
        clim = a_all[a_all.model == "climatology"].set_index("window_id").traj_rmse
        for model in models:
            a = a_all[a_all.model == model][["window_id", "cell_id", "traj_rmse"]]
            b = sep.scores[(sep.scores.model == model) & (sep.scores.layer == layer)][["window_id", "traj_rmse"]]
            if a.empty or b.empty:
                continue
            j = a.merge(b, on="window_id", suffixes=("_joint", "_sep")).assign(clim=lambda d: d.window_id.map(clim))
            cell = j.groupby("cell_id")[["traj_rmse_joint", "traj_rmse_sep", "clim"]].mean()
            diff = (cell.traj_rmse_sep - cell.traj_rmse_joint).to_numpy()
            boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(n_boot)]
            rows.append({"layer": layer, "model": model, "cells": len(cell), "windows": len(j),
                         "rmse_joint": cell.traj_rmse_joint.mean(), "rmse_separate": cell.traj_rmse_sep.mean(),
                         "skill_vs_climatology_joint": 1 - cell.traj_rmse_joint.mean() / cell.clim.mean(),
                         "skill_vs_climatology_separate": 1 - cell.traj_rmse_sep.mean() / cell.clim.mean(),
                         "delta_separate_minus_joint": diff.mean(),
                         "ci_lo": float(np.percentile(boots, 2.5)), "ci_hi": float(np.percentile(boots, 97.5))})
    return pd.DataFrame(rows)


EXAMPLE_MIN_DAYS, EXAMPLE_BAND, EXAMPLE_SEED = 8, 0.05, 0
EXAMPLE_GROUPS = ["lowest 5%", "middle 5% (median)", "highest 5%"]   # bands of the uncorrected product's RMSE


def best_overall_model(headline_tab: pd.DataFrame, candidates=LEARNED):
    """The candidate with the highest skill vs pooled climatology averaged over datasets (equal weight per
    dataset), among candidates scored on every dataset of the table; ties go to the earlier candidate.
    Returns (model, mean skill)."""
    t = headline_tab[headline_tab.model.isin(candidates)].dropna(subset=["skill_vs_climatology"])
    n_sets = headline_tab.dataset.nunique()
    g = t.groupby("model").skill_vs_climatology.agg(["mean", "size"])
    g = g[g["size"] == n_sets].reindex([m for m in candidates if m in g.index[g["size"] == n_sets]])
    if g.empty:
        raise ValueError("no candidate model is scored on every dataset")
    model = g["mean"].idxmax()
    return model, float(g.at[model, "mean"])


def select_example_windows(scores: pd.DataFrame, min_days=EXAMPLE_MIN_DAYS, band=EXAMPLE_BAND,
                           seed=EXAMPLE_SEED) -> pd.DataFrame:
    """Per (product, layer): three windows drawn at random (seeded) from three bands of the uncorrected
    product's trajectory RMSE against the probe, among windows with >= min_days scored days: the lowest
    `band` (percentile rank <= band), the `band` around the median (0.5 +- band/2) and the highest `band`
    (> 1 - band). Percentile rank = rank / count, ties broken by window_id. Each band's candidates exclude
    stations already picked for the dataset; an empty band gives no window. Returns the picks with their
    group (EXAMPLE_GROUPS) and percentile rank (column "percentile", 0-1)."""
    u = scores[(scores.model == "uncorrected") & (scores.n_scored >= min_days)]
    out = []
    for k, ((product, layer), g) in enumerate(u.groupby(["product", "layer"], sort=False)):
        rng = np.random.default_rng([seed, k])
        g = g.sort_values(["traj_rmse", "window_id"]).reset_index(drop=True)
        g["percentile"] = np.arange(1, len(g) + 1) / len(g)
        bands = {EXAMPLE_GROUPS[0]: g.percentile <= band,
                 EXAMPLE_GROUPS[1]: (g.percentile > 0.5 - band / 2) & (g.percentile <= 0.5 + band / 2),
                 EXAMPLE_GROUPS[2]: g.percentile > 1 - band}
        used = set()
        for group, mask in bands.items():
            cand = g[mask & ~g.station_id.isin(used)].sort_values("window_id")
            if cand.empty:
                continue
            pick = cand.iloc[[int(rng.integers(len(cand)))]].assign(group=group)
            used.add(pick.station_id.iat[0])
            out.append(pick)
    return (pd.concat(out, ignore_index=True) if out
            else u.iloc[:0].assign(percentile=pd.Series(dtype=float), group=pd.Series(dtype=str)))


def example_windows(run: Run, picks: pd.DataFrame, model: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-day series of the picked windows (probe Δs, the uncorrected product's and `model`'s CV held-out
    Δs, daily CHIRPS rain; Δs = 0 at t = 0 by definition) and their T14 rows. Invalid days are NaN for the
    Δs series (they are not scored)."""
    ids = list(picks.window_id)
    wdir = Path(run.manifest["windows_dir"])
    flt = [("window_id", "in", ids)]
    days = pd.read_parquet(wdir / "window_days.parquet", columns=["window_id", "t", "date", "valid", "probe_ds"], filters=flt)
    rain = F.rename_legacy(pd.read_parquet(wdir / "window_forcing.parquet", filters=flt))[["window_id", "t", "day_rain_mm"]]
    pred = pd.read_parquet(run.path / "predictions.parquet", columns=["window_id", "t", "model", "ds_hat"],
                           filters=flt + [("model", "in", ["uncorrected", model])])
    pred = pred.pivot_table(index=["window_id", "t"], columns="model", values="ds_hat").reset_index()
    d = days.merge(pred, on=["window_id", "t"], how="left").merge(rain, on=["window_id", "t"], how="left")
    for col in ("uncorrected", model):
        d.loc[d.t == 0, col] = 0.0
        d.loc[~d.valid, col] = np.nan
    d.loc[~d.valid, "probe_ds"] = np.nan
    windows = pd.read_parquet(wdir / "windows.parquet", columns=["window_id", "start", "n_days"], filters=flt)
    sc = run.scores[run.scores.window_id.isin(ids) & (run.scores.model == model)].set_index("window_id").traj_rmse
    tab = picks.merge(windows, on="window_id").assign(
        dataset=lambda x: [DATASET_LABEL[(p, l)] for p, l in zip(x["product"], x.layer)],
        start=lambda x: pd.to_datetime(x.start).dt.date.astype(str),
        uncorrected_traj_rmse=lambda x: x.traj_rmse, best_model=model,
        best_traj_rmse=lambda x: x.window_id.map(sc))
    tab = tab[["dataset", "group", "window_id", "station_id", "cell_id", "start", "n_days", "n_scored", "percentile",
               "uncorrected_traj_rmse", "best_model", "best_traj_rmse"]].rename(
        columns={"percentile": "uncorrected_percentile"})
    return d.sort_values(["window_id", "t"]), tab


def sample_table(cv: dict, temporal: dict) -> pd.DataFrame:
    rows = []
    for split, runs in (("CV (5 spatial folds)", cv), ("Temporal check (test 2024-2025)", temporal)):
        for (product, layer), r in runs.items():
            c = r.metrics[(r.metrics.stratum == "all") & (r.metrics.model == "uncorrected") & (r.metrics["product"] == product)
                          & (r.metrics.layer == layer)].set_index("metric").value
            rows.append({"split": split, "dataset": DATASET_LABEL[(product, layer)], "cells": int(c["n_cells"]),
                         "stations": int(c["n_stations"]), "windows": int(c["n_windows"]),
                         "train_windows": r.manifest.get("train_windows"), "test_windows": r.manifest.get("test_windows")})
    return pd.DataFrame(rows)


def tuning_table(runs: list) -> pd.DataFrame:
    rows = []
    for r in runs:
        for model, folds in r.manifest.get("chosen_params", {}).items():
            for fold, prm in folds.items():
                rows.append({"run": r.path.name, "model": model, "fold": fold, **prm})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figures

def fig_map(out: Path):
    split = pd.read_csv(paths.REPO / "config" / "split_assignment.csv")
    st = pd.read_csv(paths.GRIDDED_POINTS / "2015-2025" / "stations.csv")
    xy = M.station_xy(st[["station_id", "lat_deg", "lon_deg"]]).merge(split[["station_id", "role", "fold"]], on="station_id")
    states = M.conus_states(paths.DATA_ROOT / "reference" / "cb_2023_us_state_20m.zip")
    fig, ax = plt.subplots(figsize=(9, 5.6), facecolor=M.SURFACE)
    states.plot(ax=ax, color=M.SURFACE, edgecolor=M.OUTLINE, linewidth=0.6)
    groups = [("train_cv", "CV stations (5 spatial folds)", C_LEARNED, "o", True),
              ("test_region", "Held-out test regions (not scored)", M.INK2, "o", False),
              ("buffer_excluded", "Buffer (never used)", M.MUTED, "x", True)]
    for prefix, label, c, mk, filled in groups:
        g = xy[xy.role.str.startswith(prefix)]
        kw = {"color": c} if mk == "x" else {"facecolors": c if filled else "none", "edgecolors": c}
        ax.scatter(g.x, g.y, s=14, marker=mk, linewidths=0.9, label=f"{label}: {len(g)}", zorder=3, **kw)
    ax.set_axis_off()
    ax.legend(loc="lower left", frameon=False, fontsize=8.5)
    ax.set_title("ISMN stations by split role", loc="left", color=M.INK, fontsize=11)
    save(fig, out, "Stations with a colocated product series; one dot per station. Test regions: SW (AZ+NM), SE (AL+GA+FL+SC), N (MT+ND+SD+MN).")


def fig_skill(table: pd.DataFrame, out: Path, title: str, oracle_line: bool = False):
    sets = list(dict.fromkeys(table.dataset))
    refs = [("skill_vs_climatology", "Skill vs pooled climatology"), ("skill_vs_uncorrected", "Skill vs uncorrected product")]
    def applicable(ds):
        # SWI is a root-zone baseline: on surface layers it returns the product unchanged by construction
        t = table[table.dataset == ds]
        return [m for m in ORDER if m in set(t.model) and m != "persistence"
                and not (m.startswith("swi") and "root zone" not in ds)]
    rows = {ds: applicable(ds) for ds in sets}
    fig, axes = plt.subplots(len(sets), 2, figsize=(11, 0.32 * sum(map(len, rows.values())) + 0.7 * len(sets) + 1.4),
                             facecolor=M.SURFACE, squeeze=False,
                             gridspec_kw={"height_ratios": [len(rows[d]) + (0.7 if oracle_line else 0) for d in sets]})
    for i, ds in enumerate(sets):
        t = table[table.dataset == ds].set_index("model")
        models = rows[ds]
        for j, (col, lab) in enumerate(refs):
            ax = axes[i, j]
            style(ax)
            XMIN = -0.6                      # values below are drawn as an arrow at the edge with their value
            lows = [float(t.at[m, col + "_ci"].strip("[]").split(",")[0]) for m in models
                    if m in t.index and col in t and pd.notna(t.at[m, col])]
            xmin = max(min(lows + [0.0]) - 0.05, XMIN - 0.02)
            for k, model in enumerate(models):
                if model not in t.index or col not in t or pd.isna(t.at[model, col]):
                    continue
                lo, hi = (float(x) for x in t.at[model, col + "_ci"].strip("[]").split(","))
                v = t.at[model, col]
                if v < XMIN:
                    ax.annotate(f"{v:.2f}", (XMIN, k), xytext=(XMIN + 0.08, k), color=M.INK2, fontsize=7.5, va="center",
                                arrowprops={"arrowstyle": "->", "color": colour(model), "linewidth": 1.5})
                    continue
                ax.plot([max(lo, XMIN), hi], [k, k], color=colour(model), linewidth=2, solid_capstyle="round")
                ax.scatter([v], [k], s=36, color=colour(model), edgecolors=M.SURFACE, linewidths=1.5, zorder=3)
            ax.axvline(0, color=M.INK2, linewidth=0.8)
            if oracle_line and "skill_vs_climatology" == col and "site_climatology" in t.index:
                ov = t.at["site_climatology", col]
                ax.axvline(ov, color=C_ORACLE, linewidth=1.2)
                ax.text(ov, -0.55, " site climatology (oracle)", color=M.INK2, fontsize=7.5, va="bottom")
            ax.set_yticks(range(len(models)), [MODEL_LABEL[m] for m in models] if j == 0 else [])
            ax.set_ylim(len(models) - 0.5, -0.5 - (0.7 if oracle_line else 0))
            if i == 0:
                ax.set_title(lab, loc="left", color=M.INK, fontsize=10)
            if j == 0:
                ax.set_ylabel(ds, color=M.INK, fontsize=9.5)
            ax.set_xlim(xmin, max(ax.get_xlim()[1], 0.05))
    fig.suptitle(title, x=0.01, ha="left", color=M.INK, fontsize=11.5)
    save(fig, out, "Skill = 1 - RMSE_model / RMSE_ref; cell-equal trajectory RMSE of normalized Δs; bars: 95% cell-bootstrap intervals. "
                     "Blue: learned; orange: uncorrected; gray: baselines; aqua: oracles.")


def fig_rmse_by_day(curves: pd.DataFrame, best: dict, out: Path, title: str):
    sets = list(dict.fromkeys(curves.dataset))
    from matplotlib.lines import Line2D
    fig, axes = plt.subplots(1, len(sets), figsize=(4.2 * len(sets), 3.9), facecolor=M.SURFACE, sharey=True, squeeze=False)
    shown = curves[curves.cells >= MIN_CELLS]
    gap = 0.06 * shown.rmse.max()          # keep end labels apart (shared y axis)
    top = shown.rmse.max()
    for ax, ds in zip(axes[0], sets):
        style(ax, "y")
        c = curves[curves.dataset == ds]
        # uncorrected last and on top: early days it overlaps the others and must not be hidden under them
        lines = [("climatology", C_BASE, 2), (best[ds], C_LEARNED, 2), ("uncorrected", C_UNCORR, 3)]
        ends = []
        for model, col, z in lines:
            g = c[(c.model == model) & (c.cells >= MIN_CELLS)]
            if g.empty:                    # say so rather than drop the line silently
                print(f"warning: F4 {ds}: no {model} day with >= {MIN_CELLS} cells; line not drawn")
                continue
            ax.plot(g.t, g.rmse, color=col, linewidth=2, solid_capstyle="round", zorder=z)
            ends.append([g.rmse.iat[-1], g.t.iat[-1], MODEL_LABEL[model].replace(" (pooled)", "")])
        ends.sort()
        for k in range(1, len(ends)):
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + gap)
        for y, x, label in ends:
            ax.text(x + 0.15, y, label, color=M.INK2, fontsize=7.5, va="center")
        top = max([top] + [e[0] for e in ends])
        ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax.set_title(ds, loc="left", color=M.INK, fontsize=10)
        ax.set_xlabel("Day of window, t", color=M.INK2, fontsize=9)
        ax.set_xlim(0.5, 13.5)
    axes[0][0].set_ylim(0, top + gap)      # every line and end label in view, linear from 0
    axes[0][0].set_ylabel("RMSE of Δs (normalized)", color=M.INK2, fontsize=9)
    handles = [Line2D([], [], color=C_UNCORR, linewidth=2), Line2D([], [], color=C_BASE, linewidth=2),
               Line2D([], [], color=C_LEARNED, linewidth=2)]
    h = fig.get_figheight()
    fig.legend(handles, [MODEL_LABEL["uncorrected"], MODEL_LABEL["climatology"], "Best learned model (named at line end)"],
               loc="upper left", bbox_to_anchor=(0.01, 1 - 0.42 / h), frameon=False, fontsize=8.5, ncol=3)
    fig.suptitle(title, x=0.01, ha="left", color=M.INK, fontsize=11.5)
    save(fig, out, top_in=0.8, note=f"Cell-equal RMSE of Δs(t) at each day, days with >= {MIN_CELLS} cells; CV out-of-fold predictions. "
                                    "Blue: the best learned model per dataset by CV skill vs climatology.")


# F5 colours: orange stays the uncorrected product's; the learned models take blue, aqua and purple, an order that
# passes the dataviz palette checks (CVD and normal-vision separation of adjacent pairs) on the light surface
STRATA_LEARNED_COLORS = ["#257de0", "#00b894", "#8a5cd6"]
STRATA_XMIN = -1.0      # F5 axis floor: points below it sit at the edge with their value written beside them


def fig_strata(tab: pd.DataFrame, models, out: Path, title: str):
    """Skill vs pooled climatology by stratum; models are the learned models to show (the uncorrected product
    is added first when the table has it)."""
    if "uncorrected" in set(tab.model) and "uncorrected" not in models:
        models = ["uncorrected"] + list(models)
    learned_i = iter(STRATA_LEARNED_COLORS)
    colors = {m: C_UNCORR if m == "uncorrected" else next(learned_i) for m in models}
    sets = list(dict.fromkeys(tab.dataset))
    shown = tab[tab.model.isin(models)]
    xmax = float(np.nanmax(np.r_[shown.skill_vs_climatology, shown.ci_hi[shown.cells >= MIN_CELLS]])) + 0.04
    keys = [k for k in STRATA if k in set(tab.stratum) and levels(tab, k)]
    nrows = sum(len(levels(tab, k)) for k in keys)
    fig, axes = plt.subplots(len(keys), len(sets), figsize=(4.0 * len(sets) + 1.5, 0.36 * nrows + 1.8 * len(keys)),
                             facecolor=M.SURFACE, sharex=True, squeeze=False,
                             gridspec_kw={"height_ratios": [max(len(levels(tab, k)), 1) for k in keys]})
    for i, key in enumerate(keys):
        for j, ds in enumerate(sets):
            lv = levels(tab, key)
            ax = axes[i, j]
            style(ax)
            t = tab[(tab.dataset == ds) & (tab.stratum == key)]
            if key == "depth":           # probe depth bins differ by layer: show only those present
                lv = levels(tab[tab.dataset == ds], key)
            for mi, model in enumerate(models):
                g = t[t.model == model].set_index("level")
                off = (mi - (len(models) - 1) / 2) * 0.22
                for k, level in enumerate(lv):
                    if level not in g.index:
                        continue
                    r = g.loc[level]
                    enough = r.cells >= MIN_CELLS
                    col = colors[model]
                    if enough:
                        ax.plot([max(r.ci_lo, STRATA_XMIN), r.ci_hi], [k + off] * 2, color=col, linewidth=1.6)
                    x, clipped = max(r.skill_vs_climatology, STRATA_XMIN), r.skill_vs_climatology < STRATA_XMIN
                    ax.scatter([x], [k + off], s=30, marker="<" if clipped else "o",
                               facecolors=col if enough else "none", edgecolors=col, linewidths=1.2, zorder=3,
                               label=MODEL_LABEL[model] if (i == 0 and j == 0 and k == 0) else None)
                    if clipped:
                        ax.annotate(f"{r.skill_vs_climatology:.2f}", (x, k + off), xytext=(6, 0), textcoords="offset points",
                                    va="center", fontsize=7, color=M.INK2)
            ax.axvline(0, color=M.INK2, linewidth=0.8)
            ax.set_xlim(STRATA_XMIN - 0.03, xmax)
            ncell = t[t.model == models[-1]].set_index("level").cells
            ax.set_yticks(range(len(lv)), [f"{l}  (n={int(ncell.get(l, 0))})" if l in ncell else l for l in lv], fontsize=8)
            ax.set_ylim(len(lv) - 0.5, -0.5)
            if i == 0:
                ax.set_title(ds, loc="left", color=M.INK, fontsize=10)
            if j == 0:
                ax.set_ylabel(STRATUM_LABEL[key], color=M.INK, fontsize=8.5)
    for ax in axes[-1]:
        ax.set_xlabel("Skill vs pooled climatology", color=M.INK2, fontsize=9)
    h = fig.get_figheight()
    fig.legend(*axes[0][0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.42 / h),
               frameon=False, fontsize=8.5, ncol=len(models))
    fig.suptitle(title, x=0.01, ha="left", color=M.INK, fontsize=11.5)
    save(fig, out, top_in=0.8, note=f"CV, cell-equal. n = cells in the stratum. Hollow markers: fewer than {MIN_CELLS} cells (no interval drawn). "
                     "Skill vs the climatology fitted on all training windows, scored on the stratum's windows. "
                     f"Axis floor {STRATA_XMIN:g}: a triangle at the edge marks a lower skill, written beside it.")


def levels(tab, key):
    if STRATA[key]:
        present = set(tab[tab.stratum == key].level)
        return [l for l in STRATA[key] if l in present]
    lv = tab[tab.stratum == key].level.unique().tolist()
    return sorted(lv, key=lambda s: float(s.split()[0]) if s.split()[0].replace(".", "").isdigit() else 1e9)


def fig_importance(imp: pd.DataFrame, out: Path, title: str):
    sets = list(dict.fromkeys(imp.dataset))
    models = [m for m in ["boosting", "parametric_end_to_end", "sequence_lstm"] if m in set(imp.model)]
    groups = [g for g in GROUP_LABEL if g in set(imp.group)]
    fig, axes = plt.subplots(1, len(sets), figsize=(4.2 * len(sets) + 1.2, 0.42 * len(groups) + 1.8), facecolor=M.SURFACE,
                             sharey=True, squeeze=False)
    for ax, ds in zip(axes[0], sets):
        style(ax)
        t = imp[imp.dataset == ds]
        for mi, model in enumerate(models):
            g = t[t.model == model].set_index("group")
            off = (mi - (len(models) - 1) / 2) * 0.22
            for k, grp in enumerate(groups):
                if grp not in g.index:
                    continue
                r = g.loc[grp]
                ax.plot([100 * r.rise_min / r.base_rmse, 100 * r.rise_max / r.base_rmse], [k + off] * 2, color=CATEGORICAL[mi],
                        linewidth=1.4)
                ax.scatter([100 * r.relative_rise], [k + off], s=30, color=CATEGORICAL[mi], edgecolors=M.SURFACE, linewidths=1.2,
                           zorder=3, label=MODEL_LABEL[model] if (ax is axes[0][0] and k == 0) else None)
        ax.axvline(0, color=M.INK2, linewidth=0.8)
        ax.set_yticks(range(len(groups)), [GROUP_LABEL[g] for g in groups])
        ax.set_ylim(len(groups) - 0.5, -0.5)
        ax.set_title(ds, loc="left", color=M.INK, fontsize=10)
        ax.set_xlabel("RMSE rise when shuffled (% of base)", color=M.INK2, fontsize=9)
    h = fig.get_figheight()
    fig.legend(*axes[0][0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.42 / h),
               frameon=False, fontsize=8.5, ncol=3)
    fig.suptitle(title, x=0.01, ha="left", color=M.INK, fontsize=11.5)
    save(fig, out, top_in=0.8, note="Grouped permutation importance on CV held-out windows (3 shuffles per fold). Dot: mean over folds; bar: fold range (not a CI).")


def fig_layers(tab: pd.DataFrame, out: Path):
    layers = [l for l in ("surface", "rootzone") if l in set(tab.layer)]
    models = [m for m in ORDER if m in set(tab.model)]
    fig, axes = plt.subplots(1, len(layers), figsize=(4.4 * len(layers) + 1.6, 0.42 * len(models) + 1.7),
                             facecolor=M.SURFACE, squeeze=False, sharey=True)
    for j, layer in enumerate(layers):
        ax = axes[0, j]
        style(ax)
        g = tab[tab.layer == layer].set_index("model")
        for k, m in enumerate(models):
            if m not in g.index:
                continue
            r = g.loc[m]
            ax.plot([r.ci_lo, r.ci_hi], [k, k], color=C_LEARNED, linewidth=2)
            ax.scatter([r.delta_separate_minus_joint], [k], s=36, color=C_LEARNED, edgecolors=M.SURFACE,
                       linewidths=1.5, zorder=3)
        ax.axvline(0, color=M.INK2, linewidth=0.8)
        ax.set_ylim(len(models) - 0.5, -0.5)
        ax.tick_params(axis="y", labelleft=j == 0)  # shared y: blank labels on one panel would blank both
        ax.set_title(DATASET_LABEL[("l4", layer)], loc="left", color=M.INK, fontsize=10)
        ax.set_xlabel("RMSE trained separately minus jointly", color=M.INK2, fontsize=9)
    axes[0, 0].set_yticks(range(len(models)), [MODEL_LABEL[m] for m in models])
    fig.suptitle("L4: one model per layer vs one model for both layers (CV)", x=0.01, ha="left", color=M.INK, fontsize=11)
    save(fig, out, "Normalized Δs. Paired per-cell differences on shared windows; 95% cell-bootstrap intervals. "
                   "Below 0: training on the layer alone is better.")


def fig_example_windows(series: pd.DataFrame, tab: pd.DataFrame, model: str, mean_skill: float, out: Path):
    """One labelled row per dataset, one column per uncorrected-error band (EXAMPLE_GROUPS): Δs(t) of the
    probe, the uncorrected product and `model` (CV held-out) above that window's daily CHIRPS rain (its own
    small axis, shared scale)."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    sets = [DATASET_LABEL[k] for k in DATASETS if DATASET_LABEL[k] in set(tab.dataset)]
    groups = [g for g in EXAMPLE_GROUPS if g in set(tab.group)]
    fig, axes = plt.subplots(len(sets), len(groups), figsize=(4.4 * len(groups) + 0.8, 3.4 * len(sets) + 1.2),
                             facecolor=M.SURFACE, squeeze=False)
    rain_top = max(5.0, 1.15 * float(series.day_rain_mm.max(skipna=True) or 0))
    for i, ds in enumerate(sets):
        for j, group in enumerate(groups):
            ax = axes[i, j]
            rows = tab[(tab.dataset == ds) & (tab.group == group)]
            if rows.empty:
                ax.set_axis_off()
                continue
            r = rows.iloc[0]
            d = series[series.window_id == r.window_id].sort_values("t")
            style(ax, "y")
            ax.axhline(0, color=M.OUTLINE, linewidth=0.8)
            for col, c, z in (("probe_ds", M.INK, 3), ("uncorrected", C_UNCORR, 2), (model, C_LEARNED, 2)):
                ax.plot(d.t, d[col], color=c, linewidth=2, marker="o", markersize=3.5, zorder=z)
            xmax = max(d.t.max(), 1) + 0.5
            ax.set_xlim(-0.5, xmax)
            ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
            ax.tick_params(labelbottom=False)
            head = f"Uncorrected error: {group}\n" if i == 0 else ""
            ax.set_title(f"{head}{r.station_id}, {r.start} (percentile {100 * r.uncorrected_percentile:.0f})\n"
                         f"RMSE: uncorrected {r.uncorrected_traj_rmse:.2f}, {MODEL_LABEL[model].lower()} "
                         f"{r.best_traj_rmse:.2f}", loc="left", color=M.INK, fontsize=8.5)
            if j == 0:
                ax.set_ylabel("Δs (normalized)", color=M.INK2, fontsize=8.5)
                # row label: the dataset, bold, left of the y label; attached to the axes (offset in points)
                # so tight_layout makes room for it and it follows the row
                ax.annotate(ds, xy=(0, 0.2), xycoords="axes fraction", xytext=(-58, 0), textcoords="offset points",
                            rotation=90, ha="right", va="center", color=M.INK, fontsize=10.5, fontweight="bold")
            rax = ax.inset_axes([0, -0.42, 1, 0.3])   # the rain panel: its own small axis under the Δs panel
            style(rax, "y")
            rax.bar(d.t, d.day_rain_mm.fillna(0), width=0.7, color=C_BASE, linewidth=0)
            rax.set_xlim(-0.5, xmax)
            rax.set_ylim(0, rain_top)
            rax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
            rax.yaxis.set_major_locator(plt.MaxNLocator(2))
            if j == 0:
                rax.set_ylabel("mm/day", color=M.INK2, fontsize=8)
            if i == len(sets) - 1:
                rax.set_xlabel("Day of window, t", color=M.INK2, fontsize=8.5)
    handles = [Line2D([], [], color=M.INK, linewidth=2, marker="o", markersize=3.5),
               Line2D([], [], color=C_UNCORR, linewidth=2, marker="o", markersize=3.5),
               Line2D([], [], color=C_LEARNED, linewidth=2, marker="o", markersize=3.5), Patch(color=C_BASE)]
    h = fig.get_figheight()
    fig.legend(handles, ["Probe (truth)", MODEL_LABEL["uncorrected"], f"{MODEL_LABEL[model]} (CV held-out prediction)",
                         "CHIRPS rain (mm/day)"], loc="upper left", bbox_to_anchor=(0.01, 1 - 0.42 / h), frameon=False,
               fontsize=8.5, ncol=4)
    fig.suptitle("Example windows across the uncorrected product's error range, with the best correction (CV)",
                 x=0.01, ha="left", color=M.INK, fontsize=11.5)
    # the rain insets scale with their panels, so one tight_layout pass overestimates the row gaps: settle first
    for _ in range(2):
        fig.tight_layout(rect=(0, 0.08, 1, 1 - 0.8 / h), h_pad=2.0)
    save(fig, out, top_in=0.8, note=(
        f"Rows: datasets. Columns: one CV window drawn at random (seed {EXAMPLE_SEED}) from the lowest 5%, the middle 5% "
        f"(around the median) and the highest 5% of the uncorrected product's trajectory RMSE against the probe, among "
        f"windows with >= {EXAMPLE_MIN_DAYS} scored days, one per station (table T14). Best overall learned model: "
        f"{MODEL_LABEL[model]} (mean CV skill vs pooled climatology over the three datasets {mean_skill:.3f}, table T2). "
        "Δs in normalized units (probe and product each scaled by their own 1st-99th percentiles; the correction "
        "predicts the probe's); Δs = 0 at t = 0; gaps: unscored (invalid) days. Rain: daily CHIRPS at the station, "
        "same scale in every panel."))


# ---------------------------------------------------------------- main

def md_table(df: pd.DataFrame, floatfmt=3) -> str:
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.{floatfmt}f}")
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    return head + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cv", nargs="+", required=True)
    p.add_argument("--temporal", nargs="*", default=[])
    p.add_argument("--oracles", nargs="*", default=[])
    p.add_argument("--layer-runs", nargs="*", default=[],
                   help="L4 CV runs trained on one layer (train.py --layers), compared with the joint L4 CV run")
    p.add_argument("--previous", nargs="*", default=[],
                   help="CV runs with the inputs before the 2026-12-09 change, paired with the --cv run of the same "
                        "product and layer (table T15)")
    p.add_argument("--depth-runs", nargs="*", default=[],
                   help="CV and temporal runs with probe depth and layer as inputs and COSMOS/PBO_H2O surface "
                        "targets (before the second 2026-12-09 change), paired with the --cv / --temporal run of "
                        "the same product, layer and mode (table T17)")
    p.add_argument("--out-dir", type=Path, default=paths.DATA_ROOT / "reports" / "2015-2025")
    a = p.parse_args()
    fig_dir, tab_dir = a.out_dir / "figures", a.out_dir / "tables"
    tab_dir.mkdir(parents=True, exist_ok=True)
    cv_runs, t_runs = load(a.cv), load(a.temporal)
    for r in cv_runs:
        if r.mode not in ("cv",):
            raise SystemExit(f"{r.path}: --cv takes CV runs (mode {r.mode})")
    cv, temporal = by_dataset(cv_runs), by_dataset(t_runs)
    tables = {}

    tables["T1_sample"] = sample_table(cv, temporal)
    tables["T2_cv_headline"] = headline(cv)
    tables["T3_cv_per_fold"] = per_fold(cv)
    t4 = headline(temporal)
    for o in load(a.oracles):          # extra oracles from a separate temporal run on the same windows
        oh = headline(by_dataset([o]))
        have = set(zip(t4.dataset, t4.model))
        keep = oh.model.isin(ORACLES) & pd.Series([(d, m) not in have for d, m in zip(oh.dataset, oh.model)], index=oh.index)
        t4 = pd.concat([t4, oh[keep]], ignore_index=True)
    tables["T4_temporal"] = t4
    for k in ("T2_cv_headline", "T3_cv_per_fold", "T4_temporal"):   # SWI applies to root zone only (surface: product unchanged)
        t = tables[k]
        tables[k] = t[~(t.model.str.startswith("swi") & ~t.dataset.str.contains("root zone"))].reset_index(drop=True)
    learned = [m for m in ["boosting", "parametric_end_to_end", "sequence_lstm"] if m in set(tables["T2_cv_headline"].model)]
    tables["T5_cv_strata"] = strata(cv, learned + ["uncorrected", "global_rescale_t"])
    best = (tables["T2_cv_headline"][tables["T2_cv_headline"].model.isin(LEARNED)]
            .sort_values("skill_vs_climatology", ascending=False).drop_duplicates("dataset").set_index("dataset").model.to_dict())

    imp = []
    for (product, layer), r in cv.items():
        ds = DATASET_LABEL[(product, layer)]
        f = r.path / "importance.csv"
        if f.exists():
            i = pd.read_csv(f)
            i = i[i.inputs.notna()]
            if "layer" not in i:
                raise SystemExit(f"{f}: importance without a layer column; rerun scripts/evaluate/interpret.py")
            i = i[i.layer == layer]
            s = (i.groupby(["model", "group"]).agg(rmse_rise=("rmse_rise", "mean"), rise_min=("rmse_rise", "min"),
                                                   rise_max=("rmse_rise", "max"), relative_rise=("relative_rise", "mean"),
                                                   base_rmse=("base_rmse", "mean"), folds=("fold", "nunique")).reset_index())
            imp.append(s.assign(dataset=ds))
    if imp:
        imp = pd.concat(imp, ignore_index=True)
        tables["T6_importance"] = imp
    sep = {}
    for r in load(a.layer_runs):
        if r.mode != "cv" or not r.manifest.get("layers") or len(r.manifest["layers"]) != 1:
            raise SystemExit(f"{r.path}: --layer-runs takes CV runs of one layer (train.py --layers)")
        sep[r.manifest["layers"][0]] = r
    if sep and ("l4", "surface") in cv:
        tables["T13_layers"] = layer_comparison(cv[("l4", "surface")], sep, [m for m in ORDER if m in LEARNED])
    if a.previous:
        tables["T15_previous_inputs"] = input_change_comparison(by_dataset(load(a.previous)), cv,
                                                                [m for m in ORDER if m in LEARNED])
    if a.depth_runs:
        dr = load(a.depth_runs)
        t17 = [input_change_comparison(by_dataset([r for r in dr if r.mode == mode]), cur, [m for m in ORDER if m in LEARNED],
                                       names=("depth", "current")).assign(split=label)
               for mode, cur, label in (("cv", cv, "CV"), ("temporal", temporal, "temporal"))]
        tables["T17_depth_inputs"] = pd.concat(t17, ignore_index=True)
    cov = pd.concat([covariate_comparison(cv, "CV"), covariate_comparison(temporal, "temporal")], ignore_index=True)
    if len(cov):
        tables["T16_covariates"] = cov
    tables["T9_tuning"] = tuning_table(cv_runs + t_runs + list(sep.values()))
    tables["T10_compute"] = pd.DataFrame([{"run": r.path.name, "model": m, "seconds": s}
                                          for r in cv_runs + t_runs for m, s in r.manifest.get("seconds", {}).items()])

    fig_map(fig_dir / "F1_stations.png")
    dry = pd.concat([drying_curves(r, prod, lay) for (prod, lay), r in cv.items()], ignore_index=True)
    tables["T0_drying_curves"] = dry
    tables["T12_drydown_fits"] = drydown_fit_table(
        {DATASET_LABEL[(prod, lay)]: drydown_fits(r, prod, lay, a.out_dir / "cache") for (prod, lay), r in cv.items()})
    fig_drying(dry, fig_dir / "F0_probe_vs_product.png")
    fig_skill(tables["T2_cv_headline"], fig_dir / "F2_skill_cv.png", "Spatial cross-validation: skill of each correction")
    if len(t4):
        fig_skill(t4, fig_dir / "F3_skill_temporal.png", "Temporal check (train before 2024, test 2024-2025 at the same stations)",
                  oracle_line=True)
    curves = pd.concat([rmse_by_day(r, prod, lay, ["uncorrected", "climatology", best[DATASET_LABEL[(prod, lay)]]], max_t=13)
                        for (prod, lay), r in cv.items()], ignore_index=True)
    tables["T11_rmse_by_day"] = curves
    fig_rmse_by_day(curves, best, fig_dir / "F4_rmse_by_day.png", "Where along the window the error sits (CV)")
    fig_strata(tables["T5_cv_strata"], learned, fig_dir / "F5_skill_by_stratum.png",
               "Skill vs pooled climatology by season, climate, land cover and depth (CV)")
    if "T6_importance" in tables:
        fig_importance(tables["T6_importance"], fig_dir / "F6_importance.png", "What the corrections rely on (CV)")
    if "T13_layers" in tables and len(tables["T13_layers"]):
        fig_layers(tables["T13_layers"], fig_dir / "F9_layers.png")
    overall, overall_skill = best_overall_model(tables["T2_cv_headline"])
    ex_series, ex_tab = [], []
    for (prod, lay), r in cv.items():
        s = r.scores[(r.scores["product"] == prod) & (r.scores.layer == lay)]
        d, t = example_windows(r, select_example_windows(s), overall)
        ex_series.append(d)
        ex_tab.append(t)
    tables["T14_example_windows"] = pd.concat(ex_tab, ignore_index=True)
    fig_example_windows(pd.concat(ex_series, ignore_index=True), tables["T14_example_windows"], overall, overall_skill,
                        fig_dir / "F10_example_windows.png")

    md = []
    for name, df in tables.items():
        df.to_csv(tab_dir / f"{name}.csv", index=False)
        if name not in ("T11_rmse_by_day",):
            md.append(f"## {name}\n\n{md_table(df)}\n")
    (a.out_dir / "tables.md").write_text("\n".join(md))
    (a.out_dir / "manifest.json").write_text(json.dumps({
        "cv": a.cv, "temporal": a.temporal, "oracles": a.oracles, "layer_runs": a.layer_runs, "previous": a.previous,
        "depth_runs": a.depth_runs,
        "best_learned_by_dataset": best,
        "best_learned_overall": {"model": overall, "mean_skill_vs_climatology": overall_skill},
        "min_cells_for_intervals": MIN_CELLS, "figures": sorted(p.name for p in fig_dir.glob("*.png")),
        "tables": sorted(tables), "created": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2))
    print(f"wrote {len(list(fig_dir.glob('*.png')))} figures and {len(tables)} tables in {a.out_dir}")


if __name__ == "__main__":
    main()

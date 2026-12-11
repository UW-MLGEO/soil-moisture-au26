"""Scores of predicted probe trajectories Δs(t) (docs/project_summary.md, Methods and evaluation; P5 rules 4-5).

Predictions are long: window_id, t, model, fold, ds_hat. The truth is window_days' probe_ds on valid
days with t >= 1 (Δs(0) = 0 by construction). Per window: trajectory RMSE and MAE, the error at day 4
(D4) and at the last valid day (D_end), and the late-rate error (day 3 to end, per day); all in
normalized units (s per day for the rate).

Summaries are cell-equal by default: each product cell's windows are averaged, then cells are
averaged ("cell" weighting; stations sharing a cell share its weight, sm_drydown.prepare.cells);
"unweighted" averages windows. Skill = 1 - RMSE_model / RMSE_ref, both cell-equal trajectory RMSE on
the same windows; a reference may be another model (e.g. boosting against global_rescale). 95% intervals
resample cells with replacement (paired for skill); skill also gets a paired interval from resampling the
300 km CV blocks with all their cells (block_ci_lo, block_ci_hi), since neighbouring cells share errors. The RMSE components
overall / within / between come from sm_drydown.evaluate.metrics.decompose on day residuals, grouped by
cell. Output rows (docs/project_summary.md, Methods: reporting) have the columns model, product, layer, fold, stratum, metric, weighting, component, value,
ci_lo, ci_hi, block_ci_lo, block_ci_hi.
"""

import numpy as np
import pandas as pd

from sm_drydown.evaluate.metrics import decompose

WINDOW_METRICS = ["traj_rmse", "traj_mae", "d4_abs_err", "dend_abs_err", "late_rate_abs_err"]


def score_days(pred: pd.DataFrame, days: pd.DataFrame, windows: pd.DataFrame) -> pd.DataFrame:
    """Predictions joined to the truth on scored days (valid, t >= 1), with station, cell, product and layer.

    windows must carry cell_id (from the features table)."""
    truth = days[days.valid & (days.t >= 1)][["window_id", "t", "probe_ds"]]
    meta = windows[["window_id", "station_id", "cell_id", "product", "layer"]]
    return pred.merge(truth, on=["window_id", "t"], how="inner").merge(meta, on="window_id", how="left")


def window_scores(scored: pd.DataFrame) -> pd.DataFrame:
    """One row per (model, window): WINDOW_METRICS plus station_id, cell_id, product, layer, fold, n_scored."""
    rows = []
    keys = ["model", "window_id"]
    for (model, wid), g in scored.sort_values(keys + ["t"]).groupby(keys, sort=False):
        t, y, yh = g.t.to_numpy(), g.probe_ds.to_numpy(float), g.ds_hat.to_numpy(float)
        e = yh - y
        at4 = np.flatnonzero(t == 4)
        late = t >= 3
        tl = t[late]

        def rate(v):
            return (v[late][0] - v[late][-1]) / (tl[-1] - tl[0]) if len(tl) >= 2 and tl[-1] > tl[0] else np.nan

        rows.append({"model": model, "window_id": wid, "station_id": g.station_id.iat[0], "cell_id": g.cell_id.iat[0], "product": g["product"].iat[0],
                     "layer": g.layer.iat[0], "fold": g.fold.iat[0] if "fold" in g else "all", "n_scored": len(g),
                     "traj_rmse": float(np.sqrt(np.mean(e ** 2))), "traj_mae": float(np.mean(np.abs(e))),
                     "d4_abs_err": float(abs(e[at4[0]])) if len(at4) else np.nan,
                     "dend_abs_err": float(abs(e[-1])), "late_rate_abs_err": float(abs(rate(yh) - rate(y)))})
    return pd.DataFrame(rows)


def group_means(values: pd.Series, groups: pd.Series) -> pd.Series:
    return values.groupby(groups.to_numpy()).mean().dropna()


def central(values: pd.Series, groups: pd.Series, weighting: str = "cell") -> float:
    """Cell-equal mean (weighting "cell": groups = cell ids) or plain mean of windows ("unweighted")."""
    v = values.dropna()
    if v.empty:
        return np.nan
    return float(group_means(v, groups[v.index]).mean() if weighting == "cell" else v.mean())


def boot_central(values: pd.Series, groups: pd.Series, n: int = 1000, seed: int = 0):
    """95% interval of the group-equal mean, resampling groups (cells)."""
    per = group_means(values, groups).to_numpy()
    if len(per) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    return tuple(np.quantile(per[rng.integers(0, len(per), (n, len(per)))].mean(axis=1), [0.025, 0.975]))


def _paired_ratio_ci(a: np.ndarray, b: np.ndarray, groups, n: int, seed: int):
    """95% interval of 1 - mean(a) / mean(b) over cells, resampling groups of cells (cells themselves, or
    blocks) with replacement; the same draws for a and b (paired). Needs >= 5 groups."""
    g = pd.DataFrame({"a": a, "b": b, "g": np.asarray(groups)}).groupby("g")[["a", "b"]].sum()
    if len(g) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (n, len(g)))
    lo, hi = np.quantile(1 - g.a.to_numpy()[idx].sum(axis=1) / g.b.to_numpy()[idx].sum(axis=1), [0.025, 0.975])
    return float(lo), float(hi)


def skill_intervals(model: pd.DataFrame, ref: pd.DataFrame, cell_block: pd.Series | None = None, n: int = 1000,
                    seed: int = 0) -> dict:
    """1 - RMSE_model / RMSE_ref on the windows both scored, cell-equal, with a paired cell bootstrap
    (ci_lo, ci_hi) and, given each cell's block (cell_block: block_id by cell_id), a paired block bootstrap
    (block_ci_lo, block_ci_hi) that resamples whole blocks with all their cells. A cell with no block counts
    as a block of its own. Intervals need >= 5 cells or blocks."""
    out = {"value": np.nan, "ci_lo": np.nan, "ci_hi": np.nan, "block_ci_lo": np.nan, "block_ci_hi": np.nan}
    both = model[["window_id", "cell_id", "traj_rmse"]].merge(ref[["window_id", "traj_rmse"]], on="window_id",
                                                              suffixes=("", "_ref")).dropna()
    if both.empty:
        return out
    pm = both.groupby("cell_id")[["traj_rmse", "traj_rmse_ref"]].mean()
    a, b = pm.traj_rmse.to_numpy(), pm.traj_rmse_ref.to_numpy()
    out["value"] = float(1 - a.mean() / b.mean())
    out["ci_lo"], out["ci_hi"] = _paired_ratio_ci(a, b, np.arange(len(pm)), n, seed)
    if cell_block is not None:
        blocks = pm.index.to_series().map(cell_block)
        blocks = blocks.where(blocks.notna(), "cell:" + pm.index.to_series().astype(str)).astype(str)
        out["block_ci_lo"], out["block_ci_hi"] = _paired_ratio_ci(a, b, blocks.to_numpy(), n, seed)
    return out


def skill(model: pd.DataFrame, ref: pd.DataFrame, n: int = 1000, seed: int = 0) -> tuple[float, float, float]:
    """1 - RMSE_model / RMSE_ref on the windows both scored, cell-equal, with a paired cell bootstrap."""
    s = skill_intervals(model, ref, None, n, seed)
    return s["value"], s["ci_lo"], s["ci_hi"]


def cell_blocks(windows: pd.DataFrame, station_block: pd.Series) -> pd.Series:
    """Each product cell's block: the most common block_id of its windows' stations (station_block:
    block_id by station_id). Cells are ~10 km and blocks 300 km, so a cell rarely spans two blocks."""
    b = windows[["cell_id", "station_id"]].assign(block=windows.station_id.map(station_block)).dropna()
    return b.groupby("cell_id").block.agg(lambda s: s.mode().iat[0])


def summarize(scored: pd.DataFrame, refs=("uncorrected",), strata=(), windows: pd.DataFrame | None = None,
              n_boot: int = 1000, cell_block: pd.Series | None = None, min_cells: int = 0) -> pd.DataFrame:
    """Long metrics table for every model, overall and within each stratum column (taken from windows).
    Skill rows carry a paired block-bootstrap interval (block_ci_lo, block_ci_hi) when cell_block (block_id
    by cell_id) is given; every other row leaves those columns empty. A stratum group in which the model has
    fewer than min_cells cells gets its count rows (n_cells, n_stations, n_windows) only; "all" always gets
    every row."""
    ws = window_scores(scored)
    if strata:
        ws = ws.merge(windows[["window_id", *strata]], on="window_id", how="left")
    groups = [("all", None)] + [(col, col) for col in strata]
    rows = []
    for (product, layer), part in ws.groupby(["product", "layer"]):
        for label, col in groups:
            for value, g in ([("all", part)] if col is None else part.groupby(col)):
                stratum = "all" if col is None else f"{label}={value}"
                for model, m in g.groupby("model"):
                    base = {"model": model, "product": product, "layer": layer, "fold": "all", "stratum": stratum,
                            "block_ci_lo": np.nan, "block_ci_hi": np.nan}
                    for count, value in (("n_cells", m.cell_id.nunique()), ("n_stations", m.station_id.nunique()),
                                         ("n_windows", m.window_id.nunique())):
                        rows.append({**base, "metric": count, "weighting": "none", "component": "overall",
                                     "value": float(value), "ci_lo": np.nan, "ci_hi": np.nan})
                    if col is not None and m.cell_id.nunique() < min_cells:
                        continue
                    for metric in WINDOW_METRICS:
                        for weighting in ("cell", "unweighted"):
                            lo, hi = (boot_central(m[metric].dropna(), m.cell_id[m[metric].notna()], n_boot)
                                      if weighting == "cell" else (np.nan, np.nan))
                            rows.append({**base, "metric": metric, "weighting": weighting, "component": "overall",
                                         "value": central(m[metric], m.cell_id, weighting), "ci_lo": lo, "ci_hi": hi})
                    for ref in refs:
                        r = g[g.model == ref]
                        if model != ref and len(r):
                            sk = skill_intervals(m, r, cell_block, n_boot)
                            rows.append({**base, "metric": f"skill_vs_{ref}", "weighting": "cell",
                                         "component": "overall", **sk})
                    if col is None:
                        d = scored[(scored.model == model) & (scored["product"] == product) & (scored.layer == layer)]
                        comp = decompose(d.probe_ds, d.ds_hat, d.cell_id)
                        for component, key in (("overall", "rmse"), ("within", "rmse_within"), ("between", "rmse_between")):
                            rows.append({**base, "metric": "day_rmse", "weighting": "cell", "component": component,
                                         "value": comp[key], "ci_lo": np.nan, "ci_hi": np.nan})
    return pd.DataFrame(rows)


def offset_ceiling(days: pd.DataFrame, by=("cell_id", "t"), n_boot: int = 1000, seed: int = 0) -> dict:
    """How much of the uncorrected product's Δs error a correction that learns only group offsets could remove.

    days: scored window days (t >= 1, valid) with window_id, t, cell_id, probe_ds, product_ds. The error
    e = product_ds - probe_ds is split into a between-group part, each group's mean e (groups: by, e.g. cell x
    day t, or cell alone), and the within-group remainder r = e - that mean. Weights are cell-equal, as in the
    training loss: each cell carries equal weight, each of its windows an equal share, spread evenly over the
    window's days; group means use the same weights, so MSE = MSE_between + MSE_within exactly.

    Returns:
    - rmse, rmse_between, rmse_within: the day-level components;
    - ceiling_day = 1 - rmse_within / rmse;
    - ceiling_traj with ci_lo/ci_hi: the same as a skill, i.e. 1 - (cell-equal mean of per-window trajectory
      RMSE of r) / (the same for e), the definition of skill_vs_uncorrected, with a paired cell bootstrap;
    - cells, windows.

    The group means are computed on the same windows they correct (in sample), so this is an upper reference
    for what offsets learned per cell (or cell and day) can gain, not a model."""
    d = days[(days.t >= 1)].dropna(subset=["probe_ds", "product_ds"]).copy()
    d["e"] = d.product_ds - d.probe_ds
    nd = d.groupby("window_id").t.transform("size")
    nw = d.groupby("cell_id").window_id.transform("nunique")
    d["w"] = 1.0 / (nd * nw)
    keys = list(by)
    d["ebar"] = (d.w * d.e).groupby([d[k] for k in keys]).transform("sum") / d.w.groupby([d[k] for k in keys]).transform("sum")
    d["r"] = d.e - d.ebar
    W = d.w.sum()
    mse, mse_b, mse_w = (float((d.w * v ** 2).sum() / W) for v in (d.e, d.ebar, d.r))
    traj = d.groupby("window_id").agg(cell_id=("cell_id", "first"), re=("e", lambda v: np.sqrt(np.mean(v ** 2))),
                                      rr=("r", lambda v: np.sqrt(np.mean(v ** 2))))
    pc = traj.groupby("cell_id")[["re", "rr"]].mean()
    value = 1 - pc.rr.mean() / pc.re.mean()
    lo = hi = np.nan
    if len(pc) >= 5:
        idx = np.random.default_rng(seed).integers(0, len(pc), (n_boot, len(pc)))
        lo, hi = np.quantile(1 - pc.rr.to_numpy()[idx].mean(axis=1) / pc.re.to_numpy()[idx].mean(axis=1), [0.025, 0.975])
    return {"rmse": np.sqrt(mse), "rmse_between": np.sqrt(mse_b), "rmse_within": np.sqrt(mse_w),
            "ceiling_day": 1 - np.sqrt(mse_w) / np.sqrt(mse), "ceiling_traj": float(value), "ci_lo": float(lo),
            "ci_hi": float(hi), "cells": int(len(pc)), "windows": int(len(traj))}

"""τ error, the secondary metric for predicted trajectories (docs/project_summary.md, Methods and evaluation).

Each model's prediction is turned into a probe-space trajectory and fitted with the same exponential as
RQ1, sm_drydown.evaluate.drydowns.fit_exponential (drydown-q's fit_event, default settings). That fit is
theta(t) = theta_w + (theta_0 - theta_w) exp(-t / tau), with theta_0 = min(window max, hi) and theta_w free
in [lo, window min].

- The trajectory starts at the probe's own day-0 value: theta_hat(0) = theta_probe(0) and
  theta_hat(t) = theta_probe(0) + (hi - lo) Δŝ(t) on the window's valid days, t >= 1. Here lo and hi are
  the probe series' 1st and 99th percentiles (pairs.csv), so theta_hat is s_probe(0) + Δŝ(t) in the
  probe's volumetric units. It is fitted with the probe's constants, so every model shares the probe's
  start and bounds.
- The uncorrected product's trajectory is therefore s_probe(0) + Δs_product(t). This differs from RQ1's
  product fit, which is the product's own theta series with the product's percentiles.
- The probe's τ is the same fit of its own theta series, as in RQ1. Only windows where the probe fit is
  valid (R² >= 0.7, 0 < τ < 1000 d) are compared. A model fit fails where it does not converge, including
  where theta_hat drops below lo, which empties the theta_w bounds.
- Windows need >= 2 valid days and a last valid day >= 4, as in drydowns.window_fits.

The error is τ_model − τ_probe in days, per window. It is summarized as the cell-equal median (the median
over product cells of each cell's median, metrics.group_median), with 95% intervals from resampling cells
and, separately, the 300 km CV blocks (metrics.boot_group_median, boot_block_group_median). There are two
versions: from every converged model fit (tau_err_days_all) and from model fits that are themselves valid
(tau_err_days_valid).
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D
from sm_drydown.evaluate.metrics import boot_block_group_median, boot_group_median, group_median


def _fit_chunk(args) -> list[dict]:
    days, pred, const, models = args
    rows = []
    pred = pred.set_index(["window_id", "model"]).sort_index() if len(pred) else pred
    for wid, g in days.groupby("window_id", sort=False):
        t = g.t.to_numpy()
        if len(t) < 2 or t[-1] < 4:
            continue
        lo, hi = const.loc[wid, "probe_lo"], const.loc[wid, "probe_hi"]
        theta = g.probe_theta.to_numpy(float)
        p = D.fit_exponential(t, theta, np.full(len(t), np.nan), lo, hi, 1.0)
        rows.append({"window_id": wid, "model": "probe", **p})
        if not np.isfinite(p["tau_days_valid"]):
            continue
        for model in models:
            if (wid, model) not in pred.index:
                continue
            ph = pred.loc[(wid, model)]
            ds = pd.Series(ph.ds_hat.to_numpy(float), index=ph.t.to_numpy()).reindex(t[1:])
            keep = np.r_[True, ds.notna().to_numpy()]
            th = np.r_[theta[0], theta[0] + (hi - lo) * ds.to_numpy()][keep]
            tt = t[keep]
            r = (D.fit_exponential(tt, th, np.full(len(tt), np.nan), lo, hi, 1.0) if len(tt) >= 2 and tt[-1] >= 4
                 else {"tau_days_all": np.nan, "tau_days_valid": np.nan, "tau_r2": np.nan})
            rows.append({"window_id": wid, "model": model, **r})
    return rows


def window_taus(pred: pd.DataFrame, days: pd.DataFrame, windows: pd.DataFrame, pairs: pd.DataFrame,
                models, jobs: int = 1) -> pd.DataFrame:
    """One row per (window, series): model "probe" for every fitted window, and each of models on windows
    whose probe fit is valid; columns tau_days_all, tau_days_valid, tau_r2.

    pred: window_id, t, model, ds_hat. days: window_days (t, valid, probe_theta). windows: window_id,
    series_id. pairs: series_id, probe_lo, probe_hi."""
    const = windows[["window_id", "series_id"]].merge(pairs[["series_id", "probe_lo", "probe_hi"]], on="series_id")
    const = const[const.window_id.isin(set(pred.window_id))].set_index("window_id")   # the run's windows only
    d = days[days.valid & days.window_id.isin(const.index)][["window_id", "t", "probe_theta"]].sort_values(["window_id", "t"])
    p = pred[pred.model.isin(models) & (pred.t >= 1)][["window_id", "t", "model", "ds_hat"]]
    ids = np.sort(d.window_id.unique())
    chunks = [set(c) for c in np.array_split(ids, max(jobs * 8, 1)) if len(c)]
    tasks = [(d[d.window_id.isin(c)], p[p.window_id.isin(c)], const.loc[sorted(c)], list(models)) for c in chunks]
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            rows = [r for part in ex.map(_fit_chunk, tasks) for r in part]
    else:
        rows = [r for task in tasks for r in _fit_chunk(task)]
    return pd.DataFrame(rows, columns=["window_id", "model", "tau_days_all", "tau_days_valid", "tau_r2"])


def errors(taus: pd.DataFrame) -> pd.DataFrame:
    """Per (model, window) on probe-valid windows: tau_err_days_all, tau_err_days_valid (NaN where that
    model fit is not converged / not valid) and failed (no converged fit)."""
    probe = taus[taus.model == "probe"].set_index("window_id").tau_days_valid.dropna()
    m = taus[(taus.model != "probe") & taus.window_id.isin(probe.index)].copy()
    tp = m.window_id.map(probe)
    m["tau_probe"] = tp
    m["tau_err_days_all"] = m.tau_days_all - tp
    m["tau_err_days_valid"] = m.tau_days_valid - tp
    m["failed"] = m.tau_days_all.isna()
    return m


def summarize(err: pd.DataFrame, windows: pd.DataFrame, strata=(), cell_block: pd.Series | None = None,
              n_boot: int = 1000, min_cells: int = 0) -> pd.DataFrame:
    """Rows in trajectory.summarize's layout (plus block_ci_lo, block_ci_hi) per product, layer, model and
    stratum: tau_err_days_all / tau_err_days_valid (cell-equal median, days), n_windows_tau_probe_valid,
    tau_fit_fail_share and tau_fit_invalid_share (shares of model fits on probe-valid windows). In a stratum
    group, a τ error whose windows come from fewer than min_cells cells is left out ("all" always has it).

    windows: window_id, cell_id, product, layer and the strata columns. cell_block: block_id per cell_id
    (the block interval is left empty without it)."""
    e = err.merge(windows[["window_id", "cell_id", "product", "layer", *strata]], on="window_id", how="left")
    groups = [("all", None)] + [(c, c) for c in strata]
    rows = []
    for (product, layer), part in e.groupby(["product", "layer"]):
        for label, col in groups:
            for value, g in ([("all", part)] if col is None else part.groupby(col)):
                stratum = "all" if col is None else f"{label}={value}"
                for model, m in g.groupby("model"):
                    base = {"model": model, "product": product, "layer": layer, "fold": "all", "stratum": stratum,
                            "component": "overall", "ci_lo": np.nan, "ci_hi": np.nan,
                            "block_ci_lo": np.nan, "block_ci_hi": np.nan}
                    n = len(m)
                    rows += [{**base, "metric": "n_windows_tau_probe_valid", "weighting": "none", "value": float(n)},
                             {**base, "metric": "tau_fit_fail_share", "weighting": "none",
                              "value": float(m.failed.mean()) if n else np.nan},
                             {**base, "metric": "tau_fit_invalid_share", "weighting": "none",
                              "value": float(m.tau_err_days_valid.isna().mean()) if n else np.nan}]
                    for metric in ("tau_err_days_all", "tau_err_days_valid"):
                        v = m[m[metric].notna()]
                        if v.empty or (col is not None and v.cell_id.nunique() < min_cells):
                            continue
                        lo, hi = boot_group_median(v[metric], v.cell_id, n_boot)
                        blo, bhi = ((boot_block_group_median(v[metric], v.cell_id, v.cell_id.map(cell_block), n_boot))
                                    if cell_block is not None else (np.nan, np.nan))
                        rows.append({**base, "metric": metric, "weighting": "cell_median",
                                     "value": group_median(v[metric], v.cell_id), "ci_lo": lo, "ci_hi": hi,
                                     "block_ci_lo": blo, "block_ci_hi": bhi})
    return pd.DataFrame(rows)

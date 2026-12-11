"""Drydown comparison of probe and product over the drydown windows (the protocol in docs/project_summary.md).

Per window and series (probe, product), on the window's valid days (t = days since day 0):

- drop_m3: theta(0) - theta(end), m3/m3; drop_s: -Δs(end), normalized (each series' own 1st-99th
  percentile scaling, docs/project_summary.md P4); d4_s: -Δs(4), normalized (windows reaching day 4).
- rate_late_m3 / rate_late_s: mean daily decline from day 3 to the last valid day (per day).
- tau_days_all / tau_days_valid: exponential decay time, theta(t) = theta_w + (theta_0 - theta_w) exp(-t / tau) with
  theta_w free between the series' 1st percentile and the window minimum.
- q_all / q_valid (with k_per_day, theta_star_m3m3): drydown shape, drydown-q's q_stage2 model
  -dtheta/dt = k ((theta - theta_w) / (theta_star - theta_w))^q, theta_w fixed at the series' 1st percentile,
  theta_star between the 1st and 99th percentiles, k <= max daily PET / (1000 dz).

Both fits are drydown-q's fit_event with its default (Morgan et al. 2025) settings. Each series uses its
own constants (1st and 99th percentiles of the pair, from pairs.csv), so probe and product are treated
alike; dz is the probe's (sensor centre depth, which equals the bottom depth for ISMN point sensors,
>= 0.05 m; 1 m for the profile) and the product layer's
thickness (L4 surface 0.05 m, root zone 1 m).

Comparison: product minus probe per window; cell-equal medians (median over the product's grid cells
of each cell's median; stations sharing a cell share it, sm_drydown.prepare.cells), 95% intervals from
resampling cells, Wilcoxon signed-rank on cell medians.
Windows are never filtered by fit quality. tau and q are reported twice: *_all from every fit that
converged, and *_valid only where the fit passes the fit-validity rule: R2 >= FIT_R2_MIN and tau in
(0, 1000) d; for q, R2 >= FIT_R2_MIN, q > Q_MIN and theta_star - theta_w >= THETA_STAR_MARGIN (drydown-q's
own fit thresholds). q has no upper bound, so cell medians, not means, summarize it. tau_r2, q_r2,
k_per_day and theta_star_m3m3 are kept for every converged fit.
"""

from functools import lru_cache
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from sm_drydown.evaluate.metrics import boot_block_group_median, boot_group_median, group_median
from sm_drydown.prepare.cells import cell_ids
from sm_drydown.prepare.windows import DRYDOWN_Q

PRODUCT_DZ_M = {"surface": 0.05, "rootzone": 1.0}
SIDES = ("probe", "product")
FIT_R2_MIN = 0.7
Q_MIN = 0.01
THETA_STAR_MARGIN = 0.005
METRICS = ["drop_m3", "drop_s", "d4_s", "rate_late_m3", "rate_late_s", "tau_days_all", "tau_days_valid", "q_all", "q_valid"]
FIT_METRICS = ("tau_days_all", "tau_days_valid", "q_all", "q_valid")
LANDCOVER = {"ENF": "Forest", "DBF": "Forest", "MF": "Forest", "EBF": "Forest", "DNF": "Forest",
             "WSA": "Savanna", "SAV": "Savanna", "GRA": "Grassland", "CRO": "Cropland", "MOS": "Cropland",
             "OSH": "Shrubland", "CSH": "Shrubland"}
SEASONS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA",
           9: "SON", 10: "SON", 11: "SON"}
BREAKDOWNS = {"season": "Season (window start)", "network": "Network", "landcover": "Land cover",
              "aridity": "60-day P/PET at day 0",
              "chirps_rain": "CHIRPS rain in the window"}


@lru_cache(maxsize=1)
def _fitting():
    """drydown-q's fit_event and its default fitting settings, from the external/drydown-q submodule."""
    if str(DRYDOWN_Q / "src") not in sys.path:
        sys.path.insert(0, str(DRYDOWN_Q / "src"))
    import yaml
    from drydown_q.config import Fitting
    from drydown_q.fitting import fit_event
    default = yaml.safe_load((DRYDOWN_Q / "config" / "default.yml").read_text())["fitting"]
    return fit_event, Fitting(**default)


def model_free(t: np.ndarray, theta: np.ndarray, s: np.ndarray) -> dict:
    """Drops and late rates of one series on its valid days (t ascending, starting at 0)."""
    end = len(t) - 1
    late = t >= 3
    span = t[late][-1] - t[late][0] if late.sum() >= 2 else 0
    at4 = np.flatnonzero(t == 4)
    return {"drop_m3": theta[0] - theta[end], "drop_s": s[0] - s[end],
            "d4_s": s[0] - s[at4[0]] if len(at4) else np.nan,
            "rate_late_m3": (theta[late][0] - theta[late][-1]) / span if span > 0 else np.nan,
            "rate_late_s": (s[late][0] - s[late][-1]) / span if span > 0 else np.nan}


def fit_exponential(t: np.ndarray, theta: np.ndarray, pet: np.ndarray, lo: float, hi: float, dz: float) -> dict:
    """The exponential part of fit(): tau_days_all (converged fit), tau_days_valid (passing the fit-validity
    rule) and tau_r2; NaN where the fit fails (including theta below lo, which empties the theta_w bounds)."""
    fit_event, cfg = _fitting()
    sensor = {"theta_fc_m3m3": hi, "min_sm_m3m3": lo, "theta_w_m3m3": lo, "dz_m": dz}
    out = {"tau_days_all": np.nan, "tau_days_valid": np.nan, "tau_r2": np.nan}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        e = fit_event(t.astype(float), theta, pet, sensor, "exponential", cfg)
    if e["fit_status"] == "ok":
        tau = e.get("tau_days", np.nan)
        out.update(tau_r2=e["r2"], tau_days_all=tau)
        if e["r2"] >= FIT_R2_MIN and 0 < tau < 1000:
            out["tau_days_valid"] = tau
    return out


def fit(t: np.ndarray, theta: np.ndarray, pet: np.ndarray, lo: float, hi: float, dz: float) -> dict:
    """Exponential tau and q_stage2 (k, q, theta_star) of one series, from every converged fit (*_all) and
    from fits passing the fit-validity rule (*_valid); NaN where a fit fails."""
    fit_event, cfg = _fitting()
    sensor = {"theta_fc_m3m3": hi, "min_sm_m3m3": lo, "theta_w_m3m3": lo, "dz_m": dz}
    out = {"tau_days_all": np.nan, "tau_days_valid": np.nan, "tau_r2": np.nan, "q_all": np.nan, "q_valid": np.nan,
           "k_per_day": np.nan, "theta_star_m3m3": np.nan, "q_r2": np.nan}
    out.update(fit_exponential(t, theta, pet, lo, hi, dz))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        q = fit_event(t.astype(float), theta, pet, sensor, "q_stage2", cfg)
        if q["fit_status"] == "ok":
            star = q.get("theta_star_m3m3", np.nan)
            out.update(q_r2=q["r2"], q_all=q.get("q", np.nan), k_per_day=q.get("k_per_day", np.nan), theta_star_m3m3=star)
            if q["r2"] >= FIT_R2_MIN and out["q_all"] > Q_MIN and star - lo >= THETA_STAR_MARGIN:
                out["q_valid"] = out["q_all"]
    return out


def series_dz(layer: str, depth_m) -> dict:
    """dz (m) for the k bound of each side: probe sensor centre depth (>= 0.05 m; 1 m for the root-zone
    profile) and the product layer's thickness."""
    probe = 1.0 if layer == "rootzone" else max(float(depth_m) if pd.notna(depth_m) else 0.0, 0.05)
    return {"probe": probe, "product": PRODUCT_DZ_M[layer]}


def window_fits(windows: pd.DataFrame, days: pd.DataFrame, pairs: pd.DataFrame,
                day_pet: pd.DataFrame | None = None) -> pd.DataFrame:
    """fit() for the probe and the product of each window on its valid days: one row per window with
    probe_* and product_* tau and q (all converged fits and valid fits), r2, k and theta_star.

    windows: window_id, series_id, layer, depth_m. days: window_days (t, valid, *_theta). pairs: the
    series' 1st/99th percentiles (pairs.csv). day_pet: window_id, t, pet_mm (optional; missing PET
    falls back to drydown-q's default). Windows with fewer than 2 valid days or ending before day 4 are
    skipped, as in window_table."""
    const = pairs.set_index("series_id")
    w = windows.set_index("window_id")
    d = days[days.valid & days.window_id.isin(w.index)]
    if day_pet is not None:
        d = d.merge(day_pet[["window_id", "t", "pet_mm"]], on=["window_id", "t"], how="left")
    rows = []
    for wid, g in d.sort_values(["window_id", "t"]).groupby("window_id", sort=False):
        t = g.t.to_numpy()
        if len(t) < 2 or t[-1] < 4:
            continue
        info = w.loc[wid]
        c = const.loc[info.series_id]
        pet = g.pet_mm.to_numpy(float) if "pet_mm" in g else np.full(len(t), np.nan)
        dz = series_dz(info.layer, info.depth_m)
        r = {"window_id": wid, "n_valid": len(t)}
        for side in SIDES:
            r.update({f"{side}_{k}": v for k, v in
                      fit(t, g[f"{side}_theta"].to_numpy(float), pet, c[f"{side}_lo"], c[f"{side}_hi"], dz[side]).items()})
        rows.append(r)
    return pd.DataFrame(rows)


def window_table(windows: pd.DataFrame, days: pd.DataFrame, pairs: pd.DataFrame, pet: pd.DataFrame | None = None,
                 fits: bool = True) -> pd.DataFrame:
    """One row per window with probe_* and product_* metrics, plus the windows.parquet columns.

    windows/days/pairs: build_windows outputs. pet: station_id, date, pet_mm (daily; optional, missing
    PET falls back to drydown-q's default)."""
    const = pairs.set_index("series_id")
    pet_map = pet.set_index(["station_id", "date"]).pet_mm if pet is not None else None
    w = windows.set_index("window_id")
    rows = []
    for wid, g in days[days.valid].sort_values(["window_id", "t"]).groupby("window_id", sort=False):
        t = g.t.to_numpy()
        if len(t) < 2 or t[-1] < 4:
            continue
        info = w.loc[wid]
        c = const.loc[info.series_id]
        r = {"window_id": wid, "n_valid": len(t)}
        if pet_map is not None:
            p = pet_map.reindex(pd.MultiIndex.from_arrays([[info.station_id] * len(g), g.date])).to_numpy(float)
        else:
            p = np.full(len(t), np.nan)
        dz = series_dz(info.layer, info.depth_m)
        for side in SIDES:
            theta, s = g[f"{side}_theta"].to_numpy(float), g[f"{side}_s"].to_numpy(float)
            r.update({f"{side}_{k}": v for k, v in model_free(t, theta, s).items()})
            if fits:
                r.update({f"{side}_{k}": v for k, v in
                          fit(t, theta, p, c[f"{side}_lo"], c[f"{side}_hi"], dz[side]).items()})
        rows.append(r)
    out = pd.DataFrame(rows).merge(windows, on="window_id")
    out["cell_id"] = cell_ids(out.lat_deg, out.lon_deg, out["product"].iat[0]) if len(out) else []
    out["landcover"] = out.igbp_class.map(LANDCOVER).fillna("Other")
    out["aridity"] = pd.cut(out.ai_60d, [-np.inf, 0.5, 1, np.inf], labels=["P/PET < 0.5", "0.5-1", "> 1"]).astype(str)
    out["season"] = out.start.dt.month.map(SEASONS)
    out["chirps_rain"] = (pd.cut(out.chirps_window_mm, [-np.inf, 2, 10, np.inf], labels=["< 2 mm", "2-10 mm", "> 10 mm"])
                          .astype(str).replace("nan", np.nan))
    return out


def paired(m: pd.DataFrame, metric: str, n_boot: int = 1000, block_col: str | None = None) -> dict:
    """Cell-equal probe and product medians of ``metric``, their difference (product - probe) with a
    95% cell-bootstrap interval, the share of cells whose product value is lower, and Wilcoxon p on cell
    medians. m needs cell_id (window_table adds it) and station_id. With block_col (e.g. the 300 km CV
    block_id), also block_ci_lo/block_ci_hi: a 95% interval from resampling whole blocks of cells."""
    p, q = m.get(f"probe_{metric}"), m.get(f"product_{metric}")
    if p is None or q is None:
        return {}
    ok = p.notna() & q.notna()
    st, diff = m.cell_id[ok], (q - p)[ok]
    per = diff.groupby(st).median()
    lo, hi = boot_group_median(diff, st, n=n_boot) if ok.any() else (np.nan, np.nan)
    out = {"metric": metric, "cells": int(st.nunique()), "stations": int(m.station_id[ok].nunique()),
           "windows": int(ok.sum()),
           "probe": group_median(p[ok], st) if ok.any() else np.nan,
           "product": group_median(q[ok], st) if ok.any() else np.nan,
           "difference": group_median(diff, st) if ok.any() else np.nan, "ci_lo": lo, "ci_hi": hi,
           "share_cells_product_lower": float((per < 0).mean()) if len(per) else np.nan,
           "wilcoxon_p": float(wilcoxon(per).pvalue) if len(per) > 10 and (per != 0).any() else np.nan}
    if block_col is not None:
        blo, bhi = (boot_block_group_median(diff, st, m[block_col][ok], n=n_boot) if ok.any() else (np.nan, np.nan))
        out.update(block_ci_lo=blo, block_ci_hi=bhi, blocks=int(m[block_col][ok].nunique()))
    return out


def mean_curves(days: pd.DataFrame, max_t: int, n_boot: int = 1000, seed: int = 0) -> pd.DataFrame:
    """Cell-equal mean Δs(t) of the probe, the product and their difference (product - probe) for
    t = 0..max_t, with 95% intervals from resampling cells (the same resample for every day and series).

    days: one row per valid window day with window_id, cell_id, t, probe_ds and product_ds. Each cell's
    windows are averaged per day first, then the cells are averaged. Returns series, t, mean, ci_lo,
    ci_hi, cells (cells with a value that day) and windows."""
    d = days[days.t <= max_t].assign(difference=lambda x: x.product_ds - x.probe_ds)
    rng = np.random.default_rng(seed)
    rows = []
    cells = np.sort(d.cell_id.unique())
    draws = rng.integers(0, len(cells), (n_boot, len(cells))) if len(cells) else None
    for series, col in (("probe", "probe_ds"), ("product", "product_ds"), ("difference", "difference")):
        mat = d.groupby(["cell_id", "t"])[col].mean().unstack("t").reindex(index=cells, columns=range(max_t + 1))
        x = mat.to_numpy(float)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            boot = np.nanmean(x[draws], axis=1) if draws is not None else np.full((1, max_t + 1), np.nan)
            lo, hi = np.nanquantile(boot, [0.025, 0.975], axis=0)
            mean = np.nanmean(x, axis=0) if len(cells) else np.full(max_t + 1, np.nan)
        n_cells = (~np.isnan(x)).sum(axis=0)
        n_win = d.groupby("t").window_id.nunique().reindex(range(max_t + 1), fill_value=0)
        rows += [{"series": series, "t": t, "mean": mean[t], "ci_lo": lo[t], "ci_hi": hi[t],
                  "cells": int(n_cells[t]), "windows": int(n_win[t])} for t in range(max_t + 1)]
    return pd.DataFrame(rows)


def summary(m: pd.DataFrame, metrics=METRICS) -> pd.DataFrame:
    return pd.DataFrame([{"layer": layer, **paired(g, k)} for layer, g in m.groupby("layer") for k in metrics])


def breakdowns(m: pd.DataFrame, metrics=("drop_m3", "drop_s", "rate_late_s"), min_cells: int = 10) -> pd.DataFrame:
    """paired() within each value of each breakdown (season, network, land cover, aridity, CHIRPS rain),
    per layer, for groups with >= min_cells product cells."""
    rows = []
    for col in [c for c in BREAKDOWNS if c in m]:
        for (layer, value), g in m.groupby(["layer", col]):
            if g.cell_id.nunique() >= min_cells:
                rows += [{"layer": layer, "breakdown": col, "value": value, **paired(g, k)} for k in metrics]
    return pd.DataFrame(rows)

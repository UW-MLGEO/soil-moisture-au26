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

Comparison: product minus probe per window; station-equal medians (median over stations of each
station's median), 95% intervals from resampling stations, Wilcoxon signed-rank on station medians.
Windows are never filtered by fit quality. tau and q are reported twice: *_all from every fit that
converged, and *_valid only where the fit passes the fit-validity rule: R2 >= FIT_R2_MIN and tau in
(0, 1000) d; for q, R2 >= FIT_R2_MIN, q > Q_MIN and theta_star - theta_w >= THETA_STAR_MARGIN (drydown-q's
own fit thresholds). q has no upper bound, so station medians, not means, summarize it. tau_r2, q_r2,
k_per_day and theta_star_m3m3 are kept for every converged fit.
"""

from functools import lru_cache
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from sm_drydown.evaluate.metrics import boot_station_median, station_median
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
BREAKDOWNS = {"network": "Network", "landcover": "Land cover", "aridity": "60-day P/PET at day 0",
              "l4_rain": "L4 forcing rain in the window"}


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


def fit(t: np.ndarray, theta: np.ndarray, pet: np.ndarray, lo: float, hi: float, dz: float) -> dict:
    """Exponential tau and q_stage2 (k, q, theta_star) of one series, from every converged fit (*_all) and
    from fits passing the fit-validity rule (*_valid); NaN where a fit fails."""
    fit_event, cfg = _fitting()
    sensor = {"theta_fc_m3m3": hi, "min_sm_m3m3": lo, "theta_w_m3m3": lo, "dz_m": dz}
    out = {"tau_days_all": np.nan, "tau_days_valid": np.nan, "tau_r2": np.nan, "q_all": np.nan, "q_valid": np.nan,
           "k_per_day": np.nan, "theta_star_m3m3": np.nan, "q_r2": np.nan}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        e = fit_event(t.astype(float), theta, pet, sensor, "exponential", cfg)
        if e["fit_status"] == "ok":
            tau = e.get("tau_days", np.nan)
            out.update(tau_r2=e["r2"], tau_days_all=tau)
            if e["r2"] >= FIT_R2_MIN and 0 < tau < 1000:
                out["tau_days_valid"] = tau
        q = fit_event(t.astype(float), theta, pet, sensor, "q_stage2", cfg)
        if q["fit_status"] == "ok":
            star = q.get("theta_star_m3m3", np.nan)
            out.update(q_r2=q["r2"], q_all=q.get("q", np.nan), k_per_day=q.get("k_per_day", np.nan), theta_star_m3m3=star)
            if q["r2"] >= FIT_R2_MIN and out["q_all"] > Q_MIN and star - lo >= THETA_STAR_MARGIN:
                out["q_valid"] = out["q_all"]
    return out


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
        probe_dz = 1.0 if info.layer == "rootzone" else max(float(info.depth_m) if pd.notna(info.depth_m) else 0.0, 0.05)
        dz = {"probe": probe_dz, "product": PRODUCT_DZ_M[info.layer]}
        for side in SIDES:
            theta, s = g[f"{side}_theta"].to_numpy(float), g[f"{side}_s"].to_numpy(float)
            r.update({f"{side}_{k}": v for k, v in model_free(t, theta, s).items()})
            if fits:
                r.update({f"{side}_{k}": v for k, v in
                          fit(t, theta, p, c[f"{side}_lo"], c[f"{side}_hi"], dz[side]).items()})
        rows.append(r)
    out = pd.DataFrame(rows).merge(windows, on="window_id")
    out["landcover"] = out.igbp_class.map(LANDCOVER).fillna("Other")
    out["aridity"] = pd.cut(out.ai_60d, [-np.inf, 0.5, 1, np.inf], labels=["P/PET < 0.5", "0.5-1", "> 1"]).astype(str)
    out["l4_rain"] = pd.cut(out.l4_rain_window_mm, [-np.inf, 2, 10, np.inf], labels=["< 2 mm", "2-10 mm", "> 10 mm"]).astype(str)
    return out


def paired(m: pd.DataFrame, metric: str, n_boot: int = 1000) -> dict:
    """Station-equal probe and product medians of ``metric``, their difference (product - probe) with a
    95% station-bootstrap interval, the share of stations whose product value is lower, and Wilcoxon p."""
    p, q = m.get(f"probe_{metric}"), m.get(f"product_{metric}")
    if p is None or q is None:
        return {}
    ok = p.notna() & q.notna()
    st, diff = m.station_id[ok], (q - p)[ok]
    per = diff.groupby(st).median()
    lo, hi = boot_station_median(diff, st, n=n_boot) if ok.any() else (np.nan, np.nan)
    return {"metric": metric, "stations": int(st.nunique()), "windows": int(ok.sum()),
            "probe": station_median(p[ok], st) if ok.any() else np.nan,
            "product": station_median(q[ok], st) if ok.any() else np.nan,
            "difference": station_median(diff, st) if ok.any() else np.nan, "ci_lo": lo, "ci_hi": hi,
            "share_product_lower": float((per < 0).mean()) if len(per) else np.nan,
            "wilcoxon_p": float(wilcoxon(per).pvalue) if len(per) > 10 and (per != 0).any() else np.nan}


def summary(m: pd.DataFrame, metrics=METRICS) -> pd.DataFrame:
    return pd.DataFrame([{"layer": layer, **paired(g, k)} for layer, g in m.groupby("layer") for k in metrics])


def breakdowns(m: pd.DataFrame, metrics=("drop_m3", "drop_s", "rate_late_s"), min_stations: int = 10) -> pd.DataFrame:
    """paired() within each value of each breakdown (network, land cover, aridity, L4 rain), per layer."""
    rows = []
    for col in BREAKDOWNS:
        for (layer, value), g in m.groupby(["layer", col]):
            if g.station_id.nunique() >= min_stations:
                rows += [{"layer": layer, "breakdown": col, "value": value, **paired(g, k)} for k in metrics]
    return pd.DataFrame(rows)

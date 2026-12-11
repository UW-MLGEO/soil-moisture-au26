"""Physics-constrained parametric drydown, two-stage (docs/project_summary.md, Methods: models).

Stage 1 (labels, training windows only): drydown-q's q_stage2 fit to each probe window
(sm_drydown.evaluate.drydowns.fit, default settings, theta_w fixed at the series' 1st percentile), turned
into the probe's own normalized units: s0 = s_probe(0), k_s = k / (theta_hi - theta_lo),
s* = (theta* - theta_lo) / (theta_hi - theta_lo), q unchanged, and s_w = 0 (the normalized 1st
percentile, as the protocol's q fits do). Labels come from every converged fit
(``fits="all"``) or only fits passing the fit-validity rule (``fits="valid"``); report both.

Stage 2: one gradient-boosting regressor per parameter on the window inputs (s0 and s* as is, log k_s,
log max(q, Q_FLOOR)), weighted cell-equal. The trajectory is the closed form of
ds/dt = -k_s (s / s*)^q from the predicted s0:

    s(t) = s* [ (s0/s*)^(1-q) - (1-q) k_s t / s* ]^(1/(1-q))   (q != 1),   s0 exp(-k_s t / s*)   (q = 1)

with the bracket floored at 0 (s stays at s_w = 0 once reached, unlike drydown-q's raw form), and
Δs_hat(t) = s(t) - s0. The probe's s(0) is predicted from allowed inputs, never given.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from sm_drydown.evaluate import drydowns as D
from sm_drydown.prepare.features import CATEGORICAL, check_allowed

LABELS = ["probe_fit_s0", "probe_fit_k_s", "probe_fit_q", "probe_fit_sstar"]
Q_FLOOR = 1e-3


def probe_labels(windows: pd.DataFrame, days: pd.DataFrame, pairs: pd.DataFrame, pet: pd.DataFrame | None,
                 fits: str = "all") -> pd.DataFrame:
    """Normalized q_stage2 parameters of each probe window (LABELS), NaN where no usable fit."""
    if fits not in ("all", "valid"):
        raise ValueError("fits must be 'all' or 'valid'")
    const = pairs.set_index("series_id")
    pet_map = pet.set_index(["station_id", "date"]).pet_mm if pet is not None else None
    info = windows.set_index("window_id")
    rows = []
    for wid, g in days[days.valid].sort_values(["window_id", "t"]).groupby("window_id", sort=False):
        t = g.t.to_numpy()
        if len(t) < 3:
            continue
        w = info.loc[wid]
        c = const.loc[w.series_id]
        lo, hi = float(c.probe_lo), float(c.probe_hi)
        p = (pet_map.reindex(pd.MultiIndex.from_arrays([[w.station_id] * len(g), g.date])).to_numpy(float)
             if pet_map is not None else np.full(len(t), np.nan))
        dz = 1.0 if w.layer == "rootzone" else max(float(w.depth_m) if pd.notna(w.depth_m) else 0.0, 0.05)
        f = D.fit(t, g.probe_theta.to_numpy(float), p, lo, hi, dz)
        q = f["q_all"] if fits == "all" else f["q_valid"]
        ok = np.isfinite(q)
        scale = hi - lo
        rows.append({"window_id": wid, "probe_fit_s0": float(g.probe_s.iat[0]),
                     "probe_fit_k_s": f["k_per_day"] / scale if ok else np.nan, "probe_fit_q": q if ok else np.nan,
                     "probe_fit_sstar": (f["theta_star_m3m3"] - lo) / scale if ok else np.nan})
    return pd.DataFrame(rows, columns=["window_id", *LABELS])


def trajectory(t, s0, k_s, q, sstar) -> np.ndarray:
    """Normalized q_stage2 solution s(t) with s_w = 0 (arrays broadcast); the bracket is floored at 0."""
    t, s0, k_s, q, sstar = (np.asarray(a, float) for a in (t, s0, k_s, q, sstar))
    one = np.isclose(q, 1.0)
    qq = np.where(one, 0.5, q)  # placeholder where the exponential branch applies
    with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
        bracket = np.maximum((np.maximum(s0, 0) / sstar) ** (1 - qq) - (1 - qq) * k_s * t / sstar, 0.0)
        power = sstar * bracket ** (1 / (1 - qq))
        expo = s0 * np.exp(-k_s * t / sstar)
    return np.where(one, expo, power)


class TwoStageParametric:
    def __init__(self, feature_cols, params: dict):
        self.cols = list(feature_cols)
        check_allowed(self.cols)
        self.params = {"random_state": 0, **params}

    def _X(self, d):
        X = d[self.cols].copy()
        for c in [c for c in CATEGORICAL if c in X]:
            X[c] = pd.Categorical(X[c].astype("string"), categories=self.categories[c])
        return X

    def fit(self, train: pd.DataFrame):
        win = train.drop_duplicates("window_id")
        self.categories = {c: sorted(win[c].dropna().astype(str).unique()) for c in CATEGORICAL if c in self.cols}
        targets = {"s0": win.probe_fit_s0, "log_k": np.log(win.probe_fit_k_s.where(win.probe_fit_k_s > 0)),
                   "log_q": np.log(win.probe_fit_q.clip(lower=Q_FLOOR)), "sstar": win.probe_fit_sstar}
        self.models = {}
        for name, y in targets.items():
            ok = y.notna().to_numpy()
            m = HistGradientBoostingRegressor(categorical_features="from_dtype", **self.params)
            m.fit(self._X(win[ok]), y[ok].to_numpy(float), sample_weight=win.weight[ok].to_numpy(float))
            self.models[name] = m
        return self

    def predict_params(self, test: pd.DataFrame) -> pd.DataFrame:
        win = test.drop_duplicates("window_id")
        X = self._X(win)
        out = pd.DataFrame({"window_id": win.window_id.to_numpy()})
        out["s0_hat"] = self.models["s0"].predict(X)
        out["k_hat"] = np.exp(self.models["log_k"].predict(X))
        out["q_hat"] = np.exp(self.models["log_q"].predict(X))
        out["sstar_hat"] = np.clip(self.models["sstar"].predict(X), 1e-3, None)
        return out

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        prm = test[["window_id", "t"]].merge(self.predict_params(test), on="window_id", how="left")
        s = trajectory(prm.t, prm.s0_hat, prm.k_hat, prm.q_hat, prm.sstar_hat)
        s0 = trajectory(0, prm.s0_hat, prm.k_hat, prm.q_hat, prm.sstar_hat)
        return s - s0


"""Exponential-filter (SWI) baseline for the L4 root zone (docs/project_summary.md, Methods: baselines).

The classic surface-to-root-zone estimate: the root-zone probe's change is predicted from the change in
the soil water index of the L4 *surface* series, Δs_hat(t) = a · [SWI_T(t) - SWI_T(0)], in normalized
units (window_forcing.parquet day_swi_T<T>, sm_drydown.prepare.swi; Beck et al. 2021 used T = 5 d).
T is chosen on the training rows from the precomputed values (config T_days, those present in the day
table) by the cell-equal day-weighted MSE; the gain a is fitted by weighted least squares without
intercept (fit_gain true) or fixed at 1 (fit_gain false). Only root-zone rows are modelled. Surface
rows, and root-zone rows whose SWI is missing (no L4 surface value on that day or on day 0), get the
uncorrected product change Δs_product so every row is scored; n_fallback counts those root-zone rows.
"""

import numpy as np
import pandas as pd


class SWIBaseline:
    def __init__(self, feature_cols=(), params: dict | None = None):
        p = params or {}
        self.T_days = list(p.get("T_days", [1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 60]))
        self.fit_gain = bool(p.get("fit_gain", True))

    @staticmethod
    def _dswi(d: pd.DataFrame, T) -> np.ndarray:
        col = f"day_swi_T{T}"
        v = d[col].to_numpy(float)
        at0 = d.loc[d.t == 0].set_index("window_id")[col]
        return v - d.window_id.map(at0).to_numpy(float)

    def fit(self, train: pd.DataFrame):
        rz = train[train.layer == "rootzone"]
        scored = (rz.t >= 1).to_numpy()
        tr = rz[scored]
        cands = [T for T in self.T_days if f"day_swi_T{T}" in train]
        if not cands:
            raise ValueError("SWI baseline: no day_swi_T<T> columns (window_forcing.parquet from an L4 extract)")
        rows = []
        for T in cands:
            x = self._dswi(rz, T)[scored]
            ok = np.isfinite(x) & np.isfinite(tr.probe_ds.to_numpy(float))
            w, y, x = tr.day_weight.to_numpy(float)[ok], tr.probe_ds.to_numpy(float)[ok], x[ok]
            if w.sum() <= 0:
                continue
            a = float(np.sum(w * x * y) / np.sum(w * x * x)) if self.fit_gain and np.sum(w * x * x) > 0 else 1.0
            rows.append({"T_days": T, "gain": a, "mse": float(np.sum(w * (a * x - y) ** 2) / np.sum(w)),
                         "rows": int(ok.sum())})
        self.results = pd.DataFrame(rows)
        if self.results.empty:
            raise ValueError("SWI baseline: no root-zone training rows with SWI")
        i = self.results.mse.idxmin()
        self.T, self.gain = self.results.T_days.tolist()[i], float(self.results.gain[i])
        return self

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        out = test.product_ds.to_numpy(float).copy()
        root = (test.layer == "rootzone").to_numpy()
        if root.any():
            x = self.gain * self._dswi(test, self.T)
            use = root & np.isfinite(x)
            out[use] = x[use]
            self.n_fallback = int((root & ~np.isfinite(x)).sum())
        out[(test.t == 0).to_numpy()] = 0.0
        return out

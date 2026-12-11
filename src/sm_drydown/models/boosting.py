"""Gradient boosting on window features, stacked by day index (docs/project_summary.md, Methods: models).

One training row per scored window day (t >= 1): the window's inputs (sm_drydown.prepare.features,
groups chosen by the run config) plus the day's own product trajectory (t, s_product(t), Δs_product(t)),
and optionally per-day forcing columns of window_forcing.parquet (config "day_inputs", e.g. the day's rain,
the previous day's rain and the running total from day 0; boosting_dayrain, since 2026-12-10).
The target is Δs_probe(t); rows are weighted by day_weight (cell-equal, sm_drydown.models.cv).
scikit-learn's HistGradientBoostingRegressor handles missing values and categorical inputs (IGBP class,
layer) natively; categories unseen in training count as missing.

Early stopping. params["early_stopping"] = "grouped" holds out whole groups of the training rows (spatial
blocks from `groups`, station_id -> block id; product cells, cell_id, for stations without a block) as
the validation set, a validation_fraction of the groups chosen with random_state, and stops when the
day-weighted validation loss has not improved for n_iter_no_change iterations (max_iter is then only a
cap). scikit-learn's own early stopping ("auto" or True) holds out random rows: other days of the same
window stay in training, so its validation loss keeps falling and it does not stop.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from sm_drydown.prepare.features import CATEGORICAL, check_allowed

DAY_INPUTS = ["t", "product_s", "product_ds"]


def grouped_holdout(train: pd.DataFrame, groups: pd.Series | None, fraction: float, seed: int) -> np.ndarray:
    """Boolean mask of the rows in a random `fraction` of whole groups (at least one group, never all;
    all False when there are fewer than 2 groups). Groups: groups[station_id], else the row's cell_id."""
    g = train.station_id.map(groups) if groups is not None else pd.Series(np.nan, index=train.index)
    g = g.astype(object).where(g.notna(), "cell:" + train.cell_id.astype(str)).astype(str)
    uniq = np.array(sorted(g.unique()))
    if len(uniq) < 2:
        return np.zeros(len(train), bool)
    n = min(max(1, int(round(fraction * len(uniq)))), len(uniq) - 1)
    held = np.random.default_rng(seed).choice(uniq, n, replace=False)
    return g.isin(set(held)).to_numpy()


class StackedBoosting:
    def __init__(self, feature_cols, params: dict, groups: pd.Series | None = None, day_inputs=()):
        extra = [c for c in day_inputs if c not in DAY_INPUTS]
        self.cols = [c for c in feature_cols if c not in DAY_INPUTS + extra] + DAY_INPUTS + extra
        self.day_inputs = extra
        check_allowed(self.cols)
        self.params = {"random_state": 0, **params}
        self.groups = groups

    def _X(self, d: pd.DataFrame) -> pd.DataFrame:
        missing = [c for c in getattr(self, "day_inputs", ()) if c not in d]  # models pickled before 2026-12-10 have none
        if missing:
            raise ValueError(f"day inputs {missing} not in the day table (window_forcing.parquet)")
        X = d[self.cols].copy()
        for c in [c for c in CATEGORICAL if c in X]:
            X[c] = pd.Categorical(X[c].astype("string"), categories=self.categories[c])
        return X

    def fit(self, train: pd.DataFrame):
        tr = train[train.t >= 1]
        self.categories = {c: sorted(tr[c].dropna().astype(str).unique()) for c in CATEGORICAL if c in self.cols}
        prm = dict(self.params)
        val = None
        if prm.get("early_stopping") == "grouped":
            held = grouped_holdout(tr, self.groups, prm.pop("validation_fraction", 0.1), prm["random_state"])
            prm["early_stopping"] = bool(held.any())
            if held.any():
                v, tr = tr[held], tr[~held]
                val = {"X_val": self._X(v), "y_val": v.probe_ds.to_numpy(float),
                       "sample_weight_val": v.day_weight.to_numpy(float)}
        self.model = HistGradientBoostingRegressor(categorical_features="from_dtype", **prm)
        self.model.fit(self._X(tr), tr.probe_ds.to_numpy(float), sample_weight=tr.day_weight.to_numpy(float),
                       **(val or {}))
        return self

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        out = self.model.predict(self._X(test))
        out[(test.t == 0).to_numpy()] = 0.0
        return out

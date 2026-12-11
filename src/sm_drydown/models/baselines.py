"""Baselines for the probe's normalized change Δs_probe(t) (docs/project_summary.md, Methods: baselines).

None uses the test probe's record. Each fits per layer on the training day table (sm_drydown.models.cv)
with its day weights (cell-equal) and predicts every test row:

- Persistence: Δs = 0.
- Climatology: the training layer's weighted mean Δs_probe by day index t (beyond the longest training
  t, the last value).
- Uncorrected: Δs_probe = Δs_product (the primary reference for skill).
- GlobalRescale: Δs_probe = a·Δs_product (with_t: + b·t), weighted least squares, no intercept since
  Δs(0) = 0.

ORACLES use the test station's own probe record and so are upper references, never competitors
(docs/project_summary.md, Methods: baselines). They are fitted per probe series on that series' own training rows and exist only for
the temporal check (training years -> held-out years at the same stations); a series without training
rows gets NaN:

- SiteClimatology: the series' own weighted mean Δs_probe by day index t.

Registered (BASELINES, ORACLES): persistence, climatology, uncorrected, global_rescale, global_rescale_t
and the site_climatology oracle. CDF (quantile) matching, global and per site, was removed from the
codebase on 2026-12-10 (user).
"""

import numpy as np
import pandas as pd

class _PerLayer:
    def fit(self, train: pd.DataFrame):
        self.by_layer = {layer: self._fit(g) for layer, g in train.groupby("layer")}
        return self

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        out = np.full(len(test), np.nan)
        for layer, idx in test.groupby("layer").indices.items():
            if layer in self.by_layer:
                out[idx] = self._predict(self.by_layer[layer], test.iloc[idx])
        out[(test.t == 0).to_numpy()] = 0.0
        return out


class Persistence:
    def fit(self, train):
        return self

    def predict(self, test):
        return np.zeros(len(test))


class Uncorrected:
    def fit(self, train):
        return self

    def predict(self, test):
        return test.product_ds.to_numpy(float)


class Climatology(_PerLayer):
    def _fit(self, g):
        g = g[g.t >= 1]
        w = g.day_weight
        mean = (g.probe_ds * w).groupby(g.t).sum() / w.groupby(g.t).sum()
        return mean

    def _predict(self, mean, test):
        t = test.t.clip(upper=mean.index.max()).to_numpy()
        return mean.reindex(np.arange(0, mean.index.max() + 1)).ffill().fillna(0.0).to_numpy()[t]


class GlobalRescale(_PerLayer):
    def __init__(self, with_t: bool = False):
        self.with_t = with_t

    def _fit(self, g):
        g = g[g.t >= 1]
        X = np.column_stack([g.product_ds, g.t] if self.with_t else [g.product_ds])
        sw = np.sqrt(g.day_weight.to_numpy())
        coef, *_ = np.linalg.lstsq(X * sw[:, None], g.probe_ds.to_numpy() * sw, rcond=None)
        return coef

    def _predict(self, coef, test):
        X = np.column_stack([test.product_ds, test.t] if self.with_t else [test.product_ds])
        return X @ coef


class _PerSeries:
    def fit(self, train: pd.DataFrame):
        self.by_series = {sid: self._fit(g) for sid, g in train.groupby("series_id")}
        return self

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        out = np.full(len(test), np.nan)
        for sid, idx in test.groupby("series_id").indices.items():
            if sid in self.by_series:
                out[idx] = self._predict(self.by_series[sid], test.iloc[idx])
                out[idx[(test.t.to_numpy()[idx] == 0)]] = 0.0
        return out


class SiteClimatology(_PerSeries):
    _fit, _predict = Climatology._fit, Climatology._predict


ORACLES = {"site_climatology": SiteClimatology}

BASELINES = {"persistence": Persistence, "climatology": Climatology, "uncorrected": Uncorrected,
             "global_rescale": GlobalRescale, "global_rescale_t": lambda: GlobalRescale(with_t=True)}

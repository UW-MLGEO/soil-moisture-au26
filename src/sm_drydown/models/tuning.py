"""Small grid search inside each training set (docs/project_summary.md P5: hyperparameters are chosen only
inside the training data of each outer split, never on its test rows).

GridSearch wraps any model factory. On fit(train) it scores every combination of the grid on inner
validation splits of the training rows, refits the best combination on all training rows, and keeps
the per-combination scores (results) and the choice (best_params). The score is the day-weighted mean
squared error of Δs on scored days (t >= 1), the training loss (cell-equal day weights).

Inner splits mirror the outer task:
- block_splits: k inner folds of whole spatial blocks (the split assignment's block_id, or stations
  when no block is known), for spatial CV and the final test;
- year_splits: the last `years` training years at the same series as validation, for the temporal check.

Parallel scoring (n_jobs > 1, train.py --jobs): the combination x inner-split fits run in n_jobs worker
processes (joblib, loky backend) with one thread each; the refit of the best combination stays in the
calling process at its own thread count. Every fit seeds itself, so the scores match serial scoring up to
float rounding from thread counts (bitwise for the float64 torch models in our checks; float32 sums and
multithreaded tree histograms can differ in the last digits).

GPUs (params["device"] == "cuda" with more than one visible GPU): the inner fits are dealt to cuda:0, cuda:1, ...
in turn (job i on GPU i mod n), so the workers running at any moment are spread evenly; the refit of the best
combination uses the params' device as given. Each row records the wall seconds of its inner fits (fit_seconds,
summed over the splits; NaN for cached rows).

Known scores (known=, train.py --known-scores): combinations whose inner score was already computed on the
same training set and inner splits (an earlier run of the same outer fold, e.g. before a grid was extended)
are taken from it instead of refitted; their rows carry cached=True. Inner splits are deterministic (seeded),
so the reused scores are the ones a refit would give.
"""

from itertools import product
import time

import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config


# tuning-row columns that are scores or bookkeeping, not grid parameters (train.py adds model, fold, chosen)
SCORE_COLUMNS = ("inner_mse", "inner_splits", "cached", "fit_seconds")


def gpu_devices(params: dict) -> list[str] | None:
    """cuda:0..cuda:n-1 when params ask for "cuda" and more than one GPU is visible, else None."""
    if str(params.get("device") or "") != "cuda":
        return None
    import torch
    n = torch.cuda.device_count()
    return [f"cuda:{i}" for i in range(n)] if n > 1 else None


def weighted_mse(test: pd.DataFrame, yhat) -> float:
    keep = (test.t >= 1).to_numpy() & np.isfinite(yhat)
    w = test.day_weight.to_numpy()[keep]
    e = np.asarray(yhat)[keep] - test.probe_ds.to_numpy()[keep]
    return float(np.sum(w * e ** 2) / np.sum(w)) if w.sum() > 0 else np.nan


def combo_key(combo: dict) -> tuple:
    """Hashable key of a grid combination; numbers compared after rounding (CSV round trips)."""
    def norm(v):
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
            return str(v)
        return round(float(v), 12)
    return tuple(sorted((k, norm(v)) for k, v in combo.items()))


def block_splits(blocks: pd.Series, k: int = 3, seed: int = 0):
    """Splitter: inner folds of whole groups. blocks: station_id -> block id (stations missing from it
    are their own block). Returns f(train) -> list of (train_mask, valid_mask)."""
    def split(train: pd.DataFrame):
        g = train.station_id.map(blocks).fillna(train.station_id).astype(str)
        uniq = np.array(sorted(g.unique()))
        rng = np.random.default_rng(seed)
        fold_of = dict(zip(rng.permutation(uniq), np.arange(len(uniq)) % k))
        f = g.map(fold_of).to_numpy()
        return [(f != i, f == i) for i in range(min(k, len(uniq)))]
    return split


def year_splits(years: int = 2):
    """Splitter: validate on windows starting in the last `years` calendar years of the training rows
    (train on windows ending before them), at series present on both sides."""
    def split(train: pd.DataFrame):
        cut = pd.Timestamp(year=int(train.start.max().year) - years + 1, month=1, day=1)
        tr, va = (train.end < cut).to_numpy(), (train.start >= cut).to_numpy()
        both = set(train.series_id[tr]) & set(train.series_id[va])
        seen = train.series_id.isin(both).to_numpy()
        return [(tr & seen, va & seen)]
    return split


def _score(make, params: dict, train: pd.DataFrame, valid: pd.DataFrame) -> tuple[float, float]:
    """(inner MSE on valid, wall seconds of the fit and prediction)."""
    t0 = time.time()
    m = make(params)
    m.fit(train)
    return weighted_mse(valid, m.predict(valid)), time.time() - t0


class GridSearch:
    def __init__(self, make, params: dict, grid: dict, splitter, n_jobs: int = 1, known: dict | None = None):
        """make(params) -> unfitted model; params: base parameters; grid: name -> list of values;
        n_jobs: worker processes for the inner fits (1: serial, in this process); known: combo_key ->
        inner_mse of combinations already scored on the same training set and inner splits."""
        self.make, self.params, self.grid, self.splitter = make, dict(params), dict(grid), splitter
        self.n_jobs = int(n_jobs)
        self.known = dict(known or {})

    def combos(self):
        names = sorted(self.grid)
        return [dict(zip(names, values)) for values in product(*(self.grid[n] for n in names))]

    def fit(self, train: pd.DataFrame):
        rows = []
        splits = [(tr, va) for tr, va in self.splitter(train) if tr.any() and va.any()]
        combos = self.combos()
        new = [c for c in combos if combo_key(c) not in self.known]
        jobs = [({**self.params, **c}, tr, va) for c in new for tr, va in splits]
        devs = gpu_devices(self.params)
        if devs:
            jobs = [({**prm, "device": devs[i % len(devs)]}, tr, va) for i, (prm, tr, va) in enumerate(jobs)]
        if self.n_jobs > 1 and len(jobs) > 1:
            with parallel_config(backend="loky", inner_max_num_threads=1):
                flat = Parallel(n_jobs=min(self.n_jobs, len(jobs)))(
                    delayed(_score)(self.make, prm, train[tr], train[va]) for prm, tr, va in jobs)
        else:
            flat = [_score(self.make, prm, train[tr], train[va]) for prm, tr, va in jobs]
        scored = {combo_key(c): flat[i * len(splits):(i + 1) * len(splits)] for i, c in enumerate(new)}
        for combo in combos:
            key = combo_key(combo)
            if key in scored:
                scores = [m for m, _ in scored[key]]
                rows.append({**combo, "inner_mse": float(np.nanmean(scores)) if scores else np.nan,
                             "inner_splits": len(splits), "cached": False,
                             "fit_seconds": round(float(sum(s for _, s in scored[key])), 2)})
            else:
                rows.append({**combo, "inner_mse": float(self.known[key]), "inner_splits": len(splits), "cached": True,
                             "fit_seconds": np.nan})
        self.results = pd.DataFrame(rows)
        best = self.results.inner_mse.idxmin() if self.results.inner_mse.notna().any() else 0
        self.best_params = {**self.params, **{k: self.results.at[best, k] for k in self.grid}}
        self.best_params = {k: (v.item() if hasattr(v, "item") else v) for k, v in self.best_params.items()}
        self.model = self.make(self.best_params)
        self.model.fit(train)
        return self

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        return self.model.predict(test)

    def __getstate__(self):
        """Pickle without the factory and splitter (closures): the fitted model, grid and scores remain."""
        return {k: v for k, v in self.__dict__.items() if k not in ("make", "splitter")}

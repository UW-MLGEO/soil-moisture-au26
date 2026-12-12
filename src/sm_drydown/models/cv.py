"""Cross-validation plumbing shared by baselines and models (docs/project_summary.md P5 rules 2 and 4).

The split is frozen in config/split_assignment.csv (P5 rule 2; config split block): spatial-block CV
folds over the train_cv stations (cv_folds), with training stations within cv_buffer_km of the
validation fold left out (buffer_exclusions); held-out test regions scored once at the end; and a
temporal check that trains on windows ending before holdout_start and tests on windows starting on or
after it at the same stations (temporal_masks). random_station_folds exists only for development dry
runs and smoke tests; its scores are not to be reported.

Every model follows one interface: ``fit(train)`` and ``predict(test) -> np.ndarray`` on day tables
(day_table), predicting Δs_probe for every row; run_cv keeps the scored rows (t >= 1).
"""

import time

import numpy as np
import pandas as pd

DAY_COLUMNS = ["window_id", "t", "valid", "probe_s", "probe_ds", "product_s", "product_ds"]


def day_table(days: pd.DataFrame, features: pd.DataFrame, labels: pd.DataFrame | None = None,
              forcing: pd.DataFrame | None = None) -> pd.DataFrame:
    """Valid window days joined to their window's features (and optional per-window training labels and
    per-day forcing, sm_drydown.prepare.features.window_forcing, on window_id and t).

    day_weight = the window's cell-equal weight / the window's scored days (t >= 1), so each product cell
    carries equal weight in the loss and each of its windows an equal share."""
    d = days[days.valid][DAY_COLUMNS].merge(features, on="window_id", how="inner")
    if labels is not None:
        d = d.merge(labels, on="window_id", how="left")
    if forcing is not None:
        d = d.merge(forcing, on=["window_id", "t"], how="left")
    n = d[d.t >= 1].groupby("window_id").size()
    d["day_weight"] = d.weight / d.window_id.map(n).fillna(1).clip(lower=1)
    return d.sort_values(["window_id", "t"]).reset_index(drop=True)


def random_station_folds(stations, k: int = 5, seed: int = 0) -> pd.Series:
    """Development only: stations assigned to k folds at random (not the project's spatial split)."""
    s = pd.Index(sorted(set(stations)))
    rng = np.random.default_rng(seed)
    return pd.Series(rng.permutation(np.arange(len(s)) % k), index=s, name="fold").map(lambda f: f"random_{f}")


def folds_from_csv(path) -> pd.Series:
    """station_id -> fold from a CSV with columns station_id, fold (rows without a fold are dropped)."""
    f = pd.read_csv(path).dropna(subset=["fold"])
    return f.set_index("station_id").fold.astype(str)


def cv_folds(split: pd.DataFrame) -> pd.Series:
    """station_id -> "cv_<fold>" for the train_cv stations of the split assignment."""
    t = split[(split.role == "train_cv") & split.fold.notna()]
    return pd.Series("cv_" + t.fold.astype(int).astype(str).to_numpy(), index=t.station_id.to_numpy(), name="fold")


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance (km, sphere of radius 6371 km) between every point of set 1 and of set 2."""
    la1, lo1 = np.radians(np.asarray(lat1, float))[:, None], np.radians(np.asarray(lon1, float))[:, None]
    la2, lo2 = np.radians(np.asarray(lat2, float))[None, :], np.radians(np.asarray(lon2, float))[None, :]
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def buffer_exclusions(coords: pd.DataFrame, folds: pd.Series, km: float) -> dict:
    """fold -> set of training stations (other folds) within km of any station of that fold.

    coords: station_id, lat_deg, lon_deg (one row per station)."""
    c = coords.drop_duplicates("station_id").set_index("station_id")
    c = c[c.index.isin(folds.index)]
    fold = folds.reindex(c.index)
    out = {}
    for f in sorted(fold.unique()):
        inside, other = c[fold == f], c[fold != f]
        d = haversine_km(inside.lat_deg, inside.lon_deg, other.lat_deg, other.lon_deg)
        out[f] = set(other.index[(d <= km).any(axis=0)])
    return out


def temporal_masks(windows: pd.DataFrame, holdout_start) -> tuple[pd.Series, pd.Series]:
    """(train, test) boolean masks over windows for the temporal check.

    train: windows ending before holdout_start; test: windows starting on or after it; windows that
    cross it are in neither. Both keep only stations (series) with windows in both periods."""
    cut = pd.Timestamp(holdout_start)
    train, test = windows.end < cut, windows.start >= cut
    both = set(windows.series_id[train]) & set(windows.series_id[test])
    seen = windows.series_id.isin(both)
    return train & seen, test & seen


def _predict_rows(model, test: pd.DataFrame, name: str, fold: str) -> pd.DataFrame:
    yhat = np.asarray(model.predict(test), float)
    keep = (test.t >= 1).to_numpy()
    return pd.DataFrame({"window_id": test.window_id.to_numpy()[keep], "t": test.t.to_numpy()[keep],
                         "model": name, "fold": fold, "ds_hat": yhat[keep]})


def run_holdout(dt: pd.DataFrame, train_windows, test_windows, models: dict, label: str, log=print,
                fitted: dict | None = None, prefit: dict | None = None):
    """Fit each model on the rows of train_windows and predict the rows of test_windows (one split).
    fitted: optional dict that receives (model name, label) -> the fitted model. With no test windows (train.py
    --mode final_fit) the models are fitted only: no predict call, no prediction rows. prefit: optional model
    name -> an already fitted model (train.py --fitted-from), used as is: not refitted, so its time is the
    predict time only."""
    train, test = dt[dt.window_id.isin(set(train_windows))], dt[dt.window_id.isin(set(test_windows))]
    preds, times = [], {}
    for name, make in models.items():
        t0 = time.time()
        if prefit and name in prefit:
            model = prefit[name]
        else:
            model = make()
            model.fit(train)
        preds.append(_predict_rows(model, test, name, label) if len(test) else
                     pd.DataFrame(columns=["window_id", "t", "model", "fold", "ds_hat"]))
        if fitted is not None:
            fitted[(name, label)] = model
        times[name] = round(time.time() - t0, 4 if prefit and name in prefit else 1)   # predict-only: ms resolution
        log(f"{name}: {times[name]} s")
    return pd.concat(preds, ignore_index=True), times


def run_cv(dt: pd.DataFrame, folds: pd.Series, models: dict, log=print, exclude: dict | None = None,
           fitted: dict | None = None, only: set | None = None):
    """Fit each model on all folds but one and predict the held-out fold, for every fold.

    dt: day_table output. folds: station_id -> fold. models: name -> zero-argument factory returning an
    unfitted model. exclude: optional fold -> training stations to leave out while that fold is
    validated (the CV buffer). fitted: optional dict that receives (model name, fold) -> the fitted
    model. only: optional set of folds to validate (default all); every other fold still trains. Returns
    (predictions: window_id, t, model, fold, ds_hat on rows with t >= 1, and wall times in seconds per
    model). Stations without a fold are left out."""
    fold = dt.station_id.map(folds)
    dt = dt[fold.notna()].assign(fold=fold[fold.notna()])
    exclude = exclude or {}
    preds, times = [], {}
    for name, make in models.items():
        t0 = time.time()
        for f in sorted(dt.fold.unique()):
            if only is not None and f not in only:
                continue
            train, test = dt[dt.fold != f], dt[dt.fold == f]
            train = train[~train.station_id.isin(exclude.get(f, set()))]
            model = make()
            model.fit(train)
            preds.append(_predict_rows(model, test, name, f))
            if fitted is not None:
                fitted[(name, f)] = model
        times[name] = round(time.time() - t0, 1)
        log(f"{name}: {times[name]} s")
    return pd.concat(preds, ignore_index=True), times

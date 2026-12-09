"""Station-equal statistics for drydown-correction evaluation (docs/project_outline.md §2.5.5, rules 4-5).

Each station's windows together carry equal weight; skill is split into a between-station part (station
mean residuals) and a within-station part (residuals minus their station mean).
"""

import numpy as np
import pandas as pd


def station_weights(stations) -> np.ndarray:
    """Weight 1 / (number of the station's windows), scaled to sum to the number of stations."""
    s = pd.Series(np.asarray(stations))
    return (1.0 / s.map(s.value_counts())).to_numpy(float)


def weighted_rmse(y, yhat, w) -> float:
    y, yhat, w = map(lambda a: np.asarray(a, float), (y, yhat, w))
    return float(np.sqrt(np.sum(w * (yhat - y) ** 2) / np.sum(w)))


def weighted_r2(y, yhat, w) -> float:
    y, yhat, w = map(lambda a: np.asarray(a, float), (y, yhat, w))
    mean = np.sum(w * y) / np.sum(w)
    return float(1 - np.sum(w * (yhat - y) ** 2) / np.sum(w * (y - mean) ** 2))


def decompose(y, yhat, stations) -> dict:
    """Station-equal RMSE overall, between stations (RMSE of station-mean residuals, one value per
    station) and within stations (station-equal RMSE of residuals minus their station mean)."""
    e = pd.Series(np.asarray(yhat, float) - np.asarray(y, float))
    st = pd.Series(np.asarray(stations))
    w = station_weights(st)
    station_mean = e.groupby(st).transform("mean")
    return {"rmse": float(np.sqrt(np.sum(w * e ** 2) / np.sum(w))),
            "rmse_between": float(np.sqrt((e.groupby(st).mean() ** 2).mean())),
            "rmse_within": float(np.sqrt(np.sum(w * (e - station_mean) ** 2) / np.sum(w)))}


def station_median(values, stations) -> float:
    """Median over stations of each station's median (a station-equal central value)."""
    return float(pd.Series(np.asarray(values, float)).groupby(np.asarray(stations)).median().median())


def boot_station_median(values, stations, n=1000, seed=0):
    """95% interval of station_median from resampling stations with replacement."""
    per = pd.Series(np.asarray(values, float)).groupby(np.asarray(stations)).median().dropna().to_numpy()
    if len(per) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    meds = np.median(per[rng.integers(0, len(per), (n, len(per)))], axis=1)
    return tuple(np.quantile(meds, [0.025, 0.975]))

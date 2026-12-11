"""Group-equal statistics for drydown-correction evaluation (docs/project_summary.md P5, rules 4-5).

A group is a product cell in the project's summaries (sm_drydown.prepare.cells): each group's rows
together carry equal weight, and error is split into a between-group part (group mean residuals) and a
within-group part (residuals minus their group mean). Any grouping key works.
"""

import numpy as np
import pandas as pd


def group_weights(groups) -> np.ndarray:
    """Weight 1 / (number of the group's rows): the weights sum to the number of groups."""
    s = pd.Series(np.asarray(groups))
    return (1.0 / s.map(s.value_counts())).to_numpy(float)


def weighted_rmse(y, yhat, w) -> float:
    y, yhat, w = map(lambda a: np.asarray(a, float), (y, yhat, w))
    return float(np.sqrt(np.sum(w * (yhat - y) ** 2) / np.sum(w)))


def weighted_r2(y, yhat, w) -> float:
    y, yhat, w = map(lambda a: np.asarray(a, float), (y, yhat, w))
    mean = np.sum(w * y) / np.sum(w)
    return float(1 - np.sum(w * (yhat - y) ** 2) / np.sum(w * (y - mean) ** 2))


def decompose(y, yhat, groups) -> dict:
    """Group-equal RMSE overall, between groups (RMSE of group-mean residuals, one value per group) and
    within groups (group-equal RMSE of residuals minus their group mean)."""
    e = pd.Series(np.asarray(yhat, float) - np.asarray(y, float))
    st = pd.Series(np.asarray(groups))
    w = group_weights(st)
    station_mean = e.groupby(st).transform("mean")
    return {"rmse": float(np.sqrt(np.sum(w * e ** 2) / np.sum(w))),
            "rmse_between": float(np.sqrt((e.groupby(st).mean() ** 2).mean())),
            "rmse_within": float(np.sqrt(np.sum(w * (e - station_mean) ** 2) / np.sum(w)))}


def group_median(values, groups) -> float:
    """Median over groups of each group's median (a group-equal central value)."""
    return float(pd.Series(np.asarray(values, float)).groupby(np.asarray(groups)).median().median())


def boot_block_group_median(values, groups, blocks, n=1000, seed=0):
    """95% interval of group_median from resampling blocks of groups with replacement (each group's
    median is taken first; a group belongs to the first block listed for it). Wider than
    boot_group_median when neighbouring groups are correlated."""
    v = pd.DataFrame({"v": np.asarray(values, float), "g": np.asarray(groups), "b": np.asarray(blocks)})
    per = v.groupby("g").agg(m=("v", "median"), b=("b", "first")).dropna()
    by_block = [g.m.to_numpy() for _, g in per.groupby("b")]
    if len(by_block) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    meds = [np.median(np.concatenate([by_block[i] for i in rng.integers(0, len(by_block), len(by_block))]))
            for _ in range(n)]
    return tuple(np.quantile(meds, [0.025, 0.975]))


def boot_group_median(values, groups, n=1000, seed=0):
    """95% interval of group_median from resampling groups with replacement."""
    per = pd.Series(np.asarray(values, float)).groupby(np.asarray(groups)).median().dropna().to_numpy()
    if len(per) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    meds = np.median(per[rng.integers(0, len(per), (n, len(per)))], axis=1)
    return tuple(np.quantile(meds, [0.025, 0.975]))

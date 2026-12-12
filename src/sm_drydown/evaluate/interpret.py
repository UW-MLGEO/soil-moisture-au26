"""Interpretation of fitted drydown-correction models on held-out rows (docs/project_summary.md, research question RQ3).

- Grouped permutation importance (boosting, parametric): for each input group of
  sm_drydown.prepare.features.GROUPS that the model uses, the group's window-level values are shuffled
  together across the held-out windows (a window keeps its own day-by-day product trajectory: t,
  product_s, product_ds are never permuted) and the rise in cell-equal trajectory RMSE is recorded.
  Larger = the model leans on that group for held-out skill. Correlated groups share credit, so a small
  value means "replaceable", not "irrelevant". Shuffled within each layer (permutation_importance_by_layer).
  IMPORTANCE_GROUPS (scripts/evaluate/interpret.py) adds climate_vegetation, the aridity and vegetation inputs
  shuffled together (they are correlated), reported alongside the separate groups (user, 2026-12-11).
- Coefficients (global_rescale, global_rescale_t): a (and b) per fold and layer.

All errors are in normalized units on scored days (t >= 1), cell-equal as in sm_drydown.evaluate.trajectory.
"""

import numpy as np
import pandas as pd

from sm_drydown.models.boosting import DAY_INPUTS
from sm_drydown.prepare.features import GROUPS

IMPORTANCE_GROUPS = {**GROUPS,
                     "climate_vegetation": lambda c: GROUPS["aridity"](c) or GROUPS["vegetation"](c)}


def unwrap(model):
    """The fitted model inside a GridSearch (or the model itself)."""
    return getattr(model, "model", model) if hasattr(model, "best_params") else model


def cell_rmse(test: pd.DataFrame, yhat) -> float:
    """Cell-equal trajectory RMSE: per-window RMSE over scored days, mean per cell, mean over cells."""
    d = test[["window_id", "cell_id", "t", "probe_ds"]].assign(e2=(np.asarray(yhat, float) - test.probe_ds.to_numpy()) ** 2)
    d = d[(d.t >= 1) & np.isfinite(d.e2)]
    per_window = d.groupby(["cell_id", "window_id"]).e2.mean() ** 0.5
    return float(per_window.groupby(level=0).mean().mean())


def model_groups(model, groups=GROUPS) -> dict:
    """group -> the model's input columns in that group (day inputs excluded)."""
    cols = [c for c in unwrap(model).cols if c not in DAY_INPUTS]
    out = {g: [c for c in cols if rule(c)] for g, rule in groups.items()}
    return {g: c for g, c in out.items() if c}


def permutation_importance(model, test: pd.DataFrame, n_repeats: int = 3, seed: int = 0, groups=GROUPS) -> pd.DataFrame:
    """Rise in cell-equal trajectory RMSE when each input group is shuffled across held-out windows."""
    base = cell_rmse(test, model.predict(test))
    rng = np.random.default_rng(seed)
    win = test.drop_duplicates("window_id").set_index("window_id")
    rows = []
    for group, cols in model_groups(model, groups).items():
        rises = []
        for _ in range(n_repeats):
            shuffled = win[cols].iloc[rng.permutation(len(win))].set_axis(win.index)
            t = test.drop(columns=cols).merge(shuffled, left_on="window_id", right_index=True, how="left")[test.columns]
            rises.append(cell_rmse(t, model.predict(t)) - base)
        rows.append({"group": group, "n_inputs": len(cols), "inputs": ",".join(cols), "base_rmse": base,
                     "rmse_rise": float(np.mean(rises)), "rmse_rise_sd": float(np.std(rises)),
                     "relative_rise": float(np.mean(rises) / base) if base > 0 else np.nan})
    return pd.DataFrame(rows)


def permutation_importance_by_layer(model, test: pd.DataFrame, n_repeats: int = 3, seed: int = 0,
                                    groups=GROUPS) -> pd.DataFrame:
    """permutation_importance within each layer (one row per layer x group).

    Windows of different layers must not be shuffled across each other: that would move one layer's input
    values into the other's windows and credit a group with the layer difference instead of what the model
    does within a layer. (Runs train one layer at a time since 2026-12-09, so there is one row set.)"""
    return pd.concat([permutation_importance(model, g, n_repeats, seed, groups).assign(layer=layer)
                      for layer, g in test.groupby("layer")], ignore_index=True)


def rescale_coefficients(model) -> list[dict]:
    """a (and b per day) of a fitted GlobalRescale, per layer."""
    out = []
    for layer, coef in getattr(model, "by_layer", {}).items():
        c = np.atleast_1d(coef)
        out.append({"layer": layer, "a": float(c[0]), "b_per_day": float(c[1]) if len(c) > 1 else np.nan})
    return out

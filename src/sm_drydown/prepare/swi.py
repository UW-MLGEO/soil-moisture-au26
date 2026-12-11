"""Exponential filter (soil water index, SWI) of a surface soil-moisture series (docs/project_summary.md, Methods: baselines).

The classic surface-to-root-zone baseline (Wagner et al. 1999; recursive form of Albergel et al. 2008):
for observations theta_n at days t_n,

    K_0 = 1, SWI_0 = theta_0;  K_n = K_{n-1} / (K_{n-1} + exp(-(t_n - t_{n-1}) / T)),
    SWI_n = SWI_{n-1} + K_n (theta_n - SWI_{n-1}),

with characteristic time T (days). Missing days are skipped (the gap enters through t_n - t_{n-1}); SWI is
defined only on observed days. scripts/prepare/build_features.py applies it to the L4 surface series of
each station (snow days masked as in the windows) and normalizes each station's SWI series to its own
1st-99th percentiles (days up to norm_end when the windows were built with one), giving the per-day
column day_swi_T<T> of window_forcing.parquet for root-zone windows.
"""

import numpy as np
import pandas as pd


def exponential_filter(days, values, T: float) -> np.ndarray:
    """SWI at each finite value (NaN elsewhere). days: day numbers (sorted ascending); values: theta."""
    days = np.asarray(days, float)
    values = np.asarray(values, float)
    out = np.full(len(values), np.nan)
    k, swi, last = 1.0, np.nan, np.nan
    for i in np.flatnonzero(np.isfinite(values)):
        if np.isnan(swi):
            swi, k = values[i], 1.0
        else:
            k = k / (k + np.exp(-(days[i] - last) / T))
            swi = swi + k * (values[i] - swi)
        last = days[i]
        out[i] = swi
    return out


def normalized_swi(series: pd.DataFrame, column: str, T: float, norm_end=None, min_days: int = 365) -> pd.Series:
    """Per station: SWI_T of `column` over its dates, scaled to the station's own 1st-99th percentiles of
    SWI (days <= norm_end if given; NaN for a station with fewer than min_days such days).
    series: station_id, date, column. Returns a Series aligned with series' index."""
    out = pd.Series(np.nan, index=series.index)
    for _, g in series.sort_values(["station_id", "date"]).groupby("station_id", sort=False):
        day = (g.date - pd.Timestamp("1970-01-01")).dt.days.to_numpy(float)
        swi = exponential_filter(day, g[column].to_numpy(float), T)
        use = np.isfinite(swi) & ((g.date <= pd.Timestamp(norm_end)).to_numpy() if norm_end is not None else True)
        if use.sum() < min_days:
            continue
        lo, hi = np.percentile(swi[use], [1, 99])
        if hi > lo:
            out.loc[g.index] = (swi - lo) / (hi - lo)
    return out

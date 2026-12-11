"""How drydown parameters vary across stations, regions and seasons, and whether the product - probe
difference has structure a model could learn (RQ1; scripts/evaluate/rq1.py).

- climate_region: NOAA NCEI's nine U.S. climate regions by state, with the four eastern regions
  (Ohio Valley, Upper Midwest, Northeast, Southeast) merged into "East", because the development stations
  hold only 11-34 stations in each of them.
- variance_shares: a linear mixed model x ~ region + season + (1 | station) on window-level values. The
  variance of x is split into region (the fitted region effects), season (the fitted season effects),
  station (the station random effect: systematic station differences that the region does not explain)
  and within-station residual (window-to-window variation and fit error). The shares follow Nakagawa and
  Schielzeth's variance decomposition for mixed models. Region and season are the coarse trends. Region
  plus station is the part that is stable for a site. The residual is event-level and cannot be learned
  from site or season alone.
- group_summary: the cell-equal median and spread of a series' value per group (each product cell's
  median first, then the median and quartiles over cells), and the typical within-station spread.
- heterogeneity: whether a paired difference varies across groups. Kruskal-Wallis on cell medians
  across regions (a cell lies in one region). Friedman on the cells that have windows in all four
  seasons, so each cell is compared with itself.
"""

import warnings

import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, kruskal

# NOAA NCEI U.S. climate regions (https://www.ncei.noaa.gov/access/monitoring/reference-maps/us-climate-regions)
NCEI_REGIONS = {
    "Northwest": ["WA", "OR", "ID"], "West": ["CA", "NV"], "Southwest": ["UT", "CO", "AZ", "NM"],
    "Northern Rockies and Plains": ["MT", "WY", "ND", "SD", "NE"], "Upper Midwest": ["MN", "WI", "MI", "IA"],
    "Ohio Valley": ["IL", "IN", "OH", "KY", "TN", "WV", "MO"], "South": ["KS", "OK", "TX", "AR", "LA", "MS"],
    "Southeast": ["AL", "GA", "FL", "SC", "NC", "VA"],
    "Northeast": ["ME", "NH", "VT", "MA", "RI", "CT", "NY", "NJ", "PA", "DE", "MD", "DC"]}
EAST = ("Ohio Valley", "Upper Midwest", "Northeast", "Southeast")
REGION_ORDER = ["Northwest", "West", "Southwest", "Northern Rockies and Plains", "South", "East"]
SEASON_ORDER = ["DJF", "MAM", "JJA", "SON"]
# UNEP aridity classes of the climatological P/PET (TerraClimate 1991-2020, features column ai_clim), wet to dry;
# the RQ1 (scripts/evaluate/rq1.py) and RQ2 (scripts/evaluate/evaluate.py) grouping
ARIDITY_BINS = [-np.inf, 0.2, 0.5, 0.65, np.inf]
ARIDITY_ORDER = ["Humid", "Dry subhumid", "Semi-arid", "Arid"]


def climate_region(state) -> str | float:
    """Climate region of a two-letter state code (NaN if unknown); the eastern regions merged as "East"."""
    for region, states in NCEI_REGIONS.items():
        if state in states:
            return "East" if region in EAST else region
    return np.nan


def aridity_class(ai: pd.Series) -> pd.Series:
    """UNEP class of P/PET: Arid < 0.2, Semi-arid 0.2-0.5, Dry subhumid 0.5-0.65, Humid >= 0.65 (left-closed);
    NaN if unknown."""
    c = pd.cut(ai, ARIDITY_BINS, right=False, labels=["Arid", "Semi-arid", "Dry subhumid", "Humid"]).astype(object)
    return c.where(ai.notna())


def variance_shares(x, station, region, season, min_windows: int = 5) -> dict:
    """Shares of the variance of x due to region, season, station (beyond region) and the within-station
    residual, from the mixed model x ~ C(region) + C(season) + (1 | station), fitted by REML.

    Only finite x at stations with >= min_windows values are used. Region shares are 0 when there is one
    region, season shares 0 when there is one season. Returns the four shares (summing to ~1; the small
    covariance between the region and season parts is left out of the denominator's split but included in
    the total), the variance components, and the counts."""
    import statsmodels.formula.api as smf
    d = pd.DataFrame({"x": np.asarray(x, float), "station": np.asarray(station), "region": np.asarray(region),
                      "season": np.asarray(season)})
    d = d[np.isfinite(d.x) & d.region.notna() & d.season.notna()]
    d = d[d.groupby("station").x.transform("size") >= min_windows]
    out = {"windows": len(d), "stations": int(d.station.nunique())}
    if out["stations"] < 10:
        return out
    terms = [f"C({c})" for c in ("region", "season") if d[c].nunique() > 1]
    formula = "x ~ " + (" + ".join(terms) if terms else "1")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = smf.mixedlm(formula, d, groups=d.station).fit(reml=True)
    exog = fit.model.exog
    names = fit.model.exog_names
    beta = fit.fe_params.to_numpy()
    part = {}
    for c in ("region", "season"):
        idx = [i for i, n in enumerate(names) if n.startswith(f"C({c})")]
        part[c] = float(np.var(exog[:, idx] @ beta[idx])) if idx else 0.0
    fixed = float(np.var(exog @ beta))
    sta = float(fit.cov_re.iloc[0, 0])
    res = float(fit.scale)
    total = fixed + sta + res
    out.update(var_region=part["region"], var_season=part["season"], var_fixed=fixed, var_station=sta,
               var_residual=res, var_total=total,
               share_region=part["region"] / total, share_season=part["season"] / total,
               share_station=sta / total, share_residual=res / total,
               share_between_stations=(part["region"] + sta) / total)
    return out


def group_summary(values, cells, stations, groups) -> pd.DataFrame:
    """Per group: cell-equal median of the values (median over cells of each cell's median) with the 25th
    and 75th percentiles over cell medians, and the median over stations (with >= 5 values) of each
    station's interquartile range (the typical within-station spread). Includes an "all" group."""
    d = pd.DataFrame({"v": np.asarray(values, float), "cell": np.asarray(cells), "station": np.asarray(stations),
                      "group": np.asarray(groups)})
    d = d[np.isfinite(d.v)]
    rows = []
    for g, sub in [("all", d)] + [(g, s) for g, s in d.groupby("group")]:
        per_cell = sub.groupby("cell").v.median()
        st = sub.groupby("station").v
        iqr = (st.quantile(0.75) - st.quantile(0.25))[st.size() >= 5]
        rows.append({"group": g, "cells": len(per_cell), "stations": sub.station.nunique(), "windows": len(sub),
                     "median": per_cell.median(), "q25": per_cell.quantile(0.25), "q75": per_cell.quantile(0.75),
                     "within_station_iqr": iqr.median() if len(iqr) else np.nan})
    return pd.DataFrame(rows)


def heterogeneity(diff, cells, groups, factor: str, min_cells: int = 10) -> dict:
    """Do the cell medians of a paired difference differ across groups? factor "region": Kruskal-Wallis over
    the groups with >= min_cells cells. factor "season": Friedman over the cells with values in all of
    the groups present (each cell compared with itself)."""
    d = pd.DataFrame({"v": np.asarray(diff, float), "cell": np.asarray(cells), "group": np.asarray(groups)})
    d = d[np.isfinite(d.v) & d.group.notna()]
    med = d.groupby(["group", "cell"]).v.median()
    if factor == "season":
        wide = med.unstack("group").dropna()
        if wide.shape[0] < min_cells or wide.shape[1] < 3:
            return {"factor": factor, "test": "Friedman", "cells": int(wide.shape[0])}
        r = friedmanchisquare(*[wide[c] for c in wide])
        return {"factor": factor, "test": "Friedman", "groups": int(wide.shape[1]), "cells": int(wide.shape[0]),
                "statistic": float(r.statistic), "p": float(r.pvalue)}
    by = {g: s.to_numpy() for g, s in med.groupby(level="group") if len(s) >= min_cells}
    if len(by) < 2:
        return {"factor": factor, "test": "Kruskal-Wallis", "groups": len(by)}
    r = kruskal(*by.values())
    return {"factor": factor, "test": "Kruskal-Wallis", "groups": len(by), "cells": int(sum(len(v) for v in by.values())),
            "statistic": float(r.statistic), "p": float(r.pvalue)}

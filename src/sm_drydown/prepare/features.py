"""Window-level model inputs for the drydown correction (docs/project_summary.md P5 rule 3).

One row per window (build_windows.py output) with identifiers, the cell-equal weight and the allowed
inputs, in groups a model run can switch on or off (config/models/*.json):

Fixed span. Where the probe's window ends is set by the probe's own decline, so no input may depend on
it: every in-window summary covers the same days 0..H for every window (H = window_span_days in
config/features.json), computed from the product and forcing series alone, including days after a short
window has ended. Window length is not an input.

- product: the product's own trajectory over days 0..H, in its own normalized units (the pair's
  product percentiles, snow days masked as in the windows): s(0), Δs at day 4 and at day H, early
  (day 0-3) and late (day 3-H) decline rates.
- rain_antecedent: CHIRPS total over the antecedent_rain_days before day 0.
- rain_window: CHIRPS total over days 0..H. CHIRPS is the only rain input, for every product (the same
  rain that selects the windows); a product's own forcing rain is never used.
- pet: gridMET PET totals over the antecedent_pet_days before day 0 and over days 0..H.
- aridity: the climatological aridity index, TerraClimate 1991-2020 P/PET (ai_clim, if the table is given).
- vegetation: MODIS LAI, tree cover (%), IGBP class (categorical) at day 0.
- soil: GLDAS 0.25 deg sand, silt and clay fractions at the station (scripts/ingest/fetch_gldas_texture.py),
  available wherever the correction is applied. (The ISMN-metadata texture sensitivity was removed on
  2026-12-09.)
No design or date inputs: probe centre depth and layer were inputs (group "design") until 2026-12-09,
when they were removed (decided 2026-12-09: the surface depths mostly identified the network, e.g. 5.08 cm
SCAN/SNOTEL vs 5.0 cm USCRN, and a corrected product has no probe depth); each layer is trained on its own.
The window's start day of year (sin/cos) was an input until 2026-12-09, and the year never was.

Window extent (group window_extent; product-selected windows only). When the windows were chosen from the
product series (window.method product_decline, under investigation since 2026-12-09) the product, not
the probe, sets where a window ends, so its length and end are known without a probe and two inputs come
back: window_n_days and window_product_s_end (the product's normalized value on the window's last day,
snow days masked). build_features adds them only for such windows, and train.py refuses them otherwise.

Removed 2026-12-09: window length (n_days) and summaries to the window's last day (the probe sets
both, for probe-selected windows), the product's antecedent wetness (wetting before day 0, 30-day mean), 60-day P/PET (ai_60d),
the SPL4SMLM porosity and wilting point, and all but one antecedent rain total.

Antecedent and span sums need >= antecedent_min_valid_fraction of their days, else NaN. Days are UTC calendar
days. Never inputs: coordinates, station/sensor/network identifiers, anything from the probe's own
record, normalization constants (FORBIDDEN, checked by check_allowed). Per-day inputs for trajectory
models: the product's s(t), Δs(t) stay in window_days.parquet; window_forcing (window_forcing.parquet)
holds each window day's CHIRPS rain and gridMET PET, their running totals from day 0, and for L4
root-zone windows the normalized SWI of the L4 surface series (sm_drydown.prepare.swi).

weight = 1 / (windows in the same product, layer and product cell): each product cell counts once, and
stations sharing a cell share its weight (sm_drydown.prepare.cells).
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.prepare.cells import cell_ids
from sm_drydown.prepare.swi import normalized_swi
from sm_drydown.utils.paths import REPO

FEATURES_CONFIG = REPO / "config" / "features.json"
ID_COLUMNS = ["window_id", "series_id", "station_id", "cell_id", "product", "layer", "region", "network", "start", "end",
              "weight"]
CATEGORICAL = ["igbp_class"]
FORBIDDEN_EXACT = {"lat_deg", "lon_deg", "station_id", "sensor_id", "series_id", "sensors", "network", "window_id",
                   "l4_row", "l4_column", "cell_id", "probe_lo", "probe_hi", "product_lo", "product_hi", "n_common", "region",
                   "depth_m", "layer"}  # probe depth and layer: removed 2026-12-09 (depth stood in for the network)
FORBIDDEN_PREFIXES = ("probe_", "product_rain")


def load_config(path: Path = FEATURES_CONFIG) -> dict:
    return json.loads(Path(path).read_text())


def check_allowed(columns) -> None:
    """Raise if any column is a forbidden input (P5 rule 3)."""
    bad = [c for c in columns if c in FORBIDDEN_EXACT or c.startswith(FORBIDDEN_PREFIXES)]
    if bad:
        raise ValueError(f"forbidden model inputs: {bad}")


def cell_weight(windows: pd.DataFrame) -> pd.Series:
    """1 / (number of windows in the same product, layer and cell_id): each product cell counts once."""
    n = windows.groupby(["product", "layer", "cell_id"]).window_id.transform("size")
    return 1.0 / n


def network_balanced_weight(features: pd.DataFrame) -> pd.Series:
    """Sensitivity weighting: the cell-equal weights rescaled so each network's windows sum to 1 (per
    product and layer), so every network counts equally (train.py --sensitivity network_balanced)."""
    total = features.groupby(["product", "layer", "network"]).weight.transform("sum")
    return features.weight / total


def prior_stat(daily: pd.DataFrame, column: str, keys: pd.DataFrame, days: int, how: str = "sum",
               min_valid: float = 0.8) -> np.ndarray:
    """Statistic of ``column`` over the ``days`` UTC days before each key's start (start excluded).

    daily: station_id, date, column. keys: station_id, start. how: sum | mean | min. NaN when fewer than
    ceil(min_valid * days) of those days have values or the station has no daily rows."""
    need = int(np.ceil(min_valid * days))
    out = np.full(len(keys), np.nan)
    by_station = {sid: g.set_index("date")[column].sort_index() for sid, g in daily.groupby("station_id")}
    for sid, idx in keys.groupby("station_id").indices.items():
        s = by_station.get(sid)
        if s is None:
            continue
        s = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D"))
        roll = getattr(s.rolling(days, min_periods=need), how)().shift(1)  # value at d covers d-days .. d-1
        out[idx] = roll.reindex(pd.DatetimeIndex(keys.start.iloc[idx])).to_numpy(float)
    return out


def span_values(daily: pd.DataFrame, column: str, keys: pd.DataFrame, days: int) -> np.ndarray:
    """(len(keys), days + 1) values of ``column`` on each key's start + 0 .. start + days (UTC days);
    NaN where missing. daily: station_id, date, column (one row per station and date). keys: station_id, start."""
    out = np.full((len(keys), days + 1), np.nan)
    by_station = {sid: g.set_index("date")[column].sort_index() for sid, g in daily.groupby("station_id")}
    for sid, idx in keys.groupby("station_id").indices.items():
        s = by_station.get(sid)
        if s is None:
            continue
        starts = pd.DatetimeIndex(keys.start.iloc[idx])
        for k in range(days + 1):
            out[idx, k] = s.reindex(starts + pd.Timedelta(days=k)).to_numpy(float)
    return out


def span_sum(values: np.ndarray, min_valid: float = 0.8) -> np.ndarray:
    """Row sums of span_values output; NaN when fewer than ceil(min_valid * span) days have values."""
    ok = np.isfinite(values).sum(axis=1) >= int(np.ceil(min_valid * values.shape[1]))
    return np.where(ok, np.nansum(values, axis=1), np.nan)


def span_trajectory(s: np.ndarray) -> pd.DataFrame:
    """Product summaries from normalized values on days 0..H (columns of s): s(0), Δs at day 4 and day H,
    early rate (decline per day from day 0 to the last value on days 1-3) and late rate (decline per day
    between the first and last values on days 3..H). NaN where the needed days are missing."""
    H = s.shape[1] - 1
    t = np.arange(H + 1)
    s0 = s[:, 0]
    out = {"product_s0": s0, "product_ds4": s[:, 4] - s0 if H >= 4 else np.full(len(s), np.nan),
           f"product_ds{H}": s[:, H] - s0}
    early, late = np.full(len(s), np.nan), np.full(len(s), np.nan)
    for i, row in enumerate(s):
        ok = np.isfinite(row)
        e = np.flatnonzero(ok & (t >= 1) & (t <= 3))
        if ok[0] and len(e):
            early[i] = (row[0] - row[e[-1]]) / e[-1]
        l = np.flatnonzero(ok & (t >= 3))
        if len(l) >= 2:
            late[i] = (row[l[0]] - row[l[-1]]) / (l[-1] - l[0])
    out["product_rate_early"], out["product_rate_late"] = early, late
    return pd.DataFrame(out)


def build_features(windows: pd.DataFrame, days: pd.DataFrame, pairs: pd.DataFrame, product: pd.DataFrame,
                   station_day: pd.DataFrame, p: dict, cfg: dict, climate: pd.DataFrame | None = None,
                   texture: pd.DataFrame | None = None) -> pd.DataFrame:
    """Feature table (ID_COLUMNS + inputs) for one product's windows.

    windows, days, pairs: build_windows.py outputs for one product. product: that product's daily table
    (station_id, date, layer, snow and rain columns per p["products"]). station_day: station_id, date,
    precip_mm (CHIRPS), pet_mm (gridMET). p: the protocol config. cfg: config/features.json.
    climate: the TerraClimate station table
    (scripts/ingest/fetch_terraclimate.py; optional), giving ai_clim. texture: the GLDAS station table
    (scripts/ingest/fetch_gldas_texture.py: station_id, gldas_{sand,silt,clay}_frac), giving the soil group
    (left out without it)."""
    name = windows["product"].iat[0]
    spec = p["products"][name]
    keys = windows[["station_id", "start"]].reset_index(drop=True)
    w = windows.reset_index(drop=True).copy()
    w["cell_id"] = cell_ids(w.lat_deg, w.lon_deg, name)
    w["weight"] = cell_weight(w).to_numpy()
    out = w[[c for c in ID_COLUMNS if c in w]].copy()
    min_valid = cfg["antecedent_min_valid_fraction"]
    H = int(cfg["window_span_days"])

    # product: trajectory over days 0..H from the product series alone, in its own normalized units
    prod = product.copy()
    snow = prod[spec["snow_column"]].fillna(0) > spec["snow_max"]
    const = pairs[pairs.status == "ok"].set_index("series_id")
    lo = w.series_id.map(const.product_lo).to_numpy(float)
    hi = w.series_id.map(const.product_hi).to_numpy(float)
    traj = pd.DataFrame(index=range(len(w)), columns=span_trajectory(np.zeros((0, H + 1))).columns, dtype=float)
    for layer, column in spec["layers"].items():
        rows = (w.layer == layer).to_numpy()
        if not rows.any():
            continue
        daily = prod[["station_id", "date"]].assign(v=prod[column].where(~snow))
        v = span_values(daily, "v", keys[rows].reset_index(drop=True), H)
        s = (v - lo[rows, None]) / (hi[rows] - lo[rows])[:, None]
        traj.loc[rows] = span_trajectory(s).to_numpy()
    out = pd.concat([out, traj], axis=1)

    # window extent: only where the product chose the window (window.method product_decline)
    if p["window"].get("method", "probe_decline") == "product_decline":
        out["window_n_days"] = w.n_days.to_numpy(float)
        end = np.full(len(w), np.nan)
        ends = w[["station_id"]].assign(start=w.end)
        for layer, column in spec["layers"].items():
            rows = (w.layer == layer).to_numpy()
            if not rows.any():
                continue
            daily = prod[["station_id", "date"]].assign(v=prod[column].where(~snow))
            v = span_values(daily, "v", ends[rows].reset_index(drop=True), 0)[:, 0]
            end[rows] = (v - lo[rows]) / (hi[rows] - lo[rows])
        out["window_product_s_end"] = end

    # rain (antecedent and days 0..H), PET (antecedent and days 0..H), climatological aridity
    for d in cfg["antecedent_rain_days"]:
        out[f"rain_prior_{d}d_mm"] = prior_stat(station_day, "precip_mm", keys, d, "sum", min_valid)
    out[f"rain_0_{H}d_mm"] = span_sum(span_values(station_day, "precip_mm", keys, H), min_valid)
    for d in cfg["antecedent_pet_days"]:
        out[f"pet_prior_{d}d_mm"] = prior_stat(station_day, "pet_mm", keys, d, "sum", min_valid)
    out[f"pet_0_{H}d_mm"] = span_sum(span_values(station_day, "pet_mm", keys, H), min_valid)
    if "ai_clim" in cfg["aridity"] and climate is not None:
        out["ai_clim"] = w.station_id.map(climate.set_index("station_id").tc_ai).to_numpy()

    # vegetation (MODIS at day 0, from the windows), soil (GLDAS)
    for col in ["lai_m2m2", "tree_cover_pct", "igbp_class"]:
        out[col] = w[col].to_numpy()
    if texture is not None:
        g = texture.set_index("station_id")
        for col in ["sand_frac", "silt_frac", "clay_frac"]:
            out[col] = w.station_id.map(g[f"gldas_{col}"]).to_numpy()
    out["igbp_class"] = out.igbp_class.astype("string")
    check_allowed(feature_columns(out))
    return out


def replace_rain(station_day: pd.DataFrame, rain: pd.DataFrame) -> pd.DataFrame:
    """station_day with precip_mm taken from rain (station_id, date, precip_mm; e.g. windows.rain_table, the
    product's own rain) instead of CHIRPS: the rain inputs then come from the same rain that selected the
    windows. Station-days in either table are kept (an outer join), so PET is missing on days only the rain
    table has and rain on days only station_day has. The rain inputs (rain_* / day_rain_*) have generic
    names; the features manifest records the rain source."""
    out = station_day.drop(columns="precip_mm").merge(rain[["station_id", "date", "precip_mm"]],
                                                      on=["station_id", "date"], how="outer")
    return out.sort_values(["station_id", "date"]).reset_index(drop=True)


def add_day_lags(forcing: pd.DataFrame) -> pd.DataFrame:
    """Add day_rain_prev_mm, the window's rain on day t - 1 (NaN on day 0, whose previous day is outside the
    window, and wherever day t - 1 is not in the table). Leaves an existing column as it is."""
    if "day_rain_prev_mm" in forcing or "day_rain_mm" not in forcing:
        return forcing
    f = forcing.sort_values(["window_id", "t"])
    prev = f.groupby("window_id")[["t", "day_rain_mm"]].shift(1)
    f["day_rain_prev_mm"] = prev.day_rain_mm.where(prev.t == f.t - 1)
    return f.loc[forcing.index]


def window_forcing(windows: pd.DataFrame, days: pd.DataFrame, station_day: pd.DataFrame,
                   product: pd.DataFrame | None = None, spec: dict | None = None, swi_T=(), norm_end=None) -> pd.DataFrame:
    """Per-day forcing of every window day (valid or not): window_id, t, day_rain_mm, day_pet_mm and
    their running totals from day 0 (day_rain_cum_mm, day_pet_cum_mm; missing days add 0). With an L4
    product table and its protocol spec (layers surface and rootzone), also day_swi_T<T> for root-zone
    windows: the station's normalized exponential filter of the L4 surface series with snow days masked
    (sm_drydown.prepare.swi.normalized_swi; percentiles over days <= norm_end when given)."""
    d = days[["window_id", "t", "date"]].merge(windows[["window_id", "station_id", "layer"]], on="window_id")
    sd = station_day[["station_id", "date", "precip_mm", "pet_mm"]]
    d = d.merge(sd, on=["station_id", "date"], how="left").sort_values(["window_id", "t"])
    d = d.rename(columns={"precip_mm": "day_rain_mm", "pet_mm": "day_pet_mm"})
    for c in ("day_rain_mm", "day_pet_mm"):
        d[c.replace("_mm", "_cum_mm")] = d[c].fillna(0).groupby(d.window_id).cumsum()
    layers = (spec or {}).get("layers", {})
    if product is not None and swi_T and {"surface", "rootzone"} <= set(layers):
        surf = product[["station_id", "date", layers["surface"]]].copy()
        snow = product[spec["snow_column"]].fillna(0) > spec["snow_max"]
        surf[layers["surface"]] = surf[layers["surface"]].where(~snow)
        surf = surf[surf.station_id.isin(set(windows.station_id[windows.layer == "rootzone"]))].reset_index(drop=True)
        key = d[["station_id", "date"]]
        root = (d.layer == "rootzone").to_numpy()
        for T in swi_T:
            surf[f"day_swi_T{T}"] = normalized_swi(surf, layers["surface"], float(T), norm_end).to_numpy()
            v = key.merge(surf[["station_id", "date", f"day_swi_T{T}"]], on=["station_id", "date"], how="left")
            d[f"day_swi_T{T}"] = np.where(root, v[f"day_swi_T{T}"].to_numpy(), np.nan)
    return d.drop(columns=["station_id", "layer", "date"]).reset_index(drop=True)


GROUPS = {
    "product": lambda c: c.startswith("product_"),
    "rain_antecedent": lambda c: c.startswith(("rain_prior_", "chirps_prior_")),  # chirps_*: names before 2026-12-10
    "rain_window": lambda c: c.startswith(("rain_0_", "chirps_0_")),
    "pet": lambda c: c.startswith("pet_"),
    "aridity": lambda c: c == "ai_clim",
    "vegetation": lambda c: c in ("lai_m2m2", "tree_cover_pct", "igbp_class"),
    "soil": lambda c: c in ("sand_frac", "silt_frac", "clay_frac"),
    "window_extent": lambda c: c.startswith("window_"),  # product-selected windows only
}
WINDOW_EXTENT = "window_extent"

# Rain inputs were named after CHIRPS until 2026-12-10 (user: generic names, since own-rain windows take their
# rain inputs from the product's rain). Feature and forcing tables built before then carry the old names; runs
# trained before then store them in their fitted models.
LEGACY_RAIN = {"day_chirps_mm": "day_rain_mm", "day_chirps_cum_mm": "day_rain_cum_mm"}


def rename_legacy(df: pd.DataFrame | None) -> pd.DataFrame | None:
    """A features or window_forcing table with pre-2026-12-10 rain names (chirps_prior_<d>d_mm, chirps_0_<H>d_mm,
    day_chirps_mm, day_chirps_cum_mm) renamed to rain_prior_<d>d_mm, rain_0_<H>d_mm, day_rain_mm,
    day_rain_cum_mm; other columns (and None) unchanged."""
    if df is None:
        return None
    new = {c: LEGACY_RAIN.get(c, re.sub(r"^chirps_(prior_|0_)", r"rain_\1", c)) for c in df.columns}
    return df.rename(columns={k: v for k, v in new.items() if k != v})


def feature_columns(features: pd.DataFrame, groups=tuple(GROUPS)) -> list[str]:
    """Input columns of the given groups (ID_COLUMNS excluded)."""
    cols = [c for c in features.columns if c not in ID_COLUMNS]
    return [c for c in cols if any(GROUPS[g](c) for g in groups)]

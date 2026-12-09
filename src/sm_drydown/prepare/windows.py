"""Probe-guided drydown windows with probe and SMAP L4 series in their own normalized units.

Implements the protocol in docs/project_summary.md with the parameters in config/drydown_correction.json:

1. Windows (window.method = probe_decline) are drydown-q's event detection on each probe series
   (Morgan 2025 settings: a start needs 4 consecutive days whose next-day decline exceeds
   0.5 mm/d / (1000 dz) with CHIRPS <= 2 mm; the event ends when the decline falls below that rate or
   at a data gap), with **no fit-quality rules**. dz is the sensor's bottom depth (>= 0.05 m; 1 m for the
   0-1 m profile); theta_fc is drydown-q's Clapp & Hornberger value for the sensor's texture class, else
   the series' 98th percentile. Windows are capped at max_days and kept if >= min_days. This is the
   only window method (docs/project_summary.md P1).
2. Pairs: L4 surface with every sensor centred <= 0.105 m; L4 root zone with the station's 0-1 m
   trapezoid profile mean (>= 3 depths from <= 0.10 m to >= 0.50 m, all reporting that day).
3. Masks are shared: a day is valid only if the probe and L4 values are present and L4 snow mass is 0;
   a window is kept if >= min_coverage of its days are valid and day 0 is valid.
4. Each series is scaled to s = (theta - lo) / (hi - lo) with its own 1st/99th percentiles over the
   pair's common valid days (>= min_common_days of them); Δs(t) = s(t) - s(0).

All dates are UTC calendar days. Inputs are plain DataFrames so the functions test without data files.
"""

import json
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from sm_drydown.utils.paths import REPO

PROTOCOL = REPO / "config" / "drydown_correction.json"
DRYDOWN_Q = REPO / "external" / "drydown-q"


def load_protocol(path: Path = PROTOCOL) -> dict:
    return json.loads(Path(path).read_text())


@lru_cache(maxsize=1)
def _drydown_q():
    """drydown-q's event detection and soil helpers, from the external/drydown-q submodule."""
    if str(DRYDOWN_Q / "src") not in sys.path:
        sys.path.insert(0, str(DRYDOWN_Q / "src"))
    import yaml
    from drydown_q import config, events, soil
    default = yaml.safe_load((DRYDOWN_Q / "config" / "default.yml").read_text())
    return events, soil, config.Soil(**default["soil"]), config.Events


def field_capacity(texture_class: pd.Series) -> pd.Series:
    """drydown-q's theta_fc (Clapp & Hornberger 1978 at -33 kPa, rounded to 0.01); NaN for silt/unknown."""
    _, soil, soil_cfg, _ = _drydown_q()
    return soil.field_capacity(texture_class.fillna("unknown"), soil_cfg)


def probe_windows(theta: pd.Series, precip_mm: pd.Series, theta_fc: float, dz_m: float, p: dict) -> pd.DataFrame:
    """Windows (start, end, n_days) from drydown-q's detect_sensor on one probe series (no fit filter).

    theta, precip_mm: daily series on the same consecutive UTC dates (theta raw, NaN where missing)."""
    events, _, _, Events = _drydown_q()
    cfg_d = p["window"]["probe_decline"]
    cfg = Events(**{k: cfg_d[k] for k in Events.__dataclass_fields__}
                 | {"mask_above_fc": bool(cfg_d["mask_above_fc"] and np.isfinite(theta_fc))})
    frame = pd.DataFrame({"date": theta.index, "theta_m3m3": theta.to_numpy(float),
                          "precip_mm": precip_mm.reindex(theta.index).to_numpy(float)})
    ev = events.detect_sensor(frame, float(theta_fc) if np.isfinite(theta_fc) else np.inf, float(dz_m), cfg)
    lo, hi = p["window"]["min_days"], p["window"]["max_days"]
    rows = []
    for e in ev.itertuples():
        end = min(e.end, e.start + hi - 1)
        if end - e.start + 1 >= lo:
            rows.append((theta.index[e.start], theta.index[end], end - e.start + 1))
    return pd.DataFrame(rows, columns=["start", "end", "n_days"])


def profile_mean(wide: pd.DataFrame, depths: np.ndarray) -> pd.Series:
    """Trapezoid depth-weighted 0-1 m mean of columns at ``depths`` (m, end values held to 0 and 1 m);
    NaN on days any column is missing."""
    order = np.argsort(depths)
    z = np.concatenate([[0.0], np.minimum(depths[order], 1.0), [1.0]])
    vals = wide.to_numpy(float)[:, order]
    vals = np.column_stack([vals[:, 0], vals, vals[:, -1]])
    out = np.trapezoid(vals, z, axis=1)
    out[np.isnan(vals).any(axis=1)] = np.nan
    return pd.Series(out, index=wide.index)


def probe_series(day: pd.DataFrame, sensors: pd.DataFrame, p: dict) -> pd.DataFrame:
    """Long table of the probe side of each pair: series_id, station_id, layer, depth_m, sensors, date,
    theta, and the detection constants dz_m and theta_fc_m3m3 (see probe_windows).

    day: sensor_id, date, theta_m3m3. sensors: sensor_id, station_id, depth_m (centre), optionally
    depth_bottom_m and texture_class (without them dz = 0.05 m and theta_fc = the 98th percentile)."""
    s_cfg, r_cfg = p["pairs"]["surface"], p["pairs"]["rootzone"]
    sens = sensors.copy()
    dz_min = p["window"]["probe_decline"]["dz_min_m"]
    sens["dz_m"] = np.maximum(sens["depth_bottom_m"] if "depth_bottom_m" in sens else dz_min, dz_min)
    sens["theta_fc_m3m3"] = (field_capacity(sens["texture_class"]).to_numpy() if "texture_class" in sens
                             else np.nan)
    d = day.merge(sens[["sensor_id", "station_id", "depth_m", "dz_m", "theta_fc_m3m3"]], on="sensor_id")
    q98 = d.groupby("sensor_id").theta_m3m3.quantile(0.98)
    d["theta_fc_m3m3"] = d.theta_fc_m3m3.fillna(d.sensor_id.map(q98))
    out = []
    surf = d[d.depth_m <= s_cfg["probe_max_depth_m"]]
    out.append(pd.DataFrame({"series_id": surf.sensor_id, "station_id": surf.station_id, "layer": "surface",
                             "depth_m": surf.depth_m, "sensors": surf.sensor_id, "date": surf.date,
                             "theta": surf.theta_m3m3, "dz_m": surf.dz_m, "theta_fc_m3m3": surf.theta_fc_m3m3}))
    deep = d[d.depth_m <= r_cfg["profile_max_depth_m"]]
    for sid, g in deep.groupby("station_id"):
        wide = g.pivot_table(index="date", columns="depth_m", values="theta_m3m3")  # replicate sensors averaged
        depths = wide.columns.to_numpy(float)
        if (len(depths) < r_cfg["profile_min_depths"] or depths.min() > r_cfg["profile_shallow_max_m"]
                or depths.max() < r_cfg["profile_deep_min_m"]):
            continue
        theta = profile_mean(wide, depths)
        out.append(pd.DataFrame({"series_id": f"{sid}:profile_0_1m", "station_id": sid, "layer": "rootzone",
                                 "depth_m": np.nan, "sensors": ";".join(sorted(g.sensor_id.unique())),
                                 "date": theta.index, "theta": theta.to_numpy(), "dz_m": 1.0,
                                 "theta_fc_m3m3": float(np.nanquantile(theta, 0.98)) if theta.notna().any()
                                 else np.nan}))
    return pd.concat(out, ignore_index=True)


def normalization(probe: np.ndarray, product: np.ndarray, p: dict):
    """(probe_lo, probe_hi, product_lo, product_hi, n_common) over common valid days, or None if too few."""
    ok = np.isfinite(probe) & np.isfinite(product)
    n = int(ok.sum())
    cfg = p["normalization"]
    if n < cfg["min_common_days"]:
        return None
    q = [cfg["lo_percentile"], cfg["hi_percentile"]]
    plo, phi = np.percentile(probe[ok], q)
    qlo, qhi = np.percentile(product[ok], q)
    if phi <= plo or qhi <= qlo:
        return None
    return float(plo), float(phi), float(qlo), float(qhi), n


def build(probe: pd.DataFrame, l4: pd.DataFrame, chirps: pd.DataFrame, p: dict):
    """Windows and their days for every probe series paired with its L4 layer.

    probe: probe_series() output. l4: station_id, date, l4_sm_surface, l4_sm_rootzone, l4_snow_mass,
    l4_precip_mm. chirps: station_id, date, precip_mm. Returns (windows, days, pairs): one row per
    series x window; one row per window day (t, theta and s of both series, Δs, valid); one row per pair
    with its normalization constants or the reason it was dropped."""
    method = p["window"].get("method", "probe_decline")
    if method != "probe_decline":
        raise ValueError(f"unknown window.method {method!r}; only probe_decline is implemented")
    snow_max = p["masks"]["l4_snow_mass_max_kg_m2"]
    cover, need0 = p["window"]["min_coverage"], p["window"]["require_day0_valid"]
    l4 = l4.set_index(["station_id", "date"]).sort_index()
    chirps = chirps.set_index(["station_id", "date"]).sort_index()
    win_rows, day_rows, pair_rows = [], [], []
    for (series_id, layer), g in probe.groupby(["series_id", "layer"], sort=True):
        sid = g.station_id.iat[0]
        info = {"series_id": series_id, "layer": layer, "station_id": sid, "depth_m": g.depth_m.iat[0],
                "sensors": g.sensors.iat[0]}
        if sid not in l4.index.get_level_values(0) or sid not in chirps.index.get_level_values(0):
            pair_rows.append({**info, "status": "no L4 or CHIRPS at station"})
            continue
        prod = l4.loc[sid]
        dates = pd.date_range(prod.index.min(), prod.index.max(), freq="D")  # consecutive, for detection
        prod = prod.reindex(dates)
        col = p["pairs"][layer]["product_column"]
        th = g.set_index("date").theta.reindex(dates).to_numpy(float)
        pv = prod[col].to_numpy(float)
        snow = prod.l4_snow_mass.to_numpy(float) > snow_max
        valid = np.isfinite(th) & np.isfinite(pv) & ~snow
        th_m, pv_m = np.where(valid, th, np.nan), np.where(valid, pv, np.nan)
        norm = normalization(th_m, pv_m, p)
        if norm is None:
            pair_rows.append({**info, "status": "too few common valid days", "n_common": int(valid.sum())})
            continue
        plo, phi, qlo, qhi, n_common = norm
        pair_rows.append({**info, "status": "ok", "n_common": n_common, "probe_lo": plo, "probe_hi": phi,
                          "product_lo": qlo, "product_hi": qhi})
        pos = pd.Series(np.arange(len(dates)), index=dates)
        s_probe, s_prod = (th_m - plo) / (phi - plo), (pv_m - qlo) / (qhi - qlo)
        rain = chirps.loc[sid].precip_mm.reindex(dates)
        found = probe_windows(pd.Series(th, dates), rain, g.theta_fc_m3m3.iat[0], g.dz_m.iat[0], p)
        for w in found.itertuples():
            k = pos.reindex(pd.date_range(w.start, w.end, freq="D")).to_numpy()
            if np.isnan(k).any():
                continue
            k = k.astype(int)
            v = valid[k]
            if v.mean() < cover or (need0 and not v[0]):
                continue
            wid = f"{series_id}|{w.start:%Y-%m-%d}"
            win_rows.append({"window_id": wid, **info, "start": w.start, "end": w.end, "n_days": w.n_days,
                             "coverage": float(v.mean()),
                             "chirps_window_mm": float(np.nansum(chirps.loc[sid].precip_mm.reindex(dates[k]))),
                             "l4_rain_window_mm": float(np.nansum(prod.l4_precip_mm.to_numpy(float)[k]))})
            day_rows.append(pd.DataFrame({
                "window_id": wid, "t": np.arange(len(k)), "date": dates[k], "valid": v,
                "probe_theta": th_m[k], "product_theta": pv_m[k], "probe_s": s_probe[k], "product_s": s_prod[k],
                "probe_ds": s_probe[k] - s_probe[k[0]], "product_ds": s_prod[k] - s_prod[k[0]]}))
    windows = pd.DataFrame(win_rows)
    days = pd.concat(day_rows, ignore_index=True) if day_rows else pd.DataFrame()
    return windows, days, pd.DataFrame(pair_rows)


def load_extract(points_dir: Path, prepared_dir: Path, p: dict) -> dict:
    """Inputs for build() from a gridded-points extract (scripts/ingest/extract_gridded_points.py) and drydown-q's
    prepared tables: stations, sensors (centre depth <= 1.02 m), day (sensor daily theta and station
    forcing), l4 (daily, with l4_precip_mm), station_day (each station's first sensor: CHIRPS, PET, MODIS),
    chirps (station_id, date, precip_mm), meta (select.json)."""
    points_dir, prepared_dir = Path(points_dir), Path(prepared_dir)
    meta = json.loads((points_dir / "select.json").read_text())
    start, stop = pd.Timestamp(meta["start"]), pd.Timestamp(meta["stop"])
    stations = pd.read_csv(points_dir / "stations.csv")
    sensors = pd.read_parquet(prepared_dir / "sensors.parquet")
    sensors = sensors[sensors.station_id.isin(stations.station_id)].copy()
    sensors["depth_m"] = (sensors.depth_top_m + sensors.depth_bottom_m) / 2
    sensors = sensors[sensors.depth_m <= p["pairs"]["rootzone"]["profile_max_depth_m"]]
    day = pd.read_parquet(prepared_dir / "station_day.parquet",
                          columns=["sensor_id", "date", "theta_m3m3", "precip_mm", "pet_mm", "precip_60d_mm",
                                   "pet_60d_mm", "lai_m2m2", "igbp_class", "tree_cover_pct",
                                   "precip_insitu_mm"],
                          filters=[("date", ">=", start), ("date", "<=", stop),
                                   ("sensor_id", "in", list(sensors.sensor_id))])
    l4 = pd.read_csv(points_dir / "l4_daily.csv.gz", parse_dates=["date"])
    if "l4_precip_mm" not in l4:
        raise ValueError(f"{points_dir}: no L4 precipitation forcing (l4_precip_mm); re-fetch the extract")
    first = sensors.sort_values(["station_id", "depth_m", "sensor_id"]).drop_duplicates("station_id")
    station_day = day[day.sensor_id.isin(first.sensor_id)].merge(first[["sensor_id", "station_id"]], on="sensor_id")
    return {"meta": meta, "stations": stations, "sensors": sensors, "day": day, "l4": l4,
            "station_day": station_day, "chirps": station_day[["station_id", "date", "precip_mm"]]}


def add_covariates(windows: pd.DataFrame, x: dict, partitions: dict, ismn_ids: pd.Series) -> pd.DataFrame:
    """Day-0 and window covariates, region and reporting-only location columns for build()'s windows.

    x: load_extract() output. partitions: config/spatial_partitions.json. ismn_ids: station_id ->
    numeric ISMN station ID. network, lat_deg, lon_deg are for reporting only, never model inputs."""
    w = windows.copy()
    sd = x["station_day"].set_index(["station_id", "date"]).sort_index()
    at0 = sd.reindex(pd.MultiIndex.from_arrays([w.station_id, w.start]))
    w["igbp_class"] = at0.igbp_class.to_numpy()
    w["tree_cover_pct"] = at0.tree_cover_pct.to_numpy()
    w["lai_m2m2"] = at0.lai_m2m2.to_numpy()
    w["ai_60d"] = (at0.precip_60d_mm / at0.pet_60d_mm.where(at0.pet_60d_mm > 0)).to_numpy()
    pet = sd.pet_mm
    w["pet_window_mm"] = [float(pet.loc[s].loc[b:e].sum()) if s in pet.index.get_level_values(0) else np.nan
                          for s, b, e in w[["station_id", "start", "end"]].itertuples(index=False)]
    sensors = x["sensors"]
    texture = ["sand_frac", "silt_frac", "clay_frac"]
    soil = sensors.sort_values(["station_id", "depth_m"]).groupby("station_id")[texture].first()
    w = w.drop(columns=texture, errors="ignore").join(soil, on="station_id")
    by_sensor = sensors.set_index("sensor_id")[texture]
    own = w.series_id.isin(by_sensor.index)
    w.loc[own, texture] = by_sensor.reindex(w.loc[own, "series_id"]).to_numpy()
    w["start_doy_sin"] = np.sin(2 * np.pi * w.start.dt.dayofyear / 365.25)
    w["start_doy_cos"] = np.cos(2 * np.pi * w.start.dt.dayofyear / 365.25)
    region_of = {sid: name for name, r in partitions["regions"].items() for sid in r["station_ids"]}
    w["region"] = w.station_id.map(ismn_ids).map(region_of)
    st = x["stations"].set_index("station_id")
    w["network"] = w.station_id.map(st.network)
    w["lat_deg"], w["lon_deg"] = w.station_id.map(st.lat_deg), w.station_id.map(st.lon_deg)
    return w


def window_metrics(days: pd.DataFrame) -> pd.DataFrame:
    """Per-window drying metrics of both series from build()'s days (valid days only), one row per window.

    For prefix in (probe, product): s0 (normalized value on day 0), drop_s = s(0) - s(last valid day),
    rate_early_s = decline per day from day 0 to the last valid day <= 3, rate_late_s = decline per day
    from the first valid day >= 3 to the last valid day, drop_theta (m3/m3, same days). traj_rmse is the
    RMSE between product and probe Δs over the window's valid days (the uncorrected product's error)."""
    d = days[days.valid].sort_values(["window_id", "t"])
    rows = []
    for wid, g in d.groupby("window_id", sort=False):
        t = g.t.to_numpy()
        row = {"window_id": wid, "n_valid": len(g), "traj_rmse": float(np.sqrt(np.mean((g.product_ds - g.probe_ds) ** 2)))}
        for side in ("probe", "product"):
            s, th = g[f"{side}_s"].to_numpy(), g[f"{side}_theta"].to_numpy()
            early, late = t <= 3, t >= 3
            row[f"{side}_s0"] = s[0]
            row[f"{side}_drop_s"] = s[0] - s[-1]
            row[f"{side}_drop_theta"] = th[0] - th[-1]
            te = t[early]
            row[f"{side}_rate_early_s"] = (s[0] - s[early][-1]) / te[-1] if te[-1] > 0 else np.nan
            tl = t[late]
            row[f"{side}_rate_late_s"] = ((s[late][0] - s[late][-1]) / (tl[-1] - tl[0])
                                          if len(tl) >= 2 and tl[-1] > tl[0] else np.nan)
        rows.append(row)
    return pd.DataFrame(rows)

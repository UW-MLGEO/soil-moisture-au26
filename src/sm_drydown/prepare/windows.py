"""Probe-guided drydown windows with probe and product (SMAP L4 or NLDAS-2 Noah) series in their own normalized units.

Implements the protocol in docs/project_summary.md with the parameters in config/drydown_correction.json:

1. Windows (window.method = probe_decline) are drydown-q's event detection on each probe series
   (Morgan 2025 settings: a start needs 4 consecutive days whose next-day decline exceeds
   0.5 mm/d / (1000 dz) with CHIRPS <= 2 mm; the event ends when the decline falls below that rate or
   at a data gap), with **no fit-quality rules**. dz is the sensor's bottom depth (>= 0.05 m; 1 m for the
   0-1 m profile); theta_fc is drydown-q's Clapp & Hornberger value for the sensor's texture class, else
   the series' 98th percentile. Windows are capped at max_days and kept if >= min_days. This is the
   protocol's window method (docs/project_summary.md P1).
   window.method = product_decline (under investigation since 2026-12-09; build_windows.py
   --window-method) applies the same detection to the product series instead, as a correction applied
   without a probe must: the product with its snow days blanked (not masked by the probe's gaps), dz the
   product layer's thickness (config window.product_decline.dz_m: L4 surface 0.05 m, NLDAS 0-10 cm 0.10 m,
   L4 root zone 1.0 m) and theta_fc the product series' 98th percentile. Coverage, day-0 and
   normalization rules are unchanged, so a window still needs the probe on >= min_coverage of its days.
   Antecedent rain (config window.antecedent_rain, off in the protocol; under investigation since
   2026-12-09, build_windows.py --antecedent-rain-mm): when min_mm is set, a window is kept only if CHIRPS
   on one of the days_before days before day 0 is >= min_mm (a missing day does not count), so windows
   follow a large rain event. Rain only: no probe information selects windows.
   window.method = rain_event (under investigation since 2026-12-10; build_windows.py --window-method
   rain_event; config window.rain_event) is not drydown-based at all: daily rain alone sets the windows
   (rain_windows). Day 0 is the day after a day with rain >= start_mm (10 mm), if day 0 has rain < end_mm
   (2 mm); the window ends the day before the next day with rain >= end_mm or a missing rain day, or after
   max_days (30) days, whichever comes first, and is kept if >= min_days. The selection rain is CHIRPS
   (window.rain_event.source chirps) or the product's own precipitation (source product,
   products.<name>.rain_column; build() argument select_rain); the model rain inputs follow the selecting rain
   (build_features.py). v1 (2026-12-10) used start_mm = end_mm = 20 with CHIRPS. No start check, decline rule or detection on the
   probe or product. Snow days are not gaps here: they are invalid days, and the coverage, day-0 and
   normalization rules are unchanged.
2. Pairs (one probe series per station and layer): the product's surface layer with the station's
   surface series, the mean of the replicate sensors at its shallowest depth centred <= 0.105 m; the
   product's root-zone layer (L4 only) with the station's 0-1 m trapezoid profile mean (>= 3 depths
   from <= 0.10 m to >= 0.50 m, all reporting that day). Product and snow columns come from the
   config's products block (l4, nldas). CHIRPS is the only rain used, for every product, except
   the investigational rain_event windows selected by the product's own rain (source product).
3. Masks are shared and applied before windowing: frozen-soil days are already absent from the probe
   series (drydown-q drops ISMN frozen-condition flags), and days on which the product's own snow column
   (L4 snow mass, Noah SWE) exceeds its snow_max (0) are blanked in the probe series before detection,
   so a snow or frozen day is a gap that ends a window (drydown-q's gap rule). Windows may fall in any
   month. A day is valid only if the probe and product values are present and it is not a snow day; a
   window is kept if >= min_coverage of its days are valid and day 0 is valid. Probe values are not
   filtered by value (exact zeros stay). Candidate windows therefore differ slightly between products.
4. Each series is scaled to s = (theta - lo) / (hi - lo) with its own 1st/99th percentiles over the
   pair's common valid days (>= min_common_days of them); Δs(t) = s(t) - s(0). For the temporal
   check (P5 rule 2) build(norm_end=...) takes the percentiles from common valid days up to norm_end
   only, so the held-out years do not inform the scaling.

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


def rain_windows(precip_mm: pd.Series, p: dict) -> pd.DataFrame:
    """Rain-event windows (start, end, n_days) from a daily rain series alone (window.method rain_event).

    precip_mm: daily totals on consecutive UTC dates (NaN where missing). A start day has rain >=
    window.rain_event.start_mm; a stop day has rain >= window.rain_event.end_mm or is missing (a missing day
    is never a start day). end_mm <= start_mm, so every start day is also a stop day. Day 0 is the day
    after a start day when day 0 is not a stop day; the window runs to the day before the next stop day, at
    most window.rain_event.max_days days, and is kept if it has >= window.min_days days."""
    cfg = p["window"]["rain_event"]
    start_mm, end_mm = cfg["start_mm"], cfg["end_mm"]
    if end_mm > start_mm:
        raise ValueError(f"window.rain_event.end_mm ({end_mm}) must be <= start_mm ({start_mm})")
    r = precip_mm.to_numpy(float)
    missing = ~np.isfinite(r)
    rv = np.where(missing, -np.inf, r)
    begin = rv >= start_mm
    stop = missing | (rv >= end_mm)  # a window may not contain either
    lo, hi = p["window"]["min_days"], cfg["max_days"]
    rows = []
    for i in np.flatnonzero(begin[:-1] & ~stop[1:]) + 1:
        nxt = np.flatnonzero(stop[i:i + hi])
        n = int(nxt[0]) if len(nxt) else min(hi, len(r) - i)
        if n >= lo:
            rows.append((precip_mm.index[i], precip_mm.index[i + n - 1], n))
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
    """Long table of the probe side of each pair, one series per station and layer: series_id
    (``<station>:surface`` or ``<station>:profile_0_1m``), station_id, layer, depth_m, sensors, date, theta,
    and the detection constants dz_m and theta_fc_m3m3 (see probe_windows).

    Surface: the daily mean of the replicate sensors at the station's shallowest depth centred <=
    probe_max_depth_m (sensors within replicate_tolerance_m of it; a day needs >= 1 of them). Its dz is
    their bottom depth (>= dz_min_m) and theta_fc the median of their texture-class values, else the
    series' 98th percentile. Stations of the networks in exclude_networks (COSMOS, PBO_H2O: not buried
    probes; the network is the station_id prefix before "/") give no surface series.

    day: sensor_id, date, theta_m3m3. sensors: sensor_id, station_id, depth_m (centre), optionally
    depth_bottom_m and texture_class (without them dz = 0.05 m and theta_fc = the 98th percentile)."""
    s_cfg, r_cfg = p["pairs"]["surface"], p["pairs"]["rootzone"]
    sens = sensors.copy()
    dz_min = p["window"]["probe_decline"]["dz_min_m"]
    sens["dz_m"] = np.maximum(sens["depth_bottom_m"] if "depth_bottom_m" in sens else dz_min, dz_min)
    sens["theta_fc_m3m3"] = (field_capacity(sens["texture_class"]).to_numpy() if "texture_class" in sens
                             else np.nan)
    d = day.merge(sens[["sensor_id", "station_id", "depth_m", "dz_m", "theta_fc_m3m3"]], on="sensor_id")
    out = []
    surf = d[d.depth_m <= s_cfg["probe_max_depth_m"]]
    surf = surf[~surf.station_id.str.split("/").str[0].isin(s_cfg.get("exclude_networks", []))]
    surf = surf[surf.depth_m <= surf.groupby("station_id").depth_m.transform("min") + s_cfg["replicate_tolerance_m"]]
    for sid, g in surf.groupby("station_id"):
        theta = g.groupby("date").theta_m3m3.mean()
        fc = g.drop_duplicates("sensor_id").theta_fc_m3m3.median()
        if not np.isfinite(fc):
            fc = float(np.nanquantile(theta, 0.98)) if theta.notna().any() else np.nan
        out.append(pd.DataFrame({"series_id": f"{sid}:surface", "station_id": sid, "layer": "surface",
                                 "depth_m": g.depth_m.min(), "sensors": ";".join(sorted(g.sensor_id.unique())),
                                 "date": theta.index, "theta": theta.to_numpy(), "dz_m": g.dz_m.max(),
                                 "theta_fc_m3m3": fc}))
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
    cols = ["series_id", "station_id", "layer", "depth_m", "sensors", "date", "theta", "dz_m", "theta_fc_m3m3"]
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=cols)


def normalization(probe: np.ndarray, product: np.ndarray, p: dict, use: np.ndarray | None = None):
    """(probe_lo, probe_hi, product_lo, product_hi, n_common) over common valid days, or None if too few.

    use: optional boolean mask of the days allowed to set the percentiles (e.g. training years only)."""
    ok = np.isfinite(probe) & np.isfinite(product)
    if use is not None:
        ok &= use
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


def build(probe: pd.DataFrame, product: pd.DataFrame, chirps: pd.DataFrame, p: dict, product_name: str = "l4",
          norm_end=None, select_rain: pd.DataFrame | None = None):
    """Windows and their days for every probe series paired with the product's layer of the same name.

    probe: probe_series() output (series of layers the product lacks, e.g. NLDAS root zone, are skipped).
    product: station_id, date, the product's layer and snow columns, as named in p["products"][product_name].
    chirps: station_id, date, precip_mm. select_rain: station_id, date, precip_mm of the rain that selects rain_event
    windows (default CHIRPS; e.g. the product's own precipitation, see rain_table). norm_end: optional last date (inclusive) of the days that set the
    normalization percentiles (default: all common valid days). Returns (windows, days, pairs): one
    row per series x window; one row per window day (t, theta and s of both series, Δs, valid); one row
    per pair with its normalization constants or the reason it was dropped. Every table carries the
    product name."""
    method = p["window"].get("method", "probe_decline")
    if method not in ("probe_decline", "product_decline", "rain_event"):
        raise ValueError(f"unknown window.method {method!r}; probe_decline, product_decline or rain_event")
    spec = p["products"][product_name]
    snow_col, snow_max = spec["snow_column"], spec["snow_max"]
    cover, need0 = p["window"]["min_coverage"], p["window"]["require_day0_valid"]
    ante = p["window"].get("antecedent_rain") or {}
    ante_mm, ante_days = ante.get("min_mm"), int(ante.get("days_before", 0))
    # per-station tables, split once (looking a station up in the full tables per series was slow)
    by_station = lambda t: {sid: g.drop(columns="station_id").set_index("date").sort_index()
                            for sid, g in t.groupby("station_id", sort=False)}
    product, chirps = by_station(product), by_station(chirps)
    select = chirps if select_rain is None else by_station(select_rain)
    win_rows, day_rows, pair_rows = [], [], []
    for (series_id, layer), g in probe[probe.layer.isin(list(spec["layers"]))].groupby(["series_id", "layer"], sort=True):
        sid = g.station_id.iat[0]
        info = {"series_id": series_id, "product": product_name, "layer": layer, "station_id": sid,
                "depth_m": g.depth_m.iat[0], "sensors": g.sensors.iat[0]}
        if sid not in product or sid not in chirps:
            pair_rows.append({**info, "status": "no product or CHIRPS at station"})
            continue
        if method == "rain_event" and sid not in select:
            pair_rows.append({**info, "status": "no selection rain at station"})
            continue
        prod = product[sid]
        dates = pd.date_range(prod.index.min(), prod.index.max(), freq="D")  # consecutive, for detection
        prod = prod.reindex(dates)
        col = spec["layers"][layer]
        th = g.set_index("date").theta.reindex(dates).to_numpy(float)
        pv = prod[col].to_numpy(float)
        snow = prod[snow_col].to_numpy(float) > snow_max
        valid = np.isfinite(th) & np.isfinite(pv) & ~snow
        th_m, pv_m = np.where(valid, th, np.nan), np.where(valid, pv, np.nan)
        norm = normalization(th_m, pv_m, p, None if norm_end is None else (dates <= pd.Timestamp(norm_end)))
        if norm is None:
            pair_rows.append({**info, "status": "too few common valid days", "n_common": int(valid.sum())})
            continue
        plo, phi, qlo, qhi, n_common = norm
        pair_rows.append({**info, "status": "ok", "n_common": n_common, "probe_lo": plo, "probe_hi": phi,
                          "product_lo": qlo, "product_hi": qhi})
        pos = pd.Series(np.arange(len(dates)), index=dates)
        s_probe, s_prod = (th_m - plo) / (phi - plo), (pv_m - qlo) / (qhi - qlo)
        rain = chirps[sid].precip_mm.reindex(dates)
        if method == "probe_decline":
            th_detect = np.where(snow, np.nan, th)  # snow days are gaps before windowing
            found = probe_windows(pd.Series(th_detect, dates), rain, g.theta_fc_m3m3.iat[0], g.dz_m.iat[0], p)
        elif method == "rain_event":  # rain alone; snow days are invalid days, not gaps
            found = rain_windows(select[sid].precip_mm.reindex(dates), p)
        else:  # the product alone: its own snow days are gaps; the probe's gaps do not shape the window
            pv_detect = np.where(snow, np.nan, pv)
            fc = float(np.nanquantile(pv_detect, 0.98)) if np.isfinite(pv_detect).any() else np.nan
            dz = p["window"]["product_decline"]["dz_m"][product_name][layer]
            found = probe_windows(pd.Series(pv_detect, dates), rain, fc, dz, p)
        for w in found.itertuples():
            if ante_mm is not None:
                before = rain.reindex(pd.date_range(w.start - pd.Timedelta(days=ante_days), periods=ante_days,
                                                    freq="D"))
                if not (before >= ante_mm).any():  # NaN (missing or outside the record) never passes
                    continue
            k = pos.reindex(pd.date_range(w.start, w.end, freq="D")).to_numpy()
            if np.isnan(k).any():
                continue
            k = k.astype(int)
            v = valid[k]
            if v.mean() < cover or (need0 and not v[0]):
                continue
            wid = f"{product_name}|{series_id}|{w.start:%Y-%m-%d}"
            win_rows.append({"window_id": wid, **info, "start": w.start, "end": w.end, "n_days": w.n_days,
                             "coverage": float(v.mean()),
                             "chirps_window_mm": float(np.nansum(rain.to_numpy()[k]))})
            day_rows.append(pd.DataFrame({
                "window_id": wid, "t": np.arange(len(k)), "date": dates[k], "valid": v,
                "probe_theta": th_m[k], "product_theta": pv_m[k], "probe_s": s_probe[k], "product_s": s_prod[k],
                "probe_ds": s_probe[k] - s_probe[k[0]], "product_ds": s_prod[k] - s_prod[k[0]]}))
    windows = pd.DataFrame(win_rows)
    days = pd.concat(day_rows, ignore_index=True) if day_rows else pd.DataFrame()
    return windows, days, pd.DataFrame(pair_rows)


STATION_COLUMNS = ["precip_mm", "pet_mm", "precip_60d_mm", "pet_60d_mm", "lai_m2m2", "igbp_class", "tree_cover_pct",
                   "precip_insitu_mm"]


def station_forcing(day: pd.DataFrame, sensors: pd.DataFrame) -> pd.DataFrame:
    """Station-level daily forcing (CHIRPS, gridMET PET, MODIS; STATION_COLUMNS) from drydown-q's per-sensor
    rows: per station and date, the first non-missing value over the station's sensors, shallowest first.
    These values are gridded at the station and identical across its sensors; a sensor's rows exist only
    while it reports, so taking one sensor's rows alone would lose the days it is offline."""
    cols = [c for c in STATION_COLUMNS if c in day]
    d = day[["sensor_id", "date", *cols]].merge(sensors[["sensor_id", "station_id", "depth_m"]], on="sensor_id")
    d = d.sort_values(["station_id", "date", "depth_m", "sensor_id"])
    return d.groupby(["station_id", "date"], as_index=False, sort=True)[cols].first()


def load_extract(points_dir: Path, prepared_dir: Path, p: dict, product_name: str = "l4",
                 product_file: Path | None = None, start=None) -> dict:
    """Inputs for build() from a gridded-points extract (scripts/ingest/extract_gridded_points.py) and drydown-q's
    prepared tables: stations, sensors (centre depth <= 1.02 m), day (sensor daily theta and station
    forcing), product (the product's daily table, cut to the extract's dates and months), station_day
    (station_forcing: CHIRPS, PET, MODIS over all the station's sensors), chirps (station_id, date, precip_mm), meta
    (select.json). product_file overrides <points_dir>/<products.<name>.file> (e.g. another extract's
    NLDAS table). start overrides select.json's start date (e.g. NLDAS from 2015-01-01 in an extract whose
    dates follow SMAP L4, which begins 2015-03-31)."""
    points_dir, prepared_dir = Path(points_dir), Path(prepared_dir)
    meta = json.loads((points_dir / "select.json").read_text())
    start, stop = pd.Timestamp(start or meta["start"]), pd.Timestamp(meta["stop"])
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
    spec = p["products"][product_name]
    path = Path(product_file) if product_file else points_dir / spec["file"]
    product = pd.read_csv(path, parse_dates=["date"])
    need = [*spec["layers"].values(), spec["snow_column"]]
    missing = [c for c in need if c not in product]
    if missing:
        raise ValueError(f"{path}: missing {missing} for product {product_name}; re-fetch the extract")
    months = months_of(meta)
    product = product[(product.date >= start) & (product.date <= stop) & product.date.dt.month.isin(months)]
    station_day = station_forcing(day, sensors)
    return {"meta": meta, "stations": stations, "sensors": sensors, "day": day, "product": product,
            "product_name": product_name, "product_file": str(path),
            "station_day": station_day, "chirps": station_day[["station_id", "date", "precip_mm"]]}


def rain_table(p: dict, product_name: str, product: pd.DataFrame, rain_file: Path | None = None) -> pd.DataFrame:
    """The product's own daily precipitation as station_id, date, precip_mm (mm per UTC day), for build()'s
    select_rain: column products.<name>.rain_column of the product table, or of rain_file when given (NLDAS
    Rainf lives in its own extract), cut to the product table's dates."""
    col = p["products"][product_name]["rain_column"]
    if rain_file is None:
        if col not in product:
            raise ValueError(f"product {product_name} table has no {col}; pass a rain file")
        t = product[["station_id", "date", col]]
    else:
        t = pd.read_csv(rain_file, parse_dates=["date"], usecols=["station_id", "date", col])
        t = t[t.date.isin(product.date.unique())]
    return t.rename(columns={col: "precip_mm"}).reset_index(drop=True)


def months_of(meta: dict) -> list[int]:
    """Calendar months of an extract's select.json ("4-10", "1-3,11-12" or none for all)."""
    text = meta.get("months")
    if not text:
        return list(range(1, 13))
    out = []
    for part in str(text).split(","):
        lo, _, hi = part.partition("-")
        out += list(range(int(lo), int(hi or lo) + 1))
    return out


def _window_sums(daily: pd.DataFrame, column: str, w: pd.DataFrame) -> np.ndarray:
    """Sum of daily[column] over each window's start..end (inclusive; missing days skipped).

    NaN for a station with no rows in daily; 0 for a window that covers none of its rows."""
    out = np.full(len(w), np.nan)
    pos = {s: np.flatnonzero(m) for s, m in ((s, (w.station_id == s).to_numpy()) for s in w.station_id.unique())}
    for s, g in daily[["station_id", "date", column]].groupby("station_id", sort=False):
        if s not in pos:
            continue
        g = g.sort_values("date")
        dates = g.date.to_numpy()
        cum = np.concatenate([[0.0], np.cumsum(g[column].fillna(0.0).to_numpy(dtype=float))])
        i = pos[s]
        lo = np.searchsorted(dates, w.start.to_numpy()[i], side="left")
        hi = np.searchsorted(dates, w.end.to_numpy()[i], side="right")
        out[i] = cum[hi] - cum[lo]
    return out


def add_covariates(windows: pd.DataFrame, x: dict, split: pd.DataFrame | None = None) -> pd.DataFrame:
    """Day-0 and window covariates, region and reporting-only location columns for build()'s windows.

    x: load_extract() output. split: the frozen split assignment (p["split"]["assignment"]: station_id,
    role, fold); region = the station's role (train_cv, test_region_*, buffer_excluded), NaN if absent.
    region, network, lat_deg, lon_deg are for reporting and splitting only, never model inputs."""
    w = windows.copy()
    sd = x["station_day"].set_index(["station_id", "date"]).sort_index()
    at0 = sd.reindex(pd.MultiIndex.from_arrays([w.station_id, w.start]))
    w["igbp_class"] = at0.igbp_class.to_numpy()
    w["tree_cover_pct"] = at0.tree_cover_pct.to_numpy()
    w["lai_m2m2"] = at0.lai_m2m2.to_numpy()
    w["ai_60d"] = (at0.precip_60d_mm / at0.pet_60d_mm.where(at0.pet_60d_mm > 0)).to_numpy()
    w["pet_window_mm"] = _window_sums(x["station_day"], "pet_mm", w)
    w["start_doy_sin"] = np.sin(2 * np.pi * w.start.dt.dayofyear / 365.25)
    w["start_doy_cos"] = np.cos(2 * np.pi * w.start.dt.dayofyear / 365.25)
    w["region"] = w.station_id.map(split.set_index("station_id").role) if split is not None else np.nan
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

"""Daily product-minus-probe residuals at ISMN stations (input exploration, absolute m3/m3).

Pairs follow the protocol (docs/project_outline.md §2.5.2; thresholds from config/drydown_correction.json):

- surface series: one per station, the mean of the replicate sensors at the station's shallowest
  depth with centre <= probe_max_depth_m (0.105 m); paired with SMAP L4 surface (0-5 cm) and
  NLDAS-2 Noah 0-10 cm;
- root-zone series: the station's 0-1 m trapezoid profile (>= 3 depths spanning <= 0.10 m to
  >= 0.50 m; NaN on days any depth is missing); paired with SMAP L4 root zone (0-100 cm).

Snow masks are per product: L4 days with snow_mass > 0 are dropped for the L4 layers, Noah days with
SWE > 0 for Noah. Residual = product - probe (m3/m3) on UTC days.
"""

import numpy as np
import pandas as pd

from sm_drydown.prepare.windows import profile_mean

# label -> (product column, probe column, snow column of the same product)
LAYERS = {"L4 surface 0-5 cm": ("l4_sm_surface", "probe_surface", "l4_snow_mass"),
          "L4 root zone 0-100 cm": ("l4_sm_rootzone", "probe_rootzone", "l4_snow_mass"),
          "Noah 0-10 cm": ("nldas_sm_0_10", "probe_surface", "nldas_swe")}
NOMINAL_DEPTHS = np.array([0.05, 0.10, 0.20, 0.50, 1.00])
DEPTH_TOLERANCE_M = 0.03     # a sensor counts at a nominal depth if its centre is within this
REPLICATE_TOLERANCE_M = 0.01  # sensors this close to the shallowest depth are replicates of it


def station_probe_series(day: pd.DataFrame, p: dict) -> pd.DataFrame:
    """One surface and one root-zone probe series per station.

    day: station_id, sensor_id, date, depth_m (sensor centre), theta_m3m3. Returns station_id, date,
    probe_surface, surface_depth_m, probe_rootzone (NaN where a station has no such series)."""
    s_cfg, r_cfg = p["pairs"]["surface"], p["pairs"]["rootzone"]
    out = []
    for sid, g in day.groupby("station_id"):
        rec = pd.DataFrame(index=pd.DatetimeIndex(sorted(g.date.unique()), name="date"))
        shallow = g[g.depth_m <= s_cfg["probe_max_depth_m"]]
        if len(shallow):
            top = shallow.depth_m.min()
            reps = shallow[shallow.depth_m <= top + REPLICATE_TOLERANCE_M]
            rec["probe_surface"] = reps.groupby("date").theta_m3m3.mean()
            rec["surface_depth_m"] = top
        else:
            rec["probe_surface"], rec["surface_depth_m"] = np.nan, np.nan
        deep = g[g.depth_m <= r_cfg["profile_max_depth_m"]]
        wide = deep.pivot_table(index="date", columns="depth_m", values="theta_m3m3")  # replicates averaged
        depths = wide.columns.to_numpy(float)
        ok = (len(depths) >= r_cfg["profile_min_depths"] and depths.min() <= r_cfg["profile_shallow_max_m"]
              and depths.max() >= r_cfg["profile_deep_min_m"])
        rec["probe_rootzone"] = profile_mean(wide, depths).reindex(rec.index) if ok else np.nan
        rec["station_id"] = sid
        out.append(rec.reset_index())
    return pd.concat(out, ignore_index=True)


def mask_snow(products: pd.DataFrame, snow_max: float = 0.0) -> pd.DataFrame:
    """Blank each product's soil moisture on its own snow days (L4 snow_mass, Noah SWE > snow_max)."""
    out = products.copy()
    for column, _, snow in LAYERS.values():
        if column in out and snow in out:
            out.loc[out[snow].fillna(0) > snow_max, column] = np.nan
    return out


def anomalies(x: pd.Series) -> pd.Series:
    """Departure from a centred 31-day running mean (>= 15 days), removing the seasonal cycle."""
    return x - x.rolling(31, center=True, min_periods=15).mean()


def metrics(product: pd.Series, probe: pd.Series, min_pairs: int) -> dict | None:
    """Agreement of two daily series on a shared daily index: n, bias, ubRMSE (SD of the residual),
    r, anomaly r and SD ratio (product / probe). None if fewer than min_pairs days have both."""
    ok = product.notna() & probe.notna()
    if ok.sum() < min_pairs:
        return None
    p, o = product[ok], probe[ok]
    resid = p - o
    pa, oa = anomalies(product).where(ok), anomalies(probe).where(ok)
    both = pa.notna() & oa.notna()
    return {"n": int(ok.sum()), "bias": float(resid.mean()), "ubrmse": float(resid.std(ddof=0)),
            "r": float(p.corr(o)) if p.std() > 0 and o.std() > 0 else np.nan,
            "anom_r": float(pa[both].corr(oa[both])) if both.sum() >= min_pairs // 2 else np.nan,
            "sd_ratio": float(p.std() / o.std()) if o.std() > 0 else np.nan}


def station_metrics(daily: pd.DataFrame, min_pairs: int) -> pd.DataFrame:
    """Per station and layer metrics from the matched daily table (station_id, date, probe and product columns)."""
    rows = []
    for sid, g in daily.groupby("station_id"):
        g = g.set_index("date").sort_index().asfreq("D")
        for layer, (column, probe, _) in LAYERS.items():
            if column in g and probe in g:
                m = metrics(g[column], g[probe], min_pairs)
                if m:
                    rows.append({"station_id": sid, "layer": layer, **m})
    return pd.DataFrame(rows)


def depth_metrics(day: pd.DataFrame, products: pd.DataFrame, min_pairs: int) -> pd.DataFrame:
    """Every sensor near a nominal depth (5, 10, 20, 50, 100 cm) against every product layer."""
    d = day.copy()
    d["nominal_m"] = NOMINAL_DEPTHS[np.abs(d.depth_m.to_numpy()[:, None] - NOMINAL_DEPTHS).argmin(axis=1)]
    d = d[np.abs(d.depth_m - d.nominal_m) <= DEPTH_TOLERANCE_M]
    prod = products.set_index(["station_id", "date"]).sort_index()
    have = set(prod.index.get_level_values(0))
    rows = []
    for (sensor, sid, nominal), g in d.groupby(["sensor_id", "station_id", "nominal_m"]):
        if sid not in have:
            continue
        o = g.set_index("date").theta_m3m3.sort_index().asfreq("D")
        pr = prod.loc[sid].reindex(o.index)
        for layer, (column, _, _) in LAYERS.items():
            if column in pr:
                m = metrics(pr[column], o, min_pairs)
                if m:
                    rows.append({"sensor_id": sensor, "station_id": sid, "nominal_depth_m": nominal, "layer": layer, **m})
    return pd.DataFrame(rows)


def summarize(sm: pd.DataFrame) -> pd.DataFrame:
    """Median and interquartile range across stations of each metric, per layer."""
    cols = ["bias", "ubrmse", "r", "anom_r", "sd_ratio"]
    g = sm.groupby("layer")[cols]
    out = pd.concat({"median": g.median(), "q25": g.quantile(0.25), "q75": g.quantile(0.75)}, axis=1)
    out.columns = [f"{m}_{s}" for s, m in out.columns]
    out = out[[f"{m}_{s}" for m in cols for s in ("median", "q25", "q75")]]
    out.insert(0, "stations", sm.groupby("layer").size())
    return out.reindex([l for l in LAYERS if l in out.index]).round(3)

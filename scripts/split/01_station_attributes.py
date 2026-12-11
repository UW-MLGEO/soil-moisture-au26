"""Station attributes for the split proposal: layer eligibility, data availability by year, climatology,
and old-window counts for the 1,210 selected stations.

Invocation (from the repository root):
    pixi run python scripts/split/01_station_attributes.py

Prerequisites (read-only inputs):
    output/gridded_points/2015-2017_apr-oct/stations.csv           station universe (1,210)
    output/drydown_q_prepared/sensors.parquet                       sensor depths
    output/drydown_q_prepared/station_day.parquet                   daily probe theta, CHIRPS precip, gridMET PET
    output/gridded_points/2015-2017_apr-oct/windows/windows.parquet old L4 windows (Apr-Oct 2015-2017)
    output/exploratory/inputs_2015-2017_apr-oct/station_metrics.csv product-minus-probe metrics
    config/drydown_correction.json                                  layer rules (pairs block)
    output/reference/terraclimate_1991_2020_stations.csv            TerraClimate 1991-2020 climatology
                                                                    (provenance in the matching .csv.json)

Outputs (output/splits/proposal_2026-12-08/):
    station_attributes.csv   one row per station
    yearly_activity.csv      probe station-days and active stations by year (2015-2025) and layer
    seasonal_activity.csv    probe station-days by year, season (DJF/MAM/JJA/SON) and layer

Rules
- Sensor depth centre = (depth_top_m + depth_bottom_m) / 2.
- Surface-eligible: the station has a sensor with centre <= 0.105 m. The surface series is the mean of
  replicates within 0.01 m of the shallowest such depth; a day is valid if >= 1 replicate has theta.
- Root-zone-eligible (L4 only): >= 3 distinct centres <= 1.02 m, the shallowest <= 0.10 m and the
  deepest >= 0.50 m. A profile day is valid only if every profile depth reports (as the windows code).
- "Data-eligible" adds >= 365 valid series days in 2015-2025 (the normalization's min_common_days; the
  product side is not checked here because the 2015-2025 product extracts are still downloading).
- An active station-year has >= 30 valid series days in that calendar year.
- Climatology (CHIRPS precip, gridMET PET, 2002-2025): per station, mean daily value per calendar month
  over the unique dates present, then annual totals = sum over months of mean x days in month. This is
  robust to missing winter rows (frozen days absent). Seasonality: warm-season (Apr-Sep) share of
  annual P; corr(monthly P, monthly PET) (negative = winter-wet/Mediterranean); PET July/January ratio
  (continentality/cold-winter proxy). Aridity index AI = P / PET (UNEP: < 0.05 hyper-arid, < 0.2 arid,
  < 0.5 semi-arid, < 0.65 dry sub-humid, >= 0.65 humid). The TerraClimate 1991-2020 columns (tc_*) are
  joined unchanged and are the primary climate descriptors in the split design; the CHIRPS/gridMET
  climatology adds seasonality measures TerraClimate's file lacks.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "output/splits/proposal_2026-12-08"
STATIONS = REPO / "output/gridded_points/2015-2017_apr-oct/stations.csv"
SENSORS = REPO / "output/drydown_q_prepared/sensors.parquet"
DAY = REPO / "output/drydown_q_prepared/station_day.parquet"
WINDOWS = REPO / "output/gridded_points/2015-2017_apr-oct/windows/windows.parquet"
METRICS = REPO / "output/exploratory/inputs_2015-2017_apr-oct/station_metrics.csv"
TC = REPO / "output/reference/terraclimate_1991_2020_stations.csv"
PROTOCOL = REPO / "config/drydown_correction.json"
YEARS = range(2015, 2026)
MIN_DAYS_TOTAL, MIN_DAYS_YEAR = 365, 30
SEASON = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA",
          9: "SON", 10: "SON", 11: "SON"}


def layer_sensors(sensors: pd.DataFrame, p: dict) -> pd.DataFrame:
    """sensor_id, station_id, layer, depth_m for the sensors that form each eligible layer series."""
    s_cfg, r_cfg = p["pairs"]["surface"], p["pairs"]["rootzone"]
    s = sensors.assign(depth_m=(sensors.depth_top_m + sensors.depth_bottom_m) / 2)
    surf = s[s.depth_m <= s_cfg["probe_max_depth_m"]]
    surf = surf[surf.depth_m <= surf.groupby("station_id").depth_m.transform("min") + s_cfg["replicate_tolerance_m"]]
    deep = s[s.depth_m <= r_cfg["profile_max_depth_m"]]
    g = deep.groupby("station_id").depth_m
    ok = (g.transform("nunique") >= r_cfg["profile_min_depths"]) & (g.transform("min") <= r_cfg["profile_shallow_max_m"]) \
        & (g.transform("max") >= r_cfg["profile_deep_min_m"])
    return pd.concat([surf.assign(layer="surface"), deep[ok].assign(layer="rootzone")])[
        ["sensor_id", "station_id", "layer", "depth_m"]]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = json.loads(PROTOCOL.read_text())
    st = pd.read_csv(STATIONS)
    sensors = pd.read_parquet(SENSORS)
    sensors = sensors[sensors.station_id.isin(st.station_id)]
    ls = layer_sensors(sensors, p)

    tbl = pq.read_table(DAY, columns=["sensor_id", "date", "theta_m3m3", "precip_mm", "pet_mm"],
                        read_dictionary=["sensor_id"],
                        filters=[("sensor_id", "in", sensors.sensor_id.tolist())])
    day = tbl.to_pandas()
    day["sensor_id"] = day.sensor_id.astype(str)
    day = day.merge(sensors[["sensor_id", "station_id"]], on="sensor_id")
    print(f"station_day rows for selected stations: {len(day):,}; dates {day.date.min()} - {day.date.max()}")

    # Climatology from unique station dates.
    clim = day.dropna(subset=["precip_mm", "pet_mm"]).drop_duplicates(["station_id", "date"])
    clim = clim.assign(month=clim.date.dt.month)
    mon = clim.groupby(["station_id", "month"])[["precip_mm", "pet_mm"]].mean()
    dim = pd.Series([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], index=range(1, 13))
    mon_tot = mon.mul(dim.reindex(mon.index.get_level_values("month")).to_numpy(), axis=0)
    full = mon_tot.groupby("station_id").size() == 12
    annual = mon_tot.groupby("station_id").sum()
    warm = mon_tot[mon_tot.index.get_level_values("month").isin(range(4, 10))].groupby("station_id").precip_mm.sum()
    pw = mon.reset_index().pivot(index="station_id", columns="month", values="pet_mm")
    pr = mon.reset_index().pivot(index="station_id", columns="month", values="precip_mm")
    cl = pd.DataFrame({
        "map_mm": annual.precip_mm, "pet_annual_mm": annual.pet_mm,
        "ai_p_over_pet": annual.precip_mm / annual.pet_mm,
        "p_warm_frac": warm / annual.precip_mm,
        "p_pet_corr": [np.corrcoef(pr.loc[i], pw.loc[i])[0, 1] if full.get(i, False) else np.nan for i in pr.index],
        "pet_jul_jan_ratio": pw[7] / pw[1],
        "clim_years": clim.groupby("station_id").date.nunique() / 365.25,
        "clim_12_months": full}, index=annual.index)

    # Layer-series validity by date.
    d = day[day.date.dt.year.between(2015, 2025) & day.theta_m3m3.notna()]
    d = d.merge(ls, on=["sensor_id", "station_id"])
    surf = d[d.layer == "surface"].drop_duplicates(["station_id", "date"])[["station_id", "date"]]
    prof = d[d.layer == "rootzone"]
    ndep = ls[ls.layer == "rootzone"].groupby("station_id").depth_m.nunique()
    pc_ = prof.groupby(["station_id", "date"]).depth_m.nunique().reset_index()
    pc_ = pc_[pc_.depth_m.to_numpy() == ndep.reindex(pc_.station_id).to_numpy()][["station_id", "date"]]
    valid = pd.concat([surf.assign(layer="surface"), pc_.assign(layer="rootzone")])
    valid["year"] = valid.date.dt.year
    valid["season"] = valid.date.dt.month.map(SEASON)

    sy = valid.groupby(["layer", "station_id", "year"]).size().rename("days").reset_index()
    tot = sy.groupby(["layer", "station_id"]).days.sum().unstack("layer").fillna(0)
    yearly = []
    for (layer, year), g in sy.groupby(["layer", "year"]):
        yearly.append({"layer": layer, "year": year, "station_days": int(g.days.sum()),
                       "active_stations": int((g.days >= MIN_DAYS_YEAR).sum()),
                       "stations_any_day": int(len(g))})
    yearly = pd.DataFrame(yearly)
    yearly.to_csv(OUT / "yearly_activity.csv", index=False)
    seas = valid.groupby(["layer", "year", "season"]).size().rename("station_days").reset_index()
    seas.to_csv(OUT / "seasonal_activity.csv", index=False)
    # Per-station active years (for the temporal hold-out analysis).
    first_last = sy[sy.days >= MIN_DAYS_YEAR].groupby(["layer", "station_id"]).year.agg(["min", "max"]).unstack("layer")
    first_last.columns = [f"{l}_{a}_active_year" for a, l in first_last.columns]
    days_y = sy.pivot_table(index="station_id", columns=["layer", "year"], values="days", fill_value=0)
    days_y.columns = [f"{l}_days_{y}" for l, y in days_y.columns]

    # Old windows (L4, Apr-Oct 2015-2017, one series per sensor): per-station windows, surface counts the
    # station's most-windowed sensor would over-count replicates, so report windows of the shallowest series.
    w = pd.read_parquet(WINDOWS, columns=["station_id", "layer", "series_id", "depth_m"])
    ww = w.groupby(["station_id", "layer", "series_id"]).size().rename("n").reset_index()
    old = ww.groupby(["station_id", "layer"]).n.max().unstack("layer").fillna(0).astype(int)
    old.columns = [f"old_windows_{c}" for c in old.columns]

    m = pd.read_csv(METRICS)
    has = m.pivot_table(index="station_id", columns="layer", values="n", aggfunc="first")
    has = pd.DataFrame({"has_metrics_l4_surface": has.get("L4 surface 0-5 cm").notna(),
                        "has_metrics_l4_rootzone": has.get("L4 root zone 0-100 cm").notna(),
                        "has_metrics_noah": has.get("Noah 0-10 cm").notna()})

    elig = ls.groupby(["station_id", "layer"]).size().unstack("layer").notna()
    out = st.set_index("station_id")
    out["surface_eligible"] = elig.get("surface").reindex(out.index).fillna(False).astype(bool)
    out["rootzone_eligible"] = elig.get("rootzone").reindex(out.index).fillna(False).astype(bool)
    out["surface_days_2015_2025"] = tot.get("surface").reindex(out.index).fillna(0).astype(int)
    out["rootzone_days_2015_2025"] = tot.get("rootzone").reindex(out.index).fillna(0).astype(int)
    out["surface_data_eligible"] = out.surface_eligible & (out.surface_days_2015_2025 >= MIN_DAYS_TOTAL)
    out["rootzone_data_eligible"] = out.rootzone_eligible & (out.rootzone_days_2015_2025 >= MIN_DAYS_TOTAL)
    out = out.join(cl).join(pd.read_csv(TC).set_index("station_id")).join(old).join(has).join(first_last).join(days_y)
    for c in ["old_windows_surface", "old_windows_rootzone"]:
        out[c] = out[c].fillna(0).astype(int)
    for c in has.columns:
        out[c] = out[c].fillna(False).astype(bool)
    out.reset_index().to_csv(OUT / "station_attributes.csv", index=False)
    print(out[["surface_eligible", "rootzone_eligible", "surface_data_eligible", "rootzone_data_eligible",
               "nldas", "has_metrics_noah"]].sum())
    print(out[["map_mm", "pet_annual_mm", "ai_p_over_pet", "p_warm_frac", "p_pet_corr", "pet_jul_jan_ratio",
               "clim_years"]].describe().round(2))
    print(yearly.pivot(index="year", columns="layer", values=["station_days", "active_stations"]))


if __name__ == "__main__":
    main()

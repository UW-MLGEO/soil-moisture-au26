"""1991-2020 TerraClimate climatology at ISMN stations from Google Earth Engine: the climatological
aridity index (docs/project_summary.md, Methods: covariates) and companions for describing station climate.

    pixi run python scripts/ingest/fetch_terraclimate.py [--prepared-dir output/drydown_q_prepared] \
        [--out output/reference/terraclimate_1991_2020_stations.csv] [--project P] [--batch 200] [--force]

Stations: every station in drydown-q's prepared sensors table (station_id, lat_deg, lon_deg; the first
sensor's coordinates). Needs Earth Engine credentials (`earthengine authenticate`) and a Cloud project.

Source: TerraClimate (Abatzoglou et al. 2018, Sci. Data 5, 170191, doi:10.1038/sdata.2017.191), Earth
Engine ``IDAHO_EPSCOR/TERRACLIMATE``, monthly, 1/24 deg (~4 km). Bands and scale factors: pr (mm/month,
x1), pet (reference ET, Penman-Monteith, mm/month, x0.1), tmmx and tmmn (deg C, x0.1). Over the 360
months 1991-01 to 2020-12, per station cell (sampled at the native scale, the cell containing the
station):

- tc_pr_mm_yr, tc_pet_mm_yr: mean annual totals (sum of the 360 months / 30);
- tc_ai: tc_pr_mm_yr / tc_pet_mm_yr (the climatological aridity index; < 0.5 semi-arid or drier);
- tc_tmean_c: mean of (tmmx + tmmn) / 2 over the months;
- tc_pr_seasonality: coefficient of variation of the 12 long-term monthly precipitation means.

Cache: --out is reused; only stations missing from it (or with NaN values) are requested, unless
--force. Alongside it: <out>.json (source, period, scale factors, retrieval time, station counts,
failures, SHA-256 of the CSV).
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.utils import paths

COLLECTION = "IDAHO_EPSCOR/TERRACLIMATE"
PERIOD = ("1991-01-01", "2021-01-01")  # end exclusive: 360 months
SCALE = {"pr": 1.0, "pet": 0.1, "tmmx": 0.1, "tmmn": 0.1}
COLUMNS = ["tc_pr_mm_yr", "tc_pet_mm_yr", "tc_ai", "tc_tmean_c", "tc_pr_seasonality"]
DEFAULT_OUT = paths.DATA_ROOT / "reference" / "terraclimate_1991_2020_stations.csv"


def stations_from_prepared(prepared: Path) -> pd.DataFrame:
    s = pd.read_parquet(prepared / "sensors.parquet", columns=["station_id", "lat_deg", "lon_deg"])
    return s.drop_duplicates("station_id").sort_values("station_id").reset_index(drop=True)


def climatology_image():
    """One image: annual pr and pet totals, mean temperature, and the 12 monthly pr means (pr_m01..pr_m12)."""
    import ee
    coll = ee.ImageCollection(COLLECTION).filterDate(*PERIOD)
    years = 30
    pr = coll.select("pr").sum().multiply(SCALE["pr"] / years).rename("pr_yr")
    pet = coll.select("pet").sum().multiply(SCALE["pet"] / years).rename("pet_yr")
    tmean = coll.map(lambda im: im.select("tmmx").add(im.select("tmmn")).multiply(0.5 * SCALE["tmmx"])).mean().rename("tmean")
    months = [coll.filter(ee.Filter.calendarRange(m, m, "month")).select("pr").mean().multiply(SCALE["pr"])
              .rename(f"pr_m{m:02d}") for m in range(1, 13)]
    return ee.Image.cat([pr, pet, tmean, *months]), coll.first().projection()


def sample(stations: pd.DataFrame, image, proj, batch: int) -> tuple[pd.DataFrame, list]:
    """Values at the cell containing each station, requested in batches of point features."""
    import ee
    rows, failures = [], []
    for i in range(0, len(stations), batch):
        part = stations.iloc[i:i + batch]
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([float(r.lon_deg), float(r.lat_deg)]),
                                              {"station_id": r.station_id}) for r in part.itertuples()])
        try:
            got = image.reduceRegions(fc, ee.Reducer.first(), crs=proj, scale=proj.nominalScale()).getInfo()
        except ee.EEException as error:  # recorded; a rerun retries these stations
            failures += [{"station_id": s, "error": str(error)[:300]} for s in part.station_id]
            continue
        rows += [f["properties"] for f in got["features"]]
        print(f"{min(i + batch, len(stations))}/{len(stations)} stations sampled", flush=True)
    return pd.DataFrame(rows), failures


def derive(raw: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"station_id": raw.station_id})
    out["tc_pr_mm_yr"] = raw.get("pr_yr")
    out["tc_pet_mm_yr"] = raw.get("pet_yr")
    out["tc_ai"] = out.tc_pr_mm_yr / out.tc_pet_mm_yr.where(out.tc_pet_mm_yr > 0)
    out["tc_tmean_c"] = raw.get("tmean")
    monthly = raw[[f"pr_m{m:02d}" for m in range(1, 13)]].astype(float) if "pr_m01" in raw else None
    out["tc_pr_seasonality"] = (monthly.std(axis=1, ddof=0) / monthly.mean(axis=1).where(monthly.mean(axis=1) > 0)
                                if monthly is not None else np.nan)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--project", default="soil-moisture-drydown-au26")
    p.add_argument("--batch", type=int, default=200)
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    import ee
    ee.Initialize(project=a.project)

    stations = stations_from_prepared(a.prepared_dir)
    have = pd.read_csv(a.out) if a.out.exists() and not a.force else pd.DataFrame(columns=["station_id", *COLUMNS])
    complete = have.dropna(subset=["tc_pr_mm_yr", "tc_pet_mm_yr"])
    todo = stations[~stations.station_id.isin(complete.station_id)]
    print(f"{len(stations)} stations; {len(complete)} cached; {len(todo)} to request", flush=True)
    failures = []
    if len(todo):
        image, proj = climatology_image()
        raw, failures = sample(todo, image, proj, a.batch)
        new = derive(raw) if len(raw) else pd.DataFrame(columns=["station_id", *COLUMNS])
        complete = pd.concat([complete[~complete.station_id.isin(new.station_id)], new], ignore_index=True)
    table = stations[["station_id"]].merge(complete, on="station_id", how="left")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(a.out, index=False)
    meta = {"source": f"Earth Engine {COLLECTION}", "citation": "Abatzoglou et al. (2018), Sci. Data 5, 170191, "
            "doi:10.1038/sdata.2017.191", "period": ["1991-01", "2020-12"], "scale_factors": SCALE,
            "sampling": "cell containing the station, native ~4 km projection", "columns": COLUMNS,
            "stations": len(table), "complete": int(table.tc_ai.notna().sum()), "failures": failures,
            "project": a.project, "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(a.out.read_bytes()).hexdigest()}
    a.out.with_suffix(a.out.suffix + ".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{meta['complete']}/{len(table)} stations complete, {len(failures)} failed; wrote {a.out}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()

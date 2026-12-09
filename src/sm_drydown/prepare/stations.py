"""Numeric ISMN station IDs for drydown-q stations, from the approved ISMN selection.

drydown-q names a station "network/station"; config/spatial_partitions.json and the ISMN API key
stations by a numeric ISMN station ID. match_stations links the two by network and station name
(letters and digits only, case ignored) and checks the match on coordinates (degrees, WGS84).
"""

import json
import re
from pathlib import Path

import pandas as pd

from sm_drydown.utils.paths import REPO

SELECTION = REPO / "config" / "ismn_conus_sm_temperature.json"
COORDINATE_TOLERANCE_DEG = 1e-3  # ISMN selection vs drydown-q coordinates


def load_selection(path: Path = SELECTION) -> dict:
    return json.loads(Path(path).read_text())


def _name_key(network, station) -> str:
    return f"{network}/" + re.sub(r"[^0-9a-z]", "", str(station).lower())


def match_stations(sensors: pd.DataFrame, selection: dict) -> pd.DataFrame:
    """One row per drydown-q station: station_id, ismn_station_id (int), network, lat_deg, lon_deg.

    sensors: any table with station_id ("network/station"), lat_deg, lon_deg (e.g. drydown-q's
    sensors.parquet). selection: the ISMN selection config (its "stations" list). Raises ValueError if a
    station is not in the selection or its coordinates differ by more than COORDINATE_TOLERANCE_DEG."""
    ismn = pd.DataFrame(selection["stations"])
    ismn["key"] = [_name_key(n, s) for n, s in zip(ismn["network"], ismn["station_name"])]
    out = sensors[["station_id", "lat_deg", "lon_deg"]].drop_duplicates("station_id").copy()
    parts = out["station_id"].str.split("/", n=1)
    out["key"] = [_name_key(n, s) for n, s in zip(parts.str[0], parts.str[1])]
    out = out.merge(ismn.rename(columns={"station_id": "ismn_station_id"})[
        ["key", "ismn_station_id", "network", "latitude", "longitude"]], on="key", how="left", validate="one_to_one")
    unmatched = out.loc[out["ismn_station_id"].isna(), "station_id"].tolist()
    if unmatched:
        raise ValueError(f"stations not in the ISMN selection: {unmatched[:5]}")
    far = ((out["lat_deg"] - out["latitude"]).abs() > COORDINATE_TOLERANCE_DEG) | \
          ((out["lon_deg"] - out["longitude"]).abs() > COORDINATE_TOLERANCE_DEG)
    if far.any():
        raise ValueError(f"name match with different coordinates: {out.loc[far, 'station_id'].tolist()[:5]}")
    out["ismn_station_id"] = out["ismn_station_id"].astype(int)
    return out[["station_id", "ismn_station_id", "network", "lat_deg", "lon_deg"]].reset_index(drop=True)

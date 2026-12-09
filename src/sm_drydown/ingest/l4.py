"""SMAP L4 soil moisture (SPL4SMGP v008) at 9 km cells: granule search, point reads, cache and daily means.

Product: SMAP L4 Global 3-hourly 9 km EASE-Grid Surface and Root Zone Soil
Moisture Geophysical Data, version 8 (SPL4SMGP v008, NSIDC DAAC, DOI
10.5067/T5RUATAQREF8; CMR collection C3480440870-NSIDC_CPRD). GEOS Catchment
land model with SMAP brightness temperatures assimilated, on the EASE-Grid 2.0
Global 9 km grid (``sm_drydown.ingest.ease2``). Each granule is a 3-hour time
average labelled in its file name by the centre time, e.g.
``SMAP_L4_SM_gph_20150401T013000_Vv8010_001.h5`` = 2015-04-01 00:00-03:00 UTC.

Variables read (group ``Geophysical_Data``; fill value -9999 becomes NaN):
``sm_surface`` (0-5 cm, m3/m3), ``sm_rootzone`` (0-100 cm, m3/m3),
``snow_mass`` (kg m-2 = mm SWE) and ``precipitation_total_surface_flux`` (the
model's precipitation forcing, kg m-2 s-1).

Reads: each variable is one compressed whole-globe chunk per granule (about
4.4 MB for ``sm_surface``), so one read serves every cell and the reads are
bandwidth bound. ``read_cells`` fetches the granule's DMR++ index and only those
chunks, as HTTP byte ranges of the URL NSIDC signs for the file
(``sm_drydown.ingest.dmrpp``), and needs an Earthdata token
(``sm_drydown.ingest.earthdata``).

Cache: one CSV per granule, ``<cache>/SPL4SMGP_008/points/<granule id>.csv``,
with columns ``row, column`` (global EASE-2 9 km indices) and the output column
of each variable (``L4_VARIABLES``). A cached table is valid when it holds every
requested cell and every variable column (``cached``); valid tables are never
read again.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re

import numpy as np
import pandas as pd

from sm_drydown.ingest import dmrpp, earthdata, ease2

SHORT_NAME = "SPL4SMGP"
VERSION = "008"
COLLECTION_ID = "C3480440870-NSIDC_CPRD"
DOI = "10.5067/T5RUATAQREF8"
GROUP = "Geophysical_Data"
FILL = -9999.0
# file variable -> output column
L4_VARIABLES = {"sm_surface": "l4_sm_surface", "sm_rootzone": "l4_sm_rootzone", "snow_mass": "l4_snow_mass",
                "precipitation_total_surface_flux": "l4_precip_flux"}
SECONDS_PER_DAY = 86400.0
MIN_VALUES_PER_DAY = 6  # of the 8 three-hourly means in a UTC day
CENTER_TIME = re.compile(r"_(\d{8}T\d{6})_")


@dataclass(frozen=True)
class Granule:
    id: str   # GranuleUR, the file name, e.g. SMAP_L4_SM_gph_20150401T013000_Vv8010_001.h5
    url: str  # HTTPS download URL


def points_dir(cache: Path) -> Path:
    return Path(cache) / f"{SHORT_NAME}_{VERSION}" / "points"


def center_time(name: str) -> pd.Timestamp:
    """UTC centre time of a 3-hourly mean, from its granule id or file name."""
    match = CENTER_TIME.search(name)
    if not match:
        raise ValueError(f"no granule centre time in {name}")
    return pd.Timestamp(datetime.strptime(match[1], "%Y%m%dT%H%M%S")).tz_localize("UTC")


def granules(start: datetime, stop: datetime) -> list[Granule]:
    """Granules centred in UTC [start, stop] (naive datetimes are UTC), newest processing of each time, by time."""
    records = earthdata.cmr_granules(COLLECTION_ID, start.isoformat(), stop.isoformat())
    newest = {}
    for r in records:
        gid = r["umm"]["GranuleUR"]
        produced = r["umm"]["DataGranule"].get("ProductionDateTime", "")
        t = center_time(gid)
        if t not in newest or produced > newest[t][0]:
            newest[t] = (produced, Granule(gid, earthdata.data_url(r, ".h5")))
    lo, hi = pd.Timestamp(start).tz_localize("UTC"), pd.Timestamp(stop).tz_localize("UTC")
    # CMR also returns granules whose 3-hour range only touches the window
    return [g for t, (_, g) in sorted(newest.items()) if lo <= t <= hi]


def cached(path: Path, cells: set) -> bool:
    """A cached granule table is valid when it holds every requested cell and every L4 variable column."""
    path = Path(path)
    if not path.exists():
        return False
    table = pd.read_csv(path)
    return set(L4_VARIABLES.values()) <= set(table.columns) and cells <= set(zip(table["row"], table["column"]))


def cells_table(grid: dict[str, np.ndarray], cells: list[tuple[int, int]], win: tuple[slice, slice]) -> pd.DataFrame:
    """Values at ``cells`` (global row, column) from arrays covering window ``win``; fill values become NaN."""
    rows, cols = win
    out = pd.DataFrame(cells, columns=["row", "column"])
    r = [c[0] - rows.start for c in cells]
    k = [c[1] - cols.start for c in cells]
    for name, column in L4_VARIABLES.items():
        values = grid[name][r, k].astype(float)
        out[column] = np.where(values == FILL, np.nan, values)
    return out


def read_cells(url: str, cells: list[tuple[int, int]], fetch=None) -> pd.DataFrame:
    """The four variables at ``cells`` in the granule at ``url``: DMR++ index, one signing, the chunks in the window."""
    paths = [f"/{GROUP}/{name}" for name in L4_VARIABLES]
    arrays = dmrpp.open_arrays(url, paths)
    signed = earthdata.signed_url(url)
    win = ease2.window(cells)
    fetch = fetch or dmrpp.fetch_bytes
    with ThreadPoolExecutor(len(paths)) as pool:
        grids = list(pool.map(lambda p: dmrpp.read_window(signed, arrays[p], win, fetch), paths))
    return cells_table(dict(zip(L4_VARIABLES, grids)), cells, win)


def write_cache(table: pd.DataFrame, path: Path) -> None:
    """Write a granule table atomically (``.part`` then rename), so a partial file is never taken as valid."""
    part = Path(f"{path}.part")
    table.to_csv(part, index=False)
    part.rename(path)


def three_hourly_from_cache(folder: Path, ids, cell_of: dict) -> pd.DataFrame:
    """Long table (station_id, time_utc, L4 columns) from cached granule tables, for each station's cell."""
    stations = list(cell_of)
    frames = []
    for gid in ids:
        table = pd.read_csv(Path(folder) / f"{gid}.csv").set_index(["row", "column"])
        values = table.loc[[cell_of[s] for s in stations]].reset_index(drop=True)
        values.insert(0, "station_id", stations)
        values.insert(1, "time_utc", center_time(gid))
        frames.append(values)
    return pd.concat(frames, ignore_index=True)


def daily(three_hourly: pd.DataFrame, cell_of: dict) -> pd.DataFrame:
    """UTC-day means per station; days need >= 6 of 8 non-missing ``l4_sm_surface`` values.

    ``l4_precip_mm`` is the mean precipitation flux (kg m-2 s-1) times 86400, mm per
    UTC day (with 6 or 7 values this assumes the missing ones equal the mean).
    Columns: station_id, date, l4_sm_surface, l4_sm_rootzone, l4_snow_mass,
    l4_precip_mm, l4_n_values, l4_row, l4_column.
    """
    frame = three_hourly.copy()
    frame["date"] = frame["time_utc"].dt.tz_convert(None).dt.normalize()
    grouped = frame.groupby(["station_id", "date"])
    out = grouped[list(L4_VARIABLES.values())].mean()
    out["l4_precip_mm"] = out.pop("l4_precip_flux") * SECONDS_PER_DAY
    out["l4_n_values"] = grouped["l4_sm_surface"].count()
    out = out[out["l4_n_values"] >= MIN_VALUES_PER_DAY].reset_index()
    cells = pd.DataFrame([(s, *c) for s, c in cell_of.items()], columns=["station_id", "l4_row", "l4_column"])
    return out.merge(cells, on="station_id")


def daily_from_cache(folder: Path, ids, cell_of: dict) -> pd.DataFrame:
    """Daily table (see ``daily``) at each station's cell from cached per-granule tables ``ids``."""
    return daily(three_hourly_from_cache(folder, ids, cell_of), cell_of)


def cell_of_stations(stations: pd.DataFrame) -> dict:
    """station_id -> (row, column) of the 9 km cell containing the station's lat_deg, lon_deg."""
    return {s: ease2.containing_cell(la, lo)
            for s, la, lo in stations[["station_id", "lat_deg", "lon_deg"]].itertuples(index=False)}

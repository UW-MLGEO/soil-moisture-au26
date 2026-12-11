"""GLDAS 0.25 deg soil sand, silt and clay fractions at ISMN stations: the default soil-texture input (it
exists wherever the correction is applied); ISMN-metadata texture is the sensitivity run
(docs/project_summary.md, Methods: covariates).

    pixi run python scripts/ingest/fetch_gldas_texture.py [--stations output/gridded_points/2015-2025/stations.csv] \
        [--cache-dir output/reference/cache/gldas_texture] [--out output/reference/gldas_texture_stations.csv]

Prerequisites: network access for the first run only (the file is public; no Earthdata Login), and a
station table with columns station_id, lat_deg, lon_deg (WGS84 degrees, longitudes east-positive),
such as the one ``scripts/ingest/extract_gridded_points.py select`` writes.

Source: the GLDAS-2 soil fraction parameter file ``GLDASp4_soilfraction_025d.nc4`` ("GLDAS p4 data",
created 2019-03-14; server Last-Modified 2023-05-31), listed on https://ldas.gsfc.nasa.gov/gldas/soils
and downloaded from URL below. GLDAS: Rodell et al. (2004), BAMS 85(3), 381-394,
doi:10.1175/BAMS-85-3-381. The fractions come from the Reynolds, Jackson and Rawls global soils
dataset (FAO Soil Map of the World linked to over 1300 pedons; 5 arc-minute, 0-30 cm layer, resampled
to 0.25 deg; GLDAS uses this top layer for every model layer): Reynolds et al. (2000), Water Resour.
Res. 36(12), 3653-3662, doi:10.1029/2000WR900130.

Grid: global land 60 S-90 N, 0.25 deg equidistant cylindrical (lat/lon, WGS84 assumed), 600 x 1440
cells with centres at -59.875 + 0.25 i N and -179.875 + 0.25 j E; fill value -9999 over water and
Antarctica. Variables ``GLDAS_soilfraction_{sand,silt,clay}``, units "-" (a 0-1 mass fraction), so the
conversion to the output's 0-1 fractions is x1 (a grid in percent would be x0.01; other units are
refused). The three fractions are not renormalised: at land cells they sum to 0.99-1.01.

Sampling: the cell containing the station, no interpolation and no nearest-valid-cell fallback.
Cells are half-open, [west, east) x [south, north), so a station exactly on a cell edge belongs to the
cell to its east or north; longitudes wrap (180 E is 180 W). A station in a fill (water/no-data) cell,
or outside the grid's latitude range, gets NaN; both counts and the station ids are recorded.

Cache: ``--cache-dir`` holds the unchanged provider file and ``<file>.json`` (URL, retrieval time,
HTTP Last-Modified and ETag, size, SHA-256). A cached file is reused when its size and SHA-256 match
the pinned values below; a missing or mismatching file is downloaded again. A download whose SHA-256
differs from the pin is refused (left as ``<file>.part``): the provider changed the file, and the pin
should be updated only after checking the change.

Output: ``--out`` (station_id, gldas_sand_frac, gldas_silt_frac, gldas_clay_frac; one row per input
station, in input order) and ``<out>.json`` (source, version, citations, retrieval time, SHA-256 of
the source file, the station table and the output, grid cell size, sampling rule, NaN counts).
"""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.utils import paths

PAGE = "https://ldas.gsfc.nasa.gov/gldas/soils"
URL = "https://ldas.gsfc.nasa.gov/sites/default/files/ldas/gldas/SOILS/GLDASp4_soilfraction_025d.nc4"
FILENAME = URL.rsplit("/", 1)[1]
SHA256 = "9ed43bb3ea6818183e2c8e64b276dd9c5dbf2c84ba356e653e814a785715f042"
SIZE = 1_808_905
VARIABLES = {"sand": "GLDAS_soilfraction_sand", "silt": "GLDAS_soilfraction_silt", "clay": "GLDAS_soilfraction_clay"}
COLUMNS = [f"gldas_{k}_frac" for k in VARIABLES]
UNIT_FACTORS = {"-": 1.0, "1": 1.0, "fraction": 1.0, "%": 0.01, "percent": 0.01}
CITATIONS = {
    "gldas": "Rodell, M., et al. (2004). The Global Land Data Assimilation System. Bull. Amer. Meteor. Soc. "
             "85(3), 381-394. doi:10.1175/BAMS-85-3-381",
    "soil_fractions": "Reynolds, C. A., Jackson, T. J., and Rawls, W. J. (2000). Estimating soil water-holding "
                      "capacities by linking the Food and Agriculture Organization Soil map of the world with global "
                      "pedon databases and continuous pedotransfer functions. Water Resour. Res. 36(12), 3653-3662. "
                      "doi:10.1029/2000WR900130",
}
SAMPLING = ("cell containing the station: half-open cells [west, east) x [south, north), so a point on an edge "
            "goes to the cell east/north of it; longitudes wrap; no interpolation; no nearest-valid-cell fallback "
            "(fill cells and points outside the grid give NaN)")
DEFAULT_STATIONS = paths.GRIDDED_POINTS / "2015-2025" / "stations.csv"
DEFAULT_CACHE = paths.DATA_ROOT / "reference" / "cache" / "gldas_texture"
DEFAULT_OUT = paths.DATA_ROOT / "reference" / "gldas_texture_stations.csv"


@dataclass(frozen=True)
class Grid:
    """A regular lat/lon grid: ``fields[name][row, col]``, rows south to north, columns west to east."""
    south: float  # southern edge of row 0 (deg N)
    west: float  # western edge of column 0 (deg E)
    dlat: float
    dlon: float
    fields: dict

    @property
    def shape(self) -> tuple[int, int]:
        return next(iter(self.fields.values())).shape

    @property
    def global_lon(self) -> bool:
        return abs(self.shape[1] * self.dlon - 360.0) < 1e-6


def to_fraction(values, units: str, fill: float | None = None) -> np.ndarray:
    """``values`` as float64 0-1 fractions: ``fill`` (and non-finite values) to NaN, then scaled by the
    factor for ``units`` ("-", "1" or "fraction": x1; "%" or "percent": x0.01). Unknown units raise."""
    key = str(units).strip().lower()
    if key not in UNIT_FACTORS:
        raise ValueError(f"unknown soil-fraction units {units!r}; expected one of {sorted(UNIT_FACTORS)}")
    out = np.array(values, dtype=np.float64)
    if fill is not None:
        out[out == fill] = np.nan
    out[~np.isfinite(out)] = np.nan
    return out * UNIT_FACTORS[key]


def axis_edge(centres) -> tuple[float, float, bool]:
    """(first edge, positive spacing, ascending) of a regularly spaced 1-D axis of cell centres."""
    c = np.asarray(centres, dtype=np.float64)
    step = np.diff(c)
    if len(c) < 2 or not np.allclose(step, step[0], rtol=0, atol=1e-4) or step[0] == 0:
        raise ValueError("axis is not regularly spaced")
    ascending = step[0] > 0
    d = abs(float(step[0]))
    return float((c.min() - d / 2)), d, bool(ascending)


def read_grid(path: Path) -> Grid:
    """The sand, silt and clay fraction fields of a GLDAS soil-fraction NetCDF, as 0-1 fractions (NaN at fill)."""
    import netCDF4
    with netCDF4.Dataset(path) as ds:
        ds.set_auto_maskandscale(False)
        south, dlat, lat_up = axis_edge(ds["lat"][:])
        west, dlon, lon_up = axis_edge(ds["lon"][:])
        fields = {}
        for key, name in VARIABLES.items():
            var = ds[name]
            raw = np.asarray(var[:], dtype=np.float64)
            if float(getattr(var, "scale_factor", 1.0)) != 1.0 or float(getattr(var, "add_offset", 0.0)) != 0.0:
                raise ValueError(f"{name}: unexpected scale_factor/add_offset")
            field = to_fraction(raw.reshape(raw.shape[-2:]), getattr(var, "units", ""), getattr(var, "_FillValue", None))
            if not lat_up:
                field = field[::-1]
            if not lon_up:
                field = field[:, ::-1]
            fields[key] = field
    return Grid(south=round(south, 6), west=round(west, 6), dlat=round(dlat, 6), dlon=round(dlon, 6), fields=fields)


def containing_cell(grid: Grid, lat, lon) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(row, col, inside) of the half-open cell containing each point; ``inside`` is False off the grid."""
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    nlat, nlon = grid.shape
    if grid.global_lon:
        lon = (lon - grid.west) % 360.0 + grid.west
    row = np.floor((lat - grid.south) / grid.dlat).astype(np.int64)
    col = np.floor((lon - grid.west) / grid.dlon).astype(np.int64)
    if grid.global_lon:
        col = col % nlon
    inside = (row >= 0) & (row < nlat) & (col >= 0) & (col < nlon) & np.isfinite(lat) & np.isfinite(lon)
    return np.where(inside, row, 0), np.where(inside, col, 0), inside


def sample(grid: Grid, stations: pd.DataFrame) -> pd.DataFrame:
    """station_id, gldas_{sand,silt,clay}_frac and ``status`` ("ok", "no_data" or "outside_grid") per station."""
    row, col, inside = containing_cell(grid, stations.lat_deg.to_numpy(), stations.lon_deg.to_numpy())
    out = pd.DataFrame({"station_id": stations.station_id.to_numpy()})
    for key, column in zip(VARIABLES, COLUMNS):
        out[column] = np.where(inside, grid.fields[key][row, col], np.nan)
    valid = out[COLUMNS].notna().all(axis=1)
    out.loc[~valid, COLUMNS] = np.nan  # all three or none
    out["status"] = np.where(~inside, "outside_grid", np.where(valid, "ok", "no_data"))
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def cached_valid(path: Path) -> bool:
    """True if ``path`` exists with the pinned size and SHA-256."""
    return path.is_file() and path.stat().st_size == SIZE and sha256(path) == SHA256


def fetch(cache_dir: Path) -> tuple[Path, dict]:
    """The cached source file (downloaded if missing or invalid) and its retrieval record."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path, record_path = cache_dir / FILENAME, cache_dir / (FILENAME + ".json")
    if cached_valid(path):
        record = json.loads(record_path.read_text()) if record_path.exists() else {
            "url": URL, "retrieved_utc": "unknown (cached file has no retrieval record)", "sha256": SHA256, "bytes": SIZE}
        print(f"cached {path} is valid (SHA-256 matches); not downloading", flush=True)
        return path, record
    from sm_drydown.ingest import earthdata  # retrying requests session; this public URL needs no login
    reason = "missing" if not path.exists() else "invalid (size or SHA-256 mismatch)"
    print(f"{path} {reason}; downloading {URL}", flush=True)
    resp = earthdata.get(URL, stream=True)
    resp.raise_for_status()
    part = path.with_name(path.name + ".part")
    with open(part, "wb") as f:
        for block in resp.iter_content(1 << 20):
            f.write(block)
    got = sha256(part)
    if part.stat().st_size != SIZE or got != SHA256:
        raise RuntimeError(f"downloaded {FILENAME} has SHA-256 {got} ({part.stat().st_size} bytes), not the pinned "
                           f"{SHA256} ({SIZE} bytes): the provider file changed. Kept as {part}; check it before "
                           "updating SHA256/SIZE in sm_drydown.ingest.gldas_texture")
    os.replace(part, path)
    record = {"url": URL, "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "http_last_modified": resp.headers.get("Last-Modified"), "http_etag": resp.headers.get("ETag"),
              "bytes": SIZE, "sha256": SHA256}
    record_path.write_text(json.dumps(record, indent=2) + "\n")
    return path, record


def file_metadata(path: Path) -> dict:
    import netCDF4
    with netCDF4.Dataset(path) as ds:
        return {k: str(getattr(ds, k)) for k in ("title", "history", "references", "DX", "DY",
                                                  "SOUTH_WEST_CORNER_LAT", "SOUTH_WEST_CORNER_LON") if k in ds.ncattrs()}


def _display_path(path: Path) -> str:
    """``path`` relative to the repository when inside it, so provenance carries no machine-specific prefix."""
    try:
        return str(path.resolve().relative_to(paths.REPO))
    except ValueError:
        return str(path)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--stations", type=Path, default=DEFAULT_STATIONS, help="CSV with station_id, lat_deg, lon_deg")
    p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = p.parse_args(argv)

    stations = pd.read_csv(a.stations, usecols=["station_id", "lat_deg", "lon_deg"])
    if not stations.station_id.is_unique:
        raise SystemExit(f"{a.stations}: station_id is not unique")
    path, record = fetch(a.cache_dir)
    grid = read_grid(path)
    sampled = sample(grid, stations)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    sampled[["station_id", *COLUMNS]].to_csv(a.out, index=False, float_format="%.6g")  # source is float32

    ok = sampled.status == "ok"
    totals = sampled.loc[ok, COLUMNS].sum(axis=1)
    meta = {
        "product": "GLDAS-2 soil fractions of sand, silt and clay, 0.25 deg (GLDAS p4 parameter file)",
        "source_url": URL, "source_page": PAGE, "file": FILENAME, "file_metadata": file_metadata(path),
        "version": "GLDAS p4 soil fraction file, created 2019-03-14 (file history); pinned by SHA-256",
        "source_retrieval": record, "citations": CITATIONS,
        "access": "public HTTPS, no login",
        "grid": {"cell_size_deg": [grid.dlat, grid.dlon], "south_edge_deg": grid.south, "west_edge_deg": grid.west,
                 "shape": list(grid.shape), "crs": "geographic lat/lon (WGS84 assumed; not stated in the file)"},
        "source_units": "- (0-1 fraction)", "conversion": "x1 to the output's 0-1 fractions; fill -9999 to NaN; "
                                                        "not renormalised to sum to 1",
        "sampling": SAMPLING,
        "stations_file": _display_path(a.stations), "stations_sha256": sha256(a.stations),
        "stations": len(sampled), "valid": int(ok.sum()),
        "nan_no_data_cell": sampled.station_id[sampled.status == "no_data"].tolist(),
        "nan_outside_grid": sampled.station_id[sampled.status == "outside_grid"].tolist(),
        "fraction_sum_range_at_stations": [round(float(totals.min()), 4), round(float(totals.max()), 4)] if ok.any() else None,
        "columns": COLUMNS, "csv_float_format": "6 significant digits (the source is float32)",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": sha256(a.out),
    }
    a.out.with_suffix(a.out.suffix + ".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{meta['valid']}/{len(sampled)} stations valid; NaN: {len(meta['nan_no_data_cell'])} in no-data cells, "
          f"{len(meta['nan_outside_grid'])} outside the grid; wrote {a.out}")


if __name__ == "__main__":
    main()

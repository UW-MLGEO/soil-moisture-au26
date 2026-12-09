"""SMAP L4 land-model constants (SPL4SMLM v008) per 9 km cell: porosity, wilting point and other static fields.

Product: SMAP L4 Global 9 km EASE-Grid Surface and Root Zone Soil Moisture Land
Model Constants, version 8 (SPL4SMLM v008, NSIDC DAAC, DOI 10.5067/PXQIBL2ALDZD;
CMR collection C3480441264-NSIDC_CPRD). One static granule
(``SMAP_L4_SM_lmc_00000000T000000_Vv8013_001.h5``, about 53 MB) holding the GEOS
Catchment model parameters behind SPL4SMGP v008, on the same EASE-Grid 2.0 9 km
grid (group ``Land-Model-Constants_Data``, fill -9999 -> NaN).

``fetch`` downloads the whole file once into a cache folder (default
``output/smap_l4_land_constants``) and validates it against the size and MD5 that
CMR lists; a valid cached file is never fetched again. ``provenance.json`` beside
it records the source URL, DOI, version, checksum and retrieval time.
``read_cells`` reads ``CONSTANTS`` at given (row, column) cells with h5py.
"""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sm_drydown.ingest import earthdata

SHORT_NAME = "SPL4SMLM"
VERSION = "008"
COLLECTION_ID = "C3480441264-NSIDC_CPRD"
DOI = "10.5067/PXQIBL2ALDZD"
GROUP = "Land-Model-Constants_Data"
FILL = -9999.0
# file variable -> (output column, units as the file states them)
CONSTANTS = {
    "clsm_poros": ("l4_porosity", "m3 m-3"),
    "clsm_wp": ("l4_wilting_point", "m3 m-3"),
    "clsm_dzsf": ("l4_dz_surface_m", "m"),
    "clsm_dzrz": ("l4_dz_rootzone_m", "m"),
    "clsm_dzpr": ("l4_dz_profile_m", "m"),
    "mwrtm_sand": ("l4_sand_fraction", "dimensionless"),
    "mwrtm_clay": ("l4_clay_fraction", "dimensionless"),
    "cell_elevation": ("l4_elevation_m", "m"),
    "cell_land_fraction": ("l4_land_fraction", "dimensionless"),
}
PROVENANCE = "provenance.json"
CHUNK = 2**20


def _granule() -> dict:
    """The collection's single granule: id, HTTPS URL, size in bytes and MD5, from CMR."""
    records = earthdata.cmr_granules(COLLECTION_ID)
    if len(records) != 1:
        raise RuntimeError(f"{SHORT_NAME} {VERSION}: expected one granule in CMR, got {len(records)}")
    url = earthdata.data_url(records[0], ".h5")
    name = url.rsplit("/", 1)[-1]
    info = next(a for a in records[0]["umm"]["DataGranule"]["ArchiveAndDistributionInformation"] if a["Name"] == name)
    if info["Checksum"]["Algorithm"].upper() != "MD5":
        raise RuntimeError(f"{name}: unexpected checksum algorithm {info['Checksum']['Algorithm']}")
    return {"name": name, "url": url, "size": int(info["SizeInBytes"]), "md5": info["Checksum"]["Value"].lower()}


def valid(path: Path, size: int, md5: str) -> bool:
    """A downloaded file is valid when its size and MD5 match the archive's."""
    path = Path(path)
    if not path.exists() or path.stat().st_size != size:
        return False
    digest = hashlib.md5()
    with path.open("rb") as f:
        while block := f.read(CHUNK):
            digest.update(block)
    return digest.hexdigest() == md5


def fetch(cache: Path) -> Path:
    """Path of the land-constants HDF5 in ``cache``, downloaded (and recorded in provenance.json) only if invalid."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    record = cache / PROVENANCE
    if record.exists():  # offline reuse: the recorded checksum vouches for the file
        meta = json.loads(record.read_text())
        path = cache / meta["granule"]
        if valid(path, meta["size_bytes"], meta["md5"]):
            return path
    granule = _granule()
    path = cache / granule["name"]
    if not valid(path, granule["size"], granule["md5"]):
        part = Path(f"{path}.part")
        with earthdata.get(earthdata.signed_url(granule["url"]), stream=True) as resp:
            resp.raise_for_status()
            with part.open("wb") as f:
                for block in resp.iter_content(CHUNK):
                    f.write(block)
        if not valid(part, granule["size"], granule["md5"]):
            raise RuntimeError(f"{granule['name']}: size or MD5 differs from CMR's after download")
        part.rename(path)
        record.write_text(json.dumps({
            "product": f"{SHORT_NAME} v{VERSION}", "doi": DOI, "cmr_collection": COLLECTION_ID,
            "granule": granule["name"], "source_url": granule["url"], "size_bytes": granule["size"],
            "md5": granule["md5"], "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            indent=2) + "\n")
    return path


def read_cells(path: Path, cells: list[tuple[int, int]]) -> pd.DataFrame:
    """``row, column`` and each ``CONSTANTS`` column at ``cells`` (global 9 km indices); fill values become NaN."""
    import h5py

    rows = np.array([r for r, _ in cells])
    cols = np.array([c for _, c in cells])
    out = pd.DataFrame({"row": rows, "column": cols})
    with h5py.File(path, "r") as f:
        group = f[GROUP]
        for name, (column, units) in CONSTANTS.items():
            data = group[name]
            stated = data.attrs.get("units", b"")
            stated = stated.decode() if isinstance(stated, bytes) else str(stated)
            if stated != units:
                raise ValueError(f"{name}: units {stated!r}, expected {units!r}")
            r0, r1 = rows.min(), rows.max() + 1
            block = data[r0:r1, :].astype(float)
            values = block[rows - r0, cols]
            out[column] = np.where(values == FILL, np.nan, values)
    return out

"""The product grid cell holding each station, for cell-equal weighting (docs/project_summary.md P5).

Each product cell weighs equally in training and evaluation; stations that share a cell share its
weight. Cell ids are strings "<product>:<row>_<column>":

- l4: the EASE-Grid 2.0 9 km cell containing the point (sm_drydown.ingest.ease2.containing_cell; the
  cell L4 values are read from).
- nldas: the NLDAS-2 0.125 deg cell whose centre is nearest the point (the cell Giovanni returns). Grid
  centres are at lon -124.9375 + 0.125 i (i = 0..463) and lat 25.0625 + 0.125 j (j = 0..223); a point
  exactly between two centres goes to the higher index.
"""

import numpy as np

from sm_drydown.ingest import ease2

NLDAS_LON0, NLDAS_LAT0, NLDAS_STEP = -124.9375, 25.0625, 0.125
NLDAS_COLUMNS, NLDAS_ROWS = 464, 224


def nldas_cell(lat, lon) -> tuple[np.ndarray, np.ndarray]:
    """(row j, column i) of the nearest NLDAS-2 0.125 deg cell centre; ValueError outside the grid."""
    lat, lon = np.atleast_1d(np.asarray(lat, float)), np.atleast_1d(np.asarray(lon, float))
    i = np.floor((lon - NLDAS_LON0) / NLDAS_STEP + 0.5).astype(int)
    j = np.floor((lat - NLDAS_LAT0) / NLDAS_STEP + 0.5).astype(int)
    if np.any((i < 0) | (i >= NLDAS_COLUMNS) | (j < 0) | (j >= NLDAS_ROWS)):
        raise ValueError("point outside the NLDAS-2 grid")
    return j, i


def cell_ids(lat, lon, product: str) -> np.ndarray:
    """Cell id string per point for product "l4" or "nldas"."""
    lat, lon = np.atleast_1d(np.asarray(lat, float)), np.atleast_1d(np.asarray(lon, float))
    if product == "l4":
        row, col = ease2.containing_cell(lat, lon)
    elif product == "nldas":
        row, col = nldas_cell(lat, lon)
    else:
        raise ValueError(f"unknown product {product!r}")
    return np.array([f"{product}:{r}_{c}" for r, c in zip(np.atleast_1d(row), np.atleast_1d(col))])

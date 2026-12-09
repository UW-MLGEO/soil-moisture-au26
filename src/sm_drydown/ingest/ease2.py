"""EASE-Grid 2.0 Global 9 km grid (EPSG:6933): WGS84 latitude/longitude <-> global (row, column).

EPSG:6933 is the cylindrical equal-area projection (standard parallels +-30 deg,
WGS84 ellipsoid) of the SMAP L4 products. The 9 km grid has 1624 rows x 3856
columns; row 0 is the northern edge and column 0 the antimeridian (180 W). The
cell size and the upper-left corner below are NSIDC's published values for the
M09 grid (Brodzik et al. 2012, doi:10.3390/ijgi1010032; NSIDC EASE-Grid 2.0
format description), in metres. Rows run north to south, columns west to east.
Latitudes beyond the grid edge (|lat| > ~85.04 deg) have no cell.
"""

import numpy as np
from pyproj import Transformer

CELL_M = 9008.055210146
X_ORIGIN = -17367530.44516138  # west edge of column 0
Y_ORIGIN = 7314540.830638585   # north edge of row 0
N_ROWS = 1624
N_COLUMNS = 3856
_TO_GRID = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)
_TO_GEO = Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)


def containing_cell(lat, lon):
    """Global (row, column) of the 9 km cell containing each WGS84 point (degrees); ints for scalars.

    A point on a cell boundary belongs to the cell south / east of it. Raises
    ``ValueError`` for points outside the grid.
    """
    x, y = _TO_GRID.transform(np.asarray(lon, float), np.asarray(lat, float))
    row = np.floor((Y_ORIGIN - np.asarray(y)) / CELL_M).astype(int)
    col = np.floor((np.asarray(x) - X_ORIGIN) / CELL_M).astype(int)
    col = np.where(col == N_COLUMNS, N_COLUMNS - 1, col)  # lon = +180 exactly is the east edge
    if np.any((row < 0) | (row >= N_ROWS) | (col < 0) | (col >= N_COLUMNS)) or not np.all(np.isfinite([x, y])):
        raise ValueError("point outside the EASE-Grid 2.0 9 km grid")
    if row.ndim == 0:
        return int(row), int(col)
    return row, col


def cell_center(row, column):
    """WGS84 (lat, lon) in degrees of the centre of global 9 km cell(s) (row, column)."""
    x = X_ORIGIN + (np.asarray(column, float) + 0.5) * CELL_M
    y = Y_ORIGIN - (np.asarray(row, float) + 0.5) * CELL_M
    lon, lat = _TO_GEO.transform(x, y)
    if np.ndim(lat) == 0:
        return float(lat), float(lon)
    return lat, lon


def window(cells) -> tuple[slice, slice]:
    """The (rows, columns) slices of the smallest window holding every (row, column) in ``cells``."""
    rows = [r for r, _ in cells]
    cols = [c for _, c in cells]
    return slice(min(rows), max(rows) + 1), slice(min(cols), max(cols) + 1)

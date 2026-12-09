"""sm_drydown.ingest.gridmet (scripts/ingest/fetch_gridmet_pet.py) writer (synthetic values; no Earth Engine access).

drydown-q reads the files as dPET: it picks each station's nearest cell centre
(argmin of |lat - lat_station| and |lon - lon_station|) and takes ``pet`` there. The files
must therefore put each station's values in the cell that contains it, on the source
grid's own cell centres, with NaN elsewhere.
"""

from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd
import xarray as xr

from sm_drydown.ingest import gridmet

# A gridMET-like grid: 1/24 deg cells, outer corner at (-125, 50), 48 columns x 24 rows.
TRANSFORM = [1 / 24, 0, -125.0, 0, -1 / 24, 50.0]
SHAPE = (48, 24)
STATIONS = pd.DataFrame({"station_id": ["NET/A", "NET/B"], "lat_deg": [49.98, 49.51], "lon_deg": [-124.99, -123.10]})


class GridmetPetTests(unittest.TestCase):
    def test_station_cell_contains_the_station(self):
        lons, lats = gridmet.grid_axes(TRANSFORM, SHAPE)
        cells = gridmet.station_cells(STATIONS, TRANSFORM)
        for s in cells.itertuples():
            self.assertLessEqual(abs(lons[s.col] - s.lon_deg), 1 / 48)    # within half a cell
            self.assertLessEqual(abs(lats[s.row] - s.lat_deg), 1 / 48)

    def test_written_file_gives_station_values_under_drydown_q_nearest_cell_rule(self):
        lons, lats = gridmet.grid_axes(TRANSFORM, SHAPE)
        cells = gridmet.station_cells(STATIONS, TRANSFORM)
        dates = pd.date_range("2020-01-01", "2020-12-31")
        values = pd.concat([pd.DataFrame({"row": s.row, "col": s.col, "date": dates, "pet": float(i + 1)})
                            for i, s in enumerate(cells.itertuples())])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2020_daily_pet.nc"
            gridmet.write_year(path, 2020, values, lons, lats)
            with xr.open_dataset(path) as ds:
                pet = ds["pet"].transpose("time", "lat", "lon")
                self.assertEqual(pet.sizes["time"], 366)                   # leap year, every day
                self.assertEqual(ds["pet"].attrs["units"], "mm/day")
                self.assertEqual(int(np.isfinite(pet.isel(time=0).to_numpy()).sum()), 2)   # only station cells
                for i, s in enumerate(STATIONS.itertuples()):
                    r = int(np.abs(ds["lat"].to_numpy() - s.lat_deg).argmin())
                    c = int(np.abs(ds["lon"].to_numpy() - s.lon_deg).argmin())
                    np.testing.assert_array_equal(pet[:, r, c].to_numpy(), i + 1)


if __name__ == "__main__":
    unittest.main()

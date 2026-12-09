"""sm_drydown.ingest.modis (scripts/ingest/fetch_modis_ee.py) decoding (synthetic values; no Earth Engine access).

Earth Engine serves MODIS as stored integers. drydown-q expects AppEEARS-style values:
scaled LAI in 0.1 m2/m2 steps, fill codes kept only in Lai_500m_raw (drydown-q keeps
raw < 248), class codes as integers, and stations keyed by sha1("network/station")[:10].
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.ingest import modis as modis_ee


class ModisEarthEngineTests(unittest.TestCase):
    def test_station_key_is_drydown_q_key(self):
        # AppEEARS returned this id for ARM/Ashton when given drydown-q's key in a pilot request.
        self.assertEqual(modis_ee.station_key("ARM/Ashton"), "0439dadf01")

    def test_lai_is_scaled_and_codes_kept_only_in_raw(self):
        out = modis_ee.decode("MOD15A2H.061", "Lai_500m", (0, 100), pd.Series([3.0, 255.0, np.nan]))
        np.testing.assert_array_equal(out["Lai_500m"], [0.3, np.nan, np.nan])       # exactly 0.3
        np.testing.assert_array_equal(out["Lai_500m_raw"], [0.3, 255.0, np.nan])

    def test_land_cover_fill_is_missing_and_classes_stay_integers(self):
        out = modis_ee.decode("MCD12Q1.061", "LC_Type1", (1, 17), pd.Series([10.0, 255.0]))
        self.assertEqual(str(out["LC_Type1"].dtype), "Int64")
        self.assertEqual(out["LC_Type1"].tolist()[0], 10)
        self.assertTrue(pd.isna(out["LC_Type1"].iloc[1]))

    def test_tree_cover_water_and_fill_are_missing(self):
        out = modis_ee.decode("MOD44B.061", "Percent_Tree_Cover", (0, 100), pd.Series([7.0, 200.0, 253.0]))
        np.testing.assert_array_equal(out["Percent_Tree_Cover"], [7.0, np.nan, np.nan])


if __name__ == "__main__":
    unittest.main()

"""Numeric ISMN station IDs (src/sm_drydown/prepare/stations.py) on a synthetic selection (no data files).

Four stations, numbered 1-4 in the selection. "Alpha One" checks that names match without spaces;
the second sensor of a station checks that each station appears once. Edge cases: a station missing
from the selection, and a name match whose coordinates differ by more than the tolerance.
"""

import unittest

import pandas as pd

from sm_drydown.prepare import stations

STATIONS = [(1, "Alpha One", 30.0, -100.0), (2, "Beta", 40.0, -110.0),
            (3, "Gamma", 41.0, -90.0), (4, "Delta", 42.0, -80.0)]
SELECTION = {"stations": [{"station_id": i, "network": "NET", "station_name": n, "latitude": lat, "longitude": lon}
                          for i, n, lat, lon in STATIONS]}
SENSORS = pd.DataFrame([{"sensor_id": f"NET/{n.replace(' ', '')}/{k}", "station_id": f"NET/{n.replace(' ', '')}",
                         "lat_deg": lat, "lon_deg": lon}
                        for _, n, lat, lon in STATIONS for k in ("a", "b")])


class MatchStations(unittest.TestCase):
    def test_one_numeric_id_per_station(self):
        out = stations.match_stations(SENSORS, SELECTION)
        self.assertEqual(out.set_index("station_id").ismn_station_id.to_dict(),
                         {"NET/AlphaOne": 1, "NET/Beta": 2, "NET/Gamma": 3, "NET/Delta": 4})
        self.assertEqual(out.ismn_station_id.dtype.kind, "i")

    def test_station_missing_from_selection_raises(self):
        with self.assertRaisesRegex(ValueError, "not in the ISMN selection"):
            stations.match_stations(SENSORS, {"stations": SELECTION["stations"][1:]})

    def test_coordinate_mismatch_raises(self):
        moved = {"stations": [dict(s, latitude=s["latitude"] + 1) for s in SELECTION["stations"]]}
        with self.assertRaisesRegex(ValueError, "different coordinates"):
            stations.match_stations(SENSORS, moved)

    def test_default_selection_is_the_approved_config(self):
        self.assertTrue(stations.SELECTION.is_file())
        self.assertIn("stations", stations.load_selection())


if __name__ == "__main__":
    unittest.main()

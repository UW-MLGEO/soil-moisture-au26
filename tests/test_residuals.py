"""Product-minus-probe residuals (src/sm_drydown/evaluate/residuals.py) on small synthetic tables.

Checks the station series rules of docs/project_summary.md P2 (one surface series per station from
the shallowest depth's replicates; the 0-1 m profile only with >= 3 depths spanning 0.10-0.50 m),
per-product snow masks, the metric definitions, and the minimum-pairs cut-off.
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import residuals as R
from sm_drydown.prepare.windows import load_protocol

P = load_protocol()
DATES = pd.date_range("2016-04-01", periods=90, freq="D")


def sensor_day(sid, sensor, depth, values):
    return pd.DataFrame({"station_id": sid, "sensor_id": sensor, "date": DATES, "depth_m": depth, "theta_m3m3": values})


class StationSeries(unittest.TestCase):
    def test_surface_uses_shallowest_depth_replicates_only(self):
        """Two 5 cm replicates are averaged; the 10 cm sensor is ignored because a shallower depth exists."""
        day = pd.concat([sensor_day("A", "a1", 0.05, 0.20), sensor_day("A", "a2", 0.05, 0.30),
                         sensor_day("A", "a3", 0.10, 0.90)])
        out = R.station_probe_series(day, P)
        self.assertTrue(np.allclose(out.probe_surface, 0.25))
        self.assertAlmostEqual(out.surface_depth_m.iat[0], 0.05)

    def test_ten_cm_used_when_no_shallower_sensor(self):
        out = R.station_probe_series(sensor_day("B", "b1", 0.10, 0.3), P)
        self.assertTrue(np.allclose(out.probe_surface, 0.3))

    def test_no_surface_series_below_cutoff(self):
        """A sensor centred at 0.11 m is deeper than probe_max_depth_m (0.105 m): no surface series."""
        out = R.station_probe_series(sensor_day("C", "c1", 0.11, 0.3), P)
        self.assertTrue(out.probe_surface.isna().all())

    def test_profile_needs_three_depths_spanning_the_layer(self):
        two = pd.concat([sensor_day("D", "d1", 0.05, 0.2), sensor_day("D", "d2", 0.5, 0.2)])
        self.assertTrue(R.station_probe_series(two, P).probe_rootzone.isna().all())
        three = pd.concat([two, sensor_day("D", "d3", 0.2, 0.2)])
        self.assertTrue(np.allclose(R.station_probe_series(three, P).probe_rootzone, 0.2))

    def test_shallow_profile_rejected(self):
        """Three depths that never reach 0.50 m do not make a 0-1 m profile."""
        day = pd.concat([sensor_day("E", f"e{i}", d, 0.2) for i, d in enumerate([0.05, 0.2, 0.3])])
        self.assertTrue(R.station_probe_series(day, P).probe_rootzone.isna().all())


class Masks(unittest.TestCase):
    def test_snow_masks_each_product_by_its_own_snow(self):
        prod = pd.DataFrame({"l4_sm_surface": [0.2, 0.2], "l4_sm_rootzone": [0.3, 0.3], "l4_snow_mass": [5.0, 0.0],
                             "nldas_sm_0_10": [0.25, 0.25], "nldas_swe": [0.0, 3.0]})
        out = R.mask_snow(prod)
        self.assertTrue(np.isnan(out.l4_sm_surface.iat[0]) and np.isnan(out.l4_sm_rootzone.iat[0]))
        self.assertEqual(out.nldas_sm_0_10.iat[0], 0.25)       # L4 snow does not blank Noah
        self.assertTrue(np.isnan(out.nldas_sm_0_10.iat[1]))     # Noah SWE blanks Noah
        self.assertEqual(out.l4_sm_surface.iat[1], 0.2)

    def test_missing_noah_columns_are_allowed(self):
        prod = pd.DataFrame({"l4_sm_surface": [0.2], "l4_sm_rootzone": [0.3], "l4_snow_mass": [np.nan]})
        self.assertEqual(R.mask_snow(prod).l4_sm_surface.iat[0], 0.2)  # NaN snow counts as no snow


class Metrics(unittest.TestCase):
    def test_constant_offset(self):
        """A product equal to probe + 0.05 has bias 0.05, ubRMSE 0, r 1, SD ratio 1."""
        o = pd.Series(0.2 + 0.05 * np.sin(np.arange(90) / 5), index=DATES)
        m = R.metrics(o + 0.05, o, 60)
        self.assertAlmostEqual(m["bias"], 0.05)
        self.assertAlmostEqual(m["ubrmse"], 0.0)
        self.assertAlmostEqual(m["r"], 1.0)
        self.assertAlmostEqual(m["sd_ratio"], 1.0)

    def test_damped_product_has_sd_ratio_below_one(self):
        o = pd.Series(0.2 + 0.05 * np.sin(np.arange(90) / 5), index=DATES)
        self.assertAlmostEqual(R.metrics(0.2 + 0.5 * (o - 0.2), o, 60)["sd_ratio"], 0.5)

    def test_too_few_pairs(self):
        o = pd.Series(0.2, index=DATES)
        p = o.copy()
        p.iloc[30:] = np.nan
        self.assertIsNone(R.metrics(p, o, 60))

    def test_station_metrics_and_summary(self):
        day = pd.concat([sensor_day("A", "a1", 0.05, 0.2 + 0.05 * np.sin(np.arange(90) / 5))])
        probes = R.station_probe_series(day, P)
        prod = pd.DataFrame({"station_id": "A", "date": DATES, "l4_sm_surface": probes.probe_surface + 0.03,
                             "l4_sm_rootzone": np.nan, "l4_snow_mass": 0.0})
        sm = R.station_metrics(probes.merge(prod, on=["station_id", "date"]), 60)
        self.assertEqual(sm.layer.tolist(), ["L4 surface 0-5 cm"])  # no profile, no Noah column: one layer
        self.assertAlmostEqual(R.summarize(sm).loc["L4 surface 0-5 cm", "bias_median"], 0.03)


if __name__ == "__main__":
    unittest.main()


class CellMeans(unittest.TestCase):
    """cell_means: stations in the same product cell are averaged before cross-cell summaries."""

    def test_stations_sharing_a_cell_count_once(self):
        sm = pd.DataFrame({"station_id": ["a", "b", "c"], "layer": "Noah 0-10 cm",
                           "lat_deg": [40.0, 40.01, 45.0], "lon_deg": [-100.01, -100.02, -100.0],
                           "bias": [0.10, 0.20, 0.00], "ubrmse": 0.05, "r": 0.8, "anom_r": 0.6, "sd_ratio": 0.9})
        c = R.cell_means(sm)
        self.assertEqual(len(c), 2)
        self.assertEqual(sorted(c.stations), [1, 2])
        self.assertAlmostEqual(c.bias.max(), 0.15)
        s = R.summarize(c)
        self.assertEqual(int(s.loc["Noah 0-10 cm", "cells"]), 2)
        self.assertAlmostEqual(s.loc["Noah 0-10 cm", "bias_median"], 0.075)

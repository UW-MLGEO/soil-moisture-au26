"""Station-equal metrics (src/sm_drydown/evaluate/metrics.py) and window metrics (windows.window_metrics).

Checks: a station with many windows does not dominate weights or medians; the within/between split
separates a constant station offset from event-to-event error; window metrics on a hand-made window.
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import metrics as E
from sm_drydown.prepare import windows as W


class StationEqual(unittest.TestCase):
    def test_weights_sum_to_one_per_station(self):
        w = E.station_weights(["a", "a", "a", "b"])
        np.testing.assert_allclose(w, [1 / 3, 1 / 3, 1 / 3, 1.0])

    def test_station_median_ignores_window_counts(self):
        self.assertEqual(E.station_median([1, 1, 1, 1, 5, 9], ["a"] * 4 + ["b", "c"]), 5.0)

    def test_constant_offset_is_between_station_error(self):
        y = np.zeros(6)
        yhat = np.array([1, 1, 1, -1, -1, -1], float)  # station offsets only
        d = E.decompose(y, yhat, ["a"] * 3 + ["b"] * 3)
        self.assertAlmostEqual(d["rmse_within"], 0.0)
        self.assertAlmostEqual(d["rmse_between"], 1.0)
        self.assertAlmostEqual(E.weighted_r2([0, 1, 2], [0, 1, 2], [1, 1, 1]), 1.0)


class WindowMetrics(unittest.TestCase):
    def test_hand_made_window(self):
        s = np.array([1.0, 0.8, 0.7, 0.6, 0.5, 0.45])
        days = pd.DataFrame({"window_id": "w", "t": np.arange(6), "valid": True,
                             "probe_s": s, "product_s": s, "probe_theta": s / 10, "product_theta": s / 10,
                             "probe_ds": s - 1, "product_ds": s - 1})
        days.loc[2, "valid"] = False  # an invalid day is skipped
        m = W.window_metrics(days).iloc[0]
        self.assertAlmostEqual(m.probe_drop_s, 0.55)
        self.assertAlmostEqual(m.probe_rate_early_s, (1.0 - 0.6) / 3)
        self.assertAlmostEqual(m.probe_rate_late_s, (0.6 - 0.45) / 2)
        self.assertAlmostEqual(m.probe_drop_theta, 0.055)
        self.assertEqual(m.traj_rmse, 0.0)
        self.assertEqual(m.n_valid, 5)


if __name__ == "__main__":
    unittest.main()

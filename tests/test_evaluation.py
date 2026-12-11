"""Station-equal metrics (src/sm_drydown/evaluate/metrics.py) and window metrics (windows.window_metrics).

Checks: a station with many windows does not dominate weights or medians; the within/between split
separates a constant station offset from event-to-event error; window metrics on a hand-made window.
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import metrics as E, trajectory
from sm_drydown.prepare import windows as W


class StationEqual(unittest.TestCase):
    def test_weights_sum_to_one_per_station(self):
        w = E.group_weights(["a", "a", "a", "b"])
        np.testing.assert_allclose(w, [1 / 3, 1 / 3, 1 / 3, 1.0])

    def test_station_median_ignores_window_counts(self):
        self.assertEqual(E.group_median([1, 1, 1, 1, 5, 9], ["a"] * 4 + ["b", "c"]), 5.0)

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


class OffsetCeiling(unittest.TestCase):
    """trajectory.offset_ceiling: the uncorrected error split into group offsets and remainder."""
    def days(self):
        import numpy as np
        rng = np.random.default_rng(1)
        rows = []
        for c in range(6):
            for w in range(1 + c % 3):           # cells hold 1-3 windows
                for t in range(1, 6):
                    probe = -0.02 * t + rng.normal(0, 0.01)
                    rows.append({"window_id": f"c{c}w{w}", "cell_id": f"c{c}", "t": t, "probe_ds": probe,
                                 "product_ds": probe + 0.01 * c * t + rng.normal(0, 0.005)})
        return pd.DataFrame(rows)

    def test_components_add_up_and_offsets_by_day_help_more(self):
        d = self.days()
        ct = trajectory.offset_ceiling(d, ("cell_id", "t"), n_boot=200)
        c = trajectory.offset_ceiling(d, ("cell_id",), n_boot=200)
        for r in (ct, c):
            self.assertAlmostEqual(r["rmse"] ** 2, r["rmse_between"] ** 2 + r["rmse_within"] ** 2, places=12)
            self.assertEqual((r["cells"], r["windows"]), (6, 12))
        # the offset grows with t, so cell x t means remove more than one mean per cell
        self.assertGreater(ct["ceiling_day"], c["ceiling_day"])
        self.assertGreater(ct["ceiling_traj"], 0.5)
        self.assertLessEqual(ct["ci_lo"], ct["ceiling_traj"])
        self.assertGreaterEqual(ct["ci_hi"], ct["ceiling_traj"])

    def test_pure_offsets_are_fully_removable(self):
        d = self.days()
        d["product_ds"] = d.probe_ds + 0.03 * d.t * (d.cell_id.str[1:].astype(int) + 1)
        r = trajectory.offset_ceiling(d, ("cell_id", "t"), n_boot=50)
        self.assertAlmostEqual(r["rmse_within"], 0.0, places=12)
        self.assertAlmostEqual(r["ceiling_traj"], 1.0, places=12)

    def test_cell_weights_are_equal(self):
        """A cell with many windows counts as much as a cell with one: duplicating every window of one cell
        leaves the components unchanged."""
        d = self.days()
        dup = d[d.cell_id == "c2"].assign(window_id=lambda x: x.window_id + "dup")
        a = trajectory.offset_ceiling(d, ("cell_id", "t"), n_boot=10)
        b = trajectory.offset_ceiling(pd.concat([d, dup]), ("cell_id", "t"), n_boot=10)
        for k in ("rmse", "rmse_between", "rmse_within"):
            self.assertAlmostEqual(a[k], b[k], places=12)

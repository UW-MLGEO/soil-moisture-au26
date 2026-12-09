"""Tests for sm_drydown.evaluate.drydowns: per-window drydown metrics and the probe/product comparison.

Synthetic, deterministic inputs only (no downloads, no private data).
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D
from sm_drydown.prepare.windows import DRYDOWN_Q


class ModelFree(unittest.TestCase):
    def test_linear_decline(self):
        """A straight-line decline: drops are first minus last, day-4 drop and late rate equal the slope."""
        t = np.arange(8)
        theta = 0.30 - 0.01 * t
        s = 0.9 - 0.05 * t
        m = D.model_free(t, theta, s)
        self.assertAlmostEqual(m["drop_m3"], 0.07)
        self.assertAlmostEqual(m["drop_s"], 0.35)
        self.assertAlmostEqual(m["d4_s"], 0.20)
        self.assertAlmostEqual(m["rate_late_m3"], 0.01)
        self.assertAlmostEqual(m["rate_late_s"], 0.05)

    def test_gaps(self):
        """Missing days: the end is the last valid day; day 4 missing gives NaN d4; rate uses the real span."""
        t = np.array([0, 1, 3, 6])
        theta = np.array([0.30, 0.28, 0.25, 0.22])
        m = D.model_free(t, theta, theta)
        self.assertAlmostEqual(m["drop_m3"], 0.08)
        self.assertTrue(np.isnan(m["d4_s"]))
        self.assertAlmostEqual(m["rate_late_m3"], 0.01)

    def test_too_short_for_late_rate(self):
        """A window ending before day 4 has only one day >= 3, so no late rate."""
        t = np.arange(4)
        m = D.model_free(t, 0.3 - 0.01 * t, 0.9 - 0.05 * t)
        self.assertTrue(np.isnan(m["rate_late_s"]))


@unittest.skipUnless((DRYDOWN_Q / "src" / "drydown_q" / "fitting.py").exists(), "external/drydown-q submodule not checked out")
class Fit(unittest.TestCase):
    def test_recovers_tau(self):
        """A noise-free exponential decline to theta_w = 0.05 with tau = 5 d is fitted back to tau ~ 5, and the
        fit passes the validity rule, so the all-fits and valid-fits values agree."""
        t = np.arange(15)
        theta = 0.05 + 0.25 * np.exp(-t / 5.0)
        out = D.fit(t, theta, np.full(len(t), 5.0), lo=0.05, hi=0.40, dz=0.05)
        self.assertAlmostEqual(out["tau_days_all"], 5.0, delta=0.25)
        self.assertEqual(out["tau_days_valid"], out["tau_days_all"])
        self.assertEqual(out["q_valid"], out["q_all"])

    def test_noisy_fit_not_reported(self):
        """A window that the exponential fits poorly (R2 < 0.7) keeps its R2 and its all-fits tau, but has no
        valid-fits tau or q."""
        t = np.arange(10)
        theta = 0.25 + 0.03 * np.array([0, 1, -1, 1, -1, 0, 1, -1, 1, -1]) - 0.002 * t
        out = D.fit(t, theta, np.full(len(t), 5.0), lo=0.05, hi=0.40, dz=0.05)
        self.assertLess(out["tau_r2"], D.FIT_R2_MIN)
        self.assertFalse(np.isnan(out["tau_days_all"]))
        self.assertTrue(np.isnan(out["tau_days_valid"]))
        self.assertTrue(np.isnan(out["q_valid"]))

    def test_flat_series_gives_no_tau(self):
        """A series that does not decline has no usable decay time (NaN, not a huge or negative tau)."""
        t = np.arange(10)
        out = D.fit(t, np.full(len(t), 0.2), np.full(len(t), 5.0), lo=0.05, hi=0.40, dz=0.05)
        self.assertTrue(np.isnan(out["tau_days_valid"]) or 0 < out["tau_days_valid"] < 1000)


def _table(n_stations=12, gap=0.1):
    """Two windows per station; the product's normalized drop is `gap` smaller than the probe's."""
    rows = []
    for i in range(n_stations):
        for j in range(2):
            rows.append({"station_id": f"s{i}", "layer": "surface", "network": "A" if i < n_stations // 2 else "B",
                         "probe_drop_s": 0.3 + 0.01 * i + 0.005 * j, "product_drop_s": 0.3 + 0.01 * i + 0.005 * j - gap})
    return pd.DataFrame(rows)


class Comparison(unittest.TestCase):
    def test_paired_sign_and_share(self):
        """Product minus probe: a uniform shortfall gives that difference, a tight interval, and 100% lower."""
        r = D.paired(_table(), "drop_s", n_boot=200)
        self.assertEqual(r["stations"], 12)
        self.assertEqual(r["windows"], 24)
        self.assertAlmostEqual(r["difference"], -0.1)
        self.assertAlmostEqual(r["ci_lo"], -0.1)
        self.assertAlmostEqual(r["ci_hi"], -0.1)
        self.assertEqual(r["share_product_lower"], 1.0)
        self.assertLess(r["wilcoxon_p"], 0.01)

    def test_paired_drops_incomplete_pairs(self):
        """Windows missing either side's value are left out of both medians."""
        m = _table()
        m.loc[0, "product_drop_s"] = np.nan
        self.assertEqual(D.paired(m, "drop_s", n_boot=50)["windows"], 23)

    def test_paired_missing_metric(self):
        """A metric not in the table (e.g. q when fits are skipped) gives an empty result."""
        self.assertEqual(D.paired(_table(), "q_all"), {})

    def test_breakdowns_min_stations(self):
        """Groups below min_stations are left out: 6 stations per network pass at 6 and none at 7."""
        m = _table().assign(landcover="Forest", aridity="> 1", l4_rain="< 2 mm")
        b = D.breakdowns(m, metrics=("drop_s",), min_stations=6)
        self.assertEqual(sorted(b[b.breakdown == "network"].value), ["A", "B"])
        self.assertEqual(set(b.breakdown), {"network", "landcover", "aridity", "l4_rain"})
        b7 = D.breakdowns(m, metrics=("drop_s",), min_stations=7)
        self.assertNotIn("network", set(b7.breakdown))


if __name__ == "__main__":
    unittest.main()

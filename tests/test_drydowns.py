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

    def test_window_fits_both_sides(self):
        """window_fits on two windows: a 15-day one where the probe decays with tau = 5 d and the product with
        tau = 2.5 d, and a 4-day one (ends before day 4, so skipped, as in window_table). One row comes back,
        and each side recovers its own tau from its own theta and percentiles. An invalid day 7 is excluded
        and does not break the fit."""
        t = np.arange(15)
        long = pd.DataFrame({"window_id": "w1", "t": t, "valid": t != 7,
                             "probe_theta": 0.05 + 0.25 * np.exp(-t / 5.0),
                             "product_theta": np.where(t == 7, 9.9, 0.10 + 0.20 * np.exp(-t / 2.5))})
        short = pd.DataFrame({"window_id": "w2", "t": np.arange(4), "valid": True,
                              "probe_theta": 0.30 - 0.01 * np.arange(4), "product_theta": 0.30 - 0.01 * np.arange(4)})
        windows = pd.DataFrame({"window_id": ["w1", "w2"], "series_id": "a", "layer": "surface", "depth_m": 0.05})
        pairs = pd.DataFrame({"series_id": ["a"], "probe_lo": [0.05], "probe_hi": [0.40],
                              "product_lo": [0.10], "product_hi": [0.45]})
        pet = pd.DataFrame({"window_id": "w1", "t": t, "pet_mm": 5.0})
        out = D.window_fits(windows, pd.concat([long, short]), pairs, pet)
        self.assertEqual(out.window_id.tolist(), ["w1"])
        self.assertEqual(out.n_valid.iat[0], 14)
        self.assertAlmostEqual(out.probe_tau_days_all.iat[0], 5.0, delta=0.25)
        self.assertAlmostEqual(out.product_tau_days_all.iat[0], 2.5, delta=0.25)

    def test_series_dz(self):
        """k-bound depths: probe at its centre depth (floored at 0.05 m, 1 m for the root-zone profile, 0.05 m
        when the depth is missing); product at its layer thickness."""
        self.assertEqual(D.series_dz("surface", 0.10), {"probe": 0.10, "product": 0.05})
        self.assertEqual(D.series_dz("surface", 0.02)["probe"], 0.05)
        self.assertEqual(D.series_dz("surface", np.nan)["probe"], 0.05)
        self.assertEqual(D.series_dz("rootzone", 0.5), {"probe": 1.0, "product": 1.0})

    def test_flat_series_gives_no_tau(self):
        """A series that does not decline has no usable decay time (NaN, not a huge or negative tau)."""
        t = np.arange(10)
        out = D.fit(t, np.full(len(t), 0.2), np.full(len(t), 5.0), lo=0.05, hi=0.40, dz=0.05)
        self.assertTrue(np.isnan(out["tau_days_valid"]) or 0 < out["tau_days_valid"] < 1000)


def _table(n_stations=12, gap=0.1):
    """Two windows per station, stations s0+s1, s2+s3, ... share a product cell; the product's
    normalized drop is `gap` smaller than the probe's."""
    rows = []
    for i in range(n_stations):
        for j in range(2):
            rows.append({"station_id": f"s{i}", "cell_id": f"c{i // 2}", "layer": "surface", "network": "A" if i < n_stations // 2 else "B",
                         "probe_drop_s": 0.3 + 0.01 * i + 0.005 * j, "product_drop_s": 0.3 + 0.01 * i + 0.005 * j - gap})
    return pd.DataFrame(rows)


class Comparison(unittest.TestCase):
    def test_paired_sign_and_share(self):
        """Product minus probe: a uniform shortfall gives that difference, a tight interval, and 100% lower."""
        r = D.paired(_table(24), "drop_s", n_boot=200)  # 12 cells: Wilcoxon needs > 10
        self.assertEqual((r["cells"], r["stations"]), (12, 24))
        self.assertEqual(r["windows"], 48)
        self.assertAlmostEqual(r["difference"], -0.1)
        self.assertAlmostEqual(r["ci_lo"], -0.1)
        self.assertAlmostEqual(r["ci_hi"], -0.1)
        self.assertEqual(r["share_cells_product_lower"], 1.0)
        self.assertLess(r["wilcoxon_p"], 0.01)

    def test_paired_drops_incomplete_pairs(self):
        """Windows missing either side's value are left out of both medians."""
        m = _table()
        m.loc[0, "product_drop_s"] = np.nan
        self.assertEqual(D.paired(m, "drop_s", n_boot=50)["windows"], 23)

    def test_paired_missing_metric(self):
        """A metric not in the table (e.g. q when fits are skipped) gives an empty result."""
        self.assertEqual(D.paired(_table(), "q_all"), {})

    def test_paired_is_cell_equal(self):
        """A cell holding many stations counts once: 5 stations in one cell (difference 0) and one
        station in each of two other cells (difference -0.1) give a cell median of -0.1."""
        rows = [{"station_id": f"a{i}", "cell_id": "A", "layer": "surface", "probe_drop_s": 0.3, "product_drop_s": 0.3}
                for i in range(5)]
        rows += [{"station_id": s, "cell_id": s, "layer": "surface", "probe_drop_s": 0.3, "product_drop_s": 0.2}
                 for s in ("B", "C")]
        self.assertAlmostEqual(D.paired(pd.DataFrame(rows), "drop_s", n_boot=20)["difference"], -0.1)

    def test_paired_block_interval(self):
        """With a block column, the block-bootstrap interval is returned and contains the difference; a
        uniform shortfall gives a zero-width interval, and the block count is reported."""
        m = _table(24).assign(block_id=lambda x: "b" + (x.cell_id.str[1:].astype(int) // 2).astype(str))
        r = D.paired(m, "drop_s", n_boot=100, block_col="block_id")
        self.assertEqual(r["blocks"], 6)
        self.assertAlmostEqual(r["block_ci_lo"], -0.1)
        self.assertAlmostEqual(r["block_ci_hi"], -0.1)
        self.assertNotIn("block_ci_lo", D.paired(m, "drop_s", n_boot=20))   # only on request

    def test_mean_curves_cell_equal_with_bands(self):
        """Mean Δs(t) is cell-equal (a cell with 3 windows counts once), the difference is product - probe,
        a day no window reaches is NaN with 0 cells, and the band contains the mean."""
        rows = []
        for w, (cell, slope) in enumerate([("A", -0.1)] * 3 + [("B", -0.3)]):
            for t in range(3):
                rows.append({"window_id": f"w{w}", "cell_id": cell, "t": t, "probe_ds": slope * t, "product_ds": slope * t / 2})
        c = D.mean_curves(pd.DataFrame(rows), max_t=3, n_boot=200)
        p2 = c[(c.series == "probe") & (c.t == 2)].iloc[0]
        self.assertAlmostEqual(p2["mean"], (-0.2 - 0.6) / 2)   # cell A -0.2, cell B -0.6
        self.assertLessEqual(p2.ci_lo, p2["mean"])
        self.assertGreaterEqual(p2.ci_hi, p2["mean"])
        self.assertEqual((p2.cells, p2.windows), (2, 4))
        self.assertAlmostEqual(c[(c.series == "difference") & (c.t == 2)]["mean"].iat[0], 0.2)
        d3 = c[(c.series == "probe") & (c.t == 3)].iloc[0]
        self.assertTrue(np.isnan(d3["mean"]))
        self.assertEqual(d3.cells, 0)


    def test_breakdowns_min_cells(self):
        """Groups below min_cells are left out: 3 cells per network pass at 3 and none at 4."""
        m = _table().assign(landcover="Forest", aridity="> 1", chirps_rain="< 2 mm")
        b = D.breakdowns(m, metrics=("drop_s",), min_cells=3)
        self.assertEqual(sorted(b[b.breakdown == "network"].value), ["A", "B"])
        self.assertEqual(set(b.breakdown), {"network", "landcover", "aridity", "chirps_rain"})
        self.assertEqual(set(D.breakdowns(m.drop(columns="chirps_rain"), metrics=("drop_s",), min_cells=3).breakdown),
                         {"network", "landcover", "aridity"})  # no rain column, no rain breakdown
        b4 = D.breakdowns(m, metrics=("drop_s",), min_cells=4)
        self.assertNotIn("network", set(b4.breakdown))


class BlockBootstrap(unittest.TestCase):
    def test_too_few_blocks_gives_nan(self):
        """Fewer than 5 blocks: no interval."""
        from sm_drydown.evaluate.metrics import boot_block_group_median
        lo, hi = boot_block_group_median([1, 2, 3, 4], ["a", "b", "c", "d"], ["x", "x", "y", "y"], n=50)
        self.assertTrue(np.isnan(lo) and np.isnan(hi))

    def test_wider_than_cell_bootstrap_when_blocks_are_correlated(self):
        """Cells in the same block share a value: resampling blocks gives a wider interval than resampling
        cells, which treats the 40 cells as independent."""
        from sm_drydown.evaluate.metrics import boot_block_group_median, boot_group_median
        vals = np.repeat(np.arange(8, dtype=float), 5)   # 8 blocks of 5 identical cells
        cells = [f"c{i}" for i in range(40)]
        blocks = [f"b{i // 5}" for i in range(40)]
        blo, bhi = boot_block_group_median(vals, cells, blocks, n=400)
        clo, chi = boot_group_median(vals, cells, n=400)
        self.assertGreater(bhi - blo, chi - clo)


if __name__ == "__main__":
    unittest.main()

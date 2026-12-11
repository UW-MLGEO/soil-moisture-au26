"""τ error (sm_drydown.evaluate.tau) and the block bootstrap of skill (trajectory.skill_intervals) on small
synthetic windows; no data files.

τ error:
- a model that predicts the probe's own Δs exactly has τ error 0 (same fit, same constants);
- a model that dries more slowly gets a positive error, one that dries faster a negative error;
- a trajectory that falls below the probe's 1st percentile cannot be fitted and counts as failed;
- windows whose probe fit is not valid (a noisy flat probe) are not compared at all;
- windows shorter than day 4 are skipped, as in drydowns.window_fits;
- the summary is the cell-equal median, with counts and fail shares per model.
Block bootstrap:
- with one cell per block the block interval equals the cell interval;
- a model whose RMSE is a fixed fraction of the reference's has every interval collapse onto the value
  (paired draws);
- when cells in a block share their errors, the block interval is wider than the cell interval;
- fewer than 5 blocks leave the block interval empty; skill() keeps its old three values.
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import tau as TAU, trajectory as T

LO, HI = 0.05, 0.45


def exp_theta(t, tau, theta0=0.35, theta_w=0.10):
    return theta_w + (theta0 - theta_w) * np.exp(-t / tau)


def window(wid, theta, t=None):
    t = np.arange(len(theta)) if t is None else t
    return pd.DataFrame({"window_id": wid, "t": t, "valid": True, "probe_theta": theta})


def pred_rows(wid, model, theta, t=None):
    """ds_hat for t >= 1 whose probe-anchored trajectory is theta (probe constants LO, HI)."""
    t = np.arange(len(theta)) if t is None else t
    s = (np.asarray(theta) - LO) / (HI - LO)
    return pd.DataFrame({"window_id": wid, "t": t[1:], "model": model, "ds_hat": (s - s[0])[1:]})


class TauError(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = np.arange(15)
        rng = np.random.default_rng(1)
        days, preds, wins = [], [], []
        for i in range(12):
            wid = f"w{i}"
            probe = exp_theta(t, 6.0)
            days.append(window(wid, probe))
            preds += [pred_rows(wid, "exact", probe), pred_rows(wid, "slow", exp_theta(t, 12.0)),
                      pred_rows(wid, "fast", exp_theta(t, 3.0)),
                      pred_rows(wid, "below", np.r_[probe[0], np.full(14, LO - 0.04)])]
            wins.append({"window_id": wid, "series_id": "S", "cell_id": f"c{i % 6}", "product": "l4", "layer": "surface"})
        # a flat noisy probe (fit not valid) and a window too short for a fit
        days.append(window("flat", 0.30 + 0.01 * rng.standard_normal(15)))
        preds.append(pred_rows("flat", "exact", exp_theta(t, 6.0)))
        days.append(window("short", exp_theta(np.arange(4), 6.0)))
        preds.append(pred_rows("short", "exact", exp_theta(np.arange(4), 6.0)))
        wins += [{"window_id": w, "series_id": "S", "cell_id": "c0", "product": "l4", "layer": "surface"}
                 for w in ("flat", "short")]
        cls.windows = pd.DataFrame(wins)
        pairs = pd.DataFrame({"series_id": ["S"], "probe_lo": [LO], "probe_hi": [HI]})
        cls.taus = TAU.window_taus(pd.concat(preds), pd.concat(days), cls.windows, pairs,
                                   ["exact", "slow", "fast", "below"], jobs=1)
        cls.err = TAU.errors(cls.taus)

    def test_exact_prediction_has_zero_error(self):
        e = self.err[self.err.model == "exact"]
        self.assertEqual(len(e), 12)
        np.testing.assert_allclose(e.tau_err_days_all, 0, atol=1e-6)

    def test_sign_follows_drying_speed(self):
        self.assertTrue((self.err[self.err.model == "slow"].tau_err_days_all > 3).all())
        self.assertTrue((self.err[self.err.model == "fast"].tau_err_days_all < -1).all())

    def test_below_probe_floor_fails(self):
        b = self.err[self.err.model == "below"]
        self.assertTrue(b.failed.all() and b.tau_err_days_all.isna().all())

    def test_invalid_and_short_probe_windows_not_compared(self):
        probe = self.taus[self.taus.model == "probe"].set_index("window_id")
        self.assertNotIn("short", probe.index)                      # ends before day 4
        self.assertTrue(np.isnan(probe.loc["flat", "tau_days_valid"]))
        self.assertNotIn("flat", set(self.err.window_id))

    def test_summary_counts_and_medians(self):
        s = TAU.summarize(self.err, self.windows, n_boot=50).set_index(["model", "metric"]).value
        self.assertEqual(s[("exact", "n_windows_tau_probe_valid")], 12)
        self.assertEqual(s[("below", "tau_fit_fail_share")], 1.0)
        self.assertEqual(s[("exact", "tau_fit_fail_share")], 0.0)
        self.assertAlmostEqual(s[("exact", "tau_err_days_all")], 0, places=5)
        self.assertAlmostEqual(s[("slow", "tau_err_days_all")], 6.0, places=3)
        self.assertNotIn(("below", "tau_err_days_all"), s.index)


def scores(rmse, ref_rmse, cells):
    n = len(cells)
    ids = [f"w{i}" for i in range(n)]
    m = pd.DataFrame({"window_id": ids, "cell_id": cells, "traj_rmse": rmse})
    r = pd.DataFrame({"window_id": ids, "cell_id": cells, "traj_rmse": ref_rmse})
    return m, r


class BlockBootstrap(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.cells = np.repeat([f"c{i:02d}" for i in range(20)], 3)
        self.ref = rng.uniform(0.05, 0.15, len(self.cells))
        self.model = self.ref * rng.uniform(0.6, 1.1, len(self.cells))

    def test_one_cell_per_block_matches_cell_interval(self):
        m, r = scores(self.model, self.ref, self.cells)
        s = T.skill_intervals(m, r, pd.Series(sorted(set(self.cells)), index=sorted(set(self.cells))), n=300)
        self.assertAlmostEqual(s["block_ci_lo"], s["ci_lo"])
        self.assertAlmostEqual(s["block_ci_hi"], s["ci_hi"])
        self.assertEqual(T.skill(m, r, 300), (s["value"], s["ci_lo"], s["ci_hi"]))

    def test_proportional_model_collapses_intervals(self):
        m, r = scores(0.7 * self.ref, self.ref, self.cells)
        blocks = pd.Series({c: f"b{int(c[1:]) // 4}" for c in set(self.cells)})
        s = T.skill_intervals(m, r, blocks, n=300)
        for k in ("value", "ci_lo", "ci_hi", "block_ci_lo", "block_ci_hi"):
            self.assertAlmostEqual(s[k], 0.3)

    def test_shared_block_errors_widen_interval(self):
        cells = [f"c{i:03d}" for i in range(100)]
        block = {c: f"b{i // 10}" for i, c in enumerate(cells)}
        rng = np.random.default_rng(2)
        shift = {f"b{k}": rng.uniform(0.5, 1.3) for k in range(10)}
        ref = np.full(100, 0.1)
        model = np.array([0.1 * shift[block[c]] for c in cells]) * rng.uniform(0.97, 1.03, 100)
        m, r = scores(model, ref, cells)
        s = T.skill_intervals(m, r, pd.Series(block), n=500)
        self.assertGreater(s["block_ci_hi"] - s["block_ci_lo"], 2 * (s["ci_hi"] - s["ci_lo"]))

    def test_few_blocks_no_interval(self):
        m, r = scores(self.model, self.ref, self.cells)
        blocks = pd.Series({c: f"b{int(c[1:]) % 4}" for c in set(self.cells)})
        s = T.skill_intervals(m, r, blocks, n=100)
        self.assertTrue(np.isnan(s["block_ci_lo"]) and np.isfinite(s["ci_lo"]))

    def test_cell_blocks_most_common(self):
        w = pd.DataFrame({"cell_id": ["a", "a", "a", "b"], "station_id": ["s1", "s1", "s2", "s3"]})
        got = T.cell_blocks(w, pd.Series({"s1": "B1", "s2": "B2", "s3": "B3"}))
        self.assertEqual(got.to_dict(), {"a": "B1", "b": "B3"})


if __name__ == "__main__":
    unittest.main()

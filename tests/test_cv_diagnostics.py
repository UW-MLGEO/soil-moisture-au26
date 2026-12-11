"""scripts/evaluate/cv_diagnostics.py on small synthetic inputs (no run dirs or data files).

- point_skill: cell-equal 1 - RMSE ratio on the windows both models scored; a window scored by one model only
  is left out; no shared windows gives NaN.
- day_errors: per-day cell-equal RMSE and skill against the uncorrected product; a perfect model has skill 1, the
  uncorrected product itself has no skill entry; a day with fewer than MIN_CELLS cells is dropped.
- tuning_times: a call closed by its "finished" line is "finished"; one cut off by a driver restart ("start:") is
  "lost"; one open when a round merges (the driver before 2026-12-11 wrote no finished lines) is "merged";
  workers are read from "(N workers)" and "(N workers, update)".
"""

import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "cv_diagnostics.py"
spec = importlib.util.spec_from_file_location("cv_diagnostics", SCRIPT)
cvd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cvd)


class PointSkill(unittest.TestCase):
    def test_cell_equal_ratio_on_shared_windows(self):
        ref = pd.DataFrame({"window_id": [1, 2, 3], "cell_id": ["a", "a", "b"], "traj_rmse": [2.0, 2.0, 4.0]})
        mod = pd.DataFrame({"window_id": [1, 2, 3, 4], "cell_id": ["a", "a", "b", "b"],
                            "traj_rmse": [1.0, 1.0, 2.0, 100.0]})  # window 4 not in ref: left out
        # cell means: model a=1, b=2 -> 1.5; ref a=2, b=4 -> 3
        self.assertAlmostEqual(cvd.point_skill(mod, ref), 0.5)

    def test_no_shared_windows_is_nan(self):
        a = pd.DataFrame({"window_id": [1], "cell_id": ["a"], "traj_rmse": [1.0]})
        b = pd.DataFrame({"window_id": [2], "cell_id": ["a"], "traj_rmse": [1.0]})
        self.assertTrue(np.isnan(cvd.point_skill(a, b)))


class DayErrors(unittest.TestCase):
    def scored(self, n_cells):
        rows = []
        for c in range(n_cells):
            for t in (1, 2):
                truth = 0.1 * t
                rows.append({"model": "uncorrected", "window_id": c, "cell_id": c, "t": t,
                             "probe_ds": truth, "ds_hat": truth + 0.05})
                rows.append({"model": "boosting", "window_id": c, "cell_id": c, "t": t,
                             "probe_ds": truth, "ds_hat": truth})
        return pd.DataFrame(rows)

    def test_perfect_model_has_skill_one(self):
        out = cvd.day_errors(self.scored(cvd.MIN_CELLS), None, 0)
        b = out[out.model == "boosting"].set_index("t")
        u = out[out.model == "uncorrected"].set_index("t")
        self.assertEqual(sorted(b.index), [1, 2])
        np.testing.assert_allclose(b.skill, 1.0)
        np.testing.assert_allclose(b.rmse, 0.0)
        np.testing.assert_allclose(u.rmse, 0.05)
        self.assertTrue(u.skill.isna().all())
        self.assertTrue((out.n_cells == cvd.MIN_CELLS).all())

    def test_days_with_too_few_cells_are_dropped(self):
        self.assertTrue(cvd.day_errors(self.scored(cvd.MIN_CELLS - 1), None, 0).empty)


class TuningTimes(unittest.TestCase):
    def test_finished_lost_and_merged_calls(self):
        log = "\n".join([
            "2026-12-11 00:00:00Z start: windows folds=[1, 2] cores=4",
            "2026-12-11 00:00:00Z fold 1: boosting sequence_lstm (2 workers)",
            "2026-12-11 01:00:00Z merged round 0",
            "2026-12-11 01:00:00Z fold 1: sequence_lstm (2 workers, update)",
            "2026-12-11 01:30:00Z start: windows folds=[1, 2] cores=8",
            "2026-12-11 01:30:00Z fold 2: sequence_lstm (4 workers, update)",
            "2026-12-11 03:30:00Z fold 2: finished sequence_lstm",
        ])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "progress.log"
            p.write_text(log + "\n")
            out = cvd.tuning_times(p).set_index(["fold", "models"])
        self.assertEqual(out.loc[(1, "boosting sequence_lstm"), "status"], "merged")
        self.assertAlmostEqual(out.loc[(1, "boosting sequence_lstm"), "hours"], 1.0)
        self.assertEqual(out.loc[(1, "sequence_lstm"), "status"], "lost")
        self.assertAlmostEqual(out.loc[(1, "sequence_lstm"), "hours"], 0.5)
        self.assertEqual(out.loc[(2, "sequence_lstm"), "status"], "finished")
        self.assertEqual(out.loc[(2, "sequence_lstm"), "workers"], 4)
        self.assertAlmostEqual(out.loc[(2, "sequence_lstm"), "hours"], 2.0)


if __name__ == "__main__":
    unittest.main()

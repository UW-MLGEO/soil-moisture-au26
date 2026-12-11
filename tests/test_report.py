"""Evaluation strata and report tables on small synthetic inputs (scripts/evaluate/{evaluate,report}.py).
No data files."""

import importlib.util
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / "evaluate" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E, R = load("evaluate"), load("report")


class Strata(unittest.TestCase):
    def test_depth_bins_and_rootzone(self):
        """Probe centre depths bin to 0-3 / 4-6 / 7-10.5 cm (0 cm included); root-zone windows are the profile."""
        w = pd.DataFrame({"igbp_class": "GRA", "ai_60d": 0.4, "chirps_window_mm": 1.0, "start": pd.Timestamp("2020-07-01"),
                          "layer": ["surface"] * 5 + ["rootzone"], "depth_m": [0.0, 0.03, 0.05, 0.06, 0.10, np.nan]})
        self.assertEqual(list(E.strata_columns(w).depth), ["0-3 cm", "0-3 cm", "4-6 cm", "4-6 cm", "7-10.5 cm", "profile 0-1 m"])


class FakeRun:
    def __init__(self, scores):
        self.scores = scores


class ReportTables(unittest.TestCase):
    def scores(self, shift=0.0):
        rows = []
        for c in range(4):
            for w in range(2):
                for model, v in (("climatology", 0.10), ("boosting", 0.08)):
                    rows.append({"model": model, "window_id": f"c{c}w{w}", "cell_id": f"c{c}", "product": "nldas",
                                 "layer": "surface", "fold": f"cv_{c % 2 + 1}", "traj_rmse": v + (shift if model == "boosting" else 0)})
        return pd.DataFrame(rows)

    def test_input_change_pairs_datasets_present_in_both(self):
        """Current minus previous-input RMSE per dataset and model on shared windows; datasets in only one set
        and models missing from a run are skipped; skill uses the current run's climatology on the same cells."""
        prev = {("nldas", "surface"): FakeRun(self.scores(0.01)), ("l4", "surface"): FakeRun(self.scores())}
        cur = {("nldas", "surface"): FakeRun(self.scores())}
        t = R.input_change_comparison(prev, cur, ["boosting", "sequence_lstm"], n_boot=50)
        self.assertEqual(list(zip(t.dataset, t.model)), [(R.DATASET_LABEL[("nldas", "surface")], "boosting")])
        self.assertAlmostEqual(t.delta_current_minus_previous.iat[0], -0.01)
        self.assertAlmostEqual(t.skill_previous.iat[0], 1 - 0.09 / 0.10)
        self.assertAlmostEqual(t.skill_current.iat[0], 0.2)
        self.assertLessEqual(t.ci_lo.iat[0], t.delta_current_minus_previous.iat[0])

    def test_input_change_uses_only_windows_still_scored(self):
        """The earlier run also scored cell c3's windows (a series dropped since, as COSMOS and PBO_H2O surface
        series were): they are left out, so 3 cells are compared; names set the column suffixes."""
        old = self.scores(0.01)
        cur = self.scores()
        cur = cur[cur.cell_id != "c3"]
        t = R.input_change_comparison({("nldas", "surface"): FakeRun(old)}, {("nldas", "surface"): FakeRun(cur)},
                                      ["boosting"], n_boot=50, names=("depth", "current"))
        self.assertEqual(t.cells.iat[0], 3)
        self.assertEqual(t.windows.iat[0], 6)
        self.assertAlmostEqual(t.delta_current_minus_depth.iat[0], -0.01)
        self.assertIn("skill_depth", t)

    def test_covariate_comparison_within_run(self):
        """Boosting minus boosting without covariates in the same run (0.08 - 0.11 = -0.03); a run without the
        no-covariate model gives no row."""
        s = self.scores()
        nc = s[s.model == "boosting"].assign(model="boosting_no_covariates", traj_rmse=0.11)
        t = R.covariate_comparison({("nldas", "surface"): FakeRun(pd.concat([s, nc], ignore_index=True)),
                                    ("l4", "surface"): FakeRun(s.assign(product="l4"))}, "CV", n_boot=50)
        self.assertEqual(len(t), 1)
        self.assertAlmostEqual(t.delta_boosting_minus_no_covariates.iat[0], -0.03)
        self.assertAlmostEqual(t.skill_no_covariates.iat[0], 1 - 0.11 / 0.10)
        self.assertEqual(t.split.iat[0], "CV")

    def test_layer_comparison_pairs_each_layer(self):
        """Separate minus joint RMSE per layer on shared windows: the joint run holds both layers, each separate
        run one; skill uses the joint run's climatology on the same cells (1 - 0.08 / 0.10 = 0.2 when joint)."""
        surf, rz = self.scores(), self.scores().assign(layer="rootzone", window_id=lambda d: d.window_id + "rz")
        joint = FakeRun(pd.concat([surf, rz], ignore_index=True))
        sep = {"surface": FakeRun(self.scores(0.01)), "rootzone": FakeRun(rz.assign(traj_rmse=rz.traj_rmse - 0.02))}
        t = R.layer_comparison(joint, sep, ["boosting", "sequence_lstm"], n_boot=50).set_index("layer")
        self.assertEqual(sorted(t.index), ["rootzone", "surface"])             # absent models are skipped
        self.assertAlmostEqual(t.at["surface", "delta_separate_minus_joint"], 0.01)
        self.assertAlmostEqual(t.at["rootzone", "delta_separate_minus_joint"], -0.02)
        self.assertAlmostEqual(t.at["surface", "skill_vs_climatology_joint"], 0.2)
        self.assertAlmostEqual(t.at["surface", "skill_vs_climatology_separate"], 1 - 0.09 / 0.10)
        self.assertEqual(t.at["surface", "cells"], 4)

    def test_per_fold_skill(self):
        """Skill vs climatology per fold from cell-mean RMSE: 1 - 0.08 / 0.10 = 0.2 in each fold."""
        f = R.per_fold({("nldas", "surface"): FakeRun(self.scores())})
        b = f[f.model == "boosting"]
        self.assertEqual(sorted(b.fold), ["cv_1", "cv_2"])
        np.testing.assert_allclose(b.skill_vs_climatology, 0.2)

    def test_best_overall_model_averages_datasets(self):
        """The learned model with the highest dataset-mean skill wins over a per-dataset winner; models missing a
        dataset and baselines are not candidates."""
        rows = [("A", "boosting", 0.30), ("B", "boosting", 0.00), ("A", "sequence_lstm", 0.20), ("B", "sequence_lstm", 0.20),
                ("A", "parametric_end_to_end", 0.90), ("A", "global_rescale_t", 0.95), ("B", "global_rescale_t", 0.95),
                ("A", "climatology", np.nan), ("B", "climatology", np.nan)]
        t = pd.DataFrame(rows, columns=["dataset", "model", "skill_vs_climatology"])
        model, skill = R.best_overall_model(t)
        self.assertEqual(model, "sequence_lstm")               # 0.20 vs boosting 0.15; end-to-end lacks B
        self.assertAlmostEqual(skill, 0.20)
        with self.assertRaises(ValueError):                     # no learned model scored on both datasets
            R.best_overall_model(t[~t.model.isin(["boosting", "sequence_lstm"])])

    def ex_scores(self, n=100):
        """n eligible windows (uncorrected RMSE 0.01 * k, station s<k>, 10 scored days) plus one short window
        (5 days, highest RMSE) and boosting rows, which are ignored."""
        d = pd.DataFrame({"window_id": [f"w{k:03d}" for k in range(1, n + 1)], "station_id": [f"s{k}" for k in range(1, n + 1)],
                          "cell_id": [f"c{k}" for k in range(1, n + 1)], "n_scored": 10, "traj_rmse": 0.01 * np.arange(1, n + 1)})
        d = pd.concat([d, pd.DataFrame([{"window_id": "short", "station_id": "sx", "cell_id": "cx", "n_scored": 5,
                                         "traj_rmse": 9.0}])], ignore_index=True)
        d = d.assign(model="uncorrected", product="nldas", layer="surface")
        return pd.concat([d, d.assign(model="boosting", traj_rmse=9.0)], ignore_index=True)

    def test_example_windows_one_per_error_band(self):
        """100 eligible windows: one pick from ranks 1-5, one from ranks 48-52 (median band) and one from 96-100;
        the short window never counts; percentiles are rank / 100; picks are reproducible with the seed and
        differ by dataset (seeded per dataset)."""
        p = R.select_example_windows(self.ex_scores(), min_days=8)
        self.assertEqual(list(p.group), R.EXAMPLE_GROUPS)
        ranks = (p.percentile * 100).round().astype(int).tolist()
        self.assertTrue(1 <= ranks[0] <= 5 and 48 <= ranks[1] <= 52 and 96 <= ranks[2] <= 100, ranks)
        self.assertNotIn("short", set(p.window_id))
        self.assertTrue((p.model == "uncorrected").all())
        pd.testing.assert_frame_equal(p, R.select_example_windows(self.ex_scores(), min_days=8))
        s = self.ex_scores()
        two = pd.concat([s, s.assign(layer="rootzone")], ignore_index=True)
        q = R.select_example_windows(two, min_days=8)
        self.assertEqual(q.groupby("layer").size().to_dict(), {"rootzone": 3, "surface": 3})

    def test_example_windows_distinct_stations_and_empty_band(self):
        """A station already picked is not drawn again (all windows at one station: only the first band gets a
        window). 20 eligible windows: each band holds exactly one (percentiles 0.05, 0.50, 1.00). 3 windows
        (percentiles 1/3, 2/3, 1): the lowest and median bands are empty and give no pick."""
        one = self.ex_scores().assign(station_id="s1")
        self.assertEqual(len(R.select_example_windows(one, min_days=8)), 1)
        p = R.select_example_windows(self.ex_scores(n=20), min_days=8)
        self.assertEqual(list(p.window_id), ["w001", "w010", "w020"])
        p = R.select_example_windows(self.ex_scores(n=3), min_days=8)
        self.assertEqual(list(p.group), ["highest 5%"])
        self.assertEqual(list(p.window_id), ["w003"])

    def test_final_test_runs_are_refused(self):
        """The report refuses a final_test run directory (held-out regions are reported separately)."""
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            Path(d, "manifest.json").write_text(json.dumps({"mode": "final_test"}))
            with self.assertRaises(SystemExit):
                R.Run(Path(d))


if __name__ == "__main__":
    unittest.main()

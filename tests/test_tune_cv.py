"""scripts/models/tune_cv.py and the train.py options it uses (--folds, --grid), on the small synthetic windows
of test_train_script (12 stations, 3 CV folds; no data files or downloads).

- Grid-edge rule: a value at the low or high edge in >= 60% of folds is an edge (>= 80% for two-value grids, so a
  3-2 split of 5 folds is not); interior choices and non-numeric grids are never edges; the extension is one
  geometric step past the edge, rounded to 1-2-3-5 x 10^k for real values and to an integer (with a floor) for
  integer values, and is None when it cannot extend.
- train.py --folds: running each fold alone gives the same predictions as one full run (other folds still train).
- train.py --grid: replaces the config grid, the tuning rows use it, and the manifest records it; a model not in
  --models or without a grid is refused.
- The driver: the merged run equals a full train.py run (predictions, chosen params of every fold); each tuned
  model runs in its own call and is saved when it finishes; a second run of the same command reruns nothing, and a
  run with a model added reruns only that model (resume); grid_edges.json is written; extended grids reach every
  fold part.
"""

import importlib.util
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

import pandas as pd

from test_train_script import train, windows_dir

DRIVER = Path(__file__).resolve().parents[1] / "scripts" / "models" / "tune_cv.py"
spec = importlib.util.spec_from_file_location("tune_cv", DRIVER)
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def drive(*args):
    argv = sys.argv
    sys.argv = [str(DRIVER), *map(str, args)]
    try:
        runpy.run_path(str(DRIVER), run_name="__main__")
    finally:
        sys.argv = argv


def sort(p):
    return p.sort_values(["model", "window_id", "t"]).reset_index(drop=True)


class EdgeRule(unittest.TestCase):
    def test_edges(self):
        g = {"lr": [0.01, 0.02, 0.05, 0.1], "leaf": [15, 31], "kind": ["a", "b"]}
        pick = lambda lrs, leaves: {f"cv_{i}": {"lr": l, "leaf": f, "kind": "a"} for i, (l, f) in enumerate(zip(lrs, leaves))}
        self.assertEqual(D.edges(pick([0.1, 0.1, 0.1, 0.05, 0.02], [15, 31, 15, 31, 31]), g), {"lr": "high"})
        self.assertEqual(D.edges(pick([0.01, 0.01, 0.01, 0.1, 0.1], [31, 31, 31, 31, 15]), g),
                         {"lr": "low", "leaf": "high"})
        self.assertEqual(D.edges(pick([0.02, 0.05, 0.02, 0.05, 0.1], [31, 31, 31, 15, 15]), g), {})  # 3-2 split
        self.assertEqual(D.edges({}, g), {})

    def test_extend(self):
        self.assertEqual(D.extend([0.01, 0.02, 0.05, 0.1], "low"), 0.005)
        self.assertEqual(D.extend([0.01, 0.02, 0.05, 0.1], "high"), 0.2)
        self.assertEqual(D.extend([0.001, 0.003, 0.01], "high"), 0.03)
        self.assertEqual(D.extend([0.0003, 0.001, 0.003], "low"), 0.0001)
        self.assertEqual(D.extend([32, 64], "high"), 128)
        self.assertEqual(D.extend([80, 160], "high"), 320)
        self.assertEqual(D.extend([15, 31], "low", "max_leaf_nodes"), 7)
        self.assertIsNone(D.extend([2, 3], "low", "max_leaf_nodes"))   # below the floor of 2
        self.assertIsNone(D.extend(["a", "b"], "high"))
        self.assertIsNone(D.extend([5], "high"))


    def test_rounds_are_counted_per_model(self):
        """next_round: a model already extended max_rounds times gets no more rounds, a model added later (no
        rounds yet) is extended, and a raised limit lets the first model extend again."""
        g = {"lr": [0.01, 0.1]}
        state = {"grids": {"old": g}, "rounds": [{"round": 1, "edges": {}, "grids": {"old": g}},
                                                  {"round": 2, "edges": {}, "grids": {"old": g}}]}
        chosen = {m: {f"cv_{i}": {"lr": 0.1} for i in range(5)} for m in ("old", "new")}
        state["grids"]["new"] = g   # as left before its first round (no config file for these names)
        found, new = D.next_round(state, ["old", "new"], chosen, 2)
        self.assertEqual((found, new), ({"new": {"lr": "high"}}, {"new": {"lr": [0.01, 0.1, 1.0]}}))
        found, new = D.next_round(state, ["old", "new"], chosen, 3)
        self.assertEqual(set(new), {"old", "new"})
        self.assertEqual(D.next_round(state, ["old"], {"old": {}}, 3), ({}, {}))   # no chosen params, no edge
        self.assertEqual(D.rounds_used(state, "old"), 2)
        self.assertEqual(D.rounds_used(state, "new"), 0)


class KnownScores(unittest.TestCase):
    """GridSearch(known=...): already-scored combinations are reused, not refitted, and the results equal a full
    rescoring (inner splits are seeded)."""
    def test_reuse_equals_rescoring(self):
        from sm_drydown.models.tuning import GridSearch, combo_key
        import numpy as np
        fits = []

        class Mean:
            def __init__(self, prm):
                self.prm = prm
                fits.append(prm["a"])

            def fit(self, d):
                self.m = float((d.probe_ds * d.day_weight).sum() / d.day_weight.sum()) * self.prm["a"]
                return self

            def predict(self, d):
                return np.full(len(d), self.m)

        rng = np.random.default_rng(0)
        d = pd.DataFrame({"station_id": [f"S{i % 9}" for i in range(180)], "t": 1 + np.arange(180) % 5,
                          "probe_ds": rng.normal(size=180), "day_weight": 1.0})
        split = lambda tr: [((tr.station_id.str[1:].astype(int) % 3) != i).to_numpy() for i in range(3)]
        splitter = lambda tr: [(m, ~m) for m in split(tr)]
        full = GridSearch(Mean, {}, {"a": [0.5, 1.0, 2.0]}, splitter).fit(d)
        known = {combo_key({"a": a}): m for a, m in zip(full.results.a, full.results.inner_mse) if a != 2.0}
        fits.clear()
        part = GridSearch(Mean, {}, {"a": [0.5, 1.0, 2.0, 4.0]}, splitter, known=known).fit(d)
        best = part.best_params["a"]
        # new combinations: one fit per inner split (3); old ones: none, except the final refit of the best
        for a in (0.5, 1.0, 2.0, 4.0):
            self.assertEqual(fits.count(a), (3 if a in (2.0, 4.0) else 0) + (a == best))
        both = part.results.set_index("a").inner_mse
        for a, m in zip(full.results.a, full.results.inner_mse):
            self.assertAlmostEqual(both[a], m, places=12)
        self.assertEqual(part.results.cached.tolist(), [True, True, False, False])


class Driver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.w, self.split = windows_dir(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def base(self, out, *models):
        return ["--windows-dir", self.w, "--mode", "cv", "--split", self.split, "--layers", "surface",
                "--out-dir", out, "--models", *models]

    def test_folds_alone_equal_a_full_run(self):
        full, parts = self.root / "full", []
        train(*self.base(full, "uncorrected", "global_rescale"))
        for k in (1, 2, 3):
            parts.append(self.root / f"f{k}")
            train(*self.base(parts[-1], "uncorrected", "global_rescale"), "--folds", k)
            self.assertEqual(json.loads((parts[-1] / "manifest.json").read_text())["folds_run"], [k])
        joined = pd.concat([pd.read_parquet(p / "predictions.parquet") for p in parts])
        pd.testing.assert_frame_equal(sort(joined), sort(pd.read_parquet(full / "predictions.parquet")))
        with self.assertRaises(SystemExit):
            train(*self.base(self.root / "bad", "uncorrected"), "--folds", 9)

    def test_grid_override(self):
        out = self.root / "g"
        grid = {"learning_rate": [0.05, 0.1], "max_leaf_nodes": [15], "min_samples_leaf": [20]}
        train(*self.base(out, "boosting"), "--grid", f"boosting={json.dumps(grid)}")
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(m["grid_overrides"], {"boosting": grid})
        self.assertEqual(m["models"]["boosting"]["grid"], grid)
        tun = pd.read_csv(out / "tuning.csv")
        self.assertEqual(sorted(tun.learning_rate.unique()), [0.05, 0.1])
        with self.assertRaises(SystemExit):
            train(*self.base(self.root / "x", "uncorrected"), "--grid", f"boosting={json.dumps(grid)}")
        with self.assertRaises(SystemExit):
            train(*self.base(self.root / "y", "uncorrected"), "--grid", 'uncorrected={"a": [1]}')

    def test_driver_matches_full_run_and_resumes(self):
        full, out = self.root / "full", self.root / "drv"
        train(*self.base(full, "uncorrected", "boosting"), "--jobs", "1")
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "boosting", "--cores", "3", "--rounds", "0")
        pd.testing.assert_frame_equal(sort(pd.read_parquet(out / "predictions.parquet")),
                                      sort(pd.read_parquet(full / "predictions.parquet")))
        m, f = json.loads((out / "manifest.json").read_text()), json.loads((full / "manifest.json").read_text())
        self.assertEqual(m["chosen_params"], f["chosen_params"])
        self.assertEqual(set(m["chosen_params"]["boosting"]), {"cv_1", "cv_2", "cv_3"})
        self.assertTrue((out / "grid_edges.json").exists())
        self.assertEqual(len(list((out / "fitted").glob("boosting__*.pkl"))), 3)
        stamp = {p: p.stat().st_mtime for p in out.glob("parts/fold*/predictions.parquet")}
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "boosting", "--cores", "3", "--rounds", "0")
        self.assertEqual(stamp, {p: p.stat().st_mtime for p in out.glob("parts/fold*/predictions.parquet")})
        self.assertIn("fold 1: done", (out / "progress.log").read_text())
        # the untuned model and the tuned model ran as separate calls, each saved when it finished
        progress = (out / "progress.log").read_text()
        self.assertIn("fold 1: finished uncorrected", progress)
        self.assertIn("fold 1: finished boosting", progress)
        self.assertEqual((out / "parts" / "fold1" / "train.log").read_text().count("predictions for"), 2)

    def test_only_unfinished_models_rerun(self):
        """A fold part holding one finished model (as after a job killed during the next) reruns only the rest."""
        out = self.root / "partial"
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "--cores", "3", "--rounds", "0")
        stamp = (out / "parts" / "fold2" / "predictions.parquet").stat().st_mtime
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "global_rescale", "--cores", "3", "--rounds", "0")
        log = (out / "progress.log").read_text().split("start:")[-1]
        self.assertIn("fold 2: global_rescale (1 workers, update)", log)
        self.assertNotIn("fold 2: uncorrected", log)
        self.assertGreater((out / "parts" / "fold2" / "predictions.parquet").stat().st_mtime, stamp)
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(set(m["models"]), {"uncorrected", "global_rescale"})

    def test_extra_models_are_added(self):
        """--extra-models appends to --models (a repeated name runs once); the finished model is not rerun."""
        out = self.root / "extra"
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "--cores", "3", "--rounds", "0")
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "uncorrected", "--extra-models", "global_rescale", "uncorrected", "--cores", "3",
              "--rounds", "0")
        log = (out / "progress.log").read_text().split("start:")[-1]
        self.assertIn("models=['uncorrected', 'global_rescale']", log)
        self.assertNotIn("fold 1: uncorrected", log)
        self.assertEqual(set(json.loads((out / "manifest.json").read_text())["models"]),
                         {"uncorrected", "global_rescale"})

    def test_known_scores_match_a_full_rerun(self):
        """train.py --known-scores with an extended grid gives the same tuning scores, choices and predictions as
        rescoring the extended grid from scratch."""
        g1 = {"learning_rate": [0.05, 0.1], "max_leaf_nodes": [15], "min_samples_leaf": [20]}
        g2 = {"learning_rate": [0.05, 0.1, 0.2], "max_leaf_nodes": [15], "min_samples_leaf": [20]}
        a, b = self.root / "a", self.root / "b"
        train(*self.base(a, "boosting"), "--folds", 1, "--grid", f"boosting={json.dumps(g1)}")
        train(*self.base(a, "boosting"), "--folds", 1, "--update", "--grid", f"boosting={json.dumps(g2)}",
              "--known-scores", a / "tuning.csv")
        train(*self.base(b, "boosting"), "--folds", 1, "--grid", f"boosting={json.dumps(g2)}")
        ta, tb = pd.read_csv(a / "tuning.csv"), pd.read_csv(b / "tuning.csv")
        self.assertEqual(ta.cached.tolist(), [True, True, False])
        pd.testing.assert_series_equal(ta.inner_mse, tb.inner_mse, rtol=1e-9)
        self.assertEqual(json.loads((a / "manifest.json").read_text())["chosen_params"],
                         json.loads((b / "manifest.json").read_text())["chosen_params"])
        pd.testing.assert_frame_equal(sort(pd.read_parquet(a / "predictions.parquet")),
                                      sort(pd.read_parquet(b / "predictions.parquet")))
        with self.assertRaises(SystemExit):
            train(*self.base(self.root / "c", "boosting"), "--known-scores", a / "tuning.csv")

    def test_extended_grid_reaches_every_fold(self):
        out = self.root / "ext"
        grid = {"learning_rate": [0.05, 0.1], "max_leaf_nodes": [15], "min_samples_leaf": [20]}
        state = {"rule": "", "grids": {"boosting": grid}, "rounds": []}
        out.mkdir()
        (out / "grid_edges.json").write_text(json.dumps(state))   # as left by an interrupted round
        drive("--windows-dir", self.w, "--layers", "surface", "--split", self.split, "--out-dir", out,
              "--models", "boosting", "--cores", "3", "--rounds", "0")
        for k in (1, 2, 3):
            pm = json.loads((out / "parts" / f"fold{k}" / "manifest.json").read_text())
            self.assertEqual(pm["models"]["boosting"]["grid"], grid)
        self.assertTrue(D.part_done(out / "parts" / "fold1", "boosting", grid))
        self.assertFalse(D.part_done(out / "parts" / "fold1", "boosting", D.config_grid("boosting")))


if __name__ == "__main__":
    unittest.main()

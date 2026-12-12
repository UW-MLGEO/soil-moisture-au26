"""The test-region pass on a small synthetic windows directory (no data files or downloads): train.py --mode
final_test --fitted-from, then scripts/evaluate/evaluate.py and scripts/evaluate/interpret.py on that run.

- --fitted-from loads each model from a final_fit run (fitted/<model>__final_fit.pkl) and only predicts: the
  predictions cover exactly the test-region windows of the layer, equal the loaded model's own predictions (no
  refit), and the manifest records the source run, that its seconds are predict times, and the code version.
- It is refused without --mode final_test, for a final_fit run of another layer (its training windows differ),
  and for a model with no fitted file; a final_test run without --confirm-final-test is refused too.
- evaluate.py on a final_test run adds the test_region stratum from the split file's roles (Southwest,
  Southeast, North), keeps the pooled "all" rows, and leaves train_cv stations out of the regions.
- interpret.py adds the climate_vegetation group (ai_clim with the vegetation inputs, shuffled together) next to
  the separate aridity and vegetation groups.
- scripts/evaluate/test_summary.py on the scored run: a section for the dataset with pooled and per-region
  counts, the pooled table, the RQ3 row of boosting against boosting without covariates and the importance
  table; a dataset with no final_test run is listed as not scored.
"""

import contextlib
import io
import json
from pathlib import Path
import pickle
import runpy
import shutil
import sys
import tempfile
import unittest

import pandas as pd

from sm_drydown.models import cv
from sm_drydown.prepare import features as F
from test_evaluate_script import evaluate
from test_train_script import train, windows_dir

INTERPRET = Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "interpret.py"
SUMMARY = INTERPRET.parent / "test_summary.py"
ROLES = {0: "test_region_southwest", 1: "test_region_southwest", 5: "test_region_southeast", 9: "test_region_north"}


def interpret(*args):
    argv = sys.argv
    sys.argv = [str(INTERPRET), *map(str, args)]
    try:
        runpy.run_path(str(INTERPRET), run_name="__main__")
    finally:
        sys.argv = argv


class FinalTestPass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.w, cls.split = windows_dir(root)
        windows = pd.read_parquet(cls.w / "windows.parquet")   # columns evaluate.py's strata need
        windows.assign(igbp_class="GRA", ai_60d=0.8, chirps_window_mm=5.0, depth_m=0.05).to_parquet(
            cls.w / "windows.parquet")
        pairs = pd.read_csv(cls.w / "pairs.csv").assign(probe_lo=0.1, probe_hi=0.4)   # for the τ fits
        pairs.to_csv(cls.w / "pairs.csv", index=False)
        f = pd.read_parquet(cls.w / "features.parquet")
        station = f.station_id.str[1:].astype(int)
        f["ai_clim"] = 0.3 + 0.05 * station
        f["weight"] = F.cell_weight(f).to_numpy()
        f.to_parquet(cls.w / "features.parquet")
        s = pd.read_csv(cls.split)
        idx = s.station_id.str[1:].astype(int)
        s["role"] = idx.map(ROLES).fillna("train_cv")
        s.loc[s.role != "train_cv", "fold"] = None
        s.to_csv(cls.split, index=False)
        cls.roles = s.set_index("station_id").role
        cls.fit = root / "final_fit"
        cls.models = ["uncorrected", "climatology", "boosting", "boosting_no_covariates"]
        train("--windows-dir", cls.w, "--mode", "final_fit", "--split", cls.split, "--out-dir", cls.fit,
              "--models", *cls.models, "--layers", "surface", "--grid",
              'boosting={"learning_rate": [0.05, 0.1], "max_leaf_nodes": [7], "min_samples_leaf": [20]}',
              "--grid", 'boosting_no_covariates={"learning_rate": [0.1], "max_leaf_nodes": [7], "min_samples_leaf": [20]}')
        cls.test = root / "final_test"
        train("--windows-dir", cls.w, "--mode", "final_test", "--confirm-final-test", "--split", cls.split,
              "--out-dir", cls.test, "--models", *cls.models, "--layers", "surface", "--fitted-from", cls.fit)
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_predicts_test_regions_with_the_loaded_models(self):
        pred = pd.read_parquet(self.test / "predictions.parquet")
        w = pd.read_parquet(self.w / "windows.parquet")
        w = w[(w.layer == "surface") & w.station_id.map(self.roles).str.startswith("test_region")]
        self.assertEqual(set(pred.window_id), set(w.window_id))
        self.assertEqual(set(pred.model), set(self.models))
        self.assertEqual(set(pred.fold), {"final_test"})
        with open(self.fit / "fitted" / "boosting__final_fit.pkl", "rb") as fh:
            model = pickle.load(fh)
        days = pd.read_parquet(self.w / "window_days.parquet")
        feats = pd.read_parquet(self.w / "features.parquet")
        dt = cv.day_table(days, feats[feats.window_id.isin(set(w.window_id))], None, None)
        dt = dt[dt.t >= 1].sort_values(["window_id", "t"])
        own = pd.Series(model.predict(dt), index=pd.MultiIndex.from_frame(dt[["window_id", "t"]]))
        got = pred[pred.model == "boosting"].set_index(["window_id", "t"]).ds_hat
        pd.testing.assert_series_equal(got.reindex(own.index), own, check_names=False)
        m = json.loads((self.test / "manifest.json").read_text())
        self.assertEqual((m["mode"], m["fitted_from"]), ("final_test", str(self.fit)))
        self.assertTrue(m["seconds_are"].startswith("predict only"))
        self.assertEqual(m["test_windows"], len(w))
        self.assertIn("commit", m["code"])
        self.assertEqual(m["chosen_params"]["boosting"]["final_test"],
                         json.loads((self.fit / "manifest.json").read_text())["chosen_params"]["boosting"]["final_fit"])

    def test_refusals(self):
        base = ["--windows-dir", self.w, "--split", self.split, "--models", "uncorrected"]
        cases = [
            ["--mode", "cv", "--layers", "surface", "--fitted-from", self.fit],                # not final_test
            ["--mode", "final_test", "--confirm-final-test", "--layers", "rootzone",          # another layer
             "--fitted-from", self.fit],
            ["--mode", "final_test", "--layers", "surface", "--fitted-from", self.fit],        # not confirmed
        ]
        for i, extra in enumerate(cases):
            out = self.root / f"refused{i}"
            with self.subTest(i=i), self.assertRaises(SystemExit):
                train(*base, *extra, "--out-dir", out)
            self.assertFalse((out / "manifest.json").exists())
        out = self.root / "refused_missing"
        with self.assertRaises(SystemExit):     # no fitted file for a model
            train("--windows-dir", self.w, "--split", self.split, "--mode", "final_test", "--confirm-final-test",
                  "--layers", "surface", "--fitted-from", self.fit, "--models", "global_rescale", "--out-dir", out)

    def test_evaluate_adds_test_regions(self):
        evaluate("--run-dir", self.test, "--n-boot", "20", "--no-tau")
        m = pd.read_csv(self.test / "metrics.csv")
        regions = {s for s in m.stratum.unique() if s.startswith("test_region=")}
        self.assertEqual(regions, {"test_region=Southwest", "test_region=Southeast", "test_region=North"})
        n = m[(m.model == "uncorrected") & (m.metric == "n_stations")].set_index("stratum").value
        self.assertEqual(n["all"], 4)
        self.assertEqual((n["test_region=Southwest"], n["test_region=Southeast"], n["test_region=North"]), (2, 1, 1))
        self.assertIn("test_region", json.loads((self.test / "metrics_manifest.json").read_text())["strata"])

    def test_interpret_adds_climate_vegetation(self):
        interpret("--run-dir", self.test, "--models", "boosting", "--n-repeats", "1")
        imp = pd.read_csv(self.test / "importance.csv")
        groups = imp.set_index("group").inputs
        self.assertIn("climate_vegetation", groups.index)
        cv_inputs = set(groups["climate_vegetation"].split(","))
        self.assertEqual(cv_inputs, {"ai_clim", *groups["vegetation"].split(",")})
        self.assertIn("aridity", groups.index)

    def test_summary_tables(self):
        root = self.root / "models"
        d = root / "2015-2025_nldas_rainwin10e2_final_test"
        shutil.copytree(self.test, d)
        evaluate("--run-dir", d, "--n-boot", "20", "--no-tau")
        interpret("--run-dir", d, "--models", "boosting", "--n-repeats", "1")
        buf, argv = io.StringIO(), sys.argv
        sys.argv = [str(SUMMARY), "--models-root", str(root)]
        try:
            with contextlib.redirect_stdout(buf):
                runpy.run_path(str(SUMMARY), run_name="__main__")
        finally:
            sys.argv = argv
        out = buf.getvalue()
        nldas = out.split("## NLDAS surface")[1].split("\n## ")[0]
        self.assertIn("| Pooled | 3 | 4 | 12 |", nldas)          # 3 product cells, 4 stations, 12 windows
        self.assertIn("| Southwest | 1 | 2 | 6 |", nldas)
        self.assertNotIn("| LSTM |", nldas)                      # models not in the run get no rows
        self.assertIn("| Boosting vs Boosting, no covariates |", nldas)
        self.assertIn("climate_vegetation", nldas)
        self.assertIn("## L4 surface\n\nnot scored yet", out)


if __name__ == "__main__":
    unittest.main()

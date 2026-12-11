"""scripts/models/tune_final.py on the small synthetic windows of test_train_script (no data files or downloads).

- best_and_edges: a parameter is at an edge when the best value is the grid's lowest or highest; single-value
  grids and interior values are not edges.
- valid: learning rates above 1, batch sizes above the inner training windows and missing extensions are invalid.
- The driver: the references and a tuned model run in their own parts and merge into one run dir with no
  predictions (fit only), the fitted models, the tuning rows of every round and a manifest carrying the rounds.
  Round 0 has no gain; a widening round extends the parameters at an edge, its grid holds the new value, and
  combinations scored before are reused (cached), so a round fits only new combinations. With min_gain above any
  possible gain the model stops after its first widening round. A second run of the same command reruns nothing.
- Two drivers on one run dir (CPU and GPU jobs): the later merge holds both drivers' finished models.
"""

import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import unittest

import pandas as pd

from test_train_script import windows_dir

DRIVER = Path(__file__).resolve().parents[1] / "scripts" / "models" / "tune_final.py"
sys.path.insert(0, str(DRIVER.parent))
import tune_final as TF  # noqa: E402


def run(*args):
    argv = sys.argv
    sys.argv = [str(DRIVER), *map(str, args)]
    try:
        runpy.run_path(str(DRIVER), run_name="__main__")
    finally:
        sys.argv = argv


class Rules(unittest.TestCase):
    def test_edges(self):
        grid = {"lr": [0.001, 0.003, 0.01], "hidden": [8, 16], "epochs": [5]}
        self.assertEqual(TF.best_and_edges(grid, {"lr": 0.001, "hidden": 16, "epochs": 5}),
                         {"lr": "low", "hidden": "high"})
        self.assertEqual(TF.best_and_edges(grid, {"lr": 0.003, "hidden": 8.0, "epochs": 5}), {"hidden": "low"})

    def test_valid(self):
        self.assertFalse(TF.valid("learning_rate", 2.0, 1000))
        self.assertFalse(TF.valid("lr", 3.0, 1000))
        self.assertFalse(TF.valid("batch_size", 4096, 1000))
        self.assertFalse(TF.valid("hidden", None, 1000))
        self.assertTrue(TF.valid("batch_size", 512, 1000))
        self.assertTrue(TF.valid("lr", 1e-5, 1000))


class Driver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        w, self.split = windows_dir(self.root)
        shutil.move(w, w.parent / "l4_rainwin10e2")   # the l4_rootzone dataset's windows folder name
        # the grid's low lr edge wins on this data or not: either way round 0 is followed by at most one more
        grids = {"grids": {"l4_rootzone": {"parametric_end_to_end": {"lr": [0.001, 0.003], "hidden": [8],
                                                                     "batch_size": [16]}}}}
        self.grids = self.root / "grids.json"
        self.grids.write_text(json.dumps(grids))
        self.out = self.root / "final"
        self.args = ["--dataset", "l4_rootzone", "--windows-root", self.root / "windows", "--split", self.split,
                     "--grids", self.grids, "--out-dir", self.out, "--cores", 2,
                     "--models", "climatology", "parametric_end_to_end", "--min-gain", 10, "--max-rounds", 3]

    def tearDown(self):
        self.tmp.cleanup()

    def test_rounds_merge_and_resume(self):
        run(*self.args)
        man = json.loads((self.out / "manifest.json").read_text())
        st = man["grid_edges"]["models"]["parametric_end_to_end"]
        self.assertEqual(st["status"], "done")
        r0 = st["rounds"][0]
        self.assertIsNone(r0["gain"])
        self.assertEqual(r0["grid"]["lr"], [0.001, 0.003])
        self.assertEqual(set(r0["edges"]), {"lr"})          # hidden and batch_size have one value: no edge
        new = r0["extend"]["lr"]
        self.assertIn(new, (0.0003, 0.01))
        self.assertEqual(len(st["rounds"]), 2)              # min_gain 10 (1000%): stop after the first widening
        self.assertIn(new, st["rounds"][1]["grid"]["lr"])
        self.assertIn("gain", st["stop"])
        tun = pd.read_csv(self.out / "tuning.csv")
        self.assertEqual(sorted(tun.lr.round(6)), sorted([0.001, 0.003, new]))
        part = pd.read_csv(self.out / "parts" / "parametric_end_to_end" / "tuning.csv")
        self.assertEqual(part.cached.sum(), 2)              # the round-0 combinations were reused
        self.assertEqual(len(pd.read_parquet(self.out / "predictions.parquet")), 0)
        self.assertEqual(sorted(f.name for f in (self.out / "fitted").iterdir()),
                         ["climatology__final_fit.pkl", "parametric_end_to_end__final_fit.pkl"])
        self.assertEqual(set(man["models"]), {"climatology", "parametric_end_to_end"})
        self.assertEqual(man["mode"], "final_fit")
        log = (self.out / "progress.log").read_text()
        run(*self.args)                                     # resume: nothing reruns
        later = (self.out / "progress.log").read_text()[len(log):]
        self.assertIn("parametric_end_to_end: already done", later)
        self.assertNotIn(": round", later)

    def test_two_drivers_share_a_run_dir(self):
        """A second driver with other models (the GPU job beside the CPU job) adds its part; its merge holds the
        first driver's finished models and its own, each with its rounds in grid_edges.json."""
        run(*self.args)
        g = json.loads(self.grids.read_text())
        g["grids"]["l4_rootzone"]["boosting"] = {"learning_rate": [0.05, 0.1], "max_leaf_nodes": [7],
                                                 "min_samples_leaf": [20]}
        self.grids.write_text(json.dumps(g))
        args = [x if x != "parametric_end_to_end" else "boosting" for x in self.args]
        args.remove("climatology")
        run(*args)
        man = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(set(man["models"]), {"climatology", "parametric_end_to_end", "boosting"})
        self.assertEqual(set(json.loads((self.out / "grid_edges.json").read_text())["models"]),
                         {"parametric_end_to_end", "boosting"})
        self.assertEqual(set(pd.read_csv(self.out / "tuning.csv").model), {"parametric_end_to_end", "boosting"})


if __name__ == "__main__":
    unittest.main()

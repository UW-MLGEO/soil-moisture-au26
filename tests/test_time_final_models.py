"""scripts/benchmark/time_final_models.py on a small synthetic windows directory (no data files or downloads).

- The chosen setting of a final_fit model is rebuilt, fitted on the train_cv windows and timed on the
  test-region windows: one row per model with the train and test window counts of the split, positive fit and
  predict times, the setting the final search chose, and predictions equal to the final model's (boosting refits
  deterministically, so max_abs_diff is 0).
- Rows are appended: a second call adds to the same CSV.
- A model without a search (a reference such as uncorrected) is refused: it has no setting to rebuild.
"""

import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

import pandas as pd
import torch

from test_train_script import train, windows_dir

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark" / "time_final_models.py"
ROLES = {0: "test_region_southwest", 1: "test_region_southwest", 5: "test_region_southeast", 9: "test_region_north"}


def time_models(*args):
    argv, threads = sys.argv, torch.get_num_threads()
    sys.argv = [str(SCRIPT), *map(str, args)]
    try:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    finally:
        sys.argv = argv
        torch.set_num_threads(threads)


class TimeFinalModels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.w, cls.split = windows_dir(root)
        s = pd.read_csv(cls.split)
        s["role"] = s.station_id.str[1:].astype(int).map(ROLES).fillna("train_cv")
        s.loc[s.role != "train_cv", "fold"] = None
        s.to_csv(cls.split, index=False)
        cls.fit = root / "final_fit"
        train("--windows-dir", cls.w, "--mode", "final_fit", "--split", cls.split, "--out-dir", cls.fit,
              "--models", "uncorrected", "boosting", "--layers", "surface", "--grid",
              'boosting={"learning_rate": [0.05, 0.1], "max_leaf_nodes": [7], "min_samples_leaf": [20]}')
        windows = pd.read_parquet(cls.w / "windows.parquet")
        windows = windows[windows.layer == "surface"]
        role = windows.station_id.map(s.set_index("station_id").role)
        cls.n_train = int((role == "train_cv").sum())
        cls.n_test = int(role.str.startswith("test_region").sum())
        cls.out = root / "times.csv"
        cls.base = ["--dataset", "l4_surface", "--windows-dir", cls.w, "--layers", "surface", "--split", cls.split,
                    "--run-dir", cls.fit, "--out", cls.out]
        time_models(*cls.base, "--models", "boosting")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_row(self):
        t = pd.read_csv(self.out)
        self.assertEqual(len(t), 1)
        r = t.iloc[0]
        self.assertEqual((r.dataset, r.model, r.device, r.threads), ("l4_surface", "boosting", "cpu", 1))
        self.assertEqual((r.train_windows, r.test_windows), (self.n_train, self.n_test))
        self.assertGreater(r.fit_seconds, 0)
        self.assertGreater(r.predict_seconds, 0)
        self.assertEqual(r.max_abs_diff, 0.0)
        chosen = json.loads((self.fit / "manifest.json").read_text())["chosen_params"]["boosting"]["final_fit"]
        params = json.loads(r.params)
        self.assertEqual({k: params[k] for k in chosen}, chosen)

    def test_append_and_refuse_untuned(self):
        out = Path(self.tmp.name) / "times2.csv"
        args = [a if a != self.out else out for a in self.base]
        time_models(*args, "--models", "boosting")
        time_models(*args, "--models", "boosting")
        self.assertEqual(len(pd.read_csv(out)), 2)
        with self.assertRaises(SystemExit):
            time_models(*args, "--models", "uncorrected")


if __name__ == "__main__":
    unittest.main()

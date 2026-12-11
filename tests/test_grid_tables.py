"""scripts/evaluate/grid_tables.py on a small synthetic run dir (no data files).

- fmt: integers print plainly, real values as m e k (3e-05 -> 3e-5, 0.01 -> 1e-2).
- run_cells: the values searched come from tuning.csv, including values added by a grid extension; values chosen
  in the manifest get their fold count in bold; an unresolved edge from grid_edges.json is named; parameters of
  other models in tuning.csv (NaN for this model) are left out; combinations per fold is the largest per-fold
  row count.
- The LSTM and end-to-end configs tune batch_size (added 2026-12-11).
"""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("grid_tables", ROOT / "scripts" / "evaluate" / "grid_tables.py")
gt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gt)


class GridTables(unittest.TestCase):
    def test_fmt(self):
        self.assertEqual([gt.fmt(v) for v in (3e-05, 0.01, 0.0003, 128, 256.0)], ["3e-5", "1e-2", "3e-4", "128", "256"])

    def test_run_cells(self):
        rows = [{"model": "m", "fold": f, "lr": lr, "hidden": 32.0, "inner_mse": 1.0}
                for f in ("cv_1", "cv_2") for lr in (1e-3, 3e-3, 1e-2)]  # 1e-2: an extension
        rows += [{"model": "other", "fold": "cv_1", "max_leaf_nodes": 15.0, "inner_mse": 1.0}]
        with tempfile.TemporaryDirectory() as d:
            run = Path(d)
            pd.DataFrame(rows).to_csv(run / "tuning.csv", index=False)
            (run / "manifest.json").write_text(json.dumps({"chosen_params": {"m": {
                "cv_1": {"lr": 0.01, "hidden": 32}, "cv_2": {"lr": 0.01, "hidden": 32}}}}))
            (run / "grid_edges.json").write_text(json.dumps({"unresolved": {"m": {"lr": "high"}}}))
            cells, combos, edges = gt.run_cells(run, "m")
        self.assertEqual(cells["lr"], "1e-3, 3e-3, **1e-2 (2)** — unresolved high edge")
        self.assertEqual(cells["hidden"], "**32 (2)**")
        self.assertNotIn("max_leaf_nodes", cells)
        self.assertEqual((combos, edges), (3, {"lr": "high"}))

    def test_batch_size_is_tuned(self):
        for n in ("sequence_lstm", "parametric_end_to_end"):
            c = json.loads((ROOT / "config" / "models" / f"{n}.json").read_text())
            self.assertIn(c["params"]["batch_size"], c["grid"]["batch_size"], n)


if __name__ == "__main__":
    unittest.main()

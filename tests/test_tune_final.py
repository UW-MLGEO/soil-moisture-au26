"""scripts/models/tune_final.py on the small synthetic windows of test_train_script (no data files or downloads).

- best_and_edges: a parameter is at an edge when the best value is the grid's lowest or highest; single-value
  grids and interior values are not edges.
- valid: learning rates above 1, batch sizes above the inner training windows and missing extensions are invalid.
- default_run_dir: the three datasets' final run dirs, with no layer suffix for NLDAS (shared with
  scripts/evaluate/learning_curves.py).
- The driver: the references and a tuned model run in their own parts and merge into one run dir with no
  predictions (fit only), the fitted models, the tuning rows of every round and a manifest carrying the rounds.
  Round 0 has no gain; a widening round extends the parameters at an edge, its grid holds the new value, and
  combinations scored before are reused (cached), so a round fits only new combinations. With min_gain above any
  possible gain the model stops after its first widening round. A second run of the same command reruns nothing.
- A round stopped part-way resumes from its score log: logged combinations are cached, the rest are fitted.
- floors / valid: the LSTMs' batch size is not widened below 64 (user, 2026-12-11); an unfinished round planned
  before the floor drops its values below it, and its gain is measured against the last finished round.
- scripts/evaluate/learning_curves.py on the final run, for an L4 layer and for NLDAS (no layer).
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


CURVES = DRIVER.parents[1] / "evaluate" / "learning_curves.py"


def curves(args):
    argv = sys.argv
    sys.argv = [str(CURVES), *map(str, args)]
    try:
        runpy.run_path(str(CURVES), run_name="__main__")
    finally:
        sys.argv = argv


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
        self.assertFalse(TF.valid("batch_size", 16, 1000, {"batch_size": 64}))   # below the floor
        self.assertTrue(TF.valid("batch_size", 64, 1000, {"batch_size": 64}))

    def test_floors(self):
        """The LSTM configs (sequence family) may not widen batch_size below 64; other models have no floor."""
        for m in ("sequence_lstm", "sequence_lstm_no_covariates"):
            self.assertEqual(TF.floors(m), {"batch_size": 64})
        for m in ("boosting", "parametric_end_to_end", "not_a_model"):
            self.assertEqual(TF.floors(m), {})

    def test_default_run_dirs(self):
        """Each dataset's final run dir; NLDAS has no layer (learning_curves.py once indexed layers[0] here)."""
        names = {d: TF.default_run_dir(*TF.tune_cv.DATASETS[d][:2]).name for d in TF.tune_cv.DATASETS}
        self.assertEqual(names, {"nldas_surface": "2015-2025_nldas_rainwin10e2_final_fit",
                                 "l4_surface": "2015-2025_l4_rainwin10e2_final_fit_layer-surface",
                                 "l4_rootzone": "2015-2025_l4_rainwin10e2_final_fit_layer-rootzone"})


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

    def test_learning_curves_for_a_layer_and_for_nldas(self):
        """scripts/evaluate/learning_curves.py on the final run: per CV fold one row per epoch with finite losses.
        l4_rootzone keeps only root-zone windows; nldas_surface has no layer (None: every window kept; both bugs
        of the first Klone run were this case)."""
        from test_core_models import with_forcing
        run(*self.args)
        l4 = self.root / "windows" / "l4_rainwin10e2"
        days = pd.read_parquet(l4 / "window_days.parquet")
        with_forcing(days).to_parquet(l4 / "window_forcing.parquet")
        shutil.copytree(l4, l4.parent / "nldas_rainwin10e2")
        n_windows = {}
        for d in ("l4_rootzone", "nldas_surface"):
            curves(["--dataset", d, "--models", "parametric_end_to_end", "--run-dir", self.out,
                    "--windows-root", self.root / "windows", "--split", self.split])
            c = pd.read_csv(self.out / "learning_curves.csv")
            self.assertEqual(sorted(c.fold.unique()), ["cv_1", "cv_2", "cv_3"])
            self.assertTrue(c[["train_loss", "valid_loss"]].notna().all().all())
            n_windows[d] = int((c.train_windows + c.valid_windows).groupby(c.fold).first().iloc[0])
        all_windows = len(pd.read_parquet(l4 / "windows.parquet"))
        self.assertEqual(n_windows, {"l4_rootzone": all_windows // 2, "nldas_surface": all_windows})

    def test_interrupted_round_resumes_from_the_score_log(self):
        """A round stopped part-way leaves its finished combinations in parts/<model>/scores_<model>.csv: the rerun
        takes them as known (cached, with the logged score) and fits only the rest. Simulated by a log holding
        one round-0 combination with a marker score; the driver's own log then gains the other combination."""
        part = self.out / "parts" / "parametric_end_to_end"
        part.mkdir(parents=True)
        log = part / "scores_parametric_end_to_end.csv"
        log.write_text("model,fold,batch_size,hidden,lr,inner_mse,inner_splits,cached,fit_seconds,complete\n"
                       "parametric_end_to_end,final_fit,16,8,0.001,1e-09,3,False,1.0,1\n")
        run(*self.args)
        tun = pd.read_csv(part / "tuning.csv")
        hit = tun[tun.lr.round(6) == 0.001]
        self.assertTrue(hit.cached.all())
        self.assertEqual(float(hit.inner_mse.iloc[0]), 1e-09)
        logged = pd.read_csv(log)
        self.assertEqual(sorted(logged.lr.round(6)), sorted(tun.lr.round(6)))   # every combination fitted is logged
        self.assertEqual((logged.lr.round(6) == 0.001).sum(), 1)                 # the known one was not refitted

    def test_unfinished_round_resumes_and_drops_values_below_a_floor(self):
        """A round stopped part-way (rounds.json: last round without a best) whose grid holds values below a floor
        set later (the LSTM batch floor, 2026-12-11) reruns without them: the values are recorded as dropped, the
        gain is measured against the last finished round, and combinations already scored are reused."""
        from types import SimpleNamespace
        from unittest import mock
        run(*self.args)
        part = self.out / "parts" / "parametric_end_to_end"
        st = json.loads((part / "rounds.json").read_text())
        last = st["rounds"][-1]
        st["rounds"][-1] = {"round": last["round"], "started": last["started"],
                            "grid": {**last["grid"], "batch_size": [4, 16]}}
        st["status"] = "running"
        st.pop("stop"), st.pop("final")
        (part / "rounds.json").write_text(json.dumps(st))
        a = SimpleNamespace(windows_dir=self.root / "windows" / "l4_rainwin10e2", layers=["rootzone"],
                            split=self.split, device=None, compile=None, min_gain=10, max_rounds=3,
                            grids=json.loads(self.grids.read_text())["grids"]["l4_rootzone"])
        lines = []
        with mock.patch.dict(TF.FLOORS, {"parametric_end_to_end": {"batch_size": 16}}):
            TF.Driver(a, self.out, lines.append).model("parametric_end_to_end", 2)
        st = json.loads((part / "rounds.json").read_text())
        r = st["rounds"][-1]
        self.assertEqual(r["dropped_below_floor"], {"batch_size": [4]})
        self.assertEqual(r["grid"]["batch_size"], [16])
        self.assertAlmostEqual(r["gain"], (st["rounds"][0]["best_inner_mse"] - r["best_inner_mse"])
                               / st["rounds"][0]["best_inner_mse"])
        self.assertEqual(st["status"], "done")
        tun = pd.read_csv(part / "tuning.csv")
        self.assertEqual(set(tun.batch_size), {16})
        self.assertTrue(tun.cached.all())                   # every combination was scored before the stop
        self.assertTrue(any("dropped values below the floor" in x for x in lines))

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

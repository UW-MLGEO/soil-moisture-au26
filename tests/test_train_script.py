"""scripts/models/train.py end to end on a small synthetic windows directory (no data files or downloads).

Covers the two run options that change which outputs a run dir holds:
- --layers: only the named layer's windows are trained and scored, and the run dir gets a _layer-<name> suffix;
  a layer the windows do not have is refused; an input missing in every window of the layer is left out;
  windows with two layers and no --layers are refused (layer is not an input, so layers never share a model).
- --update: rerunning some models in an existing run dir replaces only their predictions, tuning rows and
  manifest entries; every other model's are kept, and a run with other inputs is refused.
- window-extent inputs (window_n_days, window_product_s_end) need product-selected windows, as the windows
  manifest records; otherwise the run is refused.
- --jobs: grid-search inner fits in worker processes give the same tuning scores and predictions as a serial
  run, and the manifest records the job count; each tuning row records its fit wall time.
- --mode final_fit: fits on every train_cv window of the layer, predicts nothing, and saves the fitted models,
  the tuning rows (batch size tuned for the end-to-end MLP) and a manifest with no test windows.
"""

import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

import pandas as pd

from test_pipeline import day_rows
from sm_drydown.prepare import features as F

TRAIN = Path(__file__).resolve().parents[1] / "scripts" / "models" / "train.py"


def windows_dir(root: Path) -> tuple[Path, Path]:
    """Surface and root-zone windows at 12 stations in 3 spatial blocks (far apart, so the CV buffer
    excludes nothing), with a split assignment putting them in 3 CV folds."""
    days, feats = day_rows(n_stations=12)
    rz_days = days.assign(window_id=days.window_id.str.replace(":surface", ":rootzone"))
    rz_feats = feats.assign(window_id=feats.window_id.str.replace(":surface", ":rootzone"),
                            series_id=feats.series_id.str.replace(":surface", ":rootzone"), layer="rootzone")
    days, feats = pd.concat([days, rz_days], ignore_index=True), pd.concat([feats, rz_feats], ignore_index=True)
    feats["weight"] = F.cell_weight(feats).to_numpy()
    station = feats.station_id.str[1:].astype(int)
    windows = feats[["window_id", "series_id", "product", "layer", "station_id", "start", "end", "n_days"]].assign(
        lat_deg=30 + 2 * station, lon_deg=-100.0)
    d = root / "windows" / "w"
    d.mkdir(parents=True)
    windows.to_parquet(d / "windows.parquet")
    days.to_parquet(d / "window_days.parquet")
    feats.to_parquet(d / "features.parquet")
    pd.DataFrame({"series_id": windows.series_id.unique()}).to_csv(d / "pairs.csv", index=False)
    stations = sorted(feats.station_id.unique(), key=lambda s: int(s[1:]))
    split = pd.DataFrame({"station_id": stations, "role": "train_cv",
                          "fold": [i % 3 + 1 for i in range(len(stations))],
                          "block_id": [f"B{i // 4}" for i in range(len(stations))]})
    split.to_csv(root / "split.csv", index=False)
    return d, root / "split.csv"


def train(*args):
    argv = sys.argv
    sys.argv = [str(TRAIN), *map(str, args)]
    try:
        runpy.run_path(str(TRAIN), run_name="__main__")
    finally:
        sys.argv = argv


class TrainScript(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.w, self.split = windows_dir(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def base(self, out, *models):
        return ["--windows-dir", self.w, "--mode", "cv", "--split", self.split, "--out-dir", out,
                "--models", *models]

    def test_two_layers_need_layers(self):
        """The windows hold surface and root zone: without --layers the run is refused and writes nothing."""
        out = self.root / "joint"
        with self.assertRaises(SystemExit):
            train(*self.base(out, "climatology"))
        self.assertFalse((out / "manifest.json").exists())

    def test_jobs_matches_serial(self):
        """--jobs 2 (inner fits in worker processes) reproduces the serial run's tuning and predictions for a
        tuned float64 model, through the script's own closures."""
        runs = {}
        for n in (1, 2):
            out = self.root / f"run_jobs{n}"
            train(*self.base(out, "parametric_end_to_end"), "--jobs", n, "--layers", "surface")
            runs[n] = out
            self.assertEqual(json.loads((out / "manifest.json").read_text())["jobs"], n)
        tun = {n: pd.read_csv(r / "tuning.csv") for n, r in runs.items()}
        self.assertTrue((tun[1].fit_seconds > 0).all())   # wall time per combination, the only column that differs
        pd.testing.assert_frame_equal(tun[2].drop(columns="fit_seconds"), tun[1].drop(columns="fit_seconds"))
        pd.testing.assert_frame_equal(pd.read_parquet(runs[2] / "predictions.parquet"),
                                      pd.read_parquet(runs[1] / "predictions.parquet"))

    def test_final_fit_predicts_nothing(self):
        """--mode final_fit tunes and fits on every train_cv window of the layer and writes no predictions: the
        fitted models (fold label final_fit), the tuning rows and a manifest with no test windows."""
        out = self.root / "final"
        train("--windows-dir", self.w, "--mode", "final_fit", "--split", self.split, "--out-dir", out,
              "--models", "climatology", "parametric_end_to_end", "--layers", "surface",
              "--grid", 'parametric_end_to_end={"lr": [0.001, 0.003], "hidden": [8], "batch_size": [16, 64]}')
        self.assertEqual(len(pd.read_parquet(out / "predictions.parquet")), 0)
        self.assertEqual(sorted(f.name for f in (out / "fitted").iterdir()),
                         ["climatology__final_fit.pkl", "parametric_end_to_end__final_fit.pkl"])
        m = json.loads((out / "manifest.json").read_text())
        n_surface = pd.read_parquet(self.w / "windows.parquet").layer.eq("surface").sum()
        self.assertEqual((m["mode"], m["test_windows"], m["train_windows"]), ("final_fit", 0, n_surface))
        tun = pd.read_csv(out / "tuning.csv")
        self.assertEqual(len(tun), 4)
        self.assertEqual(set(tun.batch_size), {16, 64})
        self.assertEqual(tun.chosen.sum(), 1)
        self.assertTrue((tun.fit_seconds > 0).all())
        self.assertEqual(set(m["chosen_params"]["parametric_end_to_end"]), {"final_fit"})

    def test_layers_trains_and_scores_one_layer(self):
        out = self.root / "run_surface"
        train(*self.base(out, "climatology"), "--layers", "surface")
        pred = pd.read_parquet(out / "predictions.parquet")
        self.assertTrue(pred.window_id.str.contains(":surface").all())
        self.assertEqual(json.loads((out / "manifest.json").read_text())["layers"], ["surface"])

    def test_input_missing_in_every_window_is_left_out(self):
        """ai_clim is missing in every root-zone window: a one-layer run leaves it out instead of failing."""
        f = pd.read_parquet(self.w / "features.parquet")
        f["ai_clim"] = f.layer.map({"surface": 0.4})
        f.to_parquet(self.w / "features.parquet")
        out = self.root / "run_rootzone"
        train(*self.base(out, "boosting"), "--no-tune", "--layers", "rootzone")
        self.assertEqual(json.loads((out / "manifest.json").read_text())["inputs_all_missing"], ["ai_clim"])
        self.assertEqual(pd.read_parquet(out / "predictions.parquet").ds_hat.isna().sum(), 0)
        with self.assertRaises(SystemExit):
            train(*self.base(self.root / "bad", "climatology"), "--layers", "deep")

    def test_window_extent_needs_product_selected_windows(self):
        """window_n_days and window_product_s_end are inputs only when the windows manifest says the product
        chose the windows (window.method product_decline): without a manifest, or with probe_decline, the run
        is refused and writes nothing; with product_decline boosting trains on them and the manifest records
        the method."""
        f = pd.read_parquet(self.w / "features.parquet")
        f["window_n_days"], f["window_product_s_end"] = f.n_days.astype(float), f.product_s0 - 0.1
        f.to_parquet(self.w / "features.parquet")
        for method in (None, "probe_decline"):
            if method:
                (self.w / "manifest.json").write_text(json.dumps({"protocol": {"window": {"method": method}}}))
            out = self.root / f"refused_{method}"
            with self.assertRaises(SystemExit):
                train(*self.base(out, "boosting"), "--no-tune", "--layers", "surface")
            self.assertFalse((out / "manifest.json").exists())
        (self.w / "manifest.json").write_text(json.dumps({"protocol": {"window": {"method": "product_decline"}}}))
        out = self.root / "product"
        train(*self.base(out, "boosting"), "--no-tune", "--layers", "surface")
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(m["window_method"], "product_decline")
        self.assertEqual(pd.read_parquet(out / "predictions.parquet").ds_hat.isna().sum(), 0)

    def test_update_replaces_only_the_rerun_models(self):
        out = self.root / "run"
        train(*self.base(out, "climatology", "uncorrected", "boosting"), "--no-tune", "--layers", "surface")
        before = pd.read_parquet(out / "predictions.parquet")
        train(*self.base(out, "uncorrected"), "--no-tune", "--update", "--layers", "surface")
        after = pd.read_parquet(out / "predictions.parquet")
        self.assertEqual(sorted(after.model.unique()), ["boosting", "climatology", "uncorrected"])
        key = ["model", "window_id", "t", "fold"]
        pd.testing.assert_frame_equal(before.sort_values(key).reset_index(drop=True),
                                      after.sort_values(key).reset_index(drop=True)[before.columns])
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(set(m["models"]), {"boosting", "climatology", "uncorrected"})
        self.assertEqual([u["models"] for u in m["updates"]], [["uncorrected"]])
        self.assertEqual(m["rows"], len(after))
        with self.assertRaises(SystemExit):                       # other inputs: rerun it whole
            train(*self.base(out, "uncorrected"), "--no-tune", "--update", "--layers", "rootzone")
        with self.assertRaises(SystemExit):                       # nothing to update
            train(*self.base(self.root / "none", "uncorrected"), "--update", "--layers", "surface")

    def test_update_of_a_run_fetched_from_another_machine(self):
        """A run whose manifest records the windows under another machine's data root (as one fetched from
        Hyak) can be updated here when that path resolves to the same local windows (paths.local_data_path);
        a recorded path that resolves elsewhere is still refused."""
        from unittest import mock
        from sm_drydown.utils import paths
        out = self.root / "fetched"
        train(*self.base(out, "uncorrected"), "--no-tune", "--layers", "surface")
        m = json.loads((out / "manifest.json").read_text())
        rel = self.w.relative_to(self.root)
        m["windows_dir"] = f"/gscratch/u/output/{rel}"
        m["features"] = f"/gscratch/u/output/{rel}/features.parquet"
        (out / "manifest.json").write_text(json.dumps(m))
        with mock.patch.object(paths, "DATA_ROOT", self.root):
            train(*self.base(out, "climatology"), "--no-tune", "--update", "--layers", "surface")
        self.assertEqual(set(json.loads((out / "manifest.json").read_text())["models"]), {"uncorrected", "climatology"})
        m = json.loads((out / "manifest.json").read_text())
        m["windows_dir"] = "/gscratch/u/output/windows/other"
        (out / "manifest.json").write_text(json.dumps(m))
        with mock.patch.object(paths, "DATA_ROOT", self.root), self.assertRaises(SystemExit):
            train(*self.base(out, "climatology"), "--no-tune", "--update", "--layers", "surface")


if __name__ == "__main__":
    unittest.main()

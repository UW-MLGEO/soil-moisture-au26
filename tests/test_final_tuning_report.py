"""scripts/evaluate/final_tuning_report.py on small synthetic run dirs (no data files or downloads).

Three final run dirs and three CV run dirs are written with one boosting model and one LSTM each:
- §1 lists the final setting and its inner MSE relative to boosting.
- §3 marks with * a round whose start-to-end interval spans a GPU stop (STOPS), and not one that does not.
- §5 (batch size) uses only the final grid of the current search: a better setting scored outside it (an epochs
  value the final path never added) does not appear there.
- §7 lists that better setting once even when its score is in both the current part and the superseded part
  (reused), and leaves out a better setting below the LSTM batch floor of 64.
- A superseded search of earlier inputs (its manifest's daily inputs differ from the current search's) is left out
  of §5 and §7, even with a far better score, and is listed in §6 with its own wall time, marked "earlier inputs";
  the superseded search of the same inputs (no manifest: inputs unknown) is listed there too.
- scripts/evaluate/learning_curve_figure.py: 2 x 3 panels (MLP, LSTM x three datasets), the two panels of a column
  share the y-axis, and the marked epoch is the minimum of the fold-mean held-out loss (here epoch 2, though one fold's
  own minimum is at epoch 3).
"""

import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "final_tuning_report.py"
DATASETS = {"nldas_surface": ("2015-2025_nldas_rainwin10e2_final_fit", "2015-2025_nldas_rainwin10e2_cv"),
            "l4_surface": ("2015-2025_l4_rainwin10e2_final_fit_layer-surface", "2015-2025_l4_rainwin10e2_cv_layer-surface"),
            "l4_rootzone": ("2015-2025_l4_rainwin10e2_final_fit_layer-rootzone",
                            "2015-2025_l4_rainwin10e2_cv_layer-rootzone")}
LSTM_GRID = {"lr": [1e-4, 1e-3], "hidden": [16], "epochs": [20, 40], "batch_size": [64, 256]}
LSTM_BEST = {"lr": 1e-3, "hidden": 16, "epochs": 40, "batch_size": 64}


def rnd(i, grid, best, mse, start, end, gain=None, edges=None):
    return {"round": i, "grid": grid, "best": best, "best_inner_mse": mse, "gain": gain, "edges": edges or {},
            "extend": {}, "started": start, "finished": end}


def write_runs(md: Path):
    for k, (final, cv) in DATASETS.items():
        run = md / final
        boost = {"learning_rate": 0.1, "max_leaf_nodes": 7, "min_samples_leaf": 500}
        models = {
            "boosting": {"status": "done", "stop": "round 0: no parameter at an edge with a valid next value",
                         "rounds": [rnd(0, {k2: [v] for k2, v in boost.items()}, boost, 0.02,
                                        "2026-12-11 18:00:00Z", "2026-12-11 18:05:00Z")]},
            # round 0 spans the 20:29Z stop (*), round 1 does not
            "sequence_lstm": {"status": "done", "device": "cuda", "stop": "round 1: gain 0.0000% <= 0.5%",
                              "rounds": [rnd(0, LSTM_GRID, LSTM_BEST, 0.019, "2026-12-11 19:00:00Z",
                                             "2026-12-11 21:00:00Z", edges={"batch_size": "low"}),
                                         rnd(1, LSTM_GRID, LSTM_BEST, 0.019, "2026-12-11 21:10:00Z",
                                             "2026-12-11 21:20:00Z", gain=0.0, edges={"batch_size": "low"})]}}
        chosen = {"boosting": {"final_fit": boost}, "sequence_lstm": {"final_fit": LSTM_BEST}}
        run.mkdir(parents=True)
        (run / "manifest.json").write_text(json.dumps({"grid_edges": {"models": models}, "chosen_params": chosen}))
        rows = [{"model": "sequence_lstm", "fold": f"cv_{f}", "epoch": e, "train_loss": 0.02 - e * 1e-4,
                 "valid_loss": 0.021 - e * 1e-4} for f in (1, 2) for e in (1, 2, 3)]
        pd.DataFrame(rows).to_csv(run / "learning_curves.csv", index=False)
        # the final grid's 8 combinations, the best at 0.019, plus a better setting outside it (epochs 10)
        tun = [{**dict(zip(LSTM_GRID, c)), "inner_mse": 0.019 if dict(zip(LSTM_GRID, c)) == LSTM_BEST else 0.0195}
               for c in pd.MultiIndex.from_product(list(LSTM_GRID.values()))]
        outside = {"lr": 1e-3, "hidden": 16, "epochs": 10, "batch_size": 64, "inner_mse": 0.0185}
        below = {"lr": 1e-3, "hidden": 16, "epochs": 40, "batch_size": 16, "inner_mse": 0.018}
        for part, extra in ((run / "parts" / "sequence_lstm", [outside]),
                            (run / "superseded" / "sequence_lstm_floor16", [outside, below])):
            part.mkdir(parents=True)
            t = pd.DataFrame(tun + extra).assign(model="sequence_lstm", fold="final_fit", inner_splits=3,
                                                 fit_seconds=12.0)
            t.to_csv(part / "tuning.csv", index=False)
        (run / "superseded" / "sequence_lstm_floor16" / "rounds.json").write_text(json.dumps(
            {"device": "cuda", "rounds": [rnd(0, LSTM_GRID, below, 0.018, "2026-12-11 19:00:00Z",
                                                "2026-12-11 21:00:00Z")]}))
        # a search of earlier inputs (daily rain): its far better in-grid score is another model's, not compared
        lstm = lambda day: {"models": {"sequence_lstm": {"groups": ["product"], "params": {"day_inputs": day}}}}
        (run / "parts" / "sequence_lstm" / "manifest.json").write_text(json.dumps(lstm(["product_s"])))
        early = run / "superseded" / "sequence_lstm_daily_forcing"
        early.mkdir(parents=True)
        (early / "manifest.json").write_text(json.dumps(lstm(["product_s", "day_rain_mm"])))
        pd.DataFrame([{**LSTM_BEST, "epochs": 20, "inner_mse": 0.015}]).assign(
            model="sequence_lstm", fold="final_fit", inner_splits=3, fit_seconds=12.0).to_csv(early / "tuning.csv", index=False)
        (early / "rounds.json").write_text(json.dumps(
            {"device": "cuda", "rounds": [rnd(0, LSTM_GRID, LSTM_BEST, 0.015, "2026-12-11 10:00:00Z",
                                                "2026-12-11 11:30:00Z")]}))
        (md / cv).mkdir(parents=True)
        (md / cv / "manifest.json").write_text(json.dumps({"chosen_params": {
            "boosting": {f"cv_{f}": boost for f in (1, 2)},
            "sequence_lstm": {f"cv_{f}": {"lr": 1e-4, "hidden": 16, "epochs": 40} for f in (1, 2)}}}))


def section(text: str, n: int) -> str:
    return text.split(f"## {n}.")[1].split("\n## ")[0]


class FinalTuningReport(unittest.TestCase):
    def test_report_on_synthetic_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_runs(Path(tmp))
            buf, argv = io.StringIO(), sys.argv
            sys.argv = [str(SCRIPT), "--models-dir", tmp]
            try:
                with contextlib.redirect_stdout(buf):
                    runpy.run_path(str(SCRIPT), run_name="__main__")
            finally:
                sys.argv = argv
        out = buf.getvalue()
        s1 = section(out, 1)
        self.assertIn("| LSTM | batch_size 64, epochs 40, hidden 16, lr 1e-3 | 0.019 | -5.0% |", s1)
        lstm_rounds = [r for r in section(out, 3).splitlines() if r.startswith("| LSTM |")]
        self.assertEqual([r.rstrip(" |").split("| ")[-1] for r in lstm_rounds][:2], ["120*", "10"])
        s5 = [r for r in section(out, 5).splitlines() if r.startswith("| NLDAS surface | LSTM | 64 |")]
        self.assertEqual(s5[0].split(" | ")[3], "0.019")          # the out-of-grid 0.0185 is not used
        s7 = [r for r in section(out, 7).splitlines() if r.startswith("| NLDAS surface |")]
        self.assertEqual(len(s7), 1)                               # once, though scored in both parts
        self.assertIn("epochs 10", s7[0])
        self.assertNotIn("batch_size 16", section(out, 7))         # below the floor
        self.assertNotIn("0.015", section(out, 5) + section(out, 7))   # the earlier-inputs search is not compared
        s6 = [r for r in section(out, 6).splitlines() if r.startswith("| NLDAS surface | LSTM (superseded")]
        self.assertEqual(sorted(r.split(" | ")[1] for r in s6),
                         ["LSTM (superseded: daily_forcing, earlier inputs)", "LSTM (superseded: floor16)"])
        self.assertIn("| 90 |", next(r for r in s6 if "daily_forcing" in r))


class LearningCurveFigure(unittest.TestCase):
    def test_panels_shared_y_and_marked_epoch(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import learning_curve_figure as LCF
        # fold-mean held-out loss: epoch 1 0.030, epoch 2 0.0225, epoch 3 0.023 -> lowest at epoch 2
        valid = {"cv_1": [0.03, 0.02, 0.025], "cv_2": [0.03, 0.025, 0.021]}
        rows = [{"model": m, "fold": f, "epoch": e + 1, "train_loss": 0.02, "valid_loss": v * scale}
                for m, scale in (("parametric_end_to_end", 1.0), ("sequence_lstm", 0.5))
                for f, vs in valid.items() for e, v in enumerate(vs)]
        curves = {lab: pd.DataFrame(rows) for lab, _ in LCF.DATASETS}
        fig = LCF.figure(curves)
        axes = fig.axes
        self.assertEqual(len(axes), 6)
        for j in range(3):   # row-major: axes[j] is the MLP panel, axes[3 + j] the LSTM panel of column j
            self.assertEqual(axes[j].get_ylim(), axes[3 + j].get_ylim())
        marker = [ln for ln in axes[0].get_lines() if ln.get_marker() == "o"][0]
        self.assertEqual(list(marker.get_xdata()), [2])
        self.assertIn("epoch 2", " ".join(t.get_text() for t in axes[0].texts))


if __name__ == "__main__":
    unittest.main()

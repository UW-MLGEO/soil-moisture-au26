"""Training and inference wall time of the fitted models of the tuned CV runs (CV only; the test regions are never
read).

    OMP_NUM_THREADS=1 pixi run python scripts/evaluate/time_models.py [--runs <run dir> ...] [--fit-fold 1] \
        [--out output/models/model_times.csv]

On one CPU thread (as each Klone grid worker ran), for each run:
- inference: every fitted model's predict() on its own fold's held-out windows (the day table built as
  scripts/evaluate/interpret.py builds it; input assembly not timed), median of 3 repeats, per fold;
- training: one refit of each learned model (boosting, boosting_no_covariates, parametric_end_to_end,
  sequence_lstm) with the settings its grid search chose, on --fit-fold's training set: the windows the other
  folds predicted, without the stations the CV buffer excludes (sm_drydown.models.cv.buffer_exclusions). This is
  the final fit only; the grid search fitted every combination on 3 inner folds first (tuning wall time:
  scripts/evaluate/cv_diagnostics.py).
Prerequisites: the tuned runs with fitted/ and predictions.parquet, and their windows. The machine should be idle
(record the load in the notes): timings on a busy machine run long.
"""

import argparse
import copy
import json
import os
from pathlib import Path
import pickle
import time

import numpy as np
import pandas as pd
import torch

from sm_drydown.evaluate import interpret as I
from sm_drydown.models import cv
from sm_drydown.prepare import features as F, windows as W
from sm_drydown.utils import paths

RUNS = ["2015-2025_nldas_rainwin10e2_cv", "2015-2025_l4_rainwin10e2_cv_layer-surface",
        "2015-2025_l4_rainwin10e2_cv_layer-rootzone"]
LEARNED = ["boosting", "boosting_no_covariates", "parametric_end_to_end", "sequence_lstm"]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--runs", nargs="+", type=Path, default=[Path("output/models") / r for r in RUNS])
    p.add_argument("--fit-fold", type=int, default=1)
    p.add_argument("--out", type=Path, default=Path("output/models/model_times.csv"))
    a = p.parse_args()
    torch.set_num_threads(1)
    rows = []
    for rd in a.runs:
        run = json.loads((rd / "manifest.json").read_text())
        wdir = paths.local_data_path(run["windows_dir"])
        days = pd.read_parquet(wdir / "window_days.parquet")
        legacy = F.rename_legacy if run.get("rain_input_names") == "rain" else (lambda df: df)
        feats = legacy(pd.read_parquet(paths.local_data_path(run["features"])))
        forcing = F.add_day_lags(legacy(pd.read_parquet(wdir / "window_forcing.parquet")))
        windows = pd.read_parquet(wdir / "windows.parquet")
        pred = pd.read_parquet(rd / "predictions.parquet", columns=["window_id", "model", "fold"]).drop_duplicates()
        fit_fold = f"cv_{a.fit_fold}"
        split = pd.read_csv(run.get("split") or "config/split_assignment.csv")
        sp = W.load_protocol(W.PROTOCOL)["split"]
        exclude = cv.buffer_exclusions(windows[["station_id", "lat_deg", "lon_deg"]], cv.cv_folds(split),
                                       sp["cv_buffer_km"]).get(fit_fold, set())
        for path in sorted((rd / "fitted").glob("*.pkl")):
            name, fold = path.stem.split("__", 1)
            cfg = run["models"].get(name)
            family = cfg.get("family") if isinstance(cfg, dict) else name
            if family in ("swi",) or name.startswith("site_"):
                continue
            with open(path, "rb") as fh:
                model = pickle.load(fh)
            ids = set(pred.window_id[(pred.model == name) & (pred.fold == fold)])
            test = cv.day_table(days, feats[feats.window_id.isin(ids)], None, forcing if family == "sequence" else None)
            reps = []
            for _ in range(3):
                t0 = time.perf_counter()
                model.predict(test)
                reps.append(time.perf_counter() - t0)
            rows.append({"run": rd.name, "model": name, "fold": fold, "what": "predict", "windows": len(ids),
                         "rows": len(test), "seconds": float(np.median(reps))})
            print(f"{rd.name} {name} {fold}: predict {np.median(reps):.3f} s ({len(ids)} windows)", flush=True)
            if fold == fit_fold and name in LEARNED:
                tr_ids = set(pred.window_id[(pred.model == name) & (pred.fold != fold)])
                tr_ids -= set(windows.window_id[windows.station_id.isin(exclude)])
                train = cv.day_table(days, feats[feats.window_id.isin(tr_ids)], None,
                                     forcing if family == "sequence" else None)
                m = copy.deepcopy(I.unwrap(model))
                t0 = time.perf_counter()
                m.fit(train)
                sec = time.perf_counter() - t0
                rows.append({"run": rd.name, "model": name, "fold": fold, "what": "fit (chosen settings)",
                             "windows": len(tr_ids), "rows": len(train), "seconds": sec,
                             "params": json.dumps({k: v for k, v in getattr(m, "params", {}).items()
                                                   if k not in ("day_inputs",)}, default=str)})
                print(f"{rd.name} {name} {fold}: fit {sec:.1f} s ({len(tr_ids)} windows)", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(a.out, index=False)
    print(f"wrote {a.out} (load average at the end: {os.getloadavg()[0]:.1f})")


if __name__ == "__main__":
    main()

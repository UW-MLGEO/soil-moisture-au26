"""Learning curves of the final neural models (decision D, 2026-12-11; docs/project_summary.md "Learning curves"):
the final setting of each model (chosen by scripts/models/tune_final.py on all train_cv stations) trained on each
of the 5 CV folds' training sets (the CV buffer excluded, as in train.py --mode cv), logging after every epoch the
loss on all training windows and on the held-out fold's windows: the training loss, day-weighted squared Δs error
with cell-equal weights (sm_drydown.models.neural fit(train, valid)). No test-region data.

    pixi run python scripts/evaluate/learning_curves.py --dataset l4_rootzone --models parametric_end_to_end
    pixi run -e cuda python scripts/evaluate/learning_curves.py --dataset l4_rootzone --models sequence_lstm \
        --device cuda

Reads the final run dir's manifest (output/models/2015-2025_<windows>_final_fit[_layer-*]/, chosen_params) and
writes learning_curves.csv there (model, fold, epoch, train_loss, valid_loss, train_windows, valid_windows,
params, device), replacing the rows of the models it runs. Folds run one after another, each fit on one thread
(or the GPU).
"""

import argparse
import json
from pathlib import Path
import sys

import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import tune_cv  # noqa: E402  (DATASETS)
import tune_final  # noqa: E402  (default_run_dir)

from sm_drydown.models import cv  # noqa: E402
from sm_drydown.models.neural import EndToEndParametric, SequenceModel  # noqa: E402
from sm_drydown.prepare import features as F, windows as W  # noqa: E402
from sm_drydown.utils import paths  # noqa: E402

FAMILIES = {"parametric_end_to_end": EndToEndParametric, "sequence": SequenceModel}


def load(windows_dir: Path, layers: list[str] | None, split_path: Path | None):
    """Day table (with daily forcing), folds and CV buffer of the train_cv windows, as train.py --mode cv.
    layers: keep only these layers' windows (L4); None keeps every window (NLDAS: one layer)."""
    windows = pd.read_parquet(windows_dir / "windows.parquet")
    if layers:
        windows = windows[windows.layer.isin(layers)].reset_index(drop=True)
    ids = set(windows.window_id)
    days = pd.read_parquet(windows_dir / "window_days.parquet")
    feats = F.rename_legacy(pd.read_parquet(windows_dir / "features.parquet"))
    feats = feats[feats.window_id.isin(ids)].reset_index(drop=True)
    feats = feats.drop(columns=[c for c in F.feature_columns(feats) if feats[c].isna().all()])
    forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(windows_dir / "window_forcing.parquet")))
    sp = W.load_protocol(W.PROTOCOL)["split"]
    split = pd.read_csv(split_path or paths.REPO / sp["assignment"])
    folds = cv.cv_folds(split)
    exclude = cv.buffer_exclusions(windows[["station_id", "lat_deg", "lon_deg"]], folds, sp["cv_buffer_km"])
    dt = cv.day_table(days[days.window_id.isin(ids)], feats, None, forcing)
    fold = dt.station_id.map(folds)
    return dt[fold.notna()].assign(fold=fold[fold.notna()]), feats, exclude


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--dataset", choices=sorted(tune_cv.DATASETS), required=True)
    a.add_argument("--models", nargs="+", default=["parametric_end_to_end", "sequence_lstm"])
    a.add_argument("--device", help="sequence models: train on this torch device (e.g. cuda)")
    a.add_argument("--run-dir", type=Path, help="default: the dataset's final run dir")
    a.add_argument("--windows-root", type=Path)
    a.add_argument("--split", type=Path)
    args = a.parse_args()
    name, layers, _ = tune_cv.DATASETS[args.dataset]
    windows_dir = (args.windows_root or paths.DATA_ROOT / "gridded_points" / "2015-2025" / "windows") / name
    run = args.run_dir or tune_final.default_run_dir(name, layers)
    chosen = json.loads((run / "manifest.json").read_text())["chosen_params"]
    missing = [m for m in args.models if m not in chosen]
    if missing:
        raise SystemExit(f"{missing}: no final setting in {run}/manifest.json")
    torch.set_num_threads(1)
    dt, feats, exclude = load(windows_dir, layers, args.split)
    rows = []
    for m in args.models:
        cfg = json.loads((paths.REPO / "config" / "models" / f"{m}.json").read_text())
        cls = FAMILIES[cfg["family"]]
        params = {**cfg["params"], **chosen[m]["final_fit"]}
        if args.device and cfg["family"] == "sequence":
            params["device"] = args.device
        cols = F.feature_columns(feats, tuple(g for g in cfg["groups"] if g in F.GROUPS))
        for f in sorted(dt.fold.unique()):
            train, valid = dt[dt.fold != f], dt[dt.fold == f]
            train = train[~train.station_id.isin(exclude.get(f, set()))]
            model = cls(cols, params).fit(train, valid)
            for c in model.curve:
                rows.append({"model": m, "fold": f, **c, "train_windows": train.window_id.nunique(),
                             "valid_windows": valid.window_id.nunique(), "params": json.dumps(chosen[m]["final_fit"]),
                             "device": params.get("device", "cpu")})
            print(f"{m} {f}: {len(model.curve)} epochs, last train {model.curve[-1]['train_loss']:.6g} "
                  f"valid {model.curve[-1]['valid_loss']:.6g}", flush=True)
    out = run / "learning_curves.csv"
    new = pd.DataFrame(rows)
    if out.exists():
        old = pd.read_csv(out)
        new = pd.concat([old[~old.model.isin(args.models)], new], ignore_index=True)
    new.to_csv(out, index=False)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

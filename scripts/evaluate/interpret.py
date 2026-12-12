"""Interpret one training run's fitted models on their own held-out rows.

    pixi run python scripts/evaluate/interpret.py --run-dir output/models/2015-2025_nldas_cv \
        [--models boosting parametric_two_stage_valid ...] [--n-repeats 3]

For each fitted model in <run-dir>/fitted/ (scripts/models/train.py), on the windows that model
predicted (its fold's held-out windows):
- boosting, parametric (two-stage and end-to-end) and sequence families: grouped permutation importance
  (sm_drydown.evaluate.interpret): the rise in cell-equal trajectory RMSE when each window-input group is
  shuffled across held-out windows (the sequence model's per-day inputs are not shuffled); the groups are
  sm_drydown.prepare.features.GROUPS plus climate_vegetation (aridity and vegetation together;
  sm_drydown.evaluate.interpret.IMPORTANCE_GROUPS);
- global_rescale(_t): the fitted coefficients; swi: the chosen T and gain, and every T's training MSE.
Runs on the test regions (final_test) are interpreted only after that run exists; nothing here
refits a model. Prerequisites: train.py for the run (manifest, fitted/, predictions.parquet, labels).

Outputs in --run-dir: importance.csv (model, fold, layer, group, inputs, base_rmse, rmse_rise, rmse_rise_sd,
relative_rise; shuffled within each layer), importance_summary.csv (mean and range over folds, per layer),
rescale_coefficients.csv, swi_choice.csv, interpret_manifest.json. (Predicted drydown parameters,
parameters.parquet and parameter_bins.csv, were removed on 2026-12-09.)
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import pickle

import pandas as pd

from sm_drydown.evaluate import interpret as I
from sm_drydown.models import cv
from sm_drydown.prepare import features as F
from sm_drydown.utils import paths


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--run-dir", required=True, type=Path)
    p.add_argument("--models", nargs="*", help="default: every fitted boosting, parametric and rescale model")
    p.add_argument("--n-repeats", type=int, default=3)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    run = json.loads((a.run_dir / "manifest.json").read_text())
    wdir = paths.local_data_path(run["windows_dir"])
    days = pd.read_parquet(wdir / "window_days.parquet")
    feats = pd.read_parquet(paths.local_data_path(run["features"]))
    # runs trained since 2026-12-10 use rain_* input names (train.py renames older tables); older runs, chirps_*
    legacy = F.rename_legacy if run.get("rain_input_names") == "rain" else (lambda df: df)
    feats = legacy(feats)
    pred = pd.read_parquet(a.run_dir / "predictions.parquet", columns=["window_id", "model", "fold"]).drop_duplicates()
    labels = {f: pd.read_parquet(path) for f in ("all", "valid") if (path := a.run_dir / f"labels_{f}.parquet").exists()}

    forcing_path = wdir / "window_forcing.parquet"
    forcing = legacy(pd.read_parquet(forcing_path)) if forcing_path.exists() else None
    imp, coefs, swi = [], [], []
    for path in sorted((a.run_dir / "fitted").glob("*.pkl")):
        name, fold = path.stem.split("__", 1)
        cfg = run["models"].get(name)
        family = cfg.get("family") if isinstance(cfg, dict) else name
        if a.models and name not in a.models:
            continue
        if family not in ("boosting", "parametric_two_stage", "parametric_end_to_end", "sequence", "swi",
                          "global_rescale", "global_rescale_t"):
            continue
        with open(path, "rb") as fh:
            model = pickle.load(fh)
        if family == "swi":
            swi.append(I.unwrap(model).results.assign(model=name, fold=fold,
                                                      chosen=lambda r: r.T_days == I.unwrap(model).T))
            continue
        if family.startswith("global_rescale"):
            coefs += [{"model": name, "fold": fold, **c} for c in I.rescale_coefficients(model)]
            continue
        ids = set(pred.window_id[(pred.model == name) & (pred.fold == fold)])
        lab = (labels.get(cfg.get("fits", "all")) if family == "parametric_two_stage" else
               labels.get("all") if family == "parametric_end_to_end" else None)
        test = cv.day_table(days, feats[feats.window_id.isin(ids)], lab if family == "parametric_two_stage" else None,
                            forcing if family == "sequence" else None)
        print(f"{name} {fold}: {test.window_id.nunique()} windows", flush=True)
        imp.append(I.permutation_importance_by_layer(model, test, a.n_repeats, a.seed, I.IMPORTANCE_GROUPS)
                   .assign(model=name, fold=fold))

    written = []
    if imp:
        imp = pd.concat(imp, ignore_index=True)
        imp.to_csv(a.run_dir / "importance.csv", index=False)
        summ = (imp.groupby(["layer", "model", "group"]).agg(rmse_rise=("rmse_rise", "mean"), rise_min=("rmse_rise", "min"),
                                                     rise_max=("rmse_rise", "max"), relative_rise=("relative_rise", "mean"),
                                                     folds=("fold", "nunique"))
                .reset_index().sort_values(["layer", "model", "rmse_rise"], ascending=[True, True, False]))
        summ.to_csv(a.run_dir / "importance_summary.csv", index=False)
        written += ["importance.csv", "importance_summary.csv"]
        print(summ.round(4).to_string(index=False))
    if coefs:
        pd.DataFrame(coefs).to_csv(a.run_dir / "rescale_coefficients.csv", index=False)
        written.append("rescale_coefficients.csv")
    if swi:
        pd.concat(swi, ignore_index=True).to_csv(a.run_dir / "swi_choice.csv", index=False)
        written.append("swi_choice.csv")
    (a.run_dir / "interpret_manifest.json").write_text(json.dumps({
        "run": str(a.run_dir), "models": a.models, "n_repeats": a.n_repeats, "seed": a.seed, "outputs": written,
        "created": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2))
    print(f"wrote {', '.join(written) or 'nothing'} in {a.run_dir}")


if __name__ == "__main__":
    main()

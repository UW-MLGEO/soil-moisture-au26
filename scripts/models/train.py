"""Predictions of the probe's normalized change Δs(t) for one product's windows, under the frozen split.

    # development: spatial-block CV over the train_cv stations (5 folds, 50 km training buffer)
    pixi run python scripts/models/train.py --windows-dir output/gridded_points/2015-2025/windows/nldas --mode cv

    # secondary check over time: train before 2024, test 2024-2025 at the same stations; needs windows
    # built with --norm-end 2023-12-31 (config split.temporal); the per-station oracle site_climatology is
    # allowed here only
    pixi run python scripts/models/train.py --windows-dir output/gridded_points/2015-2025/windows/nldas_norm20231231 \
        --mode temporal --models uncorrected climatology global_rescale_t boosting site_climatology

    # final models: tune and fit on all train_cv stations, no predictions (scripts/models/tune_final.py drives it)
    pixi run python scripts/models/train.py --windows-dir ... --mode final_fit
    # the held-out test regions, once, at the end (train on all train_cv windows, all years)
    pixi run python scripts/models/train.py --windows-dir ... --mode final_test --confirm-final-test
    # the same with the final models already fitted by --mode final_fit (no refit; their search is not repeated)
    pixi run python scripts/models/train.py --windows-dir ... --mode final_test --confirm-final-test \
        --fitted-from output/models/2015-2025_<windows>_final_fit[_layer-<layer>] --models ...

    # development dry runs only (not the project split; never report): --mode random --random-folds 5

    # sensitivity runs (off by default; each writes its own run dir with a _sens-<name> suffix):
    #   --sensitivity network_balanced   each network's windows carry equal total training weight
    #   --sensitivity no_snotel          SNOTEL windows left out of training and scoring

    common options: [--models persistence climatology uncorrected global_rescale global_rescale_t boosting ...]
        [--features <windows-dir>/features.parquet] [--split config/split_assignment.csv]
        [--prepared-dir output/drydown_q_prepared] [--no-tune] [--sensitivity ...] [--jobs 4]
        [--layers surface | rootzone] [--update] [--out-dir output/models/<extract>_<windows>_<mode>[_notune][_sens-<name>][_layer-<layer>]]

    # L4: one model per layer, as the protocol specifies (docs/project_summary.md). Windows with more than
    # one layer need --layers: layer is not an input (removed with probe depth on 2026-12-09).
    pixi run python scripts/models/train.py --windows-dir output/gridded_points/2015-2025/windows/l4 --mode cv --layers surface

    # rerun some models in an existing run dir, keeping every other model's outputs
    pixi run python scripts/models/train.py --windows-dir ... --mode cv --models boosting boosting_no_covariates --update

    # one outer fold only, with a replaced grid (scripts/models/tune_cv.py runs folds in parallel and merges them)
    pixi run python scripts/models/train.py --windows-dir ... --mode cv --folds 2 --out-dir <run>/parts/fold2 \
        --models boosting --grid 'boosting={"learning_rate": [0.005, 0.01, 0.02, 0.05, 0.1]}'

Models: the baselines and oracles in sm_drydown.models.baselines, and any config/models/<name>.json:
boosting, boosting_no_covariates (method 1), boosting_dayrain (boosting plus the day's rain on each daily row;
a variant under investigation since 2026-12-10, needs window_forcing.parquet), parametric_two_stage, parametric_two_stage_valid (2a),
parametric_end_to_end (2b), sequence_lstm (3) and the L4 root-zone exponential-filter baseline swi (score
it in the root-zone stratum). Dropped 2026-12-09: swi_unscaled. Removed from the codebase on 2026-12-10: CDF
matching (global_cdf, site_cdf) and the fitted-curve oracles site_curve and site_curve_all. The split is
config/split_assignment.csv (config split block, docs/project_summary.md P5 rule 2): station roles
train_cv (CV folds 1-5), test_region_* and buffer_excluded (never used). Training weights are
cell-equal (sm_drydown.prepare.features.cell_weight). Models whose config has a "grid" are tuned inside
every training set (sm_drydown.models.tuning.GridSearch: spatial-block inner folds; in the temporal check
the last 2 training years); --no-tune uses their base params; --jobs N scores the grid's inner fits in N
one-thread worker processes (default 1, serial; the LSTM gains nothing from threads, so with two runs at
once on 8 cores use --jobs 4 each). Prerequisites: scripts/prepare/build_windows.py
and scripts/prepare/build_features.py for the windows (window_forcing.parquet for sequence_lstm and swi);
for the two-stage parametric models, drydown-q's prepared
station_day (gridMET PET bounds the fitted k).

With --fitted-from, each model is loaded from <run>/fitted/<model>__final_fit.pkl and only predicts; the run
must be a final_fit run of the same windows, layers and training windows, and the manifest's "seconds" are then
predict times. Every manifest records the code version ("code": git commit and `git status --short`).

Outputs in --out-dir: predictions.parquet (window_id, t, model, fold, ds_hat; t >= 1), folds.csv
(station_id, fold as used), labels_<fits>.parquet (parametric runs), manifest.json (inputs, mode, model
configs, buffer exclusions per fold, chosen hyperparameters, row counts, wall time per model), tuning.csv
(every grid combination's inner score per model and fold), fitted/<model>__<fold>.pkl (the fitted models,
for scripts/evaluate/interpret.py).
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import pickle
import subprocess

import numpy as np
import pandas as pd

from sm_drydown.models import baselines as B, cv
from sm_drydown.models.boosting import StackedBoosting
from sm_drydown.models.neural import EndToEndParametric, SequenceModel
from sm_drydown.models.parametric import TwoStageParametric, probe_labels
from sm_drydown.models import tuning as T
from sm_drydown.models.swi import SWIBaseline
from sm_drydown.models.tuning import GridSearch
from sm_drydown.prepare import features as F, windows as W
from sm_drydown.utils import paths

MODEL_CONFIGS = paths.REPO / "config" / "models"
DEFAULT_MODELS = ["persistence", "climatology", "uncorrected", "global_rescale", "global_rescale_t",
                  "boosting"]


def station_pet(prepared: Path, stations, start, stop) -> pd.DataFrame:
    """Daily gridMET PET per station (mean over its sensors' rows), station_id, date, pet_mm."""
    sensors = pd.read_parquet(prepared / "sensors.parquet", columns=["sensor_id", "station_id"])
    sensors = sensors[sensors.station_id.isin(set(stations))]
    day = pd.read_parquet(prepared / "station_day.parquet", columns=["sensor_id", "date", "pet_mm"],
                          filters=[("date", ">=", start), ("date", "<=", stop),
                                   ("sensor_id", "in", list(sensors.sensor_id))])
    return day.merge(sensors, on="sensor_id").groupby(["station_id", "date"], as_index=False).pet_mm.mean()


SENSITIVITIES = ["network_balanced", "no_snotel"]


def code_version() -> dict:
    """The repository's git commit and `git status --short` lines (None where git is unavailable)."""
    def git(*args):
        try:
            return subprocess.run(["git", *args], cwd=paths.REPO, capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
    status = git("status", "--short")
    return {"commit": (git("rev-parse", "HEAD") or "").strip() or None,
            "status": None if status is None else status.splitlines()}


def factory(name: str, feats: pd.DataFrame, splitter=None, tune: bool = True, blocks: pd.Series | None = None,
            jobs: int = 1, grid: dict | None = None, known: dict | None = None, device: str | None = None,
            compile_mode: str | None = None, score_log: Path | None = None, tags: dict | None = None):
    """(zero-argument model factory, config or None). Configs with a grid are wrapped in GridSearch (jobs:
    its worker processes). blocks (station_id -> spatial block) go to the boosting family's grouped early
    stopping. grid: optional replacement of the config's grid (train.py --grid); the returned config
    carries the grid used. score_log, tags: GridSearch's score log (train.py --score-log-dir)."""
    if name in B.BASELINES:
        return B.BASELINES[name], None
    if name in B.ORACLES:
        return B.ORACLES[name], None
    cfg = json.loads((MODEL_CONFIGS / f"{name}.json").read_text())
    if grid is not None:
        if not cfg.get("grid"):
            raise SystemExit(f"--grid {name}: its config has no grid to replace")
        cfg["grid"] = {k: list(v) for k, v in grid.items()}
    if device and cfg["family"] == "sequence":   # train.py --device: the GPU loop of sm_drydown.models.neural
        cfg["params"] = {**cfg["params"], "device": device}
    if compile_mode and cfg["family"] == "sequence":   # train.py --compile (GPU loop only)
        cfg["params"] = {**cfg["params"], "compile": compile_mode}
    cols = F.feature_columns(feats, tuple(g for g in cfg["groups"] if g in F.GROUPS))
    families = {"boosting": StackedBoosting, "parametric_two_stage": TwoStageParametric,
                "parametric_end_to_end": EndToEndParametric, "sequence": SequenceModel, "swi": SWIBaseline}
    if cfg["family"] not in families:
        raise ValueError(f"{name}: unknown family {cfg['family']!r}")
    cls = families[cfg["family"]]
    if cfg["family"] == "boosting":
        cls = (lambda base, extra: lambda cols, prm: base(cols, prm, groups=blocks, day_inputs=extra))(
            cls, tuple(cfg.get("day_inputs", ())))
    if tune and cfg.get("grid") and splitter is not None:
        return (lambda: GridSearch(lambda prm: cls(cols, prm), cfg["params"], cfg["grid"], splitter, n_jobs=jobs,
                                   known=known, score_log=score_log, tags=tags)), cfg
    return (lambda: cls(cols, cfg["params"])), cfg


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--windows-dir", required=True, type=Path)
    p.add_argument("--features", type=Path)
    p.add_argument("--mode", choices=["cv", "temporal", "final_fit", "final_test", "random"], default="cv",
                   help="final_fit: tune and fit on all train_cv stations and predict nothing (the final models, "
                        "for review before any test scoring); final_test: the same, then score the test regions "
                        "(needs --confirm-final-test)")
    p.add_argument("--random-folds", type=int, default=5, help="--mode random only: k random station folds")
    p.add_argument("--confirm-final-test", action="store_true", help="required by --mode final_test")
    p.add_argument("--fitted-from", type=Path,
                   help="--mode final_test only: a --mode final_fit run dir; each model is loaded from its "
                        "fitted/<model>__final_fit.pkl and predicts the test regions without refitting")
    p.add_argument("--split", type=Path, help="default: the protocol's split.assignment")
    p.add_argument("--protocol", type=Path, default=W.PROTOCOL)
    p.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    p.add_argument("--prepared-dir", type=Path, default=paths.PREPARED)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--no-tune", action="store_true", help="use the configs' base params (no grid search)")
    p.add_argument("--jobs", type=int, default=1, help="worker processes for the grid search's inner fits "
                                                        "(one thread each; default 1, serial)")
    p.add_argument("--sensitivity", nargs="*", default=[], choices=SENSITIVITIES,
                   help="optional sensitivity runs (default none)")
    p.add_argument("--layers", nargs="+", help="train and score only these layers' windows (e.g. surface, or "
                                               "rootzone); the run dir gets a _layer-<names> suffix")
    p.add_argument("--update", action="store_true",
                   help="rerun only --models in an existing run dir: their predictions, tuning rows, fitted models "
                        "and manifest entries are replaced, every other model's are kept")
    p.add_argument("--grid", action="append", default=[], metavar="MODEL=JSON",
                   help='replace a model\'s config grid for this run, e.g. --grid \'boosting={"learning_rate": '
                        '[0.005, 0.01]}\' (repeatable; recorded in the manifest as grid_overrides and in the '
                        'model\'s config entry)')
    p.add_argument("--folds", nargs="+", type=int,
                   help="--mode cv only: run only these outer folds (e.g. 1 3); training sets still use every other "
                        "fold, so the predictions equal those of a full run (scripts/models/tune_cv.py runs the "
                        "folds in parallel this way and merges them)")
    p.add_argument("--device", help="sequence models only: train on this torch device (e.g. mps, cuda) with the "
                                    "GPU loop of sm_drydown.models.neural; equal to the CPU results to float32 "
                                    "rounding, not bitwise; recorded in the model's params")
    p.add_argument("--compile", help="with --device cuda: compile the sequence models' training loss in this "
                                     "torch.compile mode (e.g. reduce-overhead; sm_drydown.models.neural); recorded "
                                     "in the model's params")
    p.add_argument("--known-scores", type=Path, nargs="+",
                   help="with exactly one --folds value (or --mode final_fit): tuning.csv files or score logs "
                        "(--score-log-dir) from earlier runs of that fold (missing files are skipped); grid combinations "
                        "they scored are reused instead of refitted (same training set and inner splits; rows marked cached)")
    p.add_argument("--score-log-dir", type=Path,
                   help="with exactly one --folds value (or --mode final_fit): append each grid combination's inner "
                        "score to <dir>/scores_<model>.csv as soon as it is done (sm_drydown.models.tuning score log), "
                        "so a run stopped part-way can resume with --known-scores <dir>/scores_<model>.csv")
    p.add_argument("--out-dir", type=Path)
    a = p.parse_args()
    grids = {}
    for g in a.grid:
        name, _, spec = g.partition("=")
        if name not in a.models:
            raise SystemExit(f"--grid {name}: not in --models")
        grids[name] = json.loads(spec)
    if a.compile and not (a.device or "").startswith("cuda"):
        raise SystemExit("--compile needs --device cuda")
    if a.folds and a.mode != "cv":
        raise SystemExit("--folds: --mode cv only")
    if a.fitted_from and a.mode != "final_test":
        raise SystemExit("--fitted-from: --mode final_test only")
    known, label = {}, None
    if a.known_scores or a.score_log_dir:
        if a.mode == "final_fit":
            label = "final_fit"   # one search on all train_cv stations
        elif not a.folds or len(a.folds) != 1:
            raise SystemExit("--known-scores and --score-log-dir need exactly one --folds value (inner scores belong "
                             "to one outer fold), or --mode final_fit")
        else:
            label = f"cv_{a.folds[0]}"
        known = T.load_known(a.known_scores or [], label)
    if a.score_log_dir:
        a.score_log_dir.mkdir(parents=True, exist_ok=True)
    t0 = datetime.now().astimezone()

    windows = pd.read_parquet(a.windows_dir / "windows.parquet")
    days = pd.read_parquet(a.windows_dir / "window_days.parquet")
    pairs = pd.read_csv(a.windows_dir / "pairs.csv")
    feats = F.rename_legacy(pd.read_parquet(a.features or a.windows_dir / "features.parquet"))  # rain_* names
    if a.layers:
        unknown = set(a.layers) - set(windows.layer)
        if unknown:
            raise SystemExit(f"--layers {sorted(unknown)}: not in these windows ({sorted(set(windows.layer))})")
        windows = windows[windows.layer.isin(a.layers)].reset_index(drop=True)
        days = days[days.window_id.isin(set(windows.window_id))]
        feats = feats[feats.window_id.isin(set(windows.window_id))].reset_index(drop=True)
    if windows.layer.nunique() > 1:
        raise SystemExit(f"these windows hold layers {sorted(set(windows.layer))}: train one layer at a time "
                         "with --layers (layer is not a model input)")
    # window length and end are inputs only where the product chose the windows (the probe sets them otherwise)
    built = (json.loads((a.windows_dir / "manifest.json").read_text())
             if (a.windows_dir / "manifest.json").exists() else {})
    window_method = built.get("protocol", {}).get("window", {}).get("method", "probe_decline")
    extent = F.feature_columns(feats, (F.WINDOW_EXTENT,))
    if extent and window_method != "product_decline":
        raise SystemExit(f"{extent}: window-extent inputs need product-selected windows (these: {window_method})")
    # inputs missing in every window carry nothing and break tree binning
    empty = [c for c in F.feature_columns(feats) if feats[c].isna().all()]
    feats = feats.drop(columns=empty)
    if empty:
        print(f"inputs missing in every window, left out: {empty}")
    forcing_path = a.windows_dir / "window_forcing.parquet"
    forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(forcing_path))) if forcing_path.exists() else None
    if "no_snotel" in a.sensitivity:
        feats = feats[feats.network != "SNOTEL"].reset_index(drop=True)
    if "network_balanced" in a.sensitivity:
        feats["weight"] = F.network_balanced_weight(feats).to_numpy()
    product = windows["product"].iat[0]
    proto = W.load_protocol(a.protocol)
    sp = proto["split"]
    split = pd.read_csv(a.split or paths.REPO / sp["assignment"])
    role = windows.station_id.map(split.set_index("station_id").role)
    LABELLED = ("parametric_two_stage",)
    oracles = [m for m in a.models if m in B.ORACLES]
    if oracles and a.mode != "temporal":
        raise SystemExit(f"{oracles}: per-station oracles use the test station's own record; --mode temporal only")
    exclude, train_ids, test_ids, folds = {}, None, None, None
    splitter = (T.year_splits(2) if a.mode == "temporal" else
                T.block_splits(split.set_index("station_id").block_id if a.mode != "random" else pd.Series(dtype=str),
                               k=3, seed=a.seed))
    if a.mode == "random":
        folds = cv.random_station_folds(feats.station_id, a.random_folds, a.seed)
        fold_tag = f"random{a.random_folds}"
    elif a.mode == "cv":
        folds = cv.cv_folds(split)
        exclude = cv.buffer_exclusions(windows[["station_id", "lat_deg", "lon_deg"]], folds, sp["cv_buffer_km"])
        fold_tag = "cv"
        if a.folds:
            unknown = {f"cv_{k}" for k in a.folds} - set(folds)
            if unknown:
                raise SystemExit(f"--folds: {sorted(unknown)} not in the split ({sorted(set(folds))})")
    elif a.mode == "temporal":
        built = json.loads((a.windows_dir / "manifest.json").read_text()).get("norm_end")
        if built != sp["temporal"]["norm_end"]:
            raise SystemExit(f"--mode temporal needs windows built with --norm-end {sp['temporal']['norm_end']} "
                             f"(these: {built})")
        w = windows[(role == "train_cv").to_numpy()]
        tr, te = cv.temporal_masks(w, sp["temporal"]["holdout_start"])
        train_ids, test_ids = w.window_id[tr], w.window_id[te]
        fold_tag = "temporal"
    elif a.mode == "final_fit":
        train_ids = windows.window_id[(role == "train_cv").to_numpy()]
        test_ids = windows.window_id.iloc[:0]   # no test-region predictions
        fold_tag = "final_fit"
    else:
        if not a.confirm_final_test:
            raise SystemExit("--mode final_test scores the held-out regions, once, at the end: add --confirm-final-test")
        train_ids = windows.window_id[(role == "train_cv").to_numpy()]
        test_ids = windows.window_id[role.str.startswith("test_region").fillna(False).to_numpy()]
        fold_tag = "final_test"
    suffix = ("_notune" if a.no_tune else "") + "".join(f"_sens-{x}" for x in sorted(a.sensitivity))
    if a.features and a.features.stem != "features":
        suffix += f"_{a.features.stem.removeprefix('features_')}"
    if a.layers:
        suffix += "_layer-" + "+".join(sorted(a.layers))
    out = a.out_dir or paths.DATA_ROOT / "models" / f"{a.windows_dir.parent.parent.name}_{a.windows_dir.name}_{fold_tag}{suffix}"
    out.mkdir(parents=True, exist_ok=True)
    old = None
    if a.update:
        if not (out / "manifest.json").exists():
            raise SystemExit(f"--update: no run in {out}")
        old = json.loads((out / "manifest.json").read_text())
        same = {"windows_dir": str(a.windows_dir), "features": str(a.features or a.windows_dir / "features.parquet"),
                "mode": a.mode, "split": str(a.split or sp["assignment"]), "sensitivity": a.sensitivity,
                "layers": a.layers, "folds_run": a.folds}
        # data paths recorded on another machine (a run fetched from Hyak) count as the same if they resolve to
        # the same local path (sm_drydown.utils.paths.local_data_path)
        local = lambda v: str(paths.local_data_path(v)) if isinstance(v, str) else v
        differ = [k for k, v in same.items()
                  if old.get(k) != v and not (k in ("windows_dir", "features") and local(old.get(k)) == local(v))]
        if differ:
            raise SystemExit(f"--update: {out} was run with other {differ}; rerun it whole")

    prefit = {}
    if a.fitted_from:
        src = json.loads((a.fitted_from / "manifest.json").read_text())
        local = lambda v: str(paths.local_data_path(v)) if isinstance(v, str) else v
        bad = {k: (src.get(k), v) for k, v in {"mode": "final_fit", "layers": a.layers,
                                               "train_windows": int(len(train_ids))}.items() if src.get(k) != v}
        if Path(local(src.get("windows_dir") or "")).resolve() != a.windows_dir.resolve():
            bad["windows_dir"] = (src.get("windows_dir"), str(a.windows_dir))
        if bad:
            raise SystemExit(f"--fitted-from {a.fitted_from}: not the final_fit run of these windows ({bad})")
        missing = [m for m in a.models if not (a.fitted_from / "fitted" / f"{m}__final_fit.pkl").exists()]
        if missing:
            raise SystemExit(f"--fitted-from {a.fitted_from}: no fitted model for {missing}")
        for m in a.models:
            with open(a.fitted_from / "fitted" / f"{m}__final_fit.pkl", "rb") as fh:
                prefit[m] = pickle.load(fh)
    made, configs = {}, {}
    for name in grids:
        if name in B.BASELINES or name in B.ORACLES:
            raise SystemExit(f"--grid {name}: a baseline has no grid")
    for name in a.models:
        made[name], configs[name] = factory(name, feats, splitter, not a.no_tune,
                                            split.set_index("station_id").block_id if a.mode != "random" else None,
                                            a.jobs, grids.get(name), known.get(name), a.device, a.compile,
                                            a.score_log_dir / f"scores_{name}.csv" if a.score_log_dir else None,
                                            {"model": name, "fold": label})
    label_sets = {}
    families = {c["family"] for c in configs.values() if c}
    if families & set(LABELLED):
        pet = station_pet(a.prepared_dir, windows.station_id.unique(), windows.start.min(), windows.end.max())
        fits = {c.get("fits", "all") for c in configs.values() if c and c["family"] in LABELLED}
        parts = []
        for f in sorted(fits):
            lab = probe_labels(windows, days, pairs, pet, f)
            parts.append(lab)
            lab.assign(fits=f).to_parquet(out / f"labels_{f}.parquet", index=False)
        print(f"probe q_stage2 labels: {', '.join(f'{f}: {x.probe_fit_q.notna().sum()}/{len(x)}' for f, x in zip(sorted(fits), parts))}")
        label_sets = dict(zip(sorted(fits), parts))
    preds, times, fitted = [], {}, {}
    for name, make in made.items():
        cfg = configs[name]
        lab = label_sets[cfg.get("fits", "all")] if cfg and cfg["family"] in LABELLED else None
        needs_forcing = cfg and (cfg["family"] in ("sequence", "swi") or bool(cfg.get("day_inputs")))
        if needs_forcing and forcing is None:
            raise SystemExit(f"{name} needs {forcing_path} (scripts/prepare/build_features.py)")
        dt = cv.day_table(days, feats, lab, forcing if needs_forcing else None)
        if folds is not None:
            pr, tm = cv.run_cv(dt, folds, {name: make}, exclude=exclude, fitted=fitted,
                               only={f"cv_{k}" for k in a.folds} if a.folds else None)
        else:
            pr, tm = cv.run_holdout(dt, train_ids, test_ids, {name: make}, fold_tag, fitted=fitted, prefit=prefit)
        preds.append(pr)
        times.update(tm)
    pred = pd.concat(preds, ignore_index=True)
    if old is not None:
        kept = pd.read_parquet(out / "predictions.parquet")
        pred = pd.concat([kept[~kept.model.isin(a.models)], pred], ignore_index=True)
    pred.to_parquet(out / "predictions.parquet", index=False)
    (out / "fitted").mkdir(exist_ok=True)
    tuning, chosen = [], {}
    for (name, fold), model in fitted.items():
        with open(out / "fitted" / f"{name}__{fold}.pkl", "wb") as fh:
            pickle.dump(model, fh)
        if isinstance(model, GridSearch):
            best = {k: model.best_params[k] for k in model.grid}
            tuning.append(model.results.assign(model=name, fold=fold,
                                               chosen=[all(r[k] == v for k, v in best.items()) for _, r in model.results.iterrows()]))
            chosen.setdefault(name, {})[fold] = best
    if old is not None and (out / "tuning.csv").exists():
        kept = pd.read_csv(out / "tuning.csv")
        tuning.insert(0, kept[~kept.model.isin(a.models)])
    if tuning:
        pd.concat(tuning, ignore_index=True).to_csv(out / "tuning.csv", index=False)
    if folds is None:
        used = windows[["station_id"]].assign(window_id=windows.window_id)
        used["fold"] = np.where(used.window_id.isin(set(test_ids)), "test",
                                np.where(used.window_id.isin(set(train_ids)), "train", "unused"))
        folds_used = used.groupby("station_id").fold.agg(lambda f: "+".join(sorted(set(f))))
    else:
        folds_used = folds
    folds_used.rename("fold").rename_axis("station_id").reset_index().to_csv(out / "folds.csv", index=False)
    models = {k: (v or "baseline") for k, v in configs.items()}
    updates = []
    if old is not None:
        models = {**{k: v for k, v in old["models"].items() if k not in models}, **models}
        chosen = {**{k: v for k, v in old.get("chosen_params", {}).items() if k not in a.models}, **chosen}
        times = {**{k: v for k, v in old.get("seconds", {}).items() if k not in a.models}, **times}
        updates = old.get("updates", []) + [{"models": a.models, "started": t0.isoformat(timespec="seconds"),
                                             "finished": datetime.now().astimezone().isoformat(timespec="seconds")}]
        t0 = datetime.fromisoformat(old["started"])
    (out / "manifest.json").write_text(json.dumps({
        "windows_dir": str(a.windows_dir), "features": str(a.features or a.windows_dir / "features.parquet"),
        "product": product, "mode": a.mode, "split": str(a.split or sp["assignment"]),
        "folds": (f"random_station_folds(k={a.random_folds}, seed={a.seed}) - development only, not the project split"
                  if a.mode == "random" else fold_tag),
        "buffer_excluded_per_fold": {k: len(v) for k, v in exclude.items()},
        "temporal": sp["temporal"] if a.mode == "temporal" else None,
        "train_windows": None if train_ids is None else int(len(train_ids)),
        "test_windows": None if test_ids is None else int(len(test_ids)),
        "folds_run": a.folds, "grid_overrides": {**{k: v for k, v in (old or {}).get("grid_overrides", {}).items()
                                                         if k not in a.models}, **grids},
        "layers": a.layers, "window_method": window_method, "rain_input_names": "rain", "inputs_all_missing": empty, "models": models, "tuned": not a.no_tune, "jobs": a.jobs, "updates": updates,
        "chosen_params": chosen, "sensitivity": a.sensitivity, "rows": len(pred),
        "windows": int(pred.window_id.nunique()), "seconds": times,
        "fitted_from": str(a.fitted_from) if a.fitted_from else None,
        "seconds_are": "predict only (models from fitted_from)" if a.fitted_from else "fit (with any search) and predict",
        "code": code_version(),
        "started": t0.isoformat(timespec="seconds"),  # first run; reruns of some models in "updates"
        "finished": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=2, default=str))
    print(f"{len(pred)} predictions for {pred.window_id.nunique()} windows; wrote {out}")


if __name__ == "__main__":
    main()

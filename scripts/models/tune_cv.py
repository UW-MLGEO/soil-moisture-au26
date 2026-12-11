"""Tuned spatial-block cross-validation for one dataset, outer folds in parallel, with the grid-edge rule.

    # one dataset on the CHIRPS windows (docs/tuning_execution_plan.md), 32 cores
    pixi run python scripts/models/tune_cv.py --dataset l4_rootzone --cores 32

    # any windows directory
    pixi run python scripts/models/tune_cv.py --windows-dir <dir> [--layers surface] --out-dir <run> \
        [--models ...] [--split config/split_assignment.csv] [--cores N] [--rounds 2] [--no-tune]

Datasets (under --windows-root, default <data>/gridded_points/2015-2025/windows; outputs under <data>/models,
named as train.py names them): nldas_surface (nldas_rainwin10e2), l4_surface and l4_rootzone (l4_rainwin10e2
with --layers). Default models: the baselines, boosting, boosting_no_covariates (RQ3 only),
parametric_end_to_end and sequence_lstm, plus swi for the root zone.

How it runs. scripts/models/train.py --mode cv runs per outer fold (--folds k), all folds at once, into
<out>/parts/fold<k>/, each with cores // folds grid workers. Within a fold, the untuned models run in one call
and each tuned model in its own call, so a model's results are saved as soon as it finishes. Every process runs with OMP_NUM_THREADS=1 (and
MKL/OpenBLAS likewise), so the final refits are single-threaded and deterministic. The parts are then merged into
<out>: predictions.parquet, tuning.csv, folds.csv, fitted/, and a manifest.json whose chosen_params cover every
fold.

Grid-edge rule (docs/project_summary.md, Tuning). After tuning, a grid parameter is at an edge when the same
lowest or highest value is chosen in at least 60% of the folds (3 of 5), or 80% (4 of 5) for a two-value grid,
where a 3-2 split carries no signal. Each edge gets one value past it: edge x (edge / its neighbour), rounded to
1, 2, 3 or 5 x 10^k for real values and to an integer for integer ones (at least 2 for max_leaf_nodes, else 1).
That model is then retuned in every fold with train.py --update --grid, reusing the inner scores of the
combinations already fitted (--known-scores), for at most --rounds rounds per model. Every
round's edges and grids are in <out>/grid_edges.json. An edge still present after the last round is recorded
there as unresolved.

Resume. A fold part whose manifest already holds a model with the expected grid is not rerun, and the
extended grids are saved before each round runs. Rerunning the same command therefore continues where a
preempted or failed job stopped. The mode is always cv: this driver never scores the test regions.

Adding models to a finished run. --extra-models appends models to the default list (or --models); with the
same --dataset and output directory, only the new models are fitted, they get their own edge rounds (rounds are
counted per model), and the finished models are not rerun (nor extended, unless one still has an edge and fewer
than --rounds rounds; in the three CHIRPS-window runs of 2026-12-11 every model with an edge had used both):

    pixi run python scripts/models/tune_cv.py --dataset nldas_surface --cores 30 \
        --extra-models sequence_lstm_no_covariates sequence_lstm_no_daily_forcing sequence_lstm_daily_forcing_only
"""

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from sm_drydown.utils import paths  # noqa: E402

TRAIN = REPO / "scripts" / "models" / "train.py"
MODEL_CONFIGS = REPO / "config" / "models"
BASELINES = ["persistence", "climatology", "uncorrected", "global_rescale", "global_rescale_t"]
TUNED = ["boosting", "boosting_no_covariates", "parametric_end_to_end", "sequence_lstm"]
DATASETS = {  # name -> (windows dir name, layers, extra models)
    "nldas_surface": ("nldas_rainwin10e2", None, []),
    "l4_surface": ("l4_rainwin10e2", ["surface"], []),
    "l4_rootzone": ("l4_rainwin10e2", ["rootzone"], ["swi"]),
}
THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
MIN_VALUE = {"max_leaf_nodes": 2}


def config_grid(name: str) -> dict | None:
    f = MODEL_CONFIGS / f"{name}.json"
    return json.loads(f.read_text()).get("grid") if f.exists() else None


def nice(x: float) -> float:
    """The value of the form m x 10^k (m in 1, 2, 3, 5) nearest to x in log scale."""
    k = math.floor(math.log10(x))
    cands = [m * 10.0 ** e for e in (k - 1, k, k + 1) for m in (1, 2, 3, 5)]
    best = min(cands, key=lambda c: abs(math.log(c) - math.log(x)))
    return float(f"{best:.6g}")


def extend(values: list, side: str, param: str = ""):
    """One value past the grid's low or high edge (geometric step from the edge's neighbour), or None when the
    grid cannot be extended (fewer than two numeric values, or the new value is invalid or already present)."""
    nums = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if len(nums) < 2 or len(nums) != len(values):
        return None
    s = sorted(nums)
    edge, nb = (s[0], s[1]) if side == "low" else (s[-1], s[-2])
    if edge <= 0 or nb <= 0:
        return None
    new = edge * edge / nb
    if all(isinstance(v, int) for v in nums):
        new = int(round(new))
        if new < MIN_VALUE.get(param, 1):
            return None
    else:
        new = nice(new)
    return None if new in nums else new


def edges(chosen: dict, grid: dict) -> dict:
    """param -> 'low' | 'high' for grid parameters whose chosen value (chosen: fold -> params) sits at the same
    edge in >= 60% of folds (>= 80% for two-value grids)."""
    n, out = len(chosen), {}
    if n == 0:
        return out
    for k, vals in grid.items():
        nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(set(nums)) < 2 or len(nums) != len(vals):
            continue
        need = math.ceil((0.8 if len(set(nums)) == 2 else 0.6) * n - 1e-9)
        picks = [c.get(k) for c in chosen.values()]
        if sum(p == max(nums) for p in picks) >= need:
            out[k] = "high"
        elif sum(p == min(nums) for p in picks) >= need:
            out[k] = "low"
    return out


def rounds_used(state: dict, model: str) -> int:
    """Edge rounds in which the model's grid was extended (grid_edges.json state)."""
    return sum(model in r["grids"] for r in state["rounds"])


def next_round(state: dict, tuned: list, chosen: dict, max_rounds: int) -> tuple[dict, dict]:
    """(edges, extended grids) of the next edge round. max_rounds bounds each model's own extensions, so a model
    added to a finished run gets its rounds and a model already extended max_rounds times gets no more. A model
    with an edge that cannot be extended is in the edges but not in the grids."""
    found, new = {}, {}
    for m in tuned:
        if rounds_used(state, m) >= max_rounds:
            continue
        now = state["grids"].get(m, config_grid(m))
        e = edges(chosen.get(m, {}), now)
        if not e:
            continue
        g = {k: list(v) for k, v in now.items()}
        for k, side in e.items():
            v = extend(g[k], side, k)
            if v is not None:
                g[k] = sorted(g[k] + [v])
        found[m] = e
        if g != now:
            new[m] = g
    return found, new


def part_done(part: Path, model: str, grid: dict | None) -> bool:
    f = part / "manifest.json"
    if not f.exists():
        return False
    m = json.loads(f.read_text())
    entry = m.get("models", {}).get(model)
    if entry is None or model not in m.get("seconds", {}):
        return False
    return grid is None or (isinstance(entry, dict) and entry.get("grid") == grid)


def run_parts(a, out: Path, folds: list, models: list, grids: dict, log) -> None:
    """train.py for every fold at once. Within a fold, the models without a grid run in one call and each tuned
    model in its own call (--update after the first), so a model's results are saved as soon as it finishes and an
    interrupted job loses at most the model in progress. Each fold reruns only its models that are not done with
    their expected grid (expected: grids[model], else the config's grid)."""
    from concurrent.futures import ThreadPoolExecutor
    jobs = max(1, a.cores // max(1, len(folds)))
    env = {**os.environ, **{v: "1" for v in THREAD_VARS}}

    def one_fold(k):
        part = out / "parts" / f"fold{k}"
        expected = {m: grids.get(m, config_grid(m)) for m in models}
        todo = [m for m in models if not part_done(part, m, expected[m])]
        if not todo:
            log(f"fold {k}: done")
            return True
        plain = [m for m in todo if not config_grid(m)]
        groups = ([plain] if plain else []) + [[m] for m in todo if config_grid(m)]
        part.mkdir(parents=True, exist_ok=True)
        for group in groups:
            update = (part / "manifest.json").exists()
            cmd = [sys.executable, str(TRAIN), "--windows-dir", str(a.windows_dir), "--mode", "cv", "--folds", str(k),
                   "--out-dir", str(part), "--jobs", str(jobs), "--models", *group]
            if a.layers:
                cmd += ["--layers", *a.layers]
            if a.split:
                cmd += ["--split", str(a.split)]
            if a.no_tune:
                cmd += ["--no-tune"]
            if a.device:
                cmd += ["--device", a.device]
            if update:
                cmd += ["--update"]
            for m in group:
                if m in grids:
                    cmd += ["--grid", f"{m}={json.dumps(grids[m])}"]
            if (part / "tuning.csv").exists():
                cmd += ["--known-scores", str(part / "tuning.csv")]  # reuse scores of combinations already fitted
            log(f"fold {k}: {' '.join(group)} ({jobs} workers{', update' if update else ''})")
            with open(part / "train.log", "a") as fh:
                if subprocess.run(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT).returncode != 0:
                    return False
            log(f"fold {k}: finished {' '.join(group)}")
        return True

    with ThreadPoolExecutor(max_workers=max(1, len(folds))) as ex:
        ok = dict(zip(folds, ex.map(one_fold, folds)))
    failed = [k for k, v in ok.items() if not v]
    if failed:
        raise SystemExit(f"train.py failed for folds {failed}; see {out}/parts/fold<k>/train.log")


def merge(out: Path, folds: list) -> dict:
    """Merge the fold parts into out; returns the merged manifest."""
    parts = [out / "parts" / f"fold{k}" for k in folds]
    ms = [json.loads((p / "manifest.json").read_text()) for p in parts]
    models = ms[0]["models"]
    for k, m in zip(folds, ms):
        if m["models"] != models:
            raise SystemExit(f"fold {k}: model configs differ from fold {folds[0]}'s; rerun the driver")
    pd.concat([pd.read_parquet(p / "predictions.parquet") for p in parts], ignore_index=True).to_parquet(
        out / "predictions.parquet", index=False)
    tuning = [pd.read_csv(p / "tuning.csv") for p in parts if (p / "tuning.csv").exists()]
    if tuning:
        pd.concat(tuning, ignore_index=True).to_csv(out / "tuning.csv", index=False)
    shutil.copy2(parts[0] / "folds.csv", out / "folds.csv")
    (out / "fitted").mkdir(exist_ok=True)
    for p in parts:
        for f in (p / "fitted").glob("*.pkl"):
            shutil.copy2(f, out / "fitted" / f.name)
    chosen = {}
    for m in ms:
        for name, per_fold in m.get("chosen_params", {}).items():
            chosen.setdefault(name, {}).update(per_fold)
    pred = pd.read_parquet(out / "predictions.parquet", columns=["window_id"])
    merged = {**{k: v for k, v in ms[0].items() if k not in ("folds_run", "updates")},
              "folds_run": None, "parts": [str(p.relative_to(out)) for p in parts],
              "chosen_params": chosen,
              "seconds": {n: round(sum(m["seconds"].get(n, 0) for m in ms), 1) for n in models},
              "seconds_per_fold": {str(k): m["seconds"] for k, m in zip(folds, ms)},
              "jobs_per_fold": ms[0]["jobs"], "jobs": None,
              "updates_per_fold": {str(k): m.get("updates", []) for k, m in zip(folds, ms)},
              "grid_overrides": ms[0].get("grid_overrides", {}),
              "rows": int(len(pred)), "windows": int(pred.window_id.nunique()),
              "started": min(m["started"] for m in ms), "finished": max(m["finished"] for m in ms)}
    (out / "manifest.json").write_text(json.dumps(merged, indent=2, default=str))
    return merged


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dataset", choices=sorted(DATASETS))
    p.add_argument("--windows-root", type=Path, help="default: <data>/gridded_points/2015-2025/windows")
    p.add_argument("--windows-dir", type=Path, help="instead of --dataset")
    p.add_argument("--layers", nargs="+")
    p.add_argument("--out-dir", type=Path)
    p.add_argument("--models", nargs="+")
    p.add_argument("--extra-models", nargs="+", default=[],
                   help="added to --models or the default models (e.g. the LSTM ablation configs)")
    p.add_argument("--split", type=Path, help="default: the protocol's split assignment")
    p.add_argument("--device", help="passed to train.py --device (sequence models on a GPU, e.g. mps)")
    p.add_argument("--cores", type=int, default=os.cpu_count() or 1)
    p.add_argument("--rounds", type=int, default=2, help="grid-extension rounds per model at most (0: none)")
    p.add_argument("--no-tune", action="store_true", help="base params, no grid search and no edge rounds (pilot)")
    a = p.parse_args()
    extra = []
    if a.dataset:
        name, layers, extra = DATASETS[a.dataset]
        a.windows_dir = (a.windows_root or paths.DATA_ROOT / "gridded_points" / "2015-2025" / "windows") / name
        a.layers = a.layers or layers
    if not a.windows_dir:
        raise SystemExit("give --dataset or --windows-dir")
    models = list(dict.fromkeys((a.models or BASELINES + TUNED + extra) + a.extra_models))
    suffix = ("_notune" if a.no_tune else "") + ("_layer-" + "+".join(sorted(a.layers)) if a.layers else "")
    out = a.out_dir or paths.DATA_ROOT / "models" / f"{a.windows_dir.parent.parent.name}_{a.windows_dir.name}_cv{suffix}"
    out.mkdir(parents=True, exist_ok=True)
    progress = open(out / "progress.log", "a")

    def log(msg):
        line = f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M:%S}Z {msg}"
        print(line, flush=True)
        progress.write(line + "\n")
        progress.flush()

    split = pd.read_csv(a.split or REPO / "config" / "split_assignment.csv")
    folds = [int(k) for k in sorted(split[(split.role == "train_cv") & split.fold.notna()].fold.astype(int).unique())]
    state_f = out / "grid_edges.json"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"rule": __doc__.split("Grid-edge rule")[1].split("Resume.")[0].strip(), "grids": {}, "rounds": []}
    log(f"start: {a.windows_dir} layers={a.layers} folds={folds} cores={a.cores} models={models}")
    run_parts(a, out, folds, models, state["grids"], log)
    merged = merge(out, folds)
    log(f"merged round {len(state['rounds'])}")
    tuned = [m for m in models if config_grid(m) and not a.no_tune]
    while True:
        found, new = next_round(state, tuned, merged["chosen_params"], a.rounds)
        if not new:
            break
        state["rounds"].append({"round": len(state["rounds"]) + 1, "edges": found, "grids": new})
        state["grids"].update(new)
        state_f.write_text(json.dumps(state, indent=2))
        log(f"round {len(state['rounds'])}: extending {json.dumps(new)}")
        run_parts(a, out, folds, list(new), state["grids"], log)
        merged = merge(out, folds)
        log(f"merged round {len(state['rounds'])}")
    state["unresolved"] = {m: e for m in tuned
                           if (e := edges(merged["chosen_params"].get(m, {}),
                                          state["grids"].get(m, config_grid(m))))}
    state_f.write_text(json.dumps(state, indent=2))
    merged["grid_edges"] = state
    (out / "manifest.json").write_text(json.dumps(merged, indent=2, default=str))
    log(f"done: {out} ({merged['windows']} windows; unresolved edges: {state['unresolved'] or 'none'})")
    progress.close()


if __name__ == "__main__":
    main()

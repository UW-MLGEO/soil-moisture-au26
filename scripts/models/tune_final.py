"""Final models of one dataset on all development stations (docs/project_summary.md "Final models";
docs/tuning_execution_plan.md §10): one grid search per model on every train_cv station (the same spatial-block
inner folds), the best setting refitted on all of them, and the grids widened round by round. Tune and fit only:
train.py --mode final_fit writes no test-region predictions.

    pixi run python scripts/models/tune_final.py --dataset l4_rootzone --cores 16      # Klone CPU job
    pixi run -e cuda python scripts/models/tune_final.py --dataset l4_rootzone --cores 8 --device cuda \
        --models sequence_lstm sequence_lstm_no_covariates [--compile reduce-overhead]  # Klone GPU job

Datasets as in tune_cv.py: nldas_surface, l4_surface, l4_rootzone. Default models: the references (uncorrected,
climatology, global_rescale; fitted, no grid), boosting, boosting_no_covariates and parametric_end_to_end. Starting
grids: config/final_grids.json (scripts/models/final_grids.py: the values the dataset's tuned CV run searched,
plus batch_size).

Widening (decided 2026-12-11, user; replaces tune_cv.py's "at most 2 rounds" here), per model:
- a parameter is at an edge when the best setting (lowest inner MSE) sits at its lowest or highest value; each
  such parameter gets one value past the edge (tune_cv.extend: edge x (edge / neighbour), rounded to 1-2-3-5 x
  10^k or to an integer), crossed with every value of the other parameters; combinations scored before are
  reused (train.py --known-scores), so a round fits only the new ones;
- after a round, gain = (best inner MSE before - best after) / best before; the model stops when gain <= --min-gain
  (0.5%), when no parameter is at an edge with a valid next value, or after --max-rounds extension rounds (6);
- invalid next values: integers below 1 (max_leaf_nodes below 2), learning rates above 1, batch sizes above the
  inner training windows (2/3 of the train_cv windows);
- the LSTM's lr and epochs, when both at edges, extend in the same round (as every parameter at an edge does).
Every round (grid, best setting, best inner MSE, gain, edges, extensions, stops) is in <out>/grid_edges.json and
the merged manifest; each step is logged in <out>/progress.log.

Models run in parallel, each in its own part dir (<out>/parts/<model>/: a train.py run dir updated in place each
round, and rounds.json, its rounds) with --cores // (number of tuned models) grid workers; the references share
one part. When this driver's models are done, every finished part in <out> is merged (tuning.csv, fitted/,
grid_edges.json, manifest.json; predictions.parquet stays empty), so a CPU job and a GPU job can share one run
dir: the later one's merge holds both (--merge-only merges again). A rerun of the same command resumes:
finished models are skipped and an interrupted model reruns its last grid with the scores already in its part:
its finished rounds' tuning.csv and its score log (parts/<model>/scores_<model>.csv, train.py --score-log-dir:
every combination scored, appended as soon as its inner splits are done), so only the combinations still
unscored are fitted.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tune_cv  # noqa: E402  (extend, DATASETS, THREAD_VARS)

from sm_drydown.utils import paths  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TRAIN = REPO / "scripts" / "models" / "train.py"
REFERENCES = ["uncorrected", "climatology", "global_rescale"]
TUNED = ["boosting", "boosting_no_covariates", "parametric_end_to_end"]
RULE = ("(docs/project_summary.md, Final models) One search on all train_cv stations. A parameter is at an edge when "
        "the best setting sits at its lowest or highest value; each gets one value past the edge (edge x (edge / "
        "neighbour), rounded to 1-2-3-5 x 10^k or to an integer). The model keeps widening while the best inner MSE "
        "improves by more than min_gain per round; it stops at gain <= min_gain, when no parameter is at an edge "
        "with a valid next value, or after max_rounds extension rounds.")
_lock = threading.Lock()
# lowest values a widening may reach, by model family (user, 2026-12-11: the LSTMs' batch size is not extended below
# 64, the smallest starting value; each halving of the batch about doubles the fit time at ~2 ms per step on the GPU,
# and on l4_rootzone batch 16 gained only ~0.6% over 64; first set to 16, then lowered to 64 the same day)
FLOORS = {"sequence": {"batch_size": 64}}


def floors(name: str) -> dict:
    """param -> lowest allowed value for this model (config/models/<name>.json family; none for unknown models)."""
    cfg = REPO / "config" / "models" / f"{name}.json"
    return FLOORS.get(json.loads(cfg.read_text()).get("family"), {}) if cfg.exists() else {}


def valid(param: str, new, n_inner: int, floor: dict | None = None) -> bool:
    if new is None:
        return False
    if floor and param in floor and new < floor[param]:
        return False
    if param in ("lr", "learning_rate") and new > 1:
        return False
    if param == "batch_size" and new > n_inner:
        return False
    return True


def best_and_edges(grid: dict, best: dict) -> dict:
    """param -> "low"/"high" for parameters whose best value is at that end of the grid (grids of 2+ values)."""
    out = {}
    for p, vals in grid.items():
        s = sorted(vals)
        if len(s) < 2 or p not in best:
            continue
        if float(best[p]) == float(s[0]):
            out[p] = "low"
        elif float(best[p]) == float(s[-1]):
            out[p] = "high"
    return out


def default_run_dir(name: str, layers) -> Path:
    """The final run dir of a windows set: output/models/2015-2025_<name>_final_fit, plus _layer-<x> per layer
    (none for NLDAS)."""
    suffix = "".join(f"_layer-{x}" for x in layers or [])
    return paths.DATA_ROOT / "models" / f"2015-2025_{name}_final_fit{suffix}"


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(text)
    tmp.replace(path)


class Driver:
    """Each model's rounds live in its part (parts/<model>/rounds.json), so two drivers can work on the same run
    dir at once (the CPU job's models and the GPU job's LSTMs); grid_edges.json is assembled at the merge."""

    def __init__(self, a, out: Path, log):
        self.a, self.out, self.log = a, out, log
        self.states = {}

    def state(self, name: str, new: dict) -> dict:
        if name not in self.states:
            f = self.out / "parts" / name / "rounds.json"
            self.states[name] = json.loads(f.read_text()) if f.exists() else new
        return self.states[name]

    def save(self, name: str):
        part = self.out / "parts" / name
        part.mkdir(parents=True, exist_ok=True)
        write_atomic(part / "rounds.json", json.dumps(self.states[name], indent=2, default=str))

    def train(self, part: Path, models: list, grid: dict | None, jobs: int) -> None:
        a = self.a
        cmd = [sys.executable, str(TRAIN), "--windows-dir", str(a.windows_dir), "--mode", "final_fit",
               "--out-dir", str(part), "--models", *models, "--jobs", str(jobs)]
        if a.layers:
            cmd += ["--layers", *a.layers]
        if a.split:
            cmd += ["--split", str(a.split)]
        if a.device:
            cmd += ["--device", a.device]
        if a.compile:
            cmd += ["--compile", a.compile]
        if grid is not None:
            cmd += ["--grid", f"{models[0]}={json.dumps(grid)}"]
        if (part / "manifest.json").exists():
            cmd += ["--update"]
        if grid is not None:
            # every combination's score is logged when done (parts/<model>/scores_<model>.csv), so a round stopped
            # part-way (time limit, preemption) resumes without refitting what it finished
            cmd += ["--score-log-dir", str(part)]
        known = [f for f in (part / "tuning.csv", part / f"scores_{models[0]}.csv") if f.exists()]
        if known:
            cmd += ["--known-scores", *map(str, known)]
        env = {**os.environ, **{v: "1" for v in tune_cv.THREAD_VARS}}
        with open(part / "train.log", "a") as fh:
            fh.write(f"\n$ {' '.join(cmd)}\n")
            fh.flush()
            r = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env)
        if r.returncode:
            raise RuntimeError(f"{models}: train.py exited {r.returncode} (see {part / 'train.log'})")

    def references(self, models: list) -> None:
        st = self.state("references", {"status": "running", "models": models})
        if st.get("status") == "done":
            return
        part = self.out / "parts" / "references"
        part.mkdir(parents=True, exist_ok=True)
        self.log(f"references {models}: fit")
        self.train(part, models, None, 1)
        st["status"] = "done"
        self.save("references")
        self.log("references: done")

    def model(self, name: str, jobs: int) -> None:
        st = self.state(name, {"status": "running", "min_gain": self.a.min_gain, "max_rounds": self.a.max_rounds,
                               "device": self.a.device, "compile": self.a.compile, "rounds": []})
        if st.get("status") == "done":
            self.log(f"{name}: already done")
            return
        part = self.out / "parts" / name
        part.mkdir(parents=True, exist_ok=True)
        grid = st["rounds"][-1]["grid"] if st["rounds"] else self.a.grids[name]
        floor = floors(name)
        below = {p: [v for v in vals if p in floor and v < floor[p]] for p, vals in grid.items()}
        below = {p: v for p, v in below.items() if v}
        if below:
            # a round planned before the floor was set (it resumes here): drop the values below it
            grid = {p: [v for v in vals if v not in below.get(p, [])] for p, vals in grid.items()}
            if st["rounds"] and st["rounds"][-1].get("best") is None:
                st["rounds"][-1].update(grid=grid, dropped_below_floor=below)
                self.save(name)
            self.log(f"{name}: dropped values below the floor {floor}: {below}")
        prev = next((r["best_inner_mse"] for r in reversed(st["rounds"]) if r.get("best") is not None), None)
        while True:
            r = len(st["rounds"]) if not (st["rounds"] and st["rounds"][-1].get("best") is None) else len(st["rounds"]) - 1
            if r == len(st["rounds"]):
                st["rounds"].append({"round": r, "grid": grid, "started": now()})
                self.save(name)
            n = 1
            for v in grid.values():
                n *= len(v)
            self.log(f"{name}: round {r}, {n} combinations, {jobs} workers")
            self.train(part, [name], grid, jobs)
            man = json.loads((part / "manifest.json").read_text())
            best = man["chosen_params"][name]["final_fit"]
            tun = pd.read_csv(part / "tuning.csv")
            mse = float(tun[(tun.model == name)].inner_mse.min())
            n_inner = int(man["train_windows"] * 2 / 3)
            rec = st["rounds"][-1]
            rec.update(best=best, best_inner_mse=mse, finished=now(),
                       gain=None if prev is None else (prev - mse) / prev)
            edges = best_and_edges(grid, best)
            rec["edges"] = edges
            ext, stopped = {}, {}
            for p, side in edges.items():
                new = tune_cv.extend(grid[p], side, p)
                (ext.__setitem__(p, new) if valid(p, new, n_inner, floor)
                 else stopped.__setitem__(p, f"next value {new} invalid"))
            rec["extend"], rec["stopped_params"] = ext, stopped
            if rec["gain"] is not None and rec["gain"] <= self.a.min_gain:
                st["stop"] = f"round {r}: gain {rec['gain']:.4%} <= {self.a.min_gain:.1%}"
            elif not ext:
                st["stop"] = f"round {r}: no parameter at an edge with a valid next value"
            elif r >= self.a.max_rounds:
                st["stop"] = f"round {r}: {self.a.max_rounds} extension rounds done (unresolved edges: {edges})"
            self.save(name)
            self.log(f"{name}: round {r} best {best} inner MSE {mse:.6g}"
                     + ("" if rec["gain"] is None else f" (gain {rec['gain']:.3%})") + f"; edges {edges}")
            if st.get("stop"):
                break
            prev = mse
            grid = {p: sorted(v + [ext[p]]) if p in ext else v for p, v in grid.items()}
            self.log(f"{name}: extending {ext}")
        # the refit of the best setting is the last train.py call's: it is the final model
        st["status"] = "done"
        st["final"] = {"best": st["rounds"][-1]["best"], "grid": grid}
        self.save(name)
        self.log(f"{name}: done ({st['stop']})")

    def merge(self) -> None:
        """Merge every finished part (rounds.json status done) into the run dir; parts still running (another
        driver's) are left out until a later merge."""
        parts, states = [], {}
        for part in sorted((self.out / "parts").iterdir()):
            f = part / "rounds.json"
            st = json.loads(f.read_text()) if f.exists() else {}
            if st.get("status") == "done" and (part / "manifest.json").exists():
                parts.append(part)
                states[part.name] = st
        tun, man_all, fitted = [], [], self.out / "fitted"
        fitted.mkdir(exist_ok=True)
        for part in parts:
            if (part / "tuning.csv").exists():
                tun.append(pd.read_csv(part / "tuning.csv"))
            for f in (part / "fitted").glob("*.pkl"):
                shutil.copy2(f, fitted / f.name)
            man_all.append(json.loads((part / "manifest.json").read_text()))
        if tun:
            write_atomic(self.out / "tuning.csv", pd.concat(tun, ignore_index=True).to_csv(index=False))
        pd.read_parquet(parts[0] / "predictions.parquet").iloc[:0].to_parquet(self.out / "predictions.parquet",
                                                                              index=False)
        edges = {"rule": RULE, "models": {k: v for k, v in states.items() if k != "references"}}
        write_atomic(self.out / "grid_edges.json", json.dumps(edges, indent=2, default=str))
        man = {k: v for k, v in man_all[0].items() if k not in ("models", "chosen_params", "seconds", "updates",
                                                               "grid_overrides", "jobs")}
        for key in ("models", "chosen_params", "seconds", "grid_overrides"):
            man[key] = {k: v for m in man_all for k, v in m.get(key, {}).items()}
        man["jobs"] = {p.name: m["jobs"] for p, m in zip(parts, man_all)}
        man["parts"] = [p.name for p in parts]
        man["grid_edges"] = edges
        man["merged"] = now()
        write_atomic(self.out / "manifest.json", json.dumps(man, indent=2, default=str))
        self.log(f"merged {[p.name for p in parts]}")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dataset", choices=sorted(tune_cv.DATASETS), required=True)
    p.add_argument("--models", nargs="+", default=REFERENCES + TUNED)
    p.add_argument("--cores", type=int, default=os.cpu_count())
    p.add_argument("--device", help="cuda: the sequence models train on the GPUs (fits dealt over all visible GPUs)")
    p.add_argument("--compile", help="with --device cuda: train.py --compile (e.g. reduce-overhead)")
    p.add_argument("--grids", type=Path, default=REPO / "config" / "final_grids.json")
    p.add_argument("--min-gain", type=float, default=0.005)
    p.add_argument("--max-rounds", type=int, default=6)
    p.add_argument("--windows-root", type=Path)
    p.add_argument("--split", type=Path)
    p.add_argument("--out-dir", type=Path)
    p.add_argument("--merge-only", action="store_true", help="merge the finished parts of the run dir and exit")
    a = p.parse_args()
    name, layers, _ = tune_cv.DATASETS[a.dataset]
    a.windows_dir = (a.windows_root or paths.DATA_ROOT / "gridded_points" / "2015-2025" / "windows") / name
    a.layers = layers
    a.grids = json.loads(a.grids.read_text())["grids"][a.dataset]
    refs = [m for m in a.models if m in REFERENCES]
    tuned = [m for m in a.models if m not in REFERENCES]
    unknown = [m for m in tuned if m not in a.grids]
    if unknown:
        raise SystemExit(f"{unknown}: no starting grid in --grids for {a.dataset}")
    out = a.out_dir or default_run_dir(name, layers)
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        line = f"{now()} {msg}"
        print(line, flush=True)
        with _lock, open(out / "progress.log", "a") as fh:
            fh.write(line + "\n")
    log(f"start: {a.dataset} models={a.models} cores={a.cores} device={a.device} compile={a.compile} "
        f"min_gain={a.min_gain} max_rounds={a.max_rounds}")
    d = Driver(a, out, log)
    if a.merge_only:
        d.merge()
        return
    jobs = max(1, a.cores // max(1, len(tuned)))
    with ThreadPoolExecutor(max_workers=len(tuned) + (1 if refs else 0)) as ex:
        futs = ([ex.submit(d.references, refs)] if refs else []) + [ex.submit(d.model, m, jobs) for m in tuned]
        errors = [f.exception() for f in futs if f.exception()]
    if errors:
        for e in errors:
            log(f"failed: {e!r}")
        raise SystemExit(1)
    d.merge()
    log(f"done: {out}")


if __name__ == "__main__":
    main()

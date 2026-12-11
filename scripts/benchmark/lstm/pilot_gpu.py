"""GPU pilot for the final LSTM tuning (docs/tuning_execution_plan.md §10.5 step 3): the repo's own training loop
(sm_drydown.models.neural.SequenceModel) on the real development windows of one dataset, on one GPU.

    pixi run -e cuda python scripts/benchmark/lstm/pilot_gpu.py --windows-dir <windows> --layers rootzone \
        --out <dir> [--part timing accuracy] [--hidden 64]

Parts (each appends JSON lines to <out>/pilot_<part>.jsonl, so a time-limit kill keeps what finished):
- timing: for the GPU loop as it is ("eager") and with params["compile"] = "reduce-overhead", at batch sizes 64,
  256 and 1024: a 1-epoch warm-up fit (first_fit_s: GPU start-up in the first, and a cold compile), then a 1-epoch
  and a 4-epoch fit on all train_cv windows; per-epoch time = (t4 - t1) / 3, setup per fit (data to the GPU, and
  compiling with the compiler's disk cache warm, as in a tuning run) = t1 - per-epoch; peak GPU memory of the process
  (torch.cuda.max_memory_allocated) and its peak resident CPU memory.
- accuracy: one setting (hidden 64, 20 epochs, lr 1e-4, batch 256) fitted on 4,000 train_cv windows by the CPU
  loop (1 thread, the reference), the eager GPU loop and the reduce-overhead loop; on 2,000 other windows, the
  largest prediction difference from the CPU loop and each loop's weighted RMSE against the probe.
"""

import argparse
import json
from pathlib import Path
import platform
import resource
import time

import numpy as np
import pandas as pd
import torch

from sm_drydown.models import cv
from sm_drydown.models.neural import SequenceModel
from sm_drydown.models.tuning import weighted_mse
from sm_drydown.prepare import features as F
from sm_drydown.utils import paths

CONFIG = paths.REPO / "config" / "models" / "sequence_lstm.json"


def load(windows_dir: Path, layers: list[str]):
    """The day table of the train_cv windows, as train.py builds it for a sequence model."""
    windows = pd.read_parquet(windows_dir / "windows.parquet")
    windows = windows[windows.layer.isin(layers)]
    split = pd.read_csv(paths.REPO / "config" / "split_assignment.csv")
    role = windows.station_id.map(split.set_index("station_id").role)
    ids = set(windows.window_id[(role == "train_cv").to_numpy()])
    days = pd.read_parquet(windows_dir / "window_days.parquet")
    feats = F.rename_legacy(pd.read_parquet(windows_dir / "features.parquet"))
    feats = feats[feats.window_id.isin(ids)].reset_index(drop=True)
    feats = feats.drop(columns=[c for c in F.feature_columns(feats) if feats[c].isna().all()])
    forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(windows_dir / "window_forcing.parquet")))
    dt = cv.day_table(days[days.window_id.isin(ids)], feats, None, forcing)
    cfg = json.loads(CONFIG.read_text())
    cols = F.feature_columns(feats, tuple(g for g in cfg["groups"] if g in F.GROUPS))
    return dt, cols, cfg["params"]


def fit_time(dt, cols, params) -> tuple[float, SequenceModel]:
    torch.cuda.synchronize()
    t0 = time.time()
    m = SequenceModel(cols, params).fit(dt)
    torch.cuda.synchronize()
    return time.time() - t0, m


def write(out: Path, part: str, row: dict):
    with open(out / f"pilot_{part}.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def timing(dt, cols, base, out, hidden):
    n = dt.window_id.nunique()
    for loop in ("eager", "reduce-overhead"):
        for bs in (64, 256, 1024):
            prm = {**base, "device": "cuda", "hidden": hidden, "lr": 1e-4, "batch_size": bs,
                   **({"compile": loop} if loop != "eager" else {})}
            try:
                torch.cuda.reset_peak_memory_stats()
                t0, _ = fit_time(dt, cols, {**prm, "epochs": 1})   # warm-up: GPU start-up, compiler disk cache
                t1, _ = fit_time(dt, cols, {**prm, "epochs": 1})
                t4, _ = fit_time(dt, cols, {**prm, "epochs": 4})
                per_epoch = (t4 - t1) / 3
                steps = int(np.ceil(n / bs))
                write(out, "timing", {"loop": loop, "batch_size": bs, "hidden": hidden, "windows": n,
                                      "steps_per_epoch": steps, "s_epoch": per_epoch,
                                      "ms_step": 1000 * per_epoch / steps, "setup_s": t1 - per_epoch,
                                      "first_fit_s": t0,
                                      "gpu_peak_mib": torch.cuda.max_memory_allocated() / 2**20,
                                      "cpu_peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024})
            except Exception as e:  # record and go on: a failed compile must not lose the eager numbers
                write(out, "timing", {"loop": loop, "batch_size": bs, "hidden": hidden, "error": repr(e)[:2000]})


def accuracy(dt, cols, base, out):
    wins = np.random.default_rng(0).permutation(dt.window_id.unique())
    tr, te = dt[dt.window_id.isin(set(wins[:4000]))], dt[dt.window_id.isin(set(wins[4000:6000]))]
    prm = {**base, "hidden": 64, "epochs": 20, "lr": 1e-4, "batch_size": 256}
    torch.set_num_threads(1)
    preds, secs = {}, {}
    for loop, extra in (("cpu", {}), ("eager", {"device": "cuda"}),
                        ("reduce-overhead", {"device": "cuda", "compile": "reduce-overhead"})):
        try:
            t0 = time.time()
            m = SequenceModel(cols, {**prm, **extra}).fit(tr)
            secs[loop] = time.time() - t0
            preds[loop] = m.predict(te)
        except Exception as e:
            write(out, "accuracy", {"loop": loop, "error": repr(e)[:2000]})
    for loop, p in preds.items():
        scored = (te.t >= 1).to_numpy()
        row = {"loop": loop, "fit_s": secs[loop], "train_windows": 4000, "test_windows": 2000,
               "weighted_rmse": float(np.sqrt(weighted_mse(te, p)))}
        if "cpu" in preds:
            row["max_abs_diff_vs_cpu"] = float(np.max(np.abs(p[scored] - preds["cpu"][scored])))
        write(out, "accuracy", row)


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--windows-dir", type=Path, required=True)
    a.add_argument("--layers", nargs="+", required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--part", nargs="+", default=["timing", "accuracy"], choices=["timing", "accuracy"])
    a.add_argument("--hidden", type=int, default=64)
    args = a.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    info = {"torch": torch.__version__, "cuda": torch.version.cuda, "cudnn": torch.backends.cudnn.version(),
            "gpus": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())],
            "capability": list(torch.cuda.get_device_capability(0)), "node": platform.node()}
    write(args.out, "info", info)
    dt, cols, base = load(args.windows_dir, args.layers)
    if "timing" in args.part:
        timing(dt, cols, base, args.out, args.hidden)
    if "accuracy" in args.part:
        accuracy(dt, cols, base, args.out)


if __name__ == "__main__":
    main()

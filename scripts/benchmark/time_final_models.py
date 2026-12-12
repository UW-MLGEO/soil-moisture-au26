"""Training and prediction time of the final models, measured apart: for each model, the chosen setting of its
final_fit run (fitted/<model>__final_fit.pkl, a GridSearch: best_params) is rebuilt unfitted with train.py's
factory (the same inputs, and the spatial blocks for boosting's early stopping), fitted once on
all train_cv windows and then predicts every test-region window. Nothing is scored or saved besides the timing
rows; the fitted copy is discarded. Inputs are built before the clock starts (as train.py's run_holdout gets them).

    # Klone CPU node (ckpt-all), one thread like the tuning workers
    pixi run python scripts/benchmark/time_final_models.py --dataset l4_surface \
        --models boosting parametric_end_to_end --out output/benchmarks/final_models/times.csv
    # Klone GPU node (gpu-rtx6k): the LSTM trains with the GPU loop
    pixi run -e cuda python scripts/benchmark/time_final_models.py --dataset l4_surface \
        --models sequence_lstm --device cuda --out output/benchmarks/final_models/times.csv

Datasets as in scripts/models/tune_cv.py (nldas_surface, l4_surface, l4_rootzone); --windows-dir, --layers,
--split and --run-dir override what --dataset implies. --threads (default 1) caps BLAS, OpenMP and torch threads.
The LSTM's predict() runs its forward pass on the CPU whatever the training device (sm_drydown.models.neural), so
its predict time is a CPU time. Before the GPU fit, one small CUDA operation starts the CUDA context, so the fit time
leaves out that one-off start.

Each row appended to --out: dataset, model, device, cpu, gpu, host, slurm_job, threads, train_windows,
test_windows, fit_seconds, predict_seconds, max_abs_diff (largest difference between the rebuilt model's
predictions and the final model's on the test rows: 0 for a deterministic refit), params (the setting, JSON), code
(git commit), measured (UTC time).
"""

import argparse
import os
import sys

# thread caps must be set before numpy, scikit-learn or torch load
_threads = sys.argv[sys.argv.index("--threads") + 1] if "--threads" in sys.argv else "1"
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
           "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = _threads

from datetime import datetime, timezone  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402
import pickle  # noqa: E402
import platform  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import train as T  # noqa: E402  (factory)
import tune_cv  # noqa: E402  (DATASETS)
import tune_final  # noqa: E402  (default_run_dir)

from sm_drydown.models import cv  # noqa: E402
from sm_drydown.prepare import features as F  # noqa: E402
from sm_drydown.utils import paths  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
COLUMNS = ["dataset", "model", "device", "cpu", "gpu", "host", "slurm_job", "threads", "train_windows",
           "test_windows", "fit_seconds", "predict_seconds", "max_abs_diff", "params", "code", "measured"]


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return platform.processor() or "unknown"


def load_inputs(windows_dir: Path, layers, split_path: Path):
    """Day rows' inputs as train.py builds them, and the train_cv and test-region window ids."""
    windows = pd.read_parquet(windows_dir / "windows.parquet")
    days = pd.read_parquet(windows_dir / "window_days.parquet")
    feats = F.rename_legacy(pd.read_parquet(windows_dir / "features.parquet"))
    if layers:
        windows = windows[windows.layer.isin(layers)].reset_index(drop=True)
        days = days[days.window_id.isin(set(windows.window_id))]
        feats = feats[feats.window_id.isin(set(windows.window_id))].reset_index(drop=True)
    feats = feats.drop(columns=[c for c in F.feature_columns(feats) if feats[c].isna().all()])
    fp = windows_dir / "window_forcing.parquet"
    forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(fp))) if fp.exists() else None
    split = pd.read_csv(split_path).set_index("station_id")
    role = windows.station_id.map(split.role)
    train_ids = set(windows.window_id[(role == "train_cv").to_numpy()])
    test_ids = set(windows.window_id[role.str.startswith("test_region").fillna(False).to_numpy()])
    return days, feats, forcing, train_ids, test_ids, split.block_id


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dataset", choices=sorted(tune_cv.DATASETS), required=True)
    p.add_argument("--models", nargs="+", required=True)
    p.add_argument("--device", help="sequence models: train on this torch device (e.g. cuda); default: as fitted")
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--windows-dir", type=Path)
    p.add_argument("--layers", nargs="+")
    p.add_argument("--split", type=Path, default=REPO / "config" / "split_assignment.csv")
    p.add_argument("--run-dir", type=Path, help="the final_fit run (default: the dataset's)")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    name, layers, _ = tune_cv.DATASETS[a.dataset]
    windows_dir = a.windows_dir or paths.DATA_ROOT / "gridded_points" / "2015-2025" / "windows" / name
    layers = a.layers if a.layers is not None else layers
    run = a.run_dir or tune_final.default_run_dir(name, layers)
    import torch   # after the thread caps
    torch.set_num_threads(a.threads)
    days, feats, forcing, train_ids, test_ids, blocks = load_inputs(windows_dir, layers, a.split)
    code = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rows = []
    for m in a.models:
        with open(run / "fitted" / f"{m}__final_fit.pkl", "rb") as fh:
            final = pickle.load(fh)
        if not hasattr(final, "best_params"):
            raise SystemExit(f"{m}: {run} holds no tuned model (no best_params); time only tuned models")
        make, cfg = T.factory(m, feats, tune=False, blocks=blocks)
        params = dict(final.best_params)
        if a.device and cfg["family"] == "sequence":
            params["device"] = a.device
        device = params.get("device") or "cpu"
        needs_forcing = cfg["family"] in ("sequence", "swi") or bool(cfg.get("day_inputs"))
        if needs_forcing and forcing is None:
            raise SystemExit(f"{m} needs {windows_dir / 'window_forcing.parquet'}")
        dt = cv.day_table(days, feats, None, forcing if needs_forcing else None)
        train, test = dt[dt.window_id.isin(train_ids)], dt[dt.window_id.isin(test_ids)]
        cfg["params"] = params   # the factory reads cfg["params"] when called: the chosen setting, not the defaults
        model = make()
        gpu = ""
        if str(device).startswith("cuda"):
            torch.zeros(1, device=device).sum().item()   # start the CUDA context outside the clock
            gpu = torch.cuda.get_device_name(torch.device(device))
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        model.fit(train)
        if gpu:
            torch.cuda.synchronize()
        fit_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        yhat = np.asarray(model.predict(test), float)
        pred_s = time.perf_counter() - t0
        ref = np.asarray(final.predict(test), float)
        rows.append({"dataset": a.dataset, "model": m, "device": device, "cpu": cpu_name(), "gpu": gpu,
                     "host": socket.gethostname(), "slurm_job": os.environ.get("SLURM_JOB_ID", ""),
                     "threads": a.threads, "train_windows": train.window_id.nunique(),
                     "test_windows": test.window_id.nunique(), "fit_seconds": round(fit_s, 2),
                     "predict_seconds": round(pred_s, 4),
                     "max_abs_diff": float(np.nanmax(np.abs(yhat - ref))) if len(ref) else np.nan,
                     "params": json.dumps({k: v for k, v in params.items()}, sort_keys=True, default=str),
                     "code": code, "measured": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        print(f"{a.dataset} {m} on {device}: fit {fit_s:.1f} s, predict {pred_s:.3f} s "
              f"({rows[-1]['train_windows']} train, {rows[-1]['test_windows']} test windows)", flush=True)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame(rows, columns=COLUMNS)
    if a.out.exists():
        new = pd.concat([pd.read_csv(a.out), new], ignore_index=True)
    new.to_csv(a.out, index=False)


if __name__ == "__main__":
    main()

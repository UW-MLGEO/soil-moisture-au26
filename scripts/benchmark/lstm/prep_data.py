"""Build the SequenceModel training tensors for one outer CV fold's training set, the way
scripts/models/train.py --mode cv does (day_table -> run_cv train split with buffer exclusions ->
SequenceModel.fit's Encoder + _prepare), and save them to $LSTM_BENCH_DATA/tensors_fold<k>.pt
(default output/benchmarks/lstm/).

    pixi run python scripts/benchmark/lstm/prep_data.py [--fold 1]

Reads output/gridded_points/2015-2025/windows/nldas_rainwin10e2/ and config/.
"""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch

REPO = Path.cwd()
sys.path.insert(0, str(REPO / "src"))
from sm_drydown.models import cv  # noqa: E402
from sm_drydown.models.neural import SequenceModel, Encoder  # noqa: E402
from sm_drydown.prepare import features as F, windows as W  # noqa: E402

import os
DATA = Path(os.environ.get("LSTM_BENCH_DATA", "output/benchmarks/lstm"))
DATA.mkdir(parents=True, exist_ok=True)
p = argparse.ArgumentParser()
p.add_argument("--fold", type=int, default=1)
a = p.parse_args()

wd = REPO / "output/gridded_points/2015-2025/windows/nldas_rainwin10e2"
windows = pd.read_parquet(wd / "windows.parquet")
days = pd.read_parquet(wd / "window_days.parquet")
feats = F.rename_legacy(pd.read_parquet(wd / "features.parquet"))
empty = [c for c in F.feature_columns(feats) if feats[c].isna().all()]
feats = feats.drop(columns=empty)
forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(wd / "window_forcing.parquet")))
cfg = json.loads((REPO / "config/models/sequence_lstm.json").read_text())
cols = F.feature_columns(feats, tuple(g for g in cfg["groups"] if g in F.GROUPS))
proto = W.load_protocol(W.PROTOCOL)
sp = proto["split"]
split = pd.read_csv(REPO / sp["assignment"])
folds = cv.cv_folds(split)
exclude = cv.buffer_exclusions(windows[["station_id", "lat_deg", "lon_deg"]], folds, sp["cv_buffer_km"])
dt = cv.day_table(days, feats, None, forcing)
fold = dt.station_id.map(folds)
dt = dt[fold.notna()].assign(fold=fold[fold.notna()])
f = f"cv_{a.fold}"
train = dt[dt.fold != f]
train = train[~train.station_id.isin(exclude.get(f, set()))]

m = SequenceModel(cols, cfg["params"])
m.encoder = Encoder().fit(train.drop_duplicates("window_id"), m.cols)
data = m._prepare(train, fit=True)
lens = data["len"].numpy()
info = {"fold": f, "rows": int(len(train)), "windows": int(data["x"].shape[0]), "L": int(data["x"].shape[1]),
        "C": int(data["x"].shape[2]), "C_static": int(data["x"].shape[2] - len(cfg["params"]["day_inputs"]) - 2),
        "n_feature_cols": len(cols),
        "len_quantiles": {str(q): float(np.quantile(lens, q)) for q in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 1)},
        "len_mean": float(lens.mean()), "valid_day_frac": float(lens.sum() / (lens.size * data["x"].shape[1])),
        "scored_days": int((data["w"] > 0).sum()), "x_bytes": int(data["x"].numel() * 4)}
print(json.dumps(info, indent=2))
torch.save({k: v for k, v in data.items()}, DATA / f"tensors_fold{a.fold}.pt")
(DATA / f"tensors_fold{a.fold}.json").write_text(json.dumps(info, indent=2))

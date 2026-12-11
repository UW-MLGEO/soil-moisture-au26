"""Shared helpers for the LSTM step-time benchmarks (docs/compute_table.md). Run from the repo root.

- load_tensors(fold): the tensors saved by prep_data.py in DATA (SequenceModel._prepare output on one outer fold's
  training set).
- load_train_df(fold, n_windows=None): the same training day table as a DataFrame (for running the repo's own
  SequenceModel.fit as the reference).
- Net: same parameters (state-dict compatible) as sm_drydown.models.neural._BiLSTM (forward-only), with
  forward(x, lengths, pack=...) so the packed and unpacked paths can be compared on identical weights.
"""

import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
REPO = Path.cwd()
# tensors and results: $LSTM_BENCH_DATA (default output/benchmarks/lstm under the repo root; git-ignored)
DATA = Path(os.environ.get("LSTM_BENCH_DATA", "output/benchmarks/lstm"))
sys.path.insert(0, str(REPO / "src"))


def load_tensors(fold: int = 1):
    return torch.load(DATA / f"tensors_fold{fold}.pt", weights_only=False)


def load_train_df(fold: int = 1, n_windows: int | None = None, seed: int = 0):
    from sm_drydown.models import cv
    from sm_drydown.prepare import features as F, windows as W
    wd = REPO / "output/gridded_points/2015-2025/windows/nldas_rainwin10e2"
    windows = pd.read_parquet(wd / "windows.parquet")
    days = pd.read_parquet(wd / "window_days.parquet")
    feats = F.rename_legacy(pd.read_parquet(wd / "features.parquet"))
    feats = feats.drop(columns=[c for c in F.feature_columns(feats) if feats[c].isna().all()])
    forcing = F.add_day_lags(F.rename_legacy(pd.read_parquet(wd / "window_forcing.parquet")))
    cfg = json.loads((REPO / "config/models/sequence_lstm.json").read_text())
    cols = F.feature_columns(feats, tuple(g for g in cfg["groups"] if g in F.GROUPS))
    sp = W.load_protocol(W.PROTOCOL)["split"]
    split = pd.read_csv(REPO / sp["assignment"])
    folds = cv.cv_folds(split)
    exclude = cv.buffer_exclusions(windows[["station_id", "lat_deg", "lon_deg"]], folds, sp["cv_buffer_km"])
    dt = cv.day_table(days, feats, None, forcing)
    fold_s = dt.station_id.map(folds)
    dt = dt[fold_s.notna()].assign(fold=fold_s[fold_s.notna()])
    f = f"cv_{fold}"
    train = dt[dt.fold != f]
    train = train[~train.station_id.isin(exclude.get(f, set()))]
    test = dt[dt.fold == f]
    if n_windows:
        rng = np.random.default_rng(seed)
        ids = rng.choice(train.window_id.unique(), n_windows, replace=False)
        train = train[train.window_id.isin(set(ids))]
        tids = rng.choice(test.window_id.unique(), min(n_windows, test.window_id.nunique()), replace=False)
        test = test[test.window_id.isin(set(tids))]
    return train, test, cols, cfg


class Net(nn.Module):
    """State-dict compatible with neural._BiLSTM (lstm.*, head.*)."""

    def __init__(self, n_in: int, hidden: int, bidirectional: bool = False):
        super().__init__()
        self.lstm = nn.LSTM(n_in, hidden, batch_first=True, bidirectional=bidirectional)
        self.head = nn.Linear((2 if bidirectional else 1) * hidden, 1)

    def forward(self, x, lengths=None, pack: bool = True):
        if pack:
            packed = nn.utils.rnn.pack_padded_sequence(x, lengths, batch_first=True, enforce_sorted=False)
            out, _ = self.lstm(packed)
            out, _ = nn.utils.rnn.pad_packed_sequence(out, batch_first=True, total_length=x.shape[1])
        else:
            out, _ = self.lstm(x)
        y = self.head(out)[..., 0]
        return y - y[:, :1]


def sync(dev):
    if dev.type == "mps":
        torch.mps.synchronize()
    elif dev.type == "cuda":
        torch.cuda.synchronize()

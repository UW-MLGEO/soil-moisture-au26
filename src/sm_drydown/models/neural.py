"""Neural core models trained directly on the probe's trajectory (docs/project_summary.md, Methods: models).

Both minimize the cell-equal day-weighted squared error of Δs_probe(t) on scored days (t >= 1), the same
loss the other models use (day_weight from sm_drydown.models.cv.day_table), with PyTorch on the CPU and
fixed seeds (params["seed"]). Precision (class attribute dtype): float64 for EndToEndParametric, whose
closed-form curve divides log(bracket) by 1 - q with q starting at 1 (float32 loses about a tenth of the
value there); float32 for SequenceModel since 2026-12-09 (about 2.2x faster than float64 for this LSTM;
predictions differ by ~1e-7). Results are deterministic for a given thread count. Window inputs are the run config's feature groups
(sm_drydown.prepare.features): numeric columns are standardized with the training rows' mean and SD,
missing values set to 0 with one missing-indicator per column that has any, categorical columns one-hot
encoded over the training levels (unseen levels: all zeros).

- EndToEndParametric (2b): a multilayer perceptron maps a window's inputs to the drydown parameters
  (s0, k_s, q, s*) of ds/dt = -k_s (s/s*)^q with s_w = 0 (normalized units), and the loss is
  taken on the closed-form trajectory Δs(t) = s(t) - s0 (sm_drydown.models.parametric.trajectory, the
  same form as the two-stage model 2a). No per-window curve fits or labels are needed. Positivity:
  s0, k_s and s* through softplus (s0 >= 1e-3, s* >= 1e-2), q = Q_FLOOR + softplus, capped at Q_MAX.
- SequenceModel (3): an LSTM over the window's days, forward in time by default (bidirectional false):
  the output at day t sees days 0..t only. A bidirectional pass would see the sequence's last day, and
  the sequence ends where the probe's window ends, so it would learn the probe-set window length (removed
  as an input 2026-12-09); params["bidirectional"] = True restores it. Each day's input is the broadcast
  window inputs plus the day's own allowed series (day_inputs: t, the product's s(t) and Δs(t), and the
  daily CHIRPS rain and gridMET PET of window_forcing.parquet, written by
  scripts/prepare/build_features.py) and an observed flag (days missing from the day table, i.e. not
  valid, are zero with flag 0). The output y(t) is a linear read-out of the hidden state and Δs_hat(t) = y(t) - y(0),
  so Δs_hat(0) = 0 by construction.

Hyperparameters (config params, tuned by sm_drydown.models.tuning.GridSearch where the config has a grid):
hidden, layers (MLP only), lr, weight_decay, epochs, batch_size (windows), seed.

Device (params["device"], default "cpu"; set by scripts/models/train.py --device). On the CPU the training loop is
the one above, unchanged. On a GPU (SequenceModel only; float32), _Torch._fit_device runs the same batches, loss
and optimizer with the tensors on the device, each batch cut to its longest window, no packing for the forward
LSTM (its output at day t sees days 0..t only, so the padded tail cannot change valid days) and one host sync
per epoch. Results equal the CPU loop's to float32 rounding, not bitwise; predictions are made on the CPU.
Speeds (2026-12-11, NLDAS fold 1, Apple M3, scratch benchmark): 2.7-8 ms per step at hidden 16-128 on the M3
GPU against 5.6-50 ms on one CPU thread.
"""

import numpy as np
import pandas as pd
import torch
from torch import nn

from sm_drydown.prepare.features import check_allowed

Q_FLOOR, Q_MAX = 1e-3, 10.0


def _inv_softplus(y: float) -> float:
    return float(np.log(np.expm1(y)))


class Encoder:
    """Window-input encoding fitted on training windows (standardize, missing indicators, one-hot)."""

    def fit(self, win: pd.DataFrame, cols):
        self.cols = list(cols)
        self.cat = [c for c in self.cols if not pd.api.types.is_numeric_dtype(win[c])]
        self.num = [c for c in self.cols if c not in self.cat]
        x = win[self.num].astype(float)
        self.mean = x.mean().fillna(0.0)
        self.sd = x.std().replace(0, 1).fillna(1.0)
        self.missing = [c for c in self.num if x[c].isna().any()]
        self.levels = {c: sorted(win[c].dropna().astype(str).unique()) for c in self.cat}
        return self

    def transform(self, win: pd.DataFrame) -> np.ndarray:
        x = ((win[self.num].astype(float) - self.mean) / self.sd)
        parts = [x.fillna(0.0).to_numpy(), win[self.missing].isna().to_numpy(float)]
        for c in self.cat:
            v = win[c].astype("string").fillna("\x00missing").to_numpy(object)
            parts.append(np.stack([(v == lv) for lv in self.levels[c]], axis=1).astype(float)
                         if self.levels[c] else np.zeros((len(win), 0)))
        return np.concatenate(parts, axis=1) if parts else np.zeros((len(win), 0))


def _grid(d: pd.DataFrame, columns, wins: pd.Index):
    """Rows (window_id, t) placed on a [windows, max t + 1] grid: values [W, L, C], observed [W, L],
    target, weight (scored days only) and the row positions (window index, t) for read-back."""
    wi = wins.get_indexer(d.window_id)
    t = d.t.to_numpy(int)
    L = int(t.max()) + 1 if len(t) else 1
    vals = np.zeros((len(wins), L, len(columns)))
    if columns:
        vals[wi, t] = np.nan_to_num(d[list(columns)].to_numpy(float))
    obs = np.zeros((len(wins), L))
    obs[wi, t] = 1.0
    y = np.zeros((len(wins), L))
    w = np.zeros((len(wins), L))
    if "probe_ds" in d:
        scored = (t >= 1) & np.isfinite(d.probe_ds.to_numpy(float))
        y[wi[scored], t[scored]] = d.probe_ds.to_numpy(float)[scored]
        w[wi[scored], t[scored]] = d.day_weight.to_numpy(float)[scored]
    return vals, obs, y, w, (wi, t)


class _Torch:
    """Shared fit/predict loop: subclasses define _prepare(d, fit) -> tensors dict and _forward(batch)."""

    defaults = {"hidden": 32, "lr": 1e-3, "weight_decay": 1e-4, "epochs": 60, "batch_size": 256, "seed": 0}
    dtype = torch.float64

    def __init__(self, feature_cols, params: dict):
        self.cols = list(feature_cols)
        check_allowed(self.cols)
        self.params = {**self.defaults, **params}

    def fit(self, train: pd.DataFrame, valid: pd.DataFrame | None = None):
        """Train on train. valid (optional; learning curves, scripts/evaluate/learning_curves.py): after every
        epoch the loss on all of train and on valid (the training loss: day-weighted squared Δs error, no
        gradient) goes to self.curve = [{"epoch", "train_loss", "valid_loss"}]. Scoring draws no random numbers,
        so the fitted model is the same with or without valid."""
        p = self.params
        dev = torch.device(str(p.get("device", "cpu")))
        if dev.type != "cpu" and self.dtype != torch.float32:
            raise ValueError(f"{type(self).__name__} trains in {self.dtype}: CPU only")
        torch.manual_seed(int(p["seed"]))
        rng = np.random.default_rng(int(p["seed"]))
        win = train.drop_duplicates("window_id")
        self.encoder = Encoder().fit(win, self.cols)
        data = self._prepare(train, fit=True)
        self.net = self._build(data)   # initialised on the CPU: the same weights on every device
        self.curve = []
        vdata = self._prepare(valid, fit=False) if valid is not None else None
        if dev.type != "cpu":
            return self._fit_device(data, rng, dev, vdata)
        opt = torch.optim.Adam(self.net.parameters(), lr=float(p["lr"]), weight_decay=float(p["weight_decay"]))
        n = data["w"].shape[0]
        bs = int(p["batch_size"])
        self.loss_history = []
        for _ in range(int(p["epochs"])):
            total = 0.0
            for b in np.array_split(rng.permutation(n), max(1, int(np.ceil(n / bs)))):
                b = torch.as_tensor(b)
                w = data["w"][b]
                if float(w.sum()) <= 0:
                    continue
                pred = self._forward({k: v[b] for k, v in data.items()})
                loss = (w * (pred - data["y"][b]) ** 2).sum() / w.sum()
                opt.zero_grad()
                loss.backward()
                opt.step()
                total += float(loss.detach()) * float(w.sum())
            self.loss_history.append(total / float(data["w"].sum()))
            if vdata is not None:
                self._log_curve(data, vdata, self._forward)
        return self

    def _log_curve(self, data: dict, vdata: dict, forward) -> None:
        """Append this epoch's loss on all training windows and on the validation windows."""
        with torch.no_grad():
            self.net.eval()
            loss = [float((d["w"] * (forward(d) - d["y"]) ** 2).sum() / d["w"].sum()) for d in (data, vdata)]
            self.net.train()
        self.curve.append({"epoch": len(self.curve) + 1, "train_loss": loss[0], "valid_loss": loss[1]})

    def _fit_device(self, data: dict, rng, dev, vdata: dict | None = None):
        """The training loop on a GPU (params["device"], e.g. "mps" or "cuda"): the same batches, loss and
        optimizer as the CPU loop, with the tensors moved to the device once, each batch cut to its longest
        window (_batch), no packing for the forward LSTM (_forward_device), and one host sync per epoch (the
        zero-weight check uses per-window weight sums computed once; the epoch loss is summed in float64 in
        the CPU loop's order). The trained net is moved back to the CPU, so predict and pickling are as
        before. Results equal the CPU loop's to float32 rounding (about 1e-7 on predictions in short fits),
        not bitwise.

        params["compile"] (e.g. "reduce-overhead", train.py --compile; off by default): the loss is computed by
        torch.compile in that mode (CUDA graphs for reduce-overhead), every batch padded to the full window
        length so the shapes are static, and Adam runs as one fused kernel. Same batches and loss; the
        prediction difference from the CPU loop is checked by scripts/benchmark/lstm/pilot_gpu.py."""
        p = self.params
        self.net = self.net.to(dev)
        compiled = self._compiled_loss(str(p["compile"])) if p.get("compile") else None
        opt = torch.optim.Adam(self.net.parameters(), lr=float(p["lr"]), weight_decay=float(p["weight_decay"]),
                               **({"fused": True} if compiled is not None else {}))
        n = data["w"].shape[0]
        bs = int(p["batch_size"])
        wsum = data["w"].sum(1).numpy()
        total_w = float(data["w"].sum())
        on_dev = {k: v.to(dev) for k, v in data.items() if k in ("x", "y", "w", "t")}
        if vdata is not None:   # learning curves: both sets on the device, scored whole after every epoch
            v_dev = {k: v.to(dev) for k, v in vdata.items() if k in ("x", "y", "w", "t")}
            curve_sets = (self._batch(on_dev, data, np.arange(n), dev),
                          self._batch(v_dev, vdata, np.arange(len(vdata["w"])), dev))
        self.loss_history = []
        for _ in range(int(p["epochs"])):
            steps = []
            for b in np.array_split(rng.permutation(n), max(1, int(np.ceil(n / bs)))):
                if wsum[b].sum() <= 0:
                    continue
                if compiled is not None:
                    batch = self._batch(on_dev, data, b, dev, full=True)
                    torch.compiler.cudagraph_mark_step_begin()
                    loss, ws = compiled(batch["x"], batch["y"], batch["w"])
                else:
                    batch = self._batch(on_dev, data, b, dev)
                    pred = self._forward_device(batch)
                    ws = batch["w"].sum()
                    loss = (batch["w"] * (pred - batch["y"]) ** 2).sum() / ws
                opt.zero_grad()
                loss.backward()
                opt.step()
                steps.append(torch.stack([loss.detach(), ws.detach()]))
            total = 0.0
            for loss_b, w_b in (torch.stack(steps).cpu().double().tolist() if steps else []):
                total += loss_b * w_b
            self.loss_history.append(total / total_w)
            if vdata is not None:
                self._log_curve(*curve_sets, self._forward_device)
        self.net = self.net.cpu()
        return self

    def _batch(self, on_dev: dict, data: dict, b, dev, full: bool = False) -> dict:
        raise NotImplementedError(f"{type(self).__name__}: no device training loop")

    def _compiled_loss(self, mode: str):
        raise NotImplementedError(f"{type(self).__name__}: no compiled training loop")

    def _forward_device(self, b):
        return self._forward(b)

    def predict(self, test: pd.DataFrame) -> np.ndarray:
        data = self._prepare(test, fit=False)
        with torch.no_grad():
            self.net.eval()
            pred = self._forward(data).numpy()
            self.net.train()
        wi, t = data["rows"]
        out = pred[wi, t].astype(float)
        out[t == 0] = 0.0
        return out


class _MLP(nn.Module):
    def __init__(self, n_in: int, hidden: int, layers: int, n_out: int):
        super().__init__()
        mods, k = [], n_in
        for _ in range(layers):
            mods += [nn.Linear(k, hidden), nn.ReLU()]
            k = hidden
        self.body = nn.Sequential(*mods)
        self.head = nn.Linear(k, n_out)

    def forward(self, x):
        return self.head(self.body(x))


def trajectory_torch(t, s0, k, q, sstar):
    """Torch form of sm_drydown.models.parametric.trajectory (q = 1 nudged to 1 + 1e-6), in log space."""
    q = torch.where((q - 1).abs() < 1e-6, torch.full_like(q, 1 + 1e-6), q)
    r = (s0 / sstar).clamp(min=1e-6)
    bracket = torch.exp((1 - q) * torch.log(r)) - (1 - q) * k * t / sstar
    return sstar * torch.exp(torch.log(bracket.clamp(min=1e-12)) / (1 - q))


class EndToEndParametric(_Torch):
    defaults = {**_Torch.defaults, "layers": 2, "epochs": 80}
    # initial parameters (normalized units, per day) before any training: a gentle convex decline
    INIT = {"s0": 0.5, "k": 0.03, "q": 1.0, "sstar": 0.8}

    def _prepare(self, d, fit):
        wins = pd.Index(d.window_id.drop_duplicates())
        x = self.encoder.transform(d.drop_duplicates("window_id").set_index("window_id").loc[wins].reset_index())
        _, obs, y, w, rows = _grid(d, [], wins)
        L = obs.shape[1]
        out = {"x": torch.as_tensor(x, dtype=self.dtype), "t": torch.arange(L, dtype=self.dtype).expand(len(wins), L).clone(),
               "y": torch.as_tensor(y, dtype=self.dtype), "w": torch.as_tensor(w, dtype=self.dtype)}
        if not fit:
            out["rows"] = rows
        return out

    def _build(self, data):
        p = self.params
        net = _MLP(data["x"].shape[1], int(p["hidden"]), int(p["layers"]), 4).to(self.dtype)
        with torch.no_grad():
            net.head.weight.mul_(0.1)
            net.head.bias.copy_(torch.tensor([_inv_softplus(self.INIT["s0"] - 1e-3), _inv_softplus(self.INIT["k"]),
                                              _inv_softplus(self.INIT["q"] - Q_FLOOR),
                                              _inv_softplus(self.INIT["sstar"] - 1e-2)], dtype=self.dtype))
        return net

    def _params(self, x):
        raw = self.net(x)
        sp = nn.functional.softplus
        return (1e-3 + sp(raw[:, 0]), sp(raw[:, 1]) + 1e-8, (Q_FLOOR + sp(raw[:, 2])).clamp(max=Q_MAX),
                1e-2 + sp(raw[:, 3]))

    def _forward(self, b):
        s0, k, q, sstar = (v[:, None] for v in self._params(b["x"]))
        return trajectory_torch(b["t"], s0, k, q, sstar) - s0

    def predict_params(self, test: pd.DataFrame) -> pd.DataFrame:
        win = test.drop_duplicates("window_id")
        with torch.no_grad():
            s0, k, q, sstar = (v.numpy() for v in self._params(torch.as_tensor(self.encoder.transform(win), dtype=self.dtype)))
        return pd.DataFrame({"window_id": win.window_id.to_numpy(), "s0_hat": s0, "k_hat": k, "q_hat": q,
                             "sstar_hat": sstar})


DAY_INPUTS = ["product_s", "product_ds", "day_rain_mm", "day_pet_mm", "day_rain_cum_mm", "day_pet_cum_mm"]


class _BiLSTM(nn.Module):
    def __init__(self, n_in: int, hidden: int, bidirectional: bool = True):
        super().__init__()
        self.lstm = nn.LSTM(n_in, hidden, batch_first=True, bidirectional=bidirectional)
        self.head = nn.Linear((2 if bidirectional else 1) * hidden, 1)

    def forward(self, x, lengths=None):
        """lengths None: no packing. Only for the forward LSTM, whose output at day t sees days 0..t only, so
        padded days after a window's end leave its valid days unchanged (they carry zero loss weight)."""
        if lengths is None:
            out, _ = self.lstm(x)
        else:
            packed = nn.utils.rnn.pack_padded_sequence(x, lengths, batch_first=True, enforce_sorted=False)
            out, _ = self.lstm(packed)
            out, _ = nn.utils.rnn.pad_packed_sequence(out, batch_first=True, total_length=x.shape[1])
        y = self.head(out)[..., 0]
        return y - y[:, :1]


class SequenceModel(_Torch):
    defaults = {**_Torch.defaults, "epochs": 40, "day_inputs": DAY_INPUTS, "t_scale": 30.0, "bidirectional": False}
    dtype = torch.float32

    def _prepare(self, d, fit):
        day = list(self.params["day_inputs"])
        missing = [c for c in day if c not in d]
        if missing:
            raise ValueError(f"sequence model: day inputs {missing} not in the day table "
                             "(build window_forcing.parquet with scripts/prepare/build_features.py)")
        if fit:
            v = d[day].astype(float)
            self.day_mean, self.day_sd = v.mean().fillna(0.0), v.std().replace(0, 1).fillna(1.0)
        wins = pd.Index(d.window_id.drop_duplicates())
        x = self.encoder.transform(d.drop_duplicates("window_id").set_index("window_id").loc[wins].reset_index())
        z = d.assign(**{c: (d[c].astype(float) - self.day_mean[c]) / self.day_sd[c] for c in day})
        vals, obs, y, w, rows = _grid(z, day, wins)
        W, L = obs.shape
        tt = np.broadcast_to(np.arange(L) / float(self.params["t_scale"]), (W, L))
        seq = np.concatenate([np.broadcast_to(x[:, None, :], (W, L, x.shape[1])), vals, obs[..., None], tt[..., None]],
                             axis=2)
        lengths = torch.as_tensor(d.groupby("window_id").t.max().reindex(wins).to_numpy(int) + 1)
        out = {"x": torch.as_tensor(seq, dtype=self.dtype), "len": lengths, "y": torch.as_tensor(y, dtype=self.dtype),
               "w": torch.as_tensor(w, dtype=self.dtype)}
        if not fit:
            out["rows"] = rows
        return out

    def _build(self, data):
        return _BiLSTM(data["x"].shape[2], int(self.params["hidden"]), bool(self.params["bidirectional"])).to(self.dtype)

    def _forward(self, b):
        return self.net(b["x"], b["len"])

    def _batch(self, on_dev, data, b, dev, full=False):
        """Rows b on the device, cut to their longest window (full: all days, for static shapes)."""
        L = on_dev["x"].shape[1] if full else int(data["len"][b].max())
        i = torch.as_tensor(b, device=dev)
        return {"x": on_dev["x"][i, :L], "y": on_dev["y"][i, :L], "w": on_dev["w"][i, :L], "len": data["len"][b]}

    def _forward_device(self, b):
        # a bidirectional pass would see the padded days: it keeps packing (lengths stay on the CPU)
        return self.net(b["x"], b["len"] if self.params["bidirectional"] else None)

    def _compiled_loss(self, mode):
        """The batch loss of the forward LSTM, compiled (static shapes; padded days carry zero weight)."""
        if self.params["bidirectional"]:
            raise ValueError("compile: forward LSTM only (a bidirectional pass would see the padded days)")
        # each fit compiles its own net: clear what earlier fits in this process compiled, or torch.compile
        # stops recompiling after its cache limit (8 per function) and silently runs uncompiled
        torch._dynamo.reset()
        net = self.net

        def loss_fn(x, y, w):
            ws = w.sum()
            return (w * (net(x) - y) ** 2).sum() / ws, ws
        return torch.compile(loss_fn, mode=mode, dynamic=False)

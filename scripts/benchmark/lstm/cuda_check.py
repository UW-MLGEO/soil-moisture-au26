"""Long-fit equivalence and determinism of the LSTM training loop on CPU vs CUDA (docs/compute_table.md).

    PYTHONPATH=scripts/benchmark/lstm pixi run python scripts/benchmark/lstm/cuda_check.py --device mps \
        --out output/benchmarks/lstm/mps_check.json [--n-train 4000 --n-test 2000]   # or --device cuda

Fits the forward LSTM (common.Net, same parameters as neural._BiLSTM) on a random subset of the fold-1 training
tensors with the result-preserving loop (per-batch trim, tensors on the device, one host sync per epoch) and
compares, on held-out windows (valid days only, predictions always made on CPU with packing):
- cpu_pack: the repo's setting (CPU, packed, 1 thread) = reference;
- cpu_nopack: CPU without packing (how far the unpacked loop drifts over a long fit);
- cuda_* : CUDA with and without packing, with deterministic settings (twice, to test run-to-run identity)
  and with the defaults (twice).
Settings: (hidden 64, 80 epochs) and (hidden 128, 20 epochs), lr 1e-4, batch 256, weight decay 1e-4, seed 0.
"""

import argparse
import json
import time

import numpy as np
import torch

from common import Net, load_tensors


def fit(d, dev, hidden, epochs, lr, pack, seed=0, bs=256):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    x, y, w, lens = d["x"], d["y"], d["w"], d["len"].numpy()
    net = Net(x.shape[2], hidden).to(dev)  # initialised on CPU, then moved: same weights on every device
    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=1e-4)
    X, Y, W = x.to(dev), y.to(dev), w.to(dev)
    wsum = w.sum(1).numpy()
    total_w = float(w.sum())
    n, hist = x.shape[0], []
    t0 = time.perf_counter()
    for _ in range(epochs):
        steps = []
        for b in np.array_split(rng.permutation(n), max(1, int(np.ceil(n / bs)))):
            if wsum[b].sum() <= 0:
                continue
            Lb = int(lens[b].max())
            bi = torch.as_tensor(b, device=dev)
            xb, yb, wb = X[bi, :Lb], Y[bi, :Lb], W[bi, :Lb]
            pred = net(xb, torch.as_tensor(lens[b]), pack=pack)
            ws = wb.sum()
            loss = (wb * (pred - yb) ** 2).sum() / ws
            opt.zero_grad()
            loss.backward()
            opt.step()
            steps.append(torch.stack([loss.detach(), ws.detach()]))
        tot = 0.0
        for l, s in torch.stack(steps).cpu().double().tolist():
            tot += l * s
        hist.append(tot / total_w)
    if dev.type == "cuda":
        torch.cuda.synchronize()
    elif dev.type == "mps":
        torch.mps.synchronize()
    return net.cpu(), np.array(hist), time.perf_counter() - t0


def predict(net, d):
    with torch.no_grad():
        net.eval()
        p = net(d["x"], d["len"], pack=True).numpy()
    L = p.shape[1]
    valid = np.arange(L)[None, :] < d["len"].numpy()[:, None]
    return p, valid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-train", type=int, default=4000)
    ap.add_argument("--n-test", type=int, default=2000)
    ap.add_argument("--device", default="cuda", help="the GPU device: cuda or mps (run names keep the cuda_ prefix)")
    a = ap.parse_args()
    torch.set_num_threads(1)
    data = load_tensors(1)
    rng = np.random.default_rng(0)
    idx = rng.permutation(data["x"].shape[0])
    tr = {k: v[torch.as_tensor(idx[:a.n_train])] for k, v in data.items() if k in ("x", "y", "w", "len")}
    te = {k: v[torch.as_tensor(idx[a.n_train:a.n_train + a.n_test])] for k, v in data.items() if k in ("x", "y", "w", "len")}
    cuda = torch.device(a.device)
    out = {"torch": torch.__version__, "device": a.device, "cuda": torch.version.cuda,
           "cudnn": torch.backends.cudnn.version() if a.device == "cuda" else None,
           "gpu": torch.cuda.get_device_name(0) if a.device == "cuda" else a.device, "n_train": a.n_train, "n_test": a.n_test, "settings": []}

    def det(flag):
        torch.use_deterministic_algorithms(flag)
        torch.backends.cudnn.deterministic = flag
        torch.backends.cudnn.benchmark = False

    for hidden, epochs in [(64, 80), (128, 20)]:
        runs = {}
        plan = [("cpu_pack", torch.device("cpu"), True, False), ("cpu_nopack", torch.device("cpu"), False, False),
                ("cuda_nopack_det", cuda, False, True), ("cuda_nopack_det_rep", cuda, False, True),
                ("cuda_pack_det", cuda, True, True),
                ("cuda_nopack_default", cuda, False, False), ("cuda_nopack_default_rep", cuda, False, False)]
        for name, dev, pack, deterministic in plan:
            try:
                det(deterministic)
                net, hist, sec = fit(tr, dev, hidden, epochs, 1e-4, pack)
                p, valid = predict(net, te)
                runs[name] = (p, hist, sec, valid)
                print(f"h{hidden} e{epochs} {name}: {sec:.1f} s, final loss {hist[-1]:.6g}", flush=True)
            except Exception as e:
                runs[name] = None
                print(f"h{hidden} e{epochs} {name}: ERROR {type(e).__name__}: {str(e)[:300]}", flush=True)
                out.setdefault("errors", {})[f"h{hidden}_{name}"] = f"{type(e).__name__}: {str(e)[:300]}"
        det(False)
        ref = runs.get("cpu_pack")
        rec = {"hidden": hidden, "epochs": epochs, "seconds": {k: (v[2] if v else None) for k, v in runs.items()}}
        if ref:
            p0, h0, _, valid = ref
            yt, wt = te["y"].numpy(), te["w"].numpy()
            rec["ref_test_rmse"] = float(np.sqrt((wt * (p0 - yt) ** 2).sum() / wt.sum()))
            rec["pred_max_abs"] = float(np.abs(p0[valid]).max())
            for k, v in runs.items():
                if v and k != "cpu_pack":
                    rec[f"{k}_vs_cpu_pack"] = {"pred_max_abs_diff": float(np.abs(v[0][valid] - p0[valid]).max()),
                                               "loss_hist_max_abs_diff": float(np.abs(v[1] - h0).max()),
                                               "test_rmse": float(np.sqrt((wt * (v[0] - yt) ** 2).sum() / wt.sum()))}
        for x_, y_ in [("cuda_nopack_det", "cuda_nopack_det_rep"), ("cuda_nopack_default", "cuda_nopack_default_rep"),
                       ("cuda_nopack_det", "cuda_pack_det")]:
            if runs.get(x_) and runs.get(y_):
                rec[f"{x_}_vs_{y_}"] = {"bitwise_equal": bool(np.array_equal(runs[x_][0], runs[y_][0])),
                                        "pred_max_abs_diff": float(np.abs(runs[x_][0] - runs[y_][0]).max())}
        out["settings"].append(rec)
        with open(a.out, "w") as fh:
            json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

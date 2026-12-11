"""Time training steps of the SequenceModel LSTM under loop/device variants on real fold-1 tensors.

    PYTHONPATH=scripts/benchmark/lstm pixi run python scripts/benchmark/lstm/bench.py --device cpu --threads 1 --hidden 16 32 64 128 \
        --variants base nopack trim resident_nosync equiv --out output/benchmarks/lstm/results.jsonl

Variant flags (see VARIANTS): pack (pack_padded_sequence as in neural.py), trim (slice each batch to its own
max length), resident (all tensors on the device once; index there; else index on host and copy the batch),
sync (the current per-step host syncs: float(w.sum()) check and float(loss.detach()) * float(w.sum())),
compile (torch.compile on the net), bucket (batches of windows of similar length; CHANGES batches), bs, amp
(autocast dtype; CHANGES numerics), static (feed only the per-day channels: a timing bound for not
broadcasting the window inputs; CHANGES the model unless re-implemented equivalently).

Timing: fresh net (seed 0) per config, `--warmup` steps, then `--blocks` blocks of `--steps` steps with a
device sync at each block boundary only (so removed per-step syncs show up); ms/step = median over blocks;
s/epoch = ms/step x batches per epoch. For bucket, one full epoch is timed instead (step times vary by bucket).
"""

import argparse
import json
import time

import numpy as np
import torch

from common import DATA, Net, load_tensors, sync

BASE = dict(pack=True, trim=False, resident=False, sync=True, compile=False, bucket=False, bs=256, amp=None,
            static=True)
VARIANTS = {
    "base": {},
    "nopack": dict(pack=False),
    "trim": dict(trim=True),
    "nopack_trim": dict(pack=False, trim=True),
    "resident_nosync": dict(resident=True, sync=False),
    "equiv": dict(pack=False, trim=True, resident=True, sync=False),
    "equiv_compile": dict(pack=False, trim=True, resident=True, sync=False, compile=True),
    "equiv_bucket": dict(pack=False, trim=True, resident=True, sync=False, bucket=True),
    "equiv_bs512": dict(pack=False, trim=True, resident=True, sync=False, bs=512),
    "equiv_bs1024": dict(pack=False, trim=True, resident=True, sync=False, bs=1024),
    "equiv_bs2048": dict(pack=False, trim=True, resident=True, sync=False, bs=2048),
    "equiv_fp16": dict(pack=False, trim=True, resident=True, sync=False, amp="float16"),
    "equiv_bf16": dict(pack=False, trim=True, resident=True, sync=False, amp="bfloat16"),
    "equiv_daychan": dict(pack=False, trim=True, resident=True, sync=False, static=False),
}


def batches(n, bs, rng, lengths=None, bucket=False):
    if not bucket:
        return np.array_split(rng.permutation(n), max(1, int(np.ceil(n / bs))))
    order = np.lexsort((rng.random(n), lengths))  # by length, random ties
    bl = [order[i:i + bs] for i in range(0, n, bs)]
    return [bl[i] for i in rng.permutation(len(bl))]


def run(cfg, data, dev, hidden, a):
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    x, y, w, lens = data["x"], data["y"], data["w"], data["len"]
    if not cfg["static"]:
        x = x[:, :, -8:].contiguous()  # the 6 day inputs + observed flag + t
    n, L, C = x.shape
    lens_np = lens.numpy()
    wsum_np = w.sum(1).numpy()
    net = Net(C, hidden).to(dev)
    model = torch.compile(net) if cfg["compile"] else net
    opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=1e-4)
    if cfg["resident"]:
        X, Y, Wt = x.to(dev), y.to(dev), w.to(dev)
    else:
        X, Y, Wt = x, y, w
    amp = getattr(torch, cfg["amp"]) if cfg["amp"] else None
    total = torch.zeros((), device=dev) if not cfg["sync"] else 0.0

    def step(b):
        nonlocal total
        Lb = int(lens_np[b].max()) if cfg["trim"] else L
        if cfg["resident"]:
            bi = torch.as_tensor(b, device=dev)
            xb, yb, wb = X[bi, :Lb], Y[bi, :Lb], Wt[bi, :Lb]
        else:
            bi = torch.as_tensor(b)
            wb = Wt[bi, :Lb]
            if cfg["sync"] and float(wb.sum()) <= 0:
                return
            xb, yb, wb = X[bi, :Lb].to(dev), Y[bi, :Lb].to(dev), wb.to(dev)
        if not cfg["sync"] and wsum_np[b].sum() <= 0:  # host-side check from precomputed weights
            return
        if cfg["resident"] and cfg["sync"] and float(wb.sum()) <= 0:
            return
        lb = torch.as_tensor(lens_np[b])  # CPU int64, as pack_padded_sequence requires
        if amp is not None:
            with torch.autocast(device_type=dev.type, dtype=amp):
                pred = model(xb, lb, pack=cfg["pack"])
            pred = pred.float()
        else:
            pred = model(xb, lb, pack=cfg["pack"])
        ws = wb.sum()
        loss = (wb * (pred - yb) ** 2).sum() / ws
        opt.zero_grad()
        loss.backward()
        opt.step()
        if cfg["sync"]:
            total += float(loss.detach()) * float(ws)
        else:
            total = total + loss.detach() * ws

    bl = batches(n, cfg["bs"], rng, lens_np, cfg["bucket"])
    nb = len(bl)
    it = iter(range(10 ** 9))

    def nxt():
        return bl[next(it) % nb]

    nw = nb if a.warmup < 0 else a.warmup + (10 if cfg["compile"] else 0)  # -1: one full epoch
    t0 = time.perf_counter()
    for _ in range(nw):
        step(nxt())
    if not cfg["sync"]:
        float(total)
    sync(dev)
    warm = dict(warmup_steps=nw, warmup_ms_step=1000 * (time.perf_counter() - t0) / nw)
    if cfg["bucket"]:
        t0 = time.perf_counter()
        for b in bl:
            step(b)
        float(total)
        sync(dev)
        ep = time.perf_counter() - t0
        return dict(ms_step=1000 * ep / nb, s_epoch=ep, batches=nb, blocks=[1000 * ep / nb], **warm)
    per = []
    for _ in range(a.blocks):
        t0 = time.perf_counter()
        for _ in range(a.steps):
            step(nxt())
        if not cfg["sync"]:
            float(total)
        sync(dev)
        per.append(1000 * (time.perf_counter() - t0) / a.steps)
    ms = float(np.median(per))
    return dict(ms_step=ms, s_epoch=ms * nb / 1000, batches=nb, blocks=per, **warm)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", default="cpu")
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--hidden", type=int, nargs="+", default=[16, 32, 64, 128])
    p.add_argument("--variants", nargs="+", default=["base"])
    p.add_argument("--warmup", type=int, default=5, help="warm-up steps; -1: one full epoch")
    p.add_argument("--blocks", type=int, default=3)
    p.add_argument("--steps", type=int, default=10)
    p.add_argument("--fold", type=int, default=1)
    p.add_argument("--out", default=str(DATA / "results.jsonl"))
    a = p.parse_args()
    torch.set_num_threads(a.threads)
    dev = torch.device(a.device)
    data = load_tensors(a.fold)
    for v in a.variants:
        cfg = {**BASE, **VARIANTS[v]}
        for h in a.hidden:
            rec = dict(warmup_arg=a.warmup, device=a.device, threads=a.threads, hidden=h, variant=v, torch=torch.__version__)
            try:
                rec.update(run(cfg, data, dev, h, a))
            except Exception as e:  # record and continue (e.g. unsupported op on MPS)
                rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            print(json.dumps({k: (round(v_, 2) if isinstance(v_, float) else v_) for k, v_ in rec.items()
                              if k != "blocks"}), flush=True)
            with open(a.out, "a") as fh:
                fh.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()

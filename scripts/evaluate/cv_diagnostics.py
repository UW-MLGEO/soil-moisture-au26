"""Per-fold skill, error by day since rain, and tuning wall times of the tuned CV runs (CV only; the test regions
are never read).

    pixi run python scripts/evaluate/cv_diagnostics.py [--models-root output/models] [--n-boot 1000] \
        > docs/tuning_cv_diagnostics.md

Prerequisites, per run (the three CHIRPS-window runs of scripts/evaluate/cv_summary.py): the tuned run with its
predictions.parquet and progress.log, and scripts/evaluate/evaluate.py (window_scores.csv). Writes into each run
dir and prints the tables as markdown:
- fold_skill.csv: per outer fold, each model's cell-equal trajectory RMSE and its skill against the uncorrected
  product, plus LSTM vs boosting and boosting vs boosting without covariates (RQ3), on the windows both scored
  (the value of sm_drydown.evaluate.trajectory.skill_intervals; point values only, one fold is ~20% of the cells).
- day_errors.csv: error by day since rain. The CHIRPS windows start at a rain event (day 0), so day t is days
  since that rain. Per day t >= 1: cell-equal RMSE (square root of the mean over cells of each cell's mean
  squared error of Δs on day t; normalized units) and skill against the uncorrected product on the same
  window-days, with a paired 95% interval resampling 300 km CV blocks (cells without a block count as their own).
  Days with fewer than 10 cells are left out.
- tuning_times.csv: wall time of each model's train.py calls per fold and round (progress.log: a call's start
  line to its "finished" line), with the grid workers per fold; calls that never finished (a cancelled or
  preempted job) are listed as lost time.
"""

import argparse
import json
import re
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from sm_drydown.evaluate import trajectory as T
from sm_drydown.utils import paths

RUNS = {"NLDAS (surface)": "2015-2025_nldas_rainwin10e2_cv",
        "L4 surface": "2015-2025_l4_rainwin10e2_cv_layer-surface",
        "L4 root zone": "2015-2025_l4_rainwin10e2_cv_layer-rootzone"}
MODELS = ["climatology", "global_rescale", "parametric_end_to_end", "boosting", "sequence_lstm"]
LABEL = {"uncorrected": "Uncorrected", "climatology": "Climatology (pooled)", "global_rescale": "Global rescale",
         "parametric_end_to_end": "Parametric e2e", "boosting": "Boosting", "sequence_lstm": "LSTM",
         "boosting_no_covariates": "Boosting, no covariates"}
PAIRS = [("sequence_lstm", "boosting"), ("boosting", "boosting_no_covariates")]
MIN_CELLS = 10
LINE = re.compile(r"^(\S+ \S+)Z fold (\d+): (finished )?(.+?)(?: \((\d+) workers(?:, update)?\))?$")


def point_skill(model: pd.DataFrame, ref: pd.DataFrame) -> float:
    """1 - RMSE_model / RMSE_ref, cell-equal, on the windows both scored (the value of
    sm_drydown.evaluate.trajectory.skill_intervals, without intervals)."""
    both = model[["window_id", "cell_id", "traj_rmse"]].merge(ref[["window_id", "traj_rmse"]], on="window_id",
                                                              suffixes=("", "_ref")).dropna()
    if both.empty:
        return np.nan
    pm = both.groupby("cell_id")[["traj_rmse", "traj_rmse_ref"]].mean()
    return float(1 - pm.traj_rmse.mean() / pm.traj_rmse_ref.mean())


def fold_skill(ws: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fold, g in ws.groupby("fold"):
        for m in MODELS + ["boosting_no_covariates"]:
            gm = g[g.model == m]
            if gm.empty:
                continue
            rows.append({"fold": fold, "model": m, "ref": "uncorrected", "n_cells": gm.cell_id.nunique(),
                         "traj_rmse": T.central(gm.traj_rmse, gm.cell_id),
                         "skill": point_skill(gm, g[g.model == "uncorrected"])})
        for m, ref in PAIRS:
            gm, gr = g[g.model == m], g[g.model == ref]
            if len(gm) and len(gr):
                rows.append({"fold": fold, "model": m, "ref": ref, "n_cells": gm.cell_id.nunique(),
                             "traj_rmse": np.nan, "skill": point_skill(gm, gr)})
    return pd.DataFrame(rows)


def day_errors(scored: pd.DataFrame, cell_block: pd.Series | None, n_boot: int, seed: int = 0) -> pd.DataFrame:
    rows = []
    s = scored.assign(e2=(scored.ds_hat - scored.probe_ds) ** 2)
    ref = s[s.model == "uncorrected"][["window_id", "t", "e2"]]
    rng = np.random.default_rng(seed)
    for (m, t), g in s[s.model.isin(MODELS + ["uncorrected", "boosting_no_covariates"])].groupby(["model", "t"]):
        per = g.groupby("cell_id").e2.mean()
        if len(per) < MIN_CELLS:
            continue
        row = {"model": m, "t": int(t), "n_cells": len(per), "n_windows": g.window_id.nunique(),
               "rmse": float(np.sqrt(per.mean())), "skill": np.nan, "block_ci_lo": np.nan, "block_ci_hi": np.nan}
        if m != "uncorrected":
            both = g[["window_id", "t", "cell_id", "e2"]].merge(ref, on=["window_id", "t"], suffixes=("", "_ref"))
            pc = both.groupby("cell_id")[["e2", "e2_ref"]].mean()
            a, b = pc.e2.to_numpy(), pc.e2_ref.to_numpy()
            row["skill"] = float(1 - np.sqrt(a.mean()) / np.sqrt(b.mean()))
            if cell_block is not None and n_boot:
                blk = pc.index.to_series().map(cell_block)
                blk = blk.where(blk.notna(), "cell:" + pc.index.to_series().astype(str)).astype(str).to_numpy()
                gb = pd.DataFrame({"a": a, "b": b, "n": 1.0, "g": blk}).groupby("g")[["a", "b", "n"]].sum()
                if len(gb) >= 5:
                    idx = rng.integers(0, len(gb), (n_boot, len(gb)))
                    A, B = gb.a.to_numpy()[idx].sum(1), gb.b.to_numpy()[idx].sum(1)
                    row["block_ci_lo"], row["block_ci_hi"] = np.quantile(1 - np.sqrt(A) / np.sqrt(B), [0.025, 0.975])
        rows.append(row)
    return pd.DataFrame(rows)


def tuning_times(progress: Path) -> pd.DataFrame:
    """Rows (fold, models, workers, start, end, hours, status): status "finished" (its finished line), "merged"
    (ended at a "merged round" line without a finished line: the driver before 2026-12-11 ran a round's models in
    one call and wrote none) or "lost" (cut off by a driver restart, i.e. a cancelled or preempted job)."""
    open_calls, rows = {}, []

    def close(key, ts, status):
        t0, w = open_calls.pop(key)
        rows.append({"fold": key[0], "models": key[1], "workers": w, "start": t0, "end": ts, "status": status,
                     "hours": (pd.Timestamp(ts) - pd.Timestamp(t0)).total_seconds() / 3600})

    for line in progress.read_text().splitlines():
        ts = line[:19]
        if " start: " in line or " merged round " in line:
            for key in list(open_calls):
                close(key, ts, "lost" if " start: " in line else "merged")
            continue
        m = LINE.match(line)
        if not m:
            continue
        _, fold, fin, models, workers = m.groups()
        key = (int(fold), models)
        if fin:
            if key in open_calls:
                close(key, ts, "finished")
        else:
            if key in open_calls:
                close(key, ts, "lost")
            open_calls[key] = (ts, int(workers) if workers else None)
    return pd.DataFrame(rows)


def f(x, d=3):
    return "–" if pd.isna(x) else f"{x:.{d}f}"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--models-root", type=Path, default=Path("output/models"))
    p.add_argument("--n-boot", type=int, default=1000)
    a = p.parse_args()
    out = ["# Tuned CV diagnostics on the CHIRPS windows (CV only)\n",
           "Generated by `pixi run python scripts/evaluate/cv_diagnostics.py > docs/tuning_cv_diagnostics.md`. "
           "Out-of-fold predictions of the five spatial CV folds, 2015–2025; Δs in normalized units; cell-equal. "
           "The held-out test regions are not scored.\n"]
    for name, run in RUNS.items():
        d = a.models_root / run
        if not (d / "window_scores.csv").exists():
            out.append(f"## {name}\n\nnot scored yet\n")
            continue
        man = json.loads((d / "manifest.json").read_text())
        ws = pd.read_csv(d / "window_scores.csv")
        fs = fold_skill(ws)
        fs.to_csv(d / "fold_skill.csv", index=False)
        out.append(f"## {name}\n\n### Skill per outer fold\n")
        folds = sorted(fs.fold.unique())
        out.append("| Model | Skill vs | " + " | ".join(folds) + " | Range | Folds > 0 |")
        out.append("|---|---|" + "---|" * (len(folds) + 2))
        for (m, ref), g in fs.groupby(["model", "ref"], sort=False):
            v = g.set_index("fold").skill.reindex(folds)
            out.append(f"| {LABEL[m]} | {LABEL[ref]} | " + " | ".join(f(x) for x in v) +
                       f" | {f(v.min())} to {f(v.max())} | {int((v > 0).sum())} of {v.notna().sum()} |")

        wdir = paths.local_data_path(man["windows_dir"])
        feats = paths.local_data_path(man["features"])
        windows = pd.read_parquet(wdir / "windows.parquet").drop(columns=["cell_id"], errors="ignore").merge(
            pd.read_parquet(feats, columns=["window_id", "cell_id"]), on="window_id", how="left")
        cell_block = None
        split = Path(man.get("split") or "config/split_assignment.csv")
        if split.exists():
            sp = pd.read_csv(split).set_index("station_id")
            if "block_id" in sp:
                cell_block = T.cell_blocks(windows.dropna(subset=["cell_id"]), sp.block_id)
        pred = pd.read_parquet(d / "predictions.parquet")
        scored = T.score_days(pred, pd.read_parquet(wdir / "window_days.parquet"), windows)
        de = day_errors(scored, cell_block, a.n_boot)
        de.to_csv(d / "day_errors.csv", index=False)
        out.append(f"\n### Error by day since rain (day 0 = the CHIRPS rain event; days with >= {MIN_CELLS} cells)\n")
        out.append("RMSE of Δs (normalized units); in brackets, skill vs uncorrected [300 km block 95% CI]. Windows "
                   "have different lengths (they end where the probe's drydown ends), so later days hold only the "
                   "longer windows.\n")
        ms = ["uncorrected"] + MODELS
        out.append("| Day | cells | " + " | ".join(LABEL[m] for m in ms) + " |")
        out.append("|---|---|" + "---|" * len(ms))
        for t, g in de.groupby("t"):
            g = g.set_index("model")
            cells = []
            for m in ms:
                if m not in g.index:
                    cells.append("–")
                    continue
                r = g.loc[m]
                cells.append(f(r.rmse, 4) if m == "uncorrected" else
                             f"{f(r.rmse, 4)} ({f(r.skill, 2)} [{f(r.block_ci_lo, 2)}, {f(r.block_ci_hi, 2)}])")
            out.append(f"| {t} | {int(g.loc['uncorrected'].n_cells) if 'uncorrected' in g.index else '–'} | "
                       + " | ".join(cells) + " |")

        tt = tuning_times(d / "progress.log")
        tt.to_csv(d / "tuning_times.csv", index=False)
        out.append("\n### Tuning wall time per fold (hours; all edge rounds; Klone CPU node, folds run at once)\n")
        out.append("Each row is one train.py call per fold (a tuned model's grid search over its inner folds plus the "
                   "final refit and the predictions); a row naming several models is a call of the driver before "
                   "2026-12-11, which ran a round's models together. Lost: calls cut off by a cancelled or "
                   "preempted job.\n")
        out.append("| Model(s) | Median per fold | Range | Grid workers per fold | Lost to cancelled calls (sum over folds) |")
        out.append("|---|---|---|---|---|")
        for models, g in tt.groupby("models", sort=False):
            done = g[g.status != "lost"].groupby("fold").hours.sum()
            lost = g[g.status == "lost"].hours.sum()
            w = sorted({int(x) for x in g.workers.dropna()})
            out.append(f"| {models} | {f(done.median(), 2)} | {f(done.min(), 2)}–{f(done.max(), 2)} | "
                       f"{', '.join(map(str, w))} | {f(lost, 2) if lost else '–'} |")
        out.append("")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())

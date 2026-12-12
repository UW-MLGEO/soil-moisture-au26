"""Review tables of the final models (docs/tuning_execution_plan.md §10): for
each dataset, the setting each model chose in its one search on all train_cv stations, every widening round, a
comparison with the 5-fold CV choices, the learning curves of the neural models, batch size against inner MSE, and
wall times. No test-region data (the final runs predict nothing).

Usage (from the repository root; needs the three final run dirs and the three tuned CV run dirs under
output/models/, fetched with scripts/hpc/fetch_from_klone.sh):
    pixi run python scripts/evaluate/final_tuning_report.py > docs/final_tuning.md

Inner MSE: the grid search's score, the day-weighted mean squared error of the daily change Δs (normalized units,
squared) on scored days, averaged over 3 inner folds of whole spatial blocks of the train_cv stations; lower is
better. Scores compare models within a dataset only.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

MODELS_DIR = Path("output/models")
DATASETS = {"nldas_surface": ("NLDAS surface", "2015-2025_nldas_rainwin10e2_final_fit", "2015-2025_nldas_rainwin10e2_cv"),
            "l4_surface": ("L4 surface", "2015-2025_l4_rainwin10e2_final_fit_layer-surface",
                           "2015-2025_l4_rainwin10e2_cv_layer-surface"),
            "l4_rootzone": ("L4 root zone", "2015-2025_l4_rainwin10e2_final_fit_layer-rootzone",
                            "2015-2025_l4_rainwin10e2_cv_layer-rootzone")}
TUNED = ["boosting", "boosting_no_covariates", "parametric_end_to_end", "sequence_lstm", "sequence_lstm_no_covariates"]
NEURAL = ["parametric_end_to_end", "sequence_lstm", "sequence_lstm_no_covariates"]
LABEL = {"boosting": "Boosting", "boosting_no_covariates": "Boosting, no covariates",
         "parametric_end_to_end": "End-to-end MLP", "sequence_lstm": "LSTM",
         "sequence_lstm_no_covariates": "LSTM, no covariates"}
SCORE_COLS = ("model", "fold", "chosen", "complete", "inner_mse", "inner_splits", "cached", "fit_seconds")
# moments a GPU round was interrupted (UTC; docs/tuning_execution_plan.md §10.7): the 320 GB memory failure, and the
# two stops for the relaunches; a round spanning one of them has a wall time that includes lost or idle time
STOPS = [pd.Timestamp("2026-12-11 20:29Z"), pd.Timestamp("2026-12-11 22:40Z"), pd.Timestamp("2026-12-12 00:31Z")]


def fmt(v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return "/".join(fmt(x) for x in v)
    v = float(v)
    if v == int(v) and abs(v) >= 1:
        return str(int(v))
    m, e = f"{v:.0e}".split("e")
    return f"{m}e{int(e)}"


def setting(d: dict) -> str:
    return ", ".join(f"{k} {fmt(v)}" for k, v in sorted(d.items()))


def table(rows: list[dict]) -> str:
    if not rows:
        return "(none)\n"
    cols = list(rows[0])
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(out) + "\n"


def scored(part: Path, model: str) -> pd.DataFrame:
    """Every combination scored for a model in one part: its tuning.csv and its score log, one row each."""
    frames = []
    for f in (part / "tuning.csv", part / f"scores_{model}.csv"):
        if f.exists():
            t = pd.read_csv(f, float_precision="round_trip")
            if "complete" in t:
                t = t[t.complete == 1]
            frames.append(t[t.model == model])
    if not frames:
        return pd.DataFrame()
    t = pd.concat(frames, ignore_index=True)
    params = [c for c in t.columns if c not in SCORE_COLS and t[c].notna().any()]
    secs = t.dropna(subset=["fit_seconds"]).groupby(params).fit_seconds.max() if "fit_seconds" in t else None
    t = t.dropna(subset=["inner_mse"]).groupby(params, as_index=False).inner_mse.first()
    if secs is not None and len(secs):
        t = t.merge(secs.reset_index(), on=params, how="left")
    return t


def inputs(part: Path, model: str):
    """(window groups, daily inputs) of a model as its part's train.py manifest records them; None without one."""
    f = part / "manifest.json"
    if not f.exists():
        return None
    cfg = json.loads(f.read_text()).get("models", {}).get(model) or {}
    return tuple(cfg.get("groups", ())), tuple((cfg.get("params") or {}).get("day_inputs", ()))


def superseded(run: Path, model: str) -> list:
    """(dir, name, same inputs) for each superseded search of a model (<run>/superseded/<model>_<name>). Same inputs:
    the same window groups and daily inputs as the current search (or either manifest missing); a search of earlier
    inputs is another model, so its scores are not compared with the current search's."""
    root, cur = run / "superseded", inputs(run / "parts" / model, model)
    longer = [m for m in TUNED if m != model and m.startswith(model)]   # sequence_lstm_no_covariates is not sequence_lstm
    out = []
    for d in sorted(root.glob(f"{model}_*")) if root.exists() else []:
        if d.is_dir() and not any(d.name.startswith(m) for m in longer):
            old = inputs(d, model)
            out.append((d, d.name.removeprefix(model + "_"), cur is None or old is None or old == cur))
    return out


def in_grid(t: pd.DataFrame, grid: dict) -> pd.DataFrame:
    """The rows of t whose every parameter takes a value of grid (a round's grid: parameter -> list of values)."""
    keep = np.ones(len(t), bool)
    for p, vals in grid.items():
        keep &= np.isclose(t[p].to_numpy(float)[:, None], np.asarray(vals, float)[None, :], rtol=1e-9).any(1)
    return t[keep]


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    args = a.parse_args()
    md = args.models_dir
    runs = {k: (lab, md / f, md / cv) for k, (lab, f, cv) in DATASETS.items()}
    man = {k: json.loads((r / "manifest.json").read_text()) for k, (_, r, _) in runs.items()}
    out = [__doc__.split("\n\n")[0].replace("\n", " "), "",
           "Generated by `scripts/evaluate/final_tuning_report.py` from the final run dirs "
           "(`output/models/2015-2025_*_final_fit*`). " + __doc__.split("\n\n")[2].replace("\n", " "), ""]

    # 1. final settings
    out += ["## 1. Final settings", "",
            "One grid search per model and dataset on all 974 train_cv stations, then a refit of the best setting. "
            "Rounds: round 0 is the starting grid; each later round extends the parameters at an edge (rule in "
            "scripts/models/tune_final.py). \"vs boosting\": inner MSE relative to boosting on the same dataset.", ""]
    for k, (lab, run, _) in runs.items():
        ge = man[k]["grid_edges"]["models"]
        chosen = man[k]["chosen_params"]
        base = ge["boosting"]["rounds"][-1]["best_inner_mse"]
        rows = []
        for m in TUNED:
            st = ge.get(m)
            if not st:
                continue
            last = st["rounds"][-1]
            rows.append({"model": LABEL[m], "final setting": setting(chosen[m]["final_fit"]),
                         "inner MSE": f"{last['best_inner_mse']:.5g}",
                         "vs boosting": f"{100 * (last['best_inner_mse'] / base - 1):+.1f}%",
                         "rounds": len(st["rounds"]),
                         "stop": st["stop"].split(": ", 1)[-1],
                         "edges at the stop": ", ".join(f"{p} {s}" for p, s in last.get("edges", {}).items()) or "none"})
        out += [f"### {lab}", "", table(rows)]

    # 2. comparison with the CV choices
    out += ["## 2. Final settings and the 5-fold CV choices", "",
            "For each tuned parameter: the final value, and the values the 5 outer folds of the tuned CV run chose "
            "(count of folds in parentheses). The CV grids had no batch size (fixed in the configs then) and no "
            "LSTM without covariates.", ""]
    for k, (lab, _, cvrun) in runs.items():
        cvc = json.loads((cvrun / "manifest.json").read_text())["chosen_params"]
        rows = []
        for m in TUNED:
            fin = man[k]["chosen_params"].get(m, {}).get("final_fit")
            if not fin:
                continue
            for p, v in sorted(fin.items()):
                folds = [c[p] for c in cvc.get(m, {}).values() if p in c]
                counts = pd.Series(folds, dtype=float).value_counts().sort_index()
                cv_txt = ", ".join(f"{fmt(x)} ({n})" for x, n in counts.items()) or "not tuned in CV"
                agree = "yes" if folds and float(v) in counts.index else ("" if not folds else "no")
                rows.append({"model": LABEL[m], "parameter": p, "final": fmt(v), "CV folds": cv_txt,
                             "final among CV choices": agree})
        out += [f"### {lab}", "", table(rows)]

    # 3. widening rounds
    out += ["## 3. Widening rounds", "",
            "Every round of every model: grid size, the values added, the best setting and its inner MSE, the gain "
            "over the previous round, the parameters at an edge, and the round's wall time (start to end; "
            "marked * where a GPU round spans a stop, so it includes lost or idle time).", ""]
    for k, (lab, run, _) in runs.items():
        ge = man[k]["grid_edges"]["models"]
        rows = []
        for m in TUNED:
            st = ge.get(m)
            if not st:
                continue
            for r in st["rounds"]:
                n = int(np.prod([len(v) for v in r["grid"].values()]))
                t0, t1 = pd.Timestamp(r["started"]), pd.Timestamp(r["finished"])
                spans = any(t0 < s < t1 for s in STOPS)
                added = r.get("dropped_below_floor")
                rows.append({"model": LABEL[m], "round": r["round"], "combinations": n,
                             "added this round": setting(st["rounds"][r["round"] - 1]["extend"]) if r["round"] else "",
                             "best": setting(r["best"]), "inner MSE": f"{r['best_inner_mse']:.5g}",
                             "gain": "" if r["gain"] is None else f"{100 * r['gain']:.2f}%",
                             "edges": ", ".join(f"{p} {s}" for p, s in r["edges"].items()) or "none",
                             "wall min": f"{(t1 - t0).total_seconds() / 60:.0f}" + ("*" if spans else "")
                             + (f" (dropped {setting(added)})" if added else "")})
        out += [f"### {lab}", "", table(rows)]

    # 4. learning curves
    out += ["## 4. Learning curves (final settings, 5 CV folds)", "",
            "Each neural model's final setting trained on each CV fold's training stations (buffer excluded) with the "
            "loss logged after every epoch on the training windows and on the held-out fold. Losses: the training "
            "loss (day-weighted squared Δs error, normalized units). \"Lowest held-out epoch\": the epoch with the "
            "lowest held-out loss (median over folds); \"last vs lowest\": how much the last epoch's held-out loss "
            "exceeds the lowest (mean over folds); a large value would mean the epoch count overfits.", ""]
    rows = []
    for k, (lab, run, _) in runs.items():
        lc = pd.read_csv(run / "learning_curves.csv")
        for m in NEURAL:
            c = lc[lc.model == m]
            if c.empty:
                continue
            last = c.loc[c.groupby("fold").epoch.idxmax()]
            low = c.loc[c.groupby("fold").valid_loss.idxmin()]
            rise = (last.set_index("fold").valid_loss / low.set_index("fold").valid_loss - 1).mean()
            rows.append({"dataset": lab, "model": LABEL[m], "epochs": int(c.epoch.max()),
                         "last train loss": f"{last.train_loss.mean():.5g}",
                         "last held-out loss": f"{last.valid_loss.mean():.5g}",
                         "lowest held-out epoch": f"{low.epoch.median():.0f}",
                         "last vs lowest": f"{100 * rise:.2f}%"})
    out += [table(rows)]

    # 5. batch size
    out += ["## 5. Batch size and inner MSE (neural models)", "",
            "Best inner MSE at each batch size with the other parameters re-tuned, over the combinations of the "
            "other parameters scored at every batch size; gap to the best batch size. \"Top 10\": how many of the "
            "model's 10 best settings use that batch size. Median fit seconds: the 3 inner fits of one combination "
            "(newly fitted combinations only). The LSTMs' batch size may not be extended below 64. A superseded "
            "search of the same inputs is shown as \"(superseded: <name>)\" (floor16: the L4 root zone search before "
            "that floor, batch 16 allowed); searches of earlier inputs are left out (§6).",
            ""]
    rows = []
    for k, (lab, run, _) in runs.items():
        sources = [(m, run / "parts" / m, "") for m in NEURAL]
        sources += [(m, d, f" (superseded: {name})") for m in NEURAL for d, name, same in superseded(run, m) if same]
        for m, part, tag in sources:
            t = scored(part, m)
            if t.empty or "batch_size" not in t:
                continue
            if not tag:   # current search: its final grid only (not reused or dropped scores outside it; see §7)
                t = in_grid(t, man[k]["grid_edges"]["models"][m]["rounds"][-1]["grid"])
            others = [p for p in t.columns if p not in ("batch_size", "inner_mse", "fit_seconds")]
            bs = sorted(t.batch_size.unique())
            full = t.groupby(others).batch_size.nunique()
            full = full[full == len(bs)].index
            bal = t.set_index(others).loc[full].reset_index()
            best = bal.inner_mse.min()
            top = t.nsmallest(10, "inner_mse").batch_size.value_counts()
            for b in bs:
                s = bal[bal.batch_size == b]
                rows.append({"dataset": lab, "model": LABEL[m] + tag, "batch": int(b),
                             "best inner MSE": f"{s.inner_mse.min():.5g}",
                             "gap": f"{100 * (s.inner_mse.min() / best - 1):+.2f}%",
                             "top 10": int(top.get(b, 0)),
                             "median fit s": "" if "fit_seconds" not in t or t[t.batch_size == b].fit_seconds.isna().all()
                             else f"{t[t.batch_size == b].fit_seconds.median():.0f}"})
    out += [table(rows)]

    # 6. time
    out += ["## 6. Wall time", "",
            "Sum of each model's round wall times (start to end; models of a job ran in parallel and shared its "
            "node); * where a round spans a GPU stop (lost or idle time included). CPU job: one ckpt-all node, 40 CPUs, "
            "13 per dataset; GPU jobs on RTX 6000s, workers per dataset in docs/tuning_execution_plan.md §10. "
            "Superseded searches are listed with their own time; \"earlier inputs\" marks a search of the model "
            "before its inputs changed.", ""]
    rows = []
    for k, (lab, run, _) in runs.items():
        ge = man[k]["grid_edges"]["models"]
        for m in TUNED:
            st = ge.get(m)
            if not st:
                continue
            mins, star = 0.0, False
            for r in st["rounds"]:
                t0, t1 = pd.Timestamp(r["started"]), pd.Timestamp(r["finished"])
                mins += (t1 - t0).total_seconds() / 60
                star |= any(t0 < s < t1 for s in STOPS)
            rows.append({"dataset": lab, "model": LABEL[m], "rounds": len(st["rounds"]),
                         "wall min": f"{mins:.0f}" + ("*" if star else ""),
                         "device": st.get("device") or "cpu"})
        for m in TUNED:
            for d, name, same in superseded(run, m):
                if not (d / "rounds.json").exists():
                    continue
                st = json.loads((d / "rounds.json").read_text())
                mins, star = 0.0, False
                for r in st["rounds"]:
                    if r.get("finished"):
                        t0, t1 = pd.Timestamp(r["started"]), pd.Timestamp(r["finished"])
                        mins += (t1 - t0).total_seconds() / 60
                        star |= any(t0 < s < t1 for s in STOPS)
                rows.append({"dataset": lab, "model": f"{LABEL[m]} (superseded: {name}"
                                                      + ("" if same else ", earlier inputs") + ")",
                             "rounds": len(st["rounds"]), "wall min": f"{mins:.0f}" + ("*" if star else ""),
                             "device": st.get("device") or "cpu"})
    out += [table(rows)]
    # 7. settings scored outside the final grid
    out += ["## 7. Better settings scored outside the final grid", "",
            "Settings that were scored (in the final search, or in a superseded search of the same inputs), satisfy "
            "the batch floor, and score better than the final setting, but are not in the final grid because the "
            "widening path that added them is not the final search's. The rule picks the best setting of the final "
            "grid; these are listed for the review, not used.", ""]
    rows = []
    for k, (lab, run, _) in runs.items():
        for m in NEURAL:
            st = man[k]["grid_edges"]["models"].get(m)
            if not st:
                continue
            final = st["rounds"][-1]["best_inner_mse"]
            parts = [run / "parts" / m] + [d for d, _, same in superseded(run, m) if same]
            t = pd.concat([scored(pt, m) for pt in parts if pt.exists()], ignore_index=True)
            if t.empty:
                continue
            prm_cols = [c for c in t.columns if c not in ("inner_mse", "fit_seconds")]
            t = t.groupby(prm_cols, as_index=False).inner_mse.first()   # a reused score appears in both parts
            if m.startswith("sequence_lstm"):
                t = t[t.batch_size >= 64]
            better = t[t.inner_mse < final * (1 - 1e-12)].nsmallest(3, "inner_mse")
            for _, r in better.iterrows():
                prm = {c: r[c] for c in prm_cols if pd.notna(r[c])}
                rows.append({"dataset": lab, "model": LABEL[m], "setting": setting(prm),
                             "inner MSE": f"{r.inner_mse:.5g}", "vs final": f"{100 * (r.inner_mse / final - 1):+.2f}%"})
    out += [table(rows)]
    out += ["## 8. How these runs were made", "",
            "- Rules: one search per dataset on all train_cv stations, starting from the "
            "values the CV runs searched plus batch size 64/256/1024; widening while the best setting is at an edge "
            "and a round gains more than 0.5%, at most 6 rounds; both boosting models from the same grid; the LSTMs' "
            "batch size not extended below 64 (an earlier floor of 16 was superseded after the batch-size analysis), the "
            "same rule for both LSTMs; the MLP's batch size has no floor (batch 4 on L4 surface); no seed check.",
            "- Inputs: the LSTM takes boosting's window inputs and the product's daily series, without daily rain or "
            "PET series. Its final search was rerun after those series were removed (on 4 RTX 6000s, no stops); the "
            "searches of the earlier inputs stay under superseded/ and appear only in §6.",
            "- Compute: CPU models on one Klone ckpt-all node (40 CPUs); LSTMs on the ml4ml group's 8 RTX 6000s. The "
            "first GPU job hit its memory limit (joblib's memmaps in /dev/shm) and lost the L4 surface and NLDAS "
            "LSTM rounds in progress; it was relaunched with memmapping off, a score log that saves every "
            "combination as it is scored, and per-dataset worker counts, and restarted once more for the batch floor "
            "of 64. Rounds marked * span those stops. docs/tuning_execution_plan.md §10.7.",
            "- Not measured: how much inner MSE changes with the random seed alone, so gaps below about 0.5% "
            "(the widening threshold) are not distinguishable from seed noise.", ""]
    print("\n".join(out).rstrip() + "\n")


if __name__ == "__main__":
    main()

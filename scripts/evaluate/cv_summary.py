"""Markdown tables of the tuned CV results on the CHIRPS windows, one section per dataset (CV only; the test
regions are never read).

    pixi run python scripts/evaluate/cv_summary.py [--models-root output/models] > docs/tuning_cv_tables.md

Prerequisites, per run under output/models/ (docs/tuning_execution_plan.md): the tuned run (scripts/models/
tune_cv.py, fetched with scripts/hpc/fetch_from_klone.sh), scripts/evaluate/evaluate.py (metrics.csv,
metrics_manifest.json) and scripts/evaluate/interpret.py (importance_summary.csv). A run not yet scored is listed
as such. Per dataset: overall trajectory RMSE, skill against the uncorrected product and the pooled climatology
and the drydown-timescale (τ) error from valid and from all fits, each with 95% intervals resampling product
cells and, separately, 300 km CV blocks; pairwise skill among the learned models and the global rescale; RQ3
(boosting vs boosting without covariates); the LSTM ablation (the full LSTM vs each ablation config) when it is
in the run; skill and τ error by UNEP aridity class and season (groups with >= 10 cells); the input groups that
raise boosting's and the LSTM's RMSE most when permuted; and the tuning record (extension rounds, final grids,
unresolved edges, chosen settings per fold).
"""
import argparse
import json
from pathlib import Path

import pandas as pd

RUNS = {"NLDAS (surface)": "2015-2025_nldas_rainwin10e2_cv",
        "L4 surface": "2015-2025_l4_rainwin10e2_cv_layer-surface",
        "L4 root zone": "2015-2025_l4_rainwin10e2_cv_layer-rootzone"}
REPORTED = ["uncorrected", "climatology", "global_rescale", "parametric_end_to_end", "boosting", "sequence_lstm"]
LEARNED = ["parametric_end_to_end", "boosting", "sequence_lstm"]
LABEL = {"uncorrected": "Uncorrected", "climatology": "Climatology (pooled)", "global_rescale": "Global rescale",
         "parametric_end_to_end": "Parametric e2e", "boosting": "Boosting", "sequence_lstm": "LSTM",
         "boosting_no_covariates": "Boosting, no covariates",
         "sequence_lstm_no_covariates": "LSTM, no covariates",
         "sequence_lstm_no_daily_forcing": "LSTM, no daily rain/PET series",
         "sequence_lstm_daily_forcing_only": "LSTM, daily rain/PET series as only covariates"}
LSTM_ABLATIONS = ["sequence_lstm_no_covariates", "sequence_lstm_no_daily_forcing", "sequence_lstm_daily_forcing_only"]


def f(x, d=3):
    return "–" if pd.isna(x) else f"{x:.{d}f}"


def ci(r, d=3):
    return f"{f(r.value, d)} [{f(r.ci_lo, d)}, {f(r.ci_hi, d)}] / [{f(r.block_ci_lo, d)}, {f(r.block_ci_hi, d)}]"


def get(m, model, metric, stratum="all", weighting=None):
    q = m[(m.model == model) & (m.metric == metric) & (m.stratum == stratum)]
    if weighting:
        q = q[q.weighting == weighting]
    return q.iloc[0] if len(q) else None


p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
p.add_argument("--models-root", type=Path, default=Path("output/models"))
ROOT = p.parse_args().models_root
out = []
for name, run in RUNS.items():
    d = ROOT / run
    if not (d / "metrics.csv").exists():
        out.append(f"## {name}\n\nnot scored yet\n")
        continue
    m = pd.read_csv(d / "metrics.csv")
    man = json.loads((d / "metrics_manifest.json").read_text())
    ge = json.loads((d / "grid_edges.json").read_text()) if (d / "grid_edges.json").exists() else None
    n = {k: get(m, "uncorrected", k).value for k in ("n_cells", "n_stations", "n_windows")}
    out.append(f"## {name}\n\n{int(n['n_cells'])} cells, {int(n['n_stations'])} stations, {int(n['n_windows'])} "
               f"windows; {man['n_blocks']} CV blocks. Value [cell 95% CI] / [block 95% CI].\n")
    out.append("| Model | Traj. RMSE | Skill vs uncorrected | Skill vs climatology | τ error, valid fits (d) | τ error, all fits (d) |")
    out.append("|---|---|---|---|---|---|")
    for mod in REPORTED + ["boosting_no_covariates"]:
        rm = get(m, mod, "traj_rmse", weighting="cell")
        if rm is None:
            continue
        cells = []
        for ref in ("uncorrected", "climatology"):
            r = get(m, mod, f"skill_vs_{ref}")
            cells.append("–" if r is None else ci(r))
        for t in ("tau_err_days_valid", "tau_err_days_all"):
            r = get(m, mod, t)
            cells.append("–" if r is None else ci(r, 2))
        out.append(f"| {LABEL[mod]} | {f(rm.value, 4)} | " + " | ".join(cells) + " |")
    out.append("\nPairwise skill (row model vs column reference):\n")
    refs = ["global_rescale", "parametric_end_to_end", "boosting"]
    out.append("| Model | " + " | ".join(f"vs {LABEL[r]}" for r in refs) + " |")
    out.append("|---|" + "---|" * len(refs))
    for mod in LEARNED:
        row = []
        for ref in refs:
            r = get(m, mod, f"skill_vs_{ref}") if mod != ref else None
            row.append("–" if r is None else ci(r))
        out.append(f"| {LABEL[mod]} | " + " | ".join(row) + " |")
    r = get(m, "boosting", "skill_vs_boosting_no_covariates")
    if r is not None:
        out.append(f"\nRQ3, skill of boosting vs boosting without covariates: {ci(r)}")
    else:
        out.append("\nRQ3: no skill row of boosting vs boosting_no_covariates (one of them is not in the run)")
    abl = [a for a in LSTM_ABLATIONS if get(m, a, "traj_rmse", weighting="cell") is not None]
    if abl:
        out.append("\nLSTM ablation (skill of the full LSTM vs each ablation; the ablation's own skill vs uncorrected):\n")
        out.append("| Ablation | LSTM vs ablation | Ablation vs uncorrected |")
        out.append("|---|---|---|")
        for a in abl:
            r, u = get(m, "sequence_lstm", f"skill_vs_{a}"), get(m, a, "skill_vs_uncorrected")
            out.append(f"| {LABEL[a]} | {'–' if r is None else ci(r)} | {'–' if u is None else ci(u)} |")
    else:
        out.append("\nLSTM ablation: not in the run")
    out.append("\nSkill vs uncorrected by group (cell-equal; groups need >= 10 cells):\n")
    strata = [s for s in m.stratum.unique() if s.split("=")[0] in ("aridity", "season")]
    order = ["aridity=Humid", "aridity=Dry subhumid", "aridity=Semi-arid", "aridity=Arid",
             "season=DJF", "season=MAM", "season=JJA", "season=SON"]
    strata = [s for s in order if s in strata]
    out.append("| Group | cells | " + " | ".join(LABEL[x] for x in REPORTED[1:]) + " |")
    out.append("|---|---|" + "---|" * (len(REPORTED) - 1))
    for s in strata:
        c = get(m, "uncorrected", "n_cells", s)
        row = []
        for mod in REPORTED[1:]:
            r = get(m, mod, "skill_vs_uncorrected", s)
            row.append("–" if r is None else f"{f(r.value)} [{f(r.ci_lo)}, {f(r.ci_hi)}]")
        out.append(f"| {s.split('=')[1]} | {int(c.value)} | " + " | ".join(row) + " |")
    out.append("\nτ error, valid fits (days), by group:\n")
    out.append("| Group | " + " | ".join(LABEL[x] for x in REPORTED) + " |")
    out.append("|---|" + "---|" * len(REPORTED))
    for s in ["all"] + strata:
        row = []
        for mod in REPORTED:
            r = get(m, mod, "tau_err_days_valid", s)
            row.append("–" if r is None else f(r.value, 2))
        out.append(f"| {s.split('=')[-1]} | " + " | ".join(row) + " |")
    imp = d / "importance_summary.csv"
    if imp.exists():
        im = pd.read_csv(imp)
        out.append("\nInput groups by RMSE rise when permuted (mean over folds; top 5 per model):\n")
        for mod in ("boosting", "parametric_end_to_end", "sequence_lstm"):
            g = im[im.model == mod].sort_values("rmse_rise", ascending=False).head(5)
            if len(g):
                out.append(f"- {LABEL[mod]}: " + ", ".join(f"{r.group} {r.relative_rise:.1%}" for r in g.itertuples()))
    if ge is None:
        out.append("\nTuning: no grid_edges.json (not a tuned run)\n")
        continue
    out.append(f"\nTuning: {len(ge['rounds'])} extension round(s); final grids {json.dumps(ge['grids'])}; "
               f"unresolved edges {json.dumps(ge.get('unresolved') or {})}\n")
    rm = json.loads((d / "manifest.json").read_text())["chosen_params"]
    for mod, folds in rm.items():
        vals = "; ".join(f"{k[-1]}: " + ", ".join(f"{p}={v}" for p, v in prm.items()) for k, prm in sorted(folds.items()))
        out.append(f"- {LABEL.get(mod, mod)}: {vals}")
    out.append("")
print("\n".join(out))

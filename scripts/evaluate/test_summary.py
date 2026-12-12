"""Markdown tables of the held-out test-region results, one section per dataset (the final models, scored once).

    pixi run python scripts/evaluate/test_summary.py [--models-root output/models] > docs/test_results.md

Prerequisites, per dataset: the final_fit run (scripts/models/tune_final.py), the final_test run made from it
(scripts/models/train.py --mode final_test --confirm-final-test --fitted-from <final_fit run>), then
scripts/evaluate/evaluate.py (metrics.csv with the test_region stratum) and scripts/evaluate/interpret.py
(importance_summary.csv) on the final_test run; for the CV column, the tuned CV run with its metrics.csv.

Per dataset: counts by test region; pooled skill against the uncorrected product and the pooled climatology and
the drydown-timescale error (valid and all fits), with 95% intervals resampling product cells and, separately,
the test stations' 300 km blocks; the same skill by test region (Southwest, Southeast, North); the tuned CV skill
beside the pooled test skill; pairwise skill among the learned models and the global rescale; RQ3 (boosting and
the LSTM each against the same model without covariates, pooled and by region); skill by UNEP aridity class and
season; permutation importance on the test windows; predict times. Groups with fewer than 10 cells have counts
only (evaluate.py MIN_GROUP_CELLS). Skill = 1 − RMSE_model / RMSE_reference, both the cell-equal trajectory RMSE
of Δs (normalized units; sm_drydown.evaluate.trajectory); τ error = cell-equal median of τ_model − τ_probe in days on windows with a valid probe fit.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

RUNS = {"NLDAS surface": ("2015-2025_nldas_rainwin10e2_final_test", "2015-2025_nldas_rainwin10e2_cv"),
        "L4 surface": ("2015-2025_l4_rainwin10e2_final_test_layer-surface", "2015-2025_l4_rainwin10e2_cv_layer-surface"),
        "L4 root zone": ("2015-2025_l4_rainwin10e2_final_test_layer-rootzone", "2015-2025_l4_rainwin10e2_cv_layer-rootzone")}
REPORTED = ["uncorrected", "climatology", "global_rescale", "parametric_end_to_end", "boosting", "sequence_lstm"]
LEARNED = ["parametric_end_to_end", "boosting", "sequence_lstm"]
ABLATION = {"boosting": "boosting_no_covariates", "sequence_lstm": "sequence_lstm_no_covariates"}
LABEL = {"uncorrected": "Uncorrected", "climatology": "Climatology (pooled)", "global_rescale": "Global rescale",
         "parametric_end_to_end": "End-to-end MLP", "boosting": "Boosting", "sequence_lstm": "LSTM",
         "boosting_no_covariates": "Boosting, no covariates", "sequence_lstm_no_covariates": "LSTM, no covariates"}
REGIONS = ["Southwest", "Southeast", "North"]
GROUP_ORDER = ["aridity=Humid", "aridity=Dry subhumid", "aridity=Semi-arid", "aridity=Arid",
               "season=DJF", "season=MAM", "season=JJA", "season=SON"]


def f(x, d=3):
    return "–" if x is None or pd.isna(x) else f"{x:.{d}f}"


def ci(r, d=3, cell=True):
    if r is None:
        return "–"
    out = f"{f(r.value, d)}"
    if cell:
        out += f" [{f(r.ci_lo, d)}, {f(r.ci_hi, d)}]"
    return out + f" / [{f(r.block_ci_lo, d)}, {f(r.block_ci_hi, d)}]"


def get(m, model, metric, stratum="all", weighting=None):
    q = m[(m.model == model) & (m.metric == metric) & (m.stratum == stratum)]
    if weighting:
        q = q[q.weighting == weighting]
    return q.iloc[0] if len(q) else None


def section(name, d, cvd):
    m = pd.read_csv(d / "metrics.csv")
    man = json.loads((d / "manifest.json").read_text())
    mm = json.loads((d / "metrics_manifest.json").read_text())
    out = [f"## {name}", ""]
    present = set(m.model)
    have = lambda mods: [x for x in mods if x in present]
    rows = [("Pooled", "all")] + [(r, f"test_region={r}") for r in REGIONS]
    out += ["| Test set | cells | stations | windows |", "|---|---|---|---|"]
    for lab, s in rows:
        n = [get(m, "uncorrected", k, s) for k in ("n_cells", "n_stations", "n_windows")]
        out.append(f"| {lab} | " + " | ".join("–" if x is None else str(int(x.value)) for x in n) + " |")
    out += ["", f"Block intervals resample {mm['n_blocks']} test blocks (300 km). Values: estimate [cell 95% CI] / "
            "[block 95% CI].", ""]

    out += ["### Pooled over the three test regions", "",
            "| Model | Traj. RMSE | Skill vs uncorrected | Skill vs climatology | τ error, valid fits (d) | τ error, all fits (d) |",
            "|---|---|---|---|---|---|"]
    for mod in REPORTED + list(ABLATION.values()):
        rm = get(m, mod, "traj_rmse", weighting="cell")
        if rm is None:
            continue
        cells = [ci(get(m, mod, f"skill_vs_{r}")) for r in ("uncorrected", "climatology")]
        cells += [ci(get(m, mod, t), 2) for t in ("tau_err_days_valid", "tau_err_days_all")]
        out.append(f"| {LABEL[mod]} | {f(rm.value, 4)} | " + " | ".join(cells) + " |")

    out += ["", "### By test region (skill vs uncorrected; estimate / [block 95% CI])", "",
            "| Model | " + " | ".join(REGIONS) + " |", "|---|" + "---|" * len(REGIONS)]
    for mod in have(REPORTED[1:] + list(ABLATION.values())):
        out.append(f"| {LABEL[mod]} | " + " | ".join(
            ci(get(m, mod, "skill_vs_uncorrected", f"test_region={r}"), cell=False) for r in REGIONS) + " |")
    out += ["", "Skill vs climatology by test region:", "",
            "| Model | " + " | ".join(REGIONS) + " |", "|---|" + "---|" * len(REGIONS)]
    for mod in have([x for x in REPORTED if x != "climatology"] + list(ABLATION.values())):
        out.append(f"| {LABEL[mod]} | " + " | ".join(
            ci(get(m, mod, "skill_vs_climatology", f"test_region={r}"), cell=False) for r in REGIONS) + " |")

    if (cvd / "metrics.csv").exists():
        c = pd.read_csv(cvd / "metrics.csv")
        out += ["", "### Tuned CV (development stations) beside the pooled test regions (skill vs uncorrected)", "",
                "CV: the nested 5-fold spatial CV with per-fold settings (docs/tuning_cv_results.md); test: the final "
                "settings refitted on all development stations.", "",
                "| Model | CV | Test (pooled) |", "|---|---|---|"]
        for mod in have(REPORTED[1:] + list(ABLATION.values())):
            out.append(f"| {LABEL[mod]} | {ci(get(c, mod, 'skill_vs_uncorrected'), cell=False)} | "
                       f"{ci(get(m, mod, 'skill_vs_uncorrected'), cell=False)} |")

    refs = ["global_rescale", "parametric_end_to_end", "boosting"]
    out += ["", "### Pairwise skill, pooled (row model vs column reference)", "",
            "| Model | " + " | ".join(f"vs {LABEL[r]}" for r in refs) + " |", "|---|" + "---|" * len(refs)]
    for mod in have(LEARNED):
        out.append(f"| {LABEL[mod]} | " + " | ".join(
            "–" if mod == r else ci(get(m, mod, f"skill_vs_{r}")) for r in refs) + " |")

    out += ["", "### RQ3: each model against the same model without covariates", "",
            "| Comparison | Pooled | " + " | ".join(REGIONS) + " |", "|---|---|" + "---|" * len(REGIONS)]
    for mod, abl in ABLATION.items():
        if mod not in present or abl not in present:
            continue
        out.append(f"| {LABEL[mod]} vs {LABEL[abl]} | {ci(get(m, mod, f'skill_vs_{abl}'))} | " + " | ".join(
            ci(get(m, mod, f"skill_vs_{abl}", f"test_region={r}"), cell=False) for r in REGIONS) + " |")

    strata = [s for s in GROUP_ORDER if s in set(m.stratum)]
    out += ["", "### Skill vs uncorrected by aridity class and season (pooled test regions; estimate [cell 95% CI])", "",
            "| Group | cells | " + " | ".join(LABEL[x] for x in have(REPORTED[1:])) + " |",
            "|---|---|" + "---|" * len(have(REPORTED[1:]))]
    for s in strata:
        c = get(m, "uncorrected", "n_cells", s)
        row = []
        for mod in have(REPORTED[1:]):
            r = get(m, mod, "skill_vs_uncorrected", s)
            row.append("–" if r is None else f"{f(r.value)} [{f(r.ci_lo)}, {f(r.ci_hi)}]")
        out.append(f"| {s.split('=')[1]} | {'–' if c is None else int(c.value)} | " + " | ".join(row) + " |")
    out += ["", "τ error, valid fits (days), by group:", "",
            "| Group | " + " | ".join(LABEL[x] for x in have(REPORTED)) + " |", "|---|" + "---|" * len(have(REPORTED))]
    for s in ["all"] + [f"test_region={r}" for r in REGIONS] + strata:
        out.append(f"| {s.split('=')[-1]} | " + " | ".join(
            f(getattr(get(m, mod, "tau_err_days_valid", s), "value", None), 2) for mod in have(REPORTED)) + " |")

    imp = d / "importance_summary.csv"
    if imp.exists():
        im = pd.read_csv(imp)
        groups = [g for g in ["product", "rain_antecedent", "rain_window", "pet", "aridity", "vegetation",
                              "climate_vegetation", "soil"] if g in set(im.group)]
        out += ["", "### Permutation importance on the test windows (relative rise in cell-equal trajectory RMSE)",
                "", "Each group's window-level inputs shuffled across the test windows (3 repeats); climate_vegetation "
                "shuffles aridity and vegetation together. The LSTM's daily series are not shuffled.", "",
                "| Model | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
        for mod in LEARNED + list(ABLATION.values()):
            g = im[im.model == mod].set_index("group").relative_rise
            if len(g):
                out.append(f"| {LABEL[mod]} | " + " | ".join(
                    "–" if k not in g.index else f"{100 * g[k]:.1f}%" for k in groups) + " |")

    secs = man.get("seconds", {})
    out += ["", f"### Predict time on all {man.get('test_windows')} test windows (ms; one process, Apple M3 CPU, "
            "models loaded from the final fit; building the model inputs not included)",
            "", "| " + " | ".join(LABEL.get(k, k) for k in secs) + " |", "|" + "---|" * len(secs),
            "| " + " | ".join(f"{1000 * v:.0f}" for v in secs.values()) + " |", ""]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--models-root", type=Path, default=Path("output/models"))
    root = p.parse_args().models_root
    out = ["# Held-out test regions: results", "",
           "Generated by `scripts/evaluate/test_summary.py`. " + __doc__.split("\n\n")[2].replace("\n", " "), ""]
    for name, (run, cv) in RUNS.items():
        d = root / run
        if not (d / "metrics.csv").exists():
            out += [f"## {name}", "", "not scored yet", ""]
            continue
        out += section(name, d, root / cv)
    print("\n".join(out).rstrip() + "\n")


if __name__ == "__main__":
    main()

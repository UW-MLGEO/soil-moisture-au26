"""Starting grids of the final models (docs/project_summary.md "Final models"; docs/tuning_execution_plan.md §10):
for each dataset and tuned model, every value its tuned CV run on the CHIRPS windows searched (tuning.csv, grid
extensions included), plus the values of any grid parameter the CV run did not tune (batch_size, added
2026-12-11) from the model's config. boosting and boosting_no_covariates start from the same grid, the union of
what either searched; sequence_lstm_no_covariates starts from sequence_lstm's (it had no CV run).

    pixi run python scripts/models/final_grids.py > config/final_grids.json

Needs the three tuned CV run dirs under output/models/ (their tuning.csv and nothing else).
"""

import argparse
from datetime import date
import json
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
CV_RUNS = {"nldas_surface": "2015-2025_nldas_rainwin10e2_cv",
           "l4_surface": "2015-2025_l4_rainwin10e2_cv_layer-surface",
           "l4_rootzone": "2015-2025_l4_rainwin10e2_cv_layer-rootzone"}
SOURCES = {"boosting": ["boosting", "boosting_no_covariates"],
           "boosting_no_covariates": ["boosting", "boosting_no_covariates"],
           "parametric_end_to_end": ["parametric_end_to_end"],
           "sequence_lstm": ["sequence_lstm"],
           "sequence_lstm_no_covariates": ["sequence_lstm"]}


def grid_for(tun: pd.DataFrame, model: str) -> dict:
    cfg = json.loads((REPO / "config" / "models" / f"{model}.json").read_text())
    rows = tun[tun.model.isin(SOURCES[model])]
    grid = {}
    for p in cfg["grid"]:
        vals = rows[p].dropna().unique().tolist() if p in rows else []
        if not vals:
            vals = list(cfg["grid"][p])          # not tuned in CV: the config's values
        if isinstance(cfg["params"].get(p), int) and not isinstance(cfg["params"].get(p), bool):
            vals = [int(round(v)) for v in vals]
        grid[p] = sorted(set(vals))
    return grid


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--models-dir", type=Path, default=REPO / "output" / "models")
    args = a.parse_args()
    out = {"note": __doc__.split("\n\n")[0].replace("\n", " "), "created": date.today().isoformat(),
           "cv_runs": CV_RUNS, "sources": SOURCES, "grids": {}}
    for ds, run in CV_RUNS.items():
        tun = pd.read_csv(args.models_dir / run / "tuning.csv")
        out["grids"][ds] = {m: grid_for(tun, m) for m in SOURCES}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

"""Spatial block ids of the held-out test stations, on the CV grid (decided 2026-12-11, user; docs/project_summary.md
"Uncertainty"): EPSG:5070, 300 km squares from origin x0 = -2,400,000 m, y0 = 200,000 m, each coloc_group placed by
its centroid, as scripts/split/03_spatial_design.py block_ids(..., "grid", 300) labels the CV stations. The test
regions' 95% intervals resample these blocks. Station locations only; no results.

Invocation (from the repository root):
    pixi run python scripts/split/05_test_blocks.py [--write]

Reads config/split_assignment.csv and output/splits/proposal_2026-12-08/station_attributes.csv (script 01).
First checks that the rule reproduces every stored CV block id (stops otherwise), then prints the test stations
and blocks per region. With --write, fills block_id for the test-region rows of config/split_assignment.csv and
changes nothing else (checked).
"""

import argparse
import importlib.util
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1].parent
spec = importlib.util.spec_from_file_location("spatial_design", REPO / "scripts" / "split" / "03_spatial_design.py")
SD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SD)


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--split", type=Path, default=REPO / "config" / "split_assignment.csv")
    a.add_argument("--attributes", type=Path, default=SD.OUT / "station_attributes.csv")
    a.add_argument("--write", action="store_true")
    args = a.parse_args()
    split = pd.read_csv(args.split, dtype=str, keep_default_na=False)   # as text: written back unchanged
    attr = pd.read_csv(args.attributes)
    xy = SD.station_xy(attr)[["station_id", "x", "y"]]
    t = split.merge(xy, on="station_id", how="left")
    if t.x.isna().any():
        raise SystemExit(f"no coordinates for {t.station_id[t.x.isna()].tolist()[:5]}")
    cv_rows = t.role == "train_cv"
    got = SD.block_ids(t[cv_rows].reset_index(drop=True), "grid", 300)
    same = (got.to_numpy() == t.block_id[cv_rows].to_numpy()).mean()
    print(f"CV block ids reproduced by the rule: {same:.1%} of {cv_rows.sum()} stations")
    if same < 1:
        raise SystemExit("the rule does not reproduce the stored CV block ids: nothing written")
    test_rows = t.role.str.startswith("test_region")
    blocks = SD.block_ids(t[test_rows].reset_index(drop=True), "grid", 300)
    new = split.copy()
    new.loc[test_rows.to_numpy(), "block_id"] = blocks.to_numpy()
    for role, g in new[test_rows.to_numpy()].groupby("role"):
        print(f"{role}: {len(g)} stations, {g.block_id.nunique()} blocks of 300 km "
              f"(largest {g.block_id.value_counts().max()} stations)")
    overlap = set(new.block_id[test_rows.to_numpy()]) & set(new.block_id[cv_rows.to_numpy()])
    print(f"test blocks that also hold CV stations (same grid square, other side of the buffer): {len(overlap)}")
    if args.write:
        other = [c for c in split.columns if c != "block_id"]
        assert new[other].equals(split[other]) and new.block_id[~test_rows.to_numpy()].equals(
            split.block_id[~test_rows.to_numpy()]), "only test block ids may change"
        new.to_csv(args.split, index=False)
        print(f"wrote {args.split}")


if __name__ == "__main__":
    main()

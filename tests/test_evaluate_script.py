"""scripts/evaluate/evaluate.py end to end on a small synthetic CV run (no data files or downloads).

Each of the 12 synthetic stations is its own product cell. Covers the RQ2 strata (overall, UNEP aridity
class, season of day 0) and the 10-cell rule for groups:
- the aridity class comes from features ai_clim through sm_drydown.evaluate.variability.aridity_class, the
  RQ1 helper: 0.65 is Humid and 0.2 Semi-arid (left-closed bounds), 0.1999 Arid;
- a group with exactly 10 cells (Humid) gets skill against both primary references, with a cell-bootstrap
  interval that brackets the value, and τ error rows; a group with 1 cell (Semi-arid, Arid) gets its count
  rows only;
- the optional region stratum (--strata region): each station's region comes from its state in the run's
  split file (sm_drydown.evaluate.variability.climate_region; OH and NY both land in "East"), and a station
  whose state is unknown is left out of the region strata but kept in the overall scores.
Also: the default run uses the aridity and season strata, adds skill of one model against another (here
climatology vs global_rescale), block interval columns (empty: the synthetic split has 3 blocks, fewer than
5), and the τ error rows with their counts (sm_drydown.evaluate.tau) for the models present, recorded in the
manifest.
"""

import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

from sm_drydown.prepare import features as F
from test_train_script import train, windows_dir

EVALUATE = Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "evaluate.py"
STATES = ["WA", "WA", "OR", "CA", "CA", "NV", "OH", "NY", "OH", "NY", "TX", "ZZ"]   # ZZ: not a U.S. state
AI_CLIM = [0.8] * 9 + [0.65, 0.2, 0.1999]   # 10 Humid (0.65 included), 1 Semi-arid, 1 Arid


def evaluate(*args):
    argv = sys.argv
    sys.argv = [str(EVALUATE), *map(str, args)]
    try:
        runpy.run_path(str(EVALUATE), run_name="__main__")
    finally:
        sys.argv = argv


class RQ2Strata(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        w, split = windows_dir(root)
        windows = pd.read_parquet(w / "windows.parquet")
        windows = windows.assign(igbp_class="GRA", ai_60d=0.8, chirps_window_mm=5.0, depth_m=0.05)
        windows.to_parquet(w / "windows.parquet")
        pairs = pd.read_csv(w / "pairs.csv").assign(probe_lo=0.1, probe_hi=0.4)   # probe_theta = 0.1 + 0.3 s
        pairs.to_csv(w / "pairs.csv", index=False)
        f = pd.read_parquet(w / "features.parquet")
        station = f.station_id.str[1:].astype(int)
        f["cell_id"] = "l4:" + station.astype(str) + "_0"                 # one cell per station
        f["ai_clim"] = station.map(dict(enumerate(AI_CLIM)))
        f["weight"] = F.cell_weight(f).to_numpy()
        f.to_parquet(w / "features.parquet")
        s = pd.read_csv(split)
        s["state"] = STATES[:len(s)]
        s.to_csv(split, index=False)
        cls.state = s.set_index("station_id").state
        cls.out = root / "run"
        train("--windows-dir", w, "--mode", "cv", "--split", split, "--out-dir", cls.out, "--layers", "surface",
              "--models", "uncorrected", "climatology", "global_rescale")
        cls.run_dir = next(root.glob("run*"))
        evaluate("--run-dir", cls.run_dir, "--refs", "uncorrected", "climatology", "--strata", "aridity", "region",
                 "--n-boot", "50", "--no-tau")
        cls.m = pd.read_csv(cls.run_dir / "metrics.csv")
        cls.default_dir = root / "default_eval"
        shutil.copytree(cls.run_dir, cls.default_dir)
        evaluate("--run-dir", cls.default_dir, "--n-boot", "50")
        cls.d = pd.read_csv(cls.default_dir / "metrics.csv")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_regions_from_split_states(self):
        """Region strata are exactly the climate regions of the known states, with East merged."""
        regions = {s.split("=", 1)[1] for s in self.m.stratum.unique() if s.startswith("region=")}
        self.assertEqual(regions, {"Northwest", "West", "East", "South"})

    def test_unknown_state_only_in_overall(self):
        """Station counts in the region strata sum to the overall count minus the station with no region."""
        n = self.m[(self.m.metric == "n_stations") & (self.m.model == "global_rescale")].set_index("stratum").value
        per_region = n[[s for s in n.index if s.startswith("region=")]].sum()
        self.assertEqual(per_region, n["all"] - 1)
        self.assertEqual(n["region=East"], 4)

    def test_aridity_classes_and_bounds(self):
        """Aridity strata are the UNEP classes of ai_clim, left-closed: 0.65 is Humid, 0.2 Semi-arid."""
        n = self.m[(self.m.metric == "n_cells") & (self.m.model == "global_rescale")].set_index("stratum").value
        self.assertEqual({s for s in n.index if s.startswith("aridity=")},
                         {"aridity=Humid", "aridity=Semi-arid", "aridity=Arid"})
        self.assertEqual(n["aridity=Humid"], 10)
        self.assertEqual(n["aridity=Semi-arid"], 1)
        self.assertEqual(n["aridity=Arid"], 1)
        self.assertEqual(n["all"], 12)

    def test_ten_cell_rule(self):
        """Humid (exactly 10 cells) and the overall row have skill against both primary references with a
        finite interval bracketing the value; Semi-arid and Arid (1 cell each) and every region (at most 4
        cells) keep their count rows and nothing else."""
        sk = self.m[(self.m.model == "global_rescale") & self.m.stratum.isin(["all", "aridity=Humid"])
                    & self.m.metric.isin(["skill_vs_uncorrected", "skill_vs_climatology"])]
        self.assertEqual(len(sk), 4)
        for _, r in sk.iterrows():
            self.assertTrue(r.ci_lo - 1e-12 <= r.value <= r.ci_hi + 1e-12, r.stratum)
        small = self.m[self.m.stratum.isin(["aridity=Semi-arid", "aridity=Arid"])
                       | self.m.stratum.str.startswith("region=")]
        self.assertFalse(small.empty)
        self.assertEqual(set(small.metric), {"n_cells", "n_stations", "n_windows"})
        self.assertEqual(json.loads((self.run_dir / "metrics_manifest.json").read_text())["min_group_cells"], 10)

    def test_default_pairwise_block_and_tau(self):
        """Default references include global_rescale, so climatology gets a skill row against it; block
        interval columns exist and are empty with 3 blocks; τ rows exist for the three models, with every
        probe-valid window counted once per model; the manifest lists the τ models and the 3 blocks."""
        d = self.d[self.d.stratum == "all"]
        self.assertEqual(len(d[(d.model == "climatology") & (d.metric == "skill_vs_global_rescale")]), 1)
        self.assertTrue({"block_ci_lo", "block_ci_hi"} <= set(self.d.columns))
        self.assertTrue(d[d.metric.str.startswith("skill_vs_")].block_ci_lo.isna().all())
        n = d[d.metric == "n_windows_tau_probe_valid"].set_index("model").value
        self.assertEqual(set(n.index), {"uncorrected", "climatology", "global_rescale"})
        self.assertEqual(n.nunique(), 1)
        self.assertGreater(n.iloc[0], 0)
        self.assertTrue(len(d[d.metric == "tau_err_days_all"]) == 3)
        man = json.loads((self.default_dir / "metrics_manifest.json").read_text())
        self.assertEqual(man["tau_models"], ["uncorrected", "climatology", "global_rescale"])
        self.assertEqual(man["n_blocks"], 3)
        self.assertEqual(man["strata"], ["aridity", "season"])
        tau = self.d[self.d.metric == "tau_err_days_all"]
        self.assertTrue(set(tau.stratum) <= {"all", "aridity=Humid"} | {f"season={x}" for x in ("DJF", "MAM", "JJA", "SON")})
        self.assertIn("aridity=Humid", set(tau.stratum))
        self.assertTrue((self.default_dir / "tau_fits.parquet").exists())


    def test_cv_summary_tables(self):
        """scripts/evaluate/cv_summary.py on the scored default run, placed as the NLDAS run: the NLDAS section
        has the overall table with cell / block intervals, RQ2 group skill for groups with >= 10 cells (Humid)
        and dashes, with the cell count, for smaller groups (Semi-arid, 1 cell); it notes the missing tuning
        record; the two L4 runs, absent here, are listed as not scored."""
        root = Path(self.tmp.name) / "models"
        shutil.copytree(self.default_dir, root / "2015-2025_nldas_rainwin10e2_cv")
        script = Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "cv_summary.py"
        r = subprocess.run([sys.executable, str(script), "--models-root", str(root)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        nldas = r.stdout.split("## L4 surface")[0]
        self.assertIn("| Global rescale |", nldas)
        self.assertRegex(nldas, r"\| Climatology \(pooled\) \| [0-9.]+ \| -?[0-9.]+ \[")
        self.assertIn("| Humid | 10 |", nldas)
        self.assertIn("| Semi-arid | 1 | – | – | – | – | – |", nldas)
        self.assertIn("no grid_edges.json", nldas)
        self.assertEqual(r.stdout.count("not scored yet"), 2)


class LocalDataPath(unittest.TestCase):
    def test_remote_output_prefix_maps_to_data_root(self):
        """A manifest path written on Hyak (.../output/<rest>) resolves to DATA_ROOT/<rest> when that exists
        locally; a path missing locally too, or with no output component, is returned unchanged."""
        from unittest import mock
        from sm_drydown.utils import paths
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, "DATA_ROOT", Path(d)):
            (Path(d) / "gridded_points" / "w").mkdir(parents=True)
            remote = "/gscratch/scrubbed/u/tuning/output/gridded_points/w"
            self.assertEqual(paths.local_data_path(remote), Path(d) / "gridded_points" / "w")
            self.assertEqual(paths.local_data_path("/gscratch/u/output/missing"), Path("/gscratch/u/output/missing"))
            self.assertEqual(paths.local_data_path("/x/elsewhere/w"), Path("/x/elsewhere/w"))


if __name__ == "__main__":
    unittest.main()

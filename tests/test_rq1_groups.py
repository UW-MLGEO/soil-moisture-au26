"""RQ1 grouping helpers in scripts/evaluate/rq1.py, on small hand-made tables (no data files).

- aridity_class: UNEP class boundaries are left-closed (0.2 is Semi-arid, 0.5 Dry subhumid, 0.65 Humid);
  an unknown P/PET stays unknown.
- spread (T9): within = median over stations of each station's IQR, between = IQR of station medians, the
  share of stations with a negative median difference; stations with fewer than 5 values are left out, and
  the difference uses only windows where both series have a value.
- levels (T8): each series' cell-equal median with a cell-bootstrap interval; groups under 10 cells dropped.
- fig_aridity_season (F7): draws the 1 x 2 levels figure (tau by aridity class wet to dry, q by season) in both
  versions, with the groups in that order, y from 0, and probe and product series for every dataset.
"""

import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("rq1", Path(__file__).resolve().parents[1] / "scripts" / "evaluate" / "rq1.py")
rq1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rq1)


class AridityClass(unittest.TestCase):
    def test_boundaries_left_closed(self):
        ai = pd.Series([0.1, 0.2, 0.49, 0.5, 0.649, 0.65, 2.0, np.nan])
        got = rq1.aridity_class(ai).tolist()
        self.assertEqual(got[:7], ["Arid", "Semi-arid", "Semi-arid", "Dry subhumid", "Dry subhumid", "Humid", "Humid"])
        self.assertTrue(pd.isna(got[7]))


class Spread(unittest.TestCase):
    def test_within_between_and_share(self):
        rows = []
        # station A: probe 10..14 (IQR 2), product = probe - 3; B: probe 20..24, product = probe + 1; C: 4 values only
        for st, base, off in (("A", 10, -3), ("B", 20, 1)):
            for k in range(5):
                rows.append({"station_id": st, "probe_tau_days_valid": base + k, "product_tau_days_valid": base + k + off,
                             "probe_d4_s": 0.1, "product_d4_s": 0.1})
        rows += [{"station_id": "C", "probe_tau_days_valid": 5.0, "product_tau_days_valid": 1.0,
                  "probe_d4_s": 0.1, "product_d4_s": 0.1}] * 4
        rows.append({"station_id": "B", "probe_tau_days_valid": 99.0, "product_tau_days_valid": np.nan,
                     "probe_d4_s": 0.1, "product_d4_s": 0.1})   # B's sixth probe value has no product pair
        t = pd.DataFrame(rows)
        out = pd.DataFrame(rq1.spread(t, {"dataset": "x"})).set_index(["metric", "series"])
        probe = out.loc[("tau_days_valid", "probe")]
        self.assertEqual(probe.stations, 2)                                  # C has 4 values
        diff = out.loc[("tau_days_valid", "difference")]
        self.assertEqual(diff.windows, 10)                                   # the unpaired value is left out
        self.assertAlmostEqual(diff.within_station_iqr, 0.0)                 # constant offset within each station
        self.assertAlmostEqual(diff.between_station_iqr, 2.0)               # medians -3 and +1: IQR (linear) = 2
        self.assertAlmostEqual(diff.share_stations_median_below0, 0.5)
        self.assertAlmostEqual(out.loc[("tau_days_valid", "product")].within_station_iqr, 2.0)


class Levels(unittest.TestCase):
    def test_group_medians_and_min_cells(self):
        rng = np.random.default_rng(0)
        rows = []
        for i in range(30):
            grp = "Humid" if i < 20 else "Arid"            # Arid has 10 cells, Humid 20
            for k in range(3):
                rows.append({"cell_id": f"c{i}", "station_id": f"s{i}", "aridity": grp, "season": "JJA", "region": "West",
                             "probe_tau_days_valid": 10 + rng.normal(), "product_tau_days_valid": 6 + rng.normal(),
                             "probe_q_valid": 2.0, "product_q_valid": np.nan})
        t = pd.DataFrame(rows)
        t.loc[t.cell_id.isin([f"c{i}" for i in range(20, 25)]), "probe_tau_days_valid"] = np.nan   # Arid probe: 5 cells
        out = pd.DataFrame(rq1.levels(t, {"dataset": "x"}, n_boot=100))
        tau = out[out.metric == "tau_days_valid"].set_index(["factor", "group", "series"])
        self.assertIn(("aridity", "Humid", "probe"), tau.index)
        self.assertIn(("aridity", "Arid", "product"), tau.index)
        self.assertNotIn(("aridity", "Arid", "probe"), tau.index)           # under 10 cells
        r = tau.loc[("aridity", "Humid", "probe")]
        self.assertTrue(r.ci_lo <= r["median"] <= r.ci_hi and 9 < r["median"] < 11)
        self.assertFalse(((out.metric == "q_valid") & (out.series == "product")).any())   # no product q at all


class Figure(unittest.TestCase):
    def test_two_level_panels(self):
        reg = rq1.REGIMES["rain"][0]
        t8 = []
        for ds in rq1.DATASETS.values():
            for metric, factor, groups in (("tau_days_valid", "aridity", rq1.ARIDITY_ORDER),
                                           ("q_valid", "season", rq1.V.SEASON_ORDER)):
                for g in groups[::-1]:                                   # input order does not matter
                    for s in ("probe", "product"):
                        t8.append({"regime": reg, "dataset": ds, "metric": metric, "factor": factor, "group": g,
                                   "series": s, "median": 10.0, "ci_lo": 8.0, "ci_hi": 12.0})
        t8.append({"regime": reg, "dataset": "NLDAS surface", "metric": "tau_days_valid", "factor": "region",
                   "group": "West", "series": "probe", "median": 99.0, "ci_lo": 98.0, "ci_hi": 100.0})   # not drawn
        figs = []
        orig = rq1.plt.close
        with tempfile.TemporaryDirectory() as d:
            rq1.plt.close = lambda f=None: figs.append(f)
            try:
                for paper in (True, False):
                    out = Path(d) / f"F7_{paper}.png"
                    rq1.fig_aridity_season(pd.DataFrame(t8), out, paper)
                    self.assertGreater(out.stat().st_size, 10_000)
            finally:
                rq1.plt.close = orig
        for f in figs:
            axes = f.axes
            self.assertEqual(len(axes), 2)
            self.assertAlmostEqual(f.get_figwidth(), 7.0)
            labels = [[t.get_text() for t in ax.get_xticklabels()] for ax in axes]
            self.assertEqual(labels[0], ["Humid", "Dry\nsubhumid", "Semi-arid", "Arid"])
            self.assertEqual(labels[1], ["DJF", "MAM", "JJA", "SON"])
            for ax in axes:
                self.assertEqual(ax.get_ylim()[0], 0)
                self.assertLess(ax.get_ylim()[1], 50)                    # the region row is not drawn
                self.assertEqual(len(ax.collections), 3 * 2 * 2)         # dataset x series x (bars, markers)
            self.assertEqual([t.get_text() for t in f.legends[0].get_texts()],
                             [*rq1.DATASETS.values(), "probe", "product"])
            orig(f)
        self.assertAlmostEqual(figs[0].get_figheight(), 3.0)


if __name__ == "__main__":
    unittest.main()

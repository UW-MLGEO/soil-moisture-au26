"""Tests for sm_drydown.evaluate.variability: climate regions, variance shares, group summaries and
heterogeneity tests (RQ1).

Synthetic, deterministic inputs only (no downloads, no private data).
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import variability as V


def _windows(station_sd, season_shift, noise_sd, n_stations=60, per_station=24, seed=0):
    """Window values = station effect + season effect + noise; two regions with no region effect."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_stations):
        eff = rng.normal(0, station_sd)
        for w in range(per_station):
            season = V.SEASON_ORDER[w % 4]
            rows.append({"station": f"s{s}", "region": "West" if s % 2 else "South", "season": season,
                         "cell": f"c{s // 2}",
                         "x": eff + season_shift * V.SEASON_ORDER.index(season) + rng.normal(0, noise_sd)})
    return pd.DataFrame(rows)


class Regions(unittest.TestCase):
    def test_state_to_region(self):
        """States map to NCEI regions; the four eastern regions merge into East; unknown codes give NaN."""
        self.assertEqual(V.climate_region("CA"), "West")
        self.assertEqual(V.climate_region("UT"), "Southwest")
        for st in ("OH", "WI", "NY", "VA"):
            self.assertEqual(V.climate_region(st), "East")
        self.assertTrue(pd.isna(V.climate_region("XX")))

    def test_every_region_in_order(self):
        """Every merged region name appears in REGION_ORDER, which the figures use."""
        names = {V.climate_region(s) for states in V.NCEI_REGIONS.values() for s in states}
        self.assertEqual(names, set(V.REGION_ORDER))


class Shares(unittest.TestCase):
    def test_station_effect_dominates(self):
        """Large station offsets with small noise and no season effect: the station share is large."""
        d = _windows(station_sd=1.0, season_shift=0.0, noise_sd=0.3)
        r = V.variance_shares(d.x, d.station, d.region, d.season)
        self.assertGreater(r["share_station"], 0.8)
        self.assertLess(r["share_season"], 0.02)
        self.assertAlmostEqual(r["share_region"] + r["share_season"] + r["share_station"] + r["share_residual"], 1, delta=0.02)

    def test_noise_dominates(self):
        """Pure window noise: the within-station share is close to 1."""
        d = _windows(station_sd=0.0, season_shift=0.0, noise_sd=1.0)
        r = V.variance_shares(d.x, d.station, d.region, d.season)
        self.assertGreater(r["share_residual"], 0.9)

    def test_season_effect_found(self):
        """A season effect as large as the noise is attributed to season, not to station."""
        d = _windows(station_sd=0.0, season_shift=1.0, noise_sd=1.0)
        r = V.variance_shares(d.x, d.station, d.region, d.season)
        self.assertGreater(r["share_season"], 0.4)
        self.assertLess(r["share_station"], 0.05)

    def test_too_few_stations(self):
        """Fewer than 10 stations with >= min_windows values: counts only, no shares."""
        d = _windows(station_sd=1.0, season_shift=0.0, noise_sd=1.0, n_stations=8)
        r = V.variance_shares(d.x, d.station, d.region, d.season)
        self.assertNotIn("share_station", r)
        self.assertEqual(r["stations"], 8)


class Summary(unittest.TestCase):
    def test_cell_equal_median_and_within_station_spread(self):
        """The group median is over cell medians (a cell with many windows counts once); the within-station
        IQR is the median of the stations' IQRs (stations with >= 5 values)."""
        rows = [{"v": v, "cell": "A", "station": "a", "group": "g"} for v in (1, 2, 3, 4, 5)]   # median 3, IQR 2
        rows += [{"v": 10.0, "cell": "B", "station": "b", "group": "g"}]
        rows += [{"v": 20.0, "cell": "C", "station": "c", "group": "h"}]
        out = V.group_summary(*[pd.DataFrame(rows)[c] for c in ("v", "cell", "station", "group")]).set_index("group")
        self.assertEqual(out.loc["g", "median"], 6.5)          # cells A (3) and B (10)
        self.assertEqual(out.loc["all", "median"], 10.0)       # cells A, B, C: 3, 10, 20
        self.assertEqual(out.loc["g", "within_station_iqr"], 2.0)
        self.assertTrue(np.isnan(out.loc["h", "within_station_iqr"]))


class Heterogeneity(unittest.TestCase):
    def test_season_shift_detected_by_friedman(self):
        """Every cell has the same season pattern: Friedman detects it."""
        rows = [{"v": i * 0.1 + k, "cell": f"c{i}", "group": s}
                for i in range(15) for k, s in enumerate(V.SEASON_ORDER)]
        d = pd.DataFrame(rows)
        r = V.heterogeneity(d.v, d.cell, d.group, "season")
        self.assertEqual((r["test"], r["cells"]), ("Friedman", 15))
        self.assertLess(r["p"], 0.001)

    def test_region_needs_two_groups_with_enough_cells(self):
        """Regions below min_cells are dropped; with fewer than two left there is no test."""
        d = pd.DataFrame({"v": np.arange(14.0), "cell": [f"c{i}" for i in range(14)], "group": ["A"] * 12 + ["B"] * 2})
        r = V.heterogeneity(d.v, d.cell, d.group, "region", min_cells=10)
        self.assertEqual(r["groups"], 1)
        self.assertNotIn("p", r)


if __name__ == "__main__":
    unittest.main()

"""Features, baselines, cross-validation, models and trajectory scores on small synthetic inputs.

Modules: sm_drydown.prepare.features, sm_drydown.models.{cv,baselines,boosting,parametric},
sm_drydown.evaluate.trajectory. No data files or downloads; every case has a known answer.
"""

import unittest

import numpy as np
import pandas as pd

from sm_drydown.evaluate import interpret as IP, trajectory as T
from sm_drydown.models import baselines as B, cv
from sm_drydown.models.boosting import StackedBoosting, grouped_holdout
from sm_drydown.models.parametric import LABELS, TwoStageParametric, trajectory
from sm_drydown.models import tuning as TG
from sm_drydown.prepare import features as F


def day_rows(n_stations=12, windows_per_station=3, n_days=8, ratio=0.5, seed=0):
    """Windows where the product dries at rate r and the probe at ratio * r (normalized units), with
    one feature (x) that sets r; stations S0+S1, S2+S3, ... share a product cell. Returns (days,
    features) in build_windows / build_features layout, with cell-equal weights."""
    rng = np.random.default_rng(seed)
    days, feats = [], []
    for i in range(n_stations):
        for j in range(windows_per_station):
            wid = f"l4|S{i}:surface|2020-0{j + 4}-01"
            x = rng.uniform(0.01, 0.05)
            t = np.arange(n_days)
            prod_s = 0.8 - x * t
            probe_s = 0.9 - ratio * x * t
            days.append(pd.DataFrame({"window_id": wid, "t": t, "valid": True, "probe_s": probe_s,
                                      "probe_ds": probe_s - probe_s[0], "product_s": prod_s,
                                      "product_ds": prod_s - prod_s[0], "probe_theta": 0.1 + 0.3 * probe_s,
                                      "date": pd.date_range(f"2020-0{j + 4}-01", periods=n_days)}))
            feats.append({"window_id": wid, "series_id": f"S{i}:surface", "station_id": f"S{i}", "cell_id": f"l4:{i // 2}_0",
                          "product": "l4", "layer": "surface", "x_rate": x,
                          "product_s0": prod_s[0], "n_days": n_days, "igbp_class": "GRA" if i % 2 else "CRO",
                          "start": pd.Timestamp(f"2020-0{j + 4}-01"), "end": pd.Timestamp(f"2020-0{j + 4}-01") + pd.Timedelta(days=n_days - 1)})
    feats = pd.DataFrame(feats)
    feats["weight"] = F.cell_weight(feats).to_numpy()
    return pd.concat(days, ignore_index=True), feats


class Features(unittest.TestCase):
    def test_add_day_lags_previous_day_only(self):
        """day_rain_prev_mm is the same window's rain on day t - 1: NaN on day 0 and after a missing day,
        never taken from another window; an existing column is kept."""
        f = pd.DataFrame({"window_id": ["a"] * 4 + ["b"] * 2, "t": [0, 1, 3, 4, 0, 1],
                          "day_rain_mm": [5.0, 1.0, 2.0, 3.0, 7.0, 0.5]})
        out = F.add_day_lags(f.iloc[::-1])                      # input order does not matter
        got = out.set_index(["window_id", "t"]).day_rain_prev_mm
        self.assertTrue(np.isnan(got[("a", 0)]) and np.isnan(got[("b", 0)]))
        self.assertEqual(got[("a", 1)], 5.0)
        self.assertTrue(np.isnan(got[("a", 3)]))                 # day 2 missing
        self.assertEqual(got[("a", 4)], 2.0)
        self.assertEqual(got[("b", 1)], 7.0)
        self.assertEqual(list(out.index), list(f.index[::-1]))   # rows keep their order
        kept = F.add_day_lags(f.assign(day_rain_prev_mm=-1.0))
        self.assertTrue((kept.day_rain_prev_mm == -1.0).all())

    def test_prior_stat_excludes_start_day_and_needs_coverage(self):
        """Antecedent sums cover the days before day 0 only, and need >= 80% of them present."""
        daily = pd.DataFrame({"station_id": "A", "date": pd.date_range("2020-01-01", periods=10),
                              "precip_mm": np.arange(10.0)})
        keys = pd.DataFrame({"station_id": ["A", "A", "B"], "start": pd.to_datetime(["2020-01-08", "2020-01-03", "2020-01-08"])})
        out = F.prior_stat(daily, "precip_mm", keys, 3)
        self.assertEqual(out[0], 4 + 5 + 6)        # Jan 5-7 (values 4, 5, 6); Jan 8 itself excluded
        self.assertTrue(np.isnan(out[1]))          # only 2 prior days exist (< ceil(0.8 * 3) = 3)
        self.assertTrue(np.isnan(out[2]))          # station without daily rows
        daily.loc[5, "precip_mm"] = np.nan
        self.assertTrue(np.isnan(F.prior_stat(daily, "precip_mm", keys[:1], 3)[0]))  # a missing day of 3

    def test_span_values_cover_fixed_days_from_start(self):
        """Days 0..H after each start come from the daily series alone (also after a short window would have
        ended); missing days are NaN; span sums need >= 80% of the H + 1 days."""
        daily = pd.DataFrame({"station_id": "A", "date": pd.date_range("2020-01-01", periods=10), "v": np.arange(10.0)})
        keys = pd.DataFrame({"station_id": ["A", "A", "B"], "start": pd.to_datetime(["2020-01-02", "2020-01-08", "2020-01-02"])})
        v = F.span_values(daily, "v", keys, 3)
        self.assertEqual(v[0].tolist(), [1, 2, 3, 4])
        self.assertEqual(v[1, :3].tolist(), [7, 8, 9])
        self.assertTrue(np.isnan(v[1, 3]) and np.isnan(v[2]).all())     # past the record; unknown station
        sums = F.span_sum(v)
        self.assertEqual(sums[0], 10)
        self.assertTrue(np.isnan(sums[1]))                               # 3 of 4 days < ceil(0.8 * 4)

    def test_span_trajectory_summaries(self):
        """s(0), Δs at day 4 and day H, early rate (day 0 to the last of days 1-3) and late rate (first to last
        of days 3..H), robust to missing days; NaN when a summary's days are missing."""
        s = np.array([[1.0, 0.9, 0.8, 0.7, 0.6, 0.55, 0.5, 0.45],
                      [1.0, np.nan, np.nan, np.nan, 0.6, np.nan, np.nan, np.nan]])
        t = F.span_trajectory(s)
        self.assertEqual(list(t.columns), ["product_s0", "product_ds4", "product_ds7", "product_rate_early", "product_rate_late"])
        np.testing.assert_allclose(t.iloc[0], [1.0, -0.4, -0.55, 0.1, (0.7 - 0.45) / 4])
        self.assertAlmostEqual(t.product_ds4.iat[1], -0.4)
        self.assertTrue(np.isnan(t.product_ds7.iat[1]) and np.isnan(t.product_rate_early.iat[1])
                        and np.isnan(t.product_rate_late.iat[1]))        # only day 4 among days 1..7

    def test_replace_rain_feeds_the_rain_inputs(self):
        """Own-rain windows (2026-12-10, user): replace_rain swaps CHIRPS for the selecting rain, keeping PET; the
        antecedent sum and window_forcing's day_rain_mm then read that rain. A day only the rain table has is
        kept (PET missing there); a day only station_day has keeps its PET and gets no rain."""
        d = pd.date_range("2020-01-01", periods=5)
        sd = pd.DataFrame({"station_id": "A", "date": d[:4], "precip_mm": 100.0, "pet_mm": 3.0})
        rain = pd.DataFrame({"station_id": "A", "date": d[1:], "precip_mm": [1.0, 2.0, 3.0, 4.0]})
        out = F.replace_rain(sd, rain)
        self.assertEqual(out.precip_mm.fillna(-1).tolist(), [-1, 1, 2, 3, 4])
        self.assertEqual(out.pet_mm.fillna(-1).tolist(), [3, 3, 3, 3, -1])
        keys = pd.DataFrame({"station_id": ["A"], "start": [d[4]]})
        self.assertEqual(F.prior_stat(out, "precip_mm", keys, 3)[0], 1 + 2 + 3)
        win = pd.DataFrame({"window_id": ["w"], "station_id": ["A"], "layer": ["surface"]})
        days = pd.DataFrame({"window_id": "w", "t": [0, 1], "date": d[3:5]})
        f = F.window_forcing(win, days, out)
        self.assertEqual(f.day_rain_mm.tolist(), [3.0, 4.0])
        self.assertEqual(f.day_rain_cum_mm.tolist(), [3.0, 7.0])

    def test_legacy_rain_names(self):
        """Tables built before 2026-12-10 name the rain inputs after CHIRPS; rename_legacy maps them to the generic
        names (and leaves chirps_window_mm, other columns and None alone); the rain groups accept both names, so
        runs trained before the rename still report their rain inputs."""
        old = pd.DataFrame(columns=["window_id", "chirps_prior_7d_mm", "chirps_0_7d_mm", "day_chirps_mm",
                                    "day_chirps_cum_mm", "chirps_window_mm", "pet_0_7d_mm"])
        self.assertEqual(list(F.rename_legacy(old).columns),
                         ["window_id", "rain_prior_7d_mm", "rain_0_7d_mm", "day_rain_mm", "day_rain_cum_mm",
                          "chirps_window_mm", "pet_0_7d_mm"])
        self.assertIsNone(F.rename_legacy(None))
        self.assertEqual(F.feature_columns(old, ("rain_antecedent",)), ["chirps_prior_7d_mm"])
        self.assertEqual(F.feature_columns(old, ("rain_window",)), ["chirps_0_7d_mm"])

    def test_forbidden_inputs_rejected(self):
        """P5 rule 3: coordinates, identifiers, probe-record columns and constants are never inputs."""
        for bad in ("lat_deg", "station_id", "network", "probe_s0", "probe_lo", "product_hi", "region", "cell_id",
                    "product_rain_prior_7d_mm", "product_rain_window_mm"):
            with self.assertRaises(ValueError):
                F.check_allowed(["product_s0", bad])
        for bad in ("depth_m", "layer"):            # removed 2026-12-09: probe depth stood in for the network
            with self.assertRaises(ValueError):
                F.check_allowed(["product_s0", bad])
        F.check_allowed(["product_s0", "rain_prior_7d_mm"])

    def test_cell_weight_counts_each_cell_once(self):
        """Stations A and B share cell X, so their three windows share one cell's weight; C has cell Y."""
        w = pd.DataFrame({"window_id": list("abcd"), "station_id": ["A", "A", "B", "C"], "cell_id": ["X", "X", "X", "Y"],
                          "product": "l4", "layer": "surface"})
        self.assertEqual(list(F.cell_weight(w)), [1 / 3, 1 / 3, 1 / 3, 1.0])
        self.assertEqual(list(F.cell_weight(w.assign(layer=["surface", "rootzone", "surface", "surface"]))),
                         [0.5, 1.0, 0.5, 1.0])  # per layer

    def test_feature_groups(self):
        """Antecedent and days 0-7 rain are separate groups, as are gridMET PET and TerraClimate aridity;
        identifiers, probe depth and layer are never inputs."""
        cols = pd.DataFrame(columns=["window_id", "station_id", "cell_id", "weight", "layer", "product_s0", "rain_prior_7d_mm",
                                     "rain_0_7d_mm", "pet_0_7d_mm", "pet_prior_30d_mm", "ai_clim", "lai_m2m2", "clay_frac",
                                     "depth_m"])
        self.assertEqual(F.feature_columns(cols, ("product",)), ["product_s0"])
        self.assertEqual(F.feature_columns(cols, ("rain_antecedent",)), ["rain_prior_7d_mm"])
        self.assertEqual(F.feature_columns(cols, ("rain_window",)), ["rain_0_7d_mm"])
        self.assertEqual(F.feature_columns(cols, ("pet",)), ["pet_0_7d_mm", "pet_prior_30d_mm"])
        self.assertEqual(F.feature_columns(cols, ("aridity",)), ["ai_clim"])
        self.assertNotIn("station_id", F.feature_columns(cols))
        self.assertNotIn("cell_id", F.feature_columns(cols))
        self.assertNotIn("layer", F.feature_columns(cols))
        self.assertNotIn("depth_m", F.feature_columns(cols))
        self.assertNotIn("design", F.GROUPS)
        # window length and end: their own group, for product-selected windows only; window_id is never an input
        ext = cols.assign(window_n_days=1.0, window_product_s_end=0.5)
        self.assertEqual(F.feature_columns(ext, ("window_extent",)), ["window_n_days", "window_product_s_end"])
        self.assertEqual(F.feature_columns(ext, ("product",)), ["product_s0"])
        self.assertNotIn("window_id", F.feature_columns(ext))


class CrossValidation(unittest.TestCase):
    def test_random_folds_deterministic_and_balanced(self):
        f = cv.random_station_folds([f"S{i}" for i in range(10)], k=5, seed=0)
        self.assertEqual(f.value_counts().tolist(), [2] * 5)
        self.assertTrue(f.equals(cv.random_station_folds([f"S{i}" for i in range(10)], k=5, seed=0)))

    def test_day_weight_sums_to_cell_count(self):
        days, feats = day_rows(n_stations=4)  # 4 stations in 2 cells
        dt = cv.day_table(days, feats)
        self.assertAlmostEqual(dt[dt.t >= 1].day_weight.sum(), 2.0)

    def test_cv_folds_from_split_roles(self):
        """Only train_cv stations get folds; test regions and buffer stations never do."""
        split = pd.DataFrame({"station_id": list("abcd"), "role": ["train_cv", "train_cv", "test_region_north", "buffer_excluded"],
                              "fold": [1, 2, np.nan, np.nan]})
        self.assertEqual(cv.cv_folds(split).to_dict(), {"a": "cv_1", "b": "cv_2"})

    def test_buffer_excludes_near_training_stations(self):
        """Training stations within km of the validation fold are left out; far ones stay (0.3 deg lat ~ 33 km)."""
        coords = pd.DataFrame({"station_id": ["a", "near", "far"], "lat_deg": [40.0, 40.3, 42.0], "lon_deg": -100.0})
        folds = pd.Series({"a": "cv_1", "near": "cv_2", "far": "cv_2"})
        ex = cv.buffer_exclusions(coords, folds, 50)
        self.assertEqual(ex, {"cv_1": {"near"}, "cv_2": {"a"}})
        self.assertAlmostEqual(float(cv.haversine_km([40.0], [-100.0], [40.3], [-100.0])[0, 0]), 33.36, places=1)

    def test_temporal_masks(self):
        """Windows crossing the cut are dropped; stations without windows on both sides are dropped."""
        w = pd.DataFrame({"window_id": list("abcd"), "series_id": ["S1", "S1", "S1", "S2"],
                          "start": pd.to_datetime(["2023-03-01", "2023-12-28", "2024-05-01", "2024-06-01"]),
                          "end": pd.to_datetime(["2023-03-09", "2024-01-05", "2024-05-08", "2024-06-09"])})
        tr, te = cv.temporal_masks(w, "2024-01-01")
        self.assertEqual(list(w.window_id[tr]), ["a"])
        self.assertEqual(list(w.window_id[te]), ["c"])

    def test_run_cv_honours_buffer(self):
        days, feats = day_rows(n_stations=6)
        dt = cv.day_table(days, feats)
        folds = pd.Series({f"S{i}": f"cv_{i % 2}" for i in range(6)})
        trained = {}

        class Spy:
            def fit(self, train):
                self.train = set(train.station_id)
                return self

            def predict(self, test):
                trained[test.station_id.iat[0]] = self.train
                return np.zeros(len(test))

        cv.run_cv(dt, folds, {"spy": Spy}, log=lambda *_: None, exclude={"cv_0": {"S1"}})
        self.assertNotIn("S1", trained["S0"])  # validating cv_0: S1 is buffered out of training
        self.assertIn("S3", trained["S0"])

    def test_run_holdout_splits_by_window(self):
        days, feats = day_rows(n_stations=2)
        dt = cv.day_table(days, feats)
        tr, te = feats.window_id[:3], feats.window_id[3:]
        pred, _ = cv.run_holdout(dt, tr, te, {"u": B.Uncorrected}, "temporal", log=lambda *_: None)
        self.assertEqual(set(pred.window_id), set(te))
        self.assertEqual(set(pred.fold), {"temporal"})

    def test_held_out_stations_never_in_training(self):
        """run_cv: a test station's rows are never in the training rows of its own fold."""
        days, feats = day_rows()
        dt = cv.day_table(days, feats)
        seen = []

        class Spy:
            def fit(self, train):
                self.train = set(train.station_id)
                return self

            def predict(self, test):
                seen.append(self.train & set(test.station_id))
                return np.zeros(len(test))

        pred, _ = cv.run_cv(dt, cv.random_station_folds(feats.station_id, 3), {"spy": Spy}, log=lambda *_: None)
        self.assertTrue(all(not s for s in seen))
        self.assertTrue((pred.t >= 1).all())
        self.assertEqual(pred.window_id.nunique(), feats.window_id.nunique())


class Baselines(unittest.TestCase):
    def setUp(self):
        days, feats = day_rows(ratio=0.5)
        self.dt = cv.day_table(days, feats)

    def test_uncorrected_persistence(self):
        self.assertTrue(np.allclose(B.Uncorrected().fit(self.dt).predict(self.dt), self.dt.product_ds))
        self.assertTrue(np.allclose(B.Persistence().fit(self.dt).predict(self.dt), 0))

    def test_global_rescale_recovers_ratio(self):
        m = B.GlobalRescale().fit(self.dt)
        self.assertAlmostEqual(float(m.by_layer["surface"][0]), 0.5)
        self.assertTrue(np.allclose(m.predict(self.dt), self.dt.probe_ds))

    def test_climatology_is_weighted_mean_by_day(self):
        pred = B.Climatology().fit(self.dt).predict(self.dt)
        at3 = self.dt.t == 3
        w = self.dt.day_weight[at3]
        self.assertAlmostEqual(pred[at3.to_numpy()][0], float((self.dt.probe_ds[at3] * w).sum() / w.sum()))
        self.assertTrue(np.allclose(pred[(self.dt.t == 0).to_numpy()], 0))

    def test_site_oracles_use_own_series_only(self):
        """Oracles fit each series on its own rows; a series absent from training gets NaN (t >= 1)."""
        train, test = self.dt[self.dt.series_id != "S0:surface"], self.dt
        m = B.SiteClimatology().fit(train)
        pred = m.predict(test)
        s1 = (test.series_id == "S1:surface").to_numpy()
        at3 = s1 & (test.t == 3).to_numpy()
        g = train[(train.series_id == "S1:surface") & (train.t == 3)]
        self.assertAlmostEqual(pred[at3][0], float((g.probe_ds * g.day_weight).sum() / g.day_weight.sum()))
        s0 = (test.series_id == "S0:surface").to_numpy()
        self.assertTrue(np.isnan(pred[s0 & (test.t >= 1).to_numpy()]).all())


class Boosting(unittest.TestCase):
    def test_learns_ratio_better_than_uncorrected(self):
        days, feats = day_rows(n_stations=30, ratio=0.5)
        dt = cv.day_table(days, feats)
        folds = cv.random_station_folds(feats.station_id, 3)
        make = lambda: StackedBoosting(["x_rate", "product_s0", "igbp_class"], {"max_iter": 100, "min_samples_leaf": 5})
        pred, _ = cv.run_cv(dt, folds, {"boost": make, "uncorrected": B.Uncorrected}, log=lambda *_: None)
        scored = T.score_days(pred, days, feats)
        ws = T.window_scores(scored)
        rmse = ws.groupby("model").traj_rmse.mean()
        self.assertLess(rmse["boost"], 0.5 * rmse["uncorrected"])

    def test_forbidden_feature_refused(self):
        with self.assertRaises(ValueError):
            StackedBoosting(["product_s0", "lat_deg"], {})

    def test_grouped_holdout_keeps_groups_whole(self):
        """Blocks are held out whole; stations without a block fall back to their cell; a single group
        is never held out (nothing would be left to train on)."""
        tr = pd.DataFrame({"station_id": list("aabbccddee") * 2, "cell_id": list("1122334455") * 2})
        blocks = pd.Series({"a": "B1", "b": "B1", "c": "B2", "d": "B3"})      # e has no block -> cell 5
        held = grouped_holdout(tr, blocks, 0.5, seed=0)
        g = tr.station_id.map(blocks).fillna("cell:" + tr.cell_id)
        self.assertTrue(held.any() and not held.all())
        for _, h in pd.Series(held).groupby(g.to_numpy()):
            self.assertEqual(h.nunique(), 1)                                   # never split a group
        self.assertFalse(grouped_holdout(tr.assign(station_id="a"), blocks, 0.5, 0).any())
        self.assertEqual(grouped_holdout(tr, None, 0.2, 0).sum(), 4)           # 5 cells -> 1 cell of 4 rows

    def test_grouped_early_stopping_stops_before_the_cap(self):
        """With grouped early stopping max_iter is only a cap: on a simple ratio the validation loss stops
        improving long before 2000 iterations. Without it, every iteration runs."""
        days, feats = day_rows(n_stations=30, ratio=0.5)
        dt = cv.day_table(days, feats)
        prm = {"max_iter": 2000, "learning_rate": 0.3, "min_samples_leaf": 5}
        es = StackedBoosting(["x_rate", "product_s0"], {**prm, "early_stopping": "grouped"}).fit(dt)
        self.assertLess(es.model.n_iter_, 2000)
        fixed = StackedBoosting(["x_rate", "product_s0"], {**prm, "max_iter": 30, "early_stopping": False}).fit(dt)
        self.assertEqual(fixed.model.n_iter_, 30)

    def test_day_rain_inputs_place_a_rain_event(self):
        """boosting_dayrain: the probe jumps by 0.1 from the day it rains (a random day per window, or no rain)
        while the product does not respond. Window-level inputs cannot say when, so plain boosting smooths the
        jump; with the day's rain, the previous day's and the running total the error falls by more than half."""
        days, feats = day_rows(n_stations=30, n_days=10, ratio=0.5)
        rng = np.random.default_rng(1)
        rain_day = {w: (rng.integers(1, 10) if rng.random() < 0.7 else 99) for w in days.window_id.unique()}
        rd = days.window_id.map(rain_day)
        days["probe_ds"] = days.probe_ds + 0.1 * (days.t >= rd)
        f = days[["window_id", "t"]].assign(day_rain_mm=np.where(days.t == rd, 15.0, 0.0))
        f["day_rain_cum_mm"] = f.groupby("window_id").day_rain_mm.cumsum()
        dt = cv.day_table(days, feats, forcing=F.add_day_lags(f))
        folds = cv.random_station_folds(feats.station_id, 3)
        prm = {"max_iter": 200, "min_samples_leaf": 5}
        make = {"plain": lambda: StackedBoosting(["x_rate", "product_s0"], prm),
                "dayrain": lambda: StackedBoosting(["x_rate", "product_s0"], prm,
                                                   day_inputs=("day_rain_mm", "day_rain_prev_mm", "day_rain_cum_mm"))}
        pred, _ = cv.run_cv(dt, folds, make, log=lambda *_: None)
        rmse = T.window_scores(T.score_days(pred, days, feats)).groupby("model").traj_rmse.mean()
        self.assertLess(rmse["dayrain"], 0.5 * rmse["plain"])

    def test_missing_day_input_raises(self):
        days, feats = day_rows(n_stations=4)
        dt = cv.day_table(days, feats)
        with self.assertRaises(ValueError):
            StackedBoosting(["x_rate"], {"max_iter": 5}, day_inputs=("day_rain_mm",)).fit(dt)


class Parametric(unittest.TestCase):
    def test_closed_form_matches_ode(self):
        """q = 1 is exponential; q = 2 matches a fine Euler integration; q < 1 stops at s_w = 0."""
        t = np.arange(0, 11.0)
        self.assertTrue(np.allclose(trajectory(t, 0.8, 0.1, 1.0, 0.5), 0.8 * np.exp(-0.1 * t / 0.5)))
        s, dt, out = 0.8, 1e-4, []
        for step in range(int(10 / dt) + 1):
            if step % int(1 / dt) == 0:
                out.append(s)
            s -= dt * 0.1 * (s / 0.5) ** 2
        self.assertTrue(np.allclose(trajectory(t, 0.8, 0.1, 2.0, 0.5), out, atol=1e-3))
        low = trajectory(np.arange(0, 60.0), 0.3, 0.1, 0.5, 0.5)
        self.assertTrue((low >= 0).all() and low[-1] == 0)

    def test_two_stage_recovers_constant_parameters(self):
        days, feats = day_rows(n_stations=20)
        labels = pd.DataFrame({"window_id": feats.window_id, "probe_fit_s0": 0.9, "probe_fit_k_s": 0.05,
                               "probe_fit_q": 1.5, "probe_fit_sstar": 0.6})
        dt = cv.day_table(days, feats, labels)
        m = TwoStageParametric(["x_rate", "product_s0"], {"max_iter": 50, "min_samples_leaf": 5}).fit(dt)
        prm = m.predict_params(dt)
        self.assertTrue(np.allclose(prm[["s0_hat", "k_hat", "q_hat", "sstar_hat"]].to_numpy(), [0.9, 0.05, 1.5, 0.6], atol=1e-6))
        pred = m.predict(dt)
        self.assertTrue(np.allclose(pred[(dt.t == 0).to_numpy()], 0))
        self.assertTrue((pred[(dt.t >= 1).to_numpy()] < 0).all())  # it dries

    def test_labels_are_not_inputs(self):
        with self.assertRaises(ValueError):
            TwoStageParametric(["product_s0", LABELS[0]], {})


class Tuning(unittest.TestCase):
    """sm_drydown.models.tuning: grid search inside the training rows only."""

    class Scaled:
        """Predicts a * Δs_product; the truth in day_rows is 0.5 * Δs_product."""
        def __init__(self, params):
            self.a = params["a"]

        def fit(self, train):
            self.n_train = len(train)
            return self

        def predict(self, test):
            return self.a * test.product_ds.to_numpy()

    def test_grid_search_picks_best_and_refits_on_all(self):
        days, feats = day_rows(n_stations=12, ratio=0.5)
        dt = cv.day_table(days, feats)
        gs = TG.GridSearch(self.Scaled, {"a": 1.0}, {"a": [0.2, 0.5, 1.0]}, TG.block_splits(pd.Series(dtype=str), k=3))
        gs.fit(dt)
        self.assertEqual(gs.best_params["a"], 0.5)
        self.assertEqual(len(gs.results), 3)
        self.assertEqual(gs.model.n_train, len(dt))  # refitted on every training row
        self.assertAlmostEqual(gs.results.set_index("a").inner_mse[0.5], 0.0)

    def test_block_splits_keep_blocks_whole(self):
        days, feats = day_rows(n_stations=12)
        dt = cv.day_table(days, feats)
        blocks = pd.Series({f"S{i}": f"B{i // 4}" for i in range(12)})  # 3 blocks of 4 stations
        for tr, va in TG.block_splits(blocks, k=3)(dt):
            self.assertFalse(set(dt.station_id[tr]) & set(dt.station_id[va]))
            self.assertEqual(dt.station_id[va].map(blocks).nunique(), 1)

    def test_year_splits_validate_on_last_years(self):
        w = pd.DataFrame({"series_id": ["S1"] * 4 + ["S2"], "t": 1,
                          "start": pd.to_datetime(["2020-05-01", "2021-12-28", "2022-06-01", "2023-06-01", "2023-07-01"]),
                          "end": pd.to_datetime(["2020-05-09", "2022-01-05", "2022-06-09", "2023-06-09", "2023-07-09"])})
        (tr, va), = TG.year_splits(2)(w)
        self.assertEqual(list(np.flatnonzero(tr)), [0])
        self.assertEqual(list(np.flatnonzero(va)), [2, 3])  # crossing window and unseen S2 left out

    def test_network_balanced_weight(self):
        f = pd.DataFrame({"product": "l4", "layer": "surface", "network": ["A", "A", "A", "B"], "weight": [1.0, 1.0, 0.5, 1.0]})
        w = F.network_balanced_weight(f)
        self.assertAlmostEqual(w[f.network == "A"].sum(), 1.0)
        self.assertAlmostEqual(w[f.network == "B"].sum(), 1.0)

    def test_run_cv_returns_fitted_models(self):
        days, feats = day_rows(n_stations=6)
        dt = cv.day_table(days, feats)
        fitted = {}
        cv.run_cv(dt, cv.random_station_folds(feats.station_id, 2), {"u": B.Uncorrected}, log=lambda *_: None, fitted=fitted)
        self.assertEqual(sorted(fitted), [("u", "random_0"), ("u", "random_1")])


class Interpretation(unittest.TestCase):
    """sm_drydown.evaluate.interpret on a model whose answer depends on rain only."""

    class RainOnly:
        cols = ["rain_0_7d_mm", "lai_m2m2"]

        def predict(self, test):
            return -0.01 * test.rain_0_7d_mm.to_numpy() * test.t.to_numpy()

    def test_permutation_importance_finds_the_used_group(self):
        days, feats = day_rows(n_stations=10)
        rng = np.random.default_rng(1)
        feats = feats.assign(rain_0_7d_mm=rng.uniform(0, 20, len(feats)), lai_m2m2=rng.uniform(0, 3, len(feats)))
        dt = cv.day_table(days, feats)
        dt["probe_ds"] = -0.01 * dt.rain_0_7d_mm * dt.t
        imp = IP.permutation_importance(self.RainOnly(), dt, n_repeats=2).set_index("group")
        self.assertAlmostEqual(imp.base_rmse.iat[0], 0.0)
        self.assertGreater(imp.rmse_rise["rain_window"], 0.01)
        self.assertAlmostEqual(imp.rmse_rise["vegetation"], 0.0)

    class LaiOnly:
        cols = ["lai_m2m2"]

        def predict(self, test):
            return np.where(test.lai_m2m2.to_numpy() > 1, -0.05, -0.01) * test.t.to_numpy()

    def test_importance_by_layer_never_moves_values_between_layers(self):
        """LAI differs only between layers (2 surface, 0 root zone) and the model reads only LAI: pooled
        shuffling credits vegetation (values move between layers); shuffling within each layer gives it no
        credit, one row per layer."""
        days, feats = day_rows(n_stations=10)
        layer = np.where(np.arange(len(feats)) % 2, "surface", "rootzone")
        feats = feats.assign(layer=layer, lai_m2m2=np.where(layer == "surface", 2.0, 0.0))
        dt = cv.day_table(days, feats)
        dt["probe_ds"] = np.where(dt.layer == "surface", -0.05, -0.01) * dt.t
        pooled = IP.permutation_importance(self.LaiOnly(), dt, n_repeats=2).set_index("group")
        self.assertGreater(pooled.rmse_rise["vegetation"], 0.01)
        by_layer = IP.permutation_importance_by_layer(self.LaiOnly(), dt, n_repeats=2)
        self.assertEqual(sorted(by_layer.layer.unique()), ["rootzone", "surface"])
        self.assertTrue(np.allclose(by_layer[by_layer.group == "vegetation"].rmse_rise, 0.0))

    def test_cell_rmse_is_cell_equal(self):
        """Window errors 1, 1, 1 in cell A and 0 in cell B: cell-equal RMSE 0.5 (window-equal 0.75)."""
        test = pd.DataFrame({"window_id": ["a", "b", "c", "d"], "cell_id": ["A", "A", "A", "B"], "t": 1, "probe_ds": 0.0})
        self.assertAlmostEqual(IP.cell_rmse(test, [1.0, 1.0, 1.0, 0.0]), 0.5)

    def test_rescale_coefficients(self):
        days, feats = day_rows(ratio=0.5)
        m = B.GlobalRescale(with_t=True).fit(cv.day_table(days, feats))
        c = IP.rescale_coefficients(m)[0]
        self.assertAlmostEqual(c["a"], 0.5)
        self.assertAlmostEqual(c["b_per_day"], 0.0)


class TrajectoryScores(unittest.TestCase):
    def scored(self):
        days, feats = day_rows(n_stations=10)
        d = days[days.t >= 1]
        model = d[["window_id", "t"]].assign(model="half", fold="all", ds_hat=d.probe_ds + 0.01)
        ref = d[["window_id", "t"]].assign(model="ref", fold="all", ds_hat=d.probe_ds + 0.02)
        return T.score_days(pd.concat([model, ref]), days, feats), feats

    def test_window_scores_and_skill(self):
        scored, _ = self.scored()
        ws = T.window_scores(scored)
        self.assertTrue(np.allclose(ws[ws.model == "half"].traj_rmse, 0.01))
        self.assertTrue(np.allclose(ws[ws.model == "half"].dend_abs_err, 0.01))
        self.assertTrue(np.allclose(ws[ws.model == "half"].late_rate_abs_err, 0, atol=1e-12))
        v, lo, hi = T.skill(ws[ws.model == "half"], ws[ws.model == "ref"])
        self.assertAlmostEqual(v, 0.5)
        self.assertAlmostEqual(lo, 0.5)

    def test_cell_equal_vs_unweighted(self):
        """One cell with many windows dominates the unweighted mean but not the cell-equal one."""
        v = pd.Series([1.0, 1.0, 1.0, 1.0, 0.0])
        st = pd.Series(["A", "A", "A", "A", "B"])
        self.assertAlmostEqual(T.central(v, st, "cell"), 0.5)
        self.assertAlmostEqual(T.central(v, st, "unweighted"), 0.8)

    def test_summary_has_skill_and_components(self):
        scored, feats = self.scored()
        m = T.summarize(scored, refs=("ref",), n_boot=50)
        sk = m[(m.metric == "skill_vs_ref") & (m.model == "half")]
        self.assertAlmostEqual(sk.value.iat[0], 0.5)
        comp = m[(m.metric == "day_rmse") & (m.model == "half")].set_index("component").value
        self.assertAlmostEqual(comp["overall"], 0.01)
        self.assertAlmostEqual(comp["within"], 0.0, places=12)  # a constant offset is all between stations
        self.assertEqual(set(m.weighting), {"cell", "unweighted", "none"})
        counts = m[(m.model == "half") & (m.stratum == "all")].set_index("metric").value
        self.assertEqual((counts["n_cells"], counts["n_stations"], counts["n_windows"]), (5, 10, 30))


if __name__ == "__main__":
    unittest.main()

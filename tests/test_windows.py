"""Drydown windows (src/sm_drydown/prepare/windows.py) on small synthetic series (no data files).

Each test names the protocol rule it checks (the protocol in docs/project_summary.md): probe-decline detection without fit filter,
rain checked only at the event start, the cap and minimum length, gaps, the 0-1 m profile mean, shared masks, coverage and day-0 rules, and per-series normalization.
"""

import copy
import unittest

import numpy as np
import pandas as pd

from sm_drydown.prepare import windows

P = windows.load_protocol()


class Protocol(unittest.TestCase):
    def test_protocol_values(self):
        self.assertEqual(P["window"]["method"], "probe_decline")
        self.assertEqual(P["window"]["probe_decline"]["fit_quality_rules"], "none")
        self.assertEqual(P["window"]["probe_decline"]["precip_max_mm_day"], 2)
        self.assertEqual((P["window"]["min_days"], P["window"]["max_days"]), (5, 30))
        self.assertEqual((P["normalization"]["lo_percentile"], P["normalization"]["hi_percentile"],
                          P["normalization"]["min_common_days"]), (1.0, 99.0, 365))
        self.assertNotIn("sensitivity_methods", P["window"])


class Profile(unittest.TestCase):
    def test_trapezoid_mean_holds_end_values(self):
        wide = pd.DataFrame({0.05: [0.1, 0.2], 0.2: [0.1, 0.3], 0.5: [0.1, np.nan]})
        out = windows.profile_mean(wide, np.array([0.05, 0.2, 0.5]))
        self.assertAlmostEqual(out.iat[0], 0.1)
        self.assertTrue(np.isnan(out.iat[1]))  # a missing depth makes the day missing

    def test_linear_profile(self):
        z = np.array([0.0, 0.5, 1.0])
        wide = pd.DataFrame([z * 0.2], columns=z)
        self.assertAlmostEqual(windows.profile_mean(wide, z).iat[0], 0.1)


def synthetic(n=60, snow_day=None, missing_probe=(), missing_l4=(), rain_days=(), decline_days=19):
    """One surface sensor at one station: flat, a rain event on day 9, a jump on day 10, a linear decline
    of 0.012 m3/m3 per day (above drydown-q's 0.01/day start rate for dz = 0.05 m) for decline_days days,
    then rewetted (+0.1) and flat from the day after."""
    dates = pd.date_range("2020-04-01", periods=n, freq="D")
    theta = np.full(n, 0.15)
    theta[10:11 + decline_days] = 0.35 - 0.012 * np.arange(decline_days + 1)
    theta[11 + decline_days:] = theta[10 + decline_days] + 0.1  # rewetting
    rng = np.random.default_rng(0)
    prod = 0.20 + 0.05 * rng.random(n)
    precip = np.zeros(n)
    precip[9] = 20
    precip[11 + decline_days:] = 10
    for d in rain_days:
        precip[d] = 5
    theta[list(missing_probe)] = np.nan
    prod[list(missing_l4)] = np.nan
    snow = np.zeros(n)
    if snow_day is not None:
        snow[snow_day] = 5.0
    day = pd.DataFrame({"sensor_id": "S1", "date": dates, "theta_m3m3": theta})
    sensors = pd.DataFrame({"sensor_id": ["S1"], "station_id": ["NET/A"], "depth_m": [0.05]})
    l4 = pd.DataFrame({"station_id": "NET/A", "date": dates, "l4_sm_surface": prod, "l4_sm_rootzone": prod,
                       "l4_snow_mass": snow, "l4_precip_mm": precip})
    chirps = pd.DataFrame({"station_id": "NET/A", "date": dates, "precip_mm": precip})
    return day, sensors, l4, chirps


def small_p(min_common=30, method="probe_decline"):
    p = copy.deepcopy(P)
    p["normalization"]["min_common_days"] = min_common
    p["window"]["probe_decline"]["mask_above_fc"] = False  # no texture class in the fixture
    p["window"]["method"] = method
    return p


class Build(unittest.TestCase):
    """Protocol event selection (probe_decline: drydown-q detection, no fit filter), masks, normalization."""

    def run_build(self, p=None, **kw):
        day, sensors, l4, chirps = synthetic(**kw)
        p = p or small_p()
        return windows.build(windows.probe_series(day, sensors, p), l4, chirps, p)

    def test_one_window_on_the_probe_decline(self):
        w, d, pairs = self.run_build()
        self.assertEqual(len(w), 1)
        self.assertEqual(w.start.iat[0], pd.Timestamp("2020-04-11"))  # day 10, first declining day
        self.assertEqual(w.n_days.iat[0], 20)  # ends on the last day before the decline stops
        first = d[d.t == 0].iloc[0]
        self.assertEqual((first.probe_ds, first.product_ds), (0.0, 0.0))
        self.assertEqual(pairs.status.iat[0], "ok")
        self.assertTrue(d.probe_s.between(-0.1, 1.1).all())

    def test_short_decline_is_not_an_event(self):
        w, _, _ = self.run_build(decline_days=3)  # 3 declining days < drydown-q's 4
        self.assertTrue(w.empty)

    def test_rain_only_checked_in_start_window(self):
        w, _, _ = self.run_build(rain_days=[11])  # CHIRPS 5 mm on day 11: days 12-15 are the first 4 candidates
        self.assertEqual(w.start.iat[0], pd.Timestamp("2020-04-13"))
        w, _, _ = self.run_build(rain_days=[20])  # rain later in the event does not end it
        self.assertEqual(w.n_days.iat[0], 20)

    def test_no_fit_quality_filter(self):
        day, sensors, l4, chirps = synthetic()
        day.loc[15:29, "theta_m3m3"] -= 0.03  # a step in the decline a fitted model would not match
        w, _, _ = windows.build(windows.probe_series(day, sensors, small_p()), l4, chirps, small_p())
        self.assertEqual(len(w), 1)

    def test_snow_day_is_masked_in_both_series(self):
        w, d, _ = self.run_build(snow_day=15)
        row = d[d.date == pd.Timestamp("2020-04-16")].iloc[0]
        self.assertFalse(row.valid)
        self.assertTrue(np.isnan(row.probe_theta) and np.isnan(row.product_theta))

    def test_probe_gap_ends_event_and_detection_resumes(self):
        w, _, _ = self.run_build(missing_probe=range(12, 17))  # drydown-q gap rule; 3 days before it < 5
        self.assertEqual(list(w.start), [pd.Timestamp("2020-04-18")])
        w, _, _ = self.run_build(missing_probe=[10])  # a missing first day moves the start
        self.assertEqual(w.start.iat[0], pd.Timestamp("2020-04-12"))

    def test_l4_coverage_rule(self):
        w, _, _ = self.run_build(missing_l4=range(12, 17))  # 15/20 valid = 0.75 < 0.8
        self.assertTrue(w.empty)
        w, _, _ = self.run_build(missing_l4=[12, 13])  # 18/20
        self.assertEqual(len(w), 1)
        w, _, _ = self.run_build(missing_l4=[10])  # day 0 invalid in L4
        self.assertTrue(w.empty)

    def test_too_few_common_days_drops_pair(self):
        w, _, pairs = self.run_build(p=small_p(min_common=365))
        self.assertTrue(w.empty)
        self.assertEqual(pairs.status.iat[0], "too few common valid days")

    def test_other_window_methods_are_rejected(self):
        with self.assertRaises(ValueError):
            self.run_build(p=small_p(method="rain"))

    def test_field_capacity_from_texture(self):
        fc = windows.field_capacity(pd.Series(["loam", "unknown", None]))
        self.assertTrue(0.2 < fc.iat[0] < 0.4)
        self.assertTrue(fc.iloc[1:].isna().all())  # caller falls back to the 98th percentile

    def test_rootzone_profile_needs_three_depths_spanning_range(self):
        day, _, l4, chirps = synthetic()
        days = pd.concat([day.assign(sensor_id=s) for s in ("A", "B", "C")])
        ok = pd.DataFrame({"sensor_id": ["A", "B", "C"], "station_id": "NET/A", "depth_m": [0.05, 0.2, 0.5]})
        shallow = ok.assign(depth_m=[0.05, 0.1, 0.2])
        p = small_p()
        self.assertIn("rootzone", set(windows.probe_series(days, ok, p).layer))
        self.assertNotIn("rootzone", set(windows.probe_series(days, shallow, p).layer))

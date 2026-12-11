"""Drydown windows (src/sm_drydown/prepare/windows.py) on small synthetic series (no data files).

Each test names the protocol rule it checks (the protocol in docs/project_summary.md): probe-decline detection without fit filter,
rain checked only at the event start, the cap and minimum length, gaps, the 0-1 m profile mean, shared masks, coverage and day-0 rules, per-series normalization,
one surface series per station (replicates averaged), and products other than L4 (NLDAS: own columns and SWE mask, no root zone, no forcing rain);
and the product_decline variant (windows detected on the product with the product layer's thickness).
"""

import copy
import unittest

import numpy as np
import pandas as pd

from sm_drydown.prepare import windows

P = windows.load_protocol()


class Protocol(unittest.TestCase):
    def test_protocol_values(self):
        self.assertEqual(P["window"]["method"], "rain_event")  # the CHIRPS windows (decided 2026-12-10)
        self.assertEqual((P["window"]["rain_event"]["start_mm"], P["window"]["rain_event"]["end_mm"]), (10, 2))
        self.assertEqual(P["window"]["rain_event"]["source"], "chirps")
        self.assertEqual(P["window"]["probe_decline"]["fit_quality_rules"], "none")
        self.assertEqual(P["window"]["probe_decline"]["precip_max_mm_day"], 2)
        self.assertEqual((P["window"]["min_days"], P["window"]["max_days"]), (5, 30))
        self.assertEqual((P["normalization"]["lo_percentile"], P["normalization"]["hi_percentile"],
                          P["normalization"]["min_common_days"]), (1.0, 99.0, 365))
        self.assertNotIn("sensitivity_methods", P["window"])
        # decided 2026-12-08: two primary skill references, and site_climatology as the main oracle
        self.assertEqual(P["evaluation"]["primary_skill_refs"], ["uncorrected", "climatology"])
        self.assertEqual(P["split"]["temporal"]["main_oracle"], "site_climatology")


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

    def test_snow_day_is_a_gap_before_windowing(self):
        """P3: a product snow day is blanked before detection, so it ends the window (gap rule) and
        detection resumes after it; without snow the same decline is one 20-day window."""
        w, d, _ = self.run_build(snow_day=15)
        self.assertEqual(list(w.start), [pd.Timestamp("2020-04-11"), pd.Timestamp("2020-04-17")])
        self.assertEqual(w.end.iat[0], pd.Timestamp("2020-04-16"))  # the snow day closes the first window
        self.assertFalse(d[(d.window_id == w.window_id.iat[0]) & (d.t == 5)].valid.iat[0])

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


def product_led(product_rate=0.012, probe_gap=(), flat_product=False, n=60):
    """Probe and product both decline from day 10 for 20 days (the synthetic() decline), the product at
    product_rate per day; probe_gap blanks probe days; flat_product replaces the product with noise far
    below any detection rate."""
    day, sensors, l4, chirps = synthetic(n=n)
    prod = np.full(n, 0.20)
    prod[10:30] = 0.40 - product_rate * np.arange(20)
    prod[30:] = prod[29] + 0.1
    if flat_product:
        prod = 0.20 + 0.0005 * np.random.default_rng(1).random(n)
    l4["l4_sm_surface"] = prod
    day.loc[list(probe_gap), "theta_m3m3"] = np.nan
    return day, sensors, l4, chirps


class ProductDecline(unittest.TestCase):
    """window.method product_decline (under investigation since 2026-12-09): the same drydown-q detection,
    run on the product series with the product layer's thickness as dz; the probe only has to cover
    >= min_coverage of the window's days."""

    def build(self, method, product="l4", **kw):
        day, sensors, l4, chirps = product_led(**kw)
        p = small_p(method=method)
        table = as_nldas(l4) if product == "nldas" else l4
        return windows.build(windows.probe_series(day, sensors, p), table, chirps, p, product)

    def test_config_gives_a_thickness_per_product_layer(self):
        dz = P["window"]["product_decline"]["dz_m"]
        self.assertEqual(dz, {"l4": {"surface": 0.05, "rootzone": 1.0}, "nldas": {"surface": 0.10}})
        self.assertEqual(P["window"]["method"], "rain_event")  # the protocol's method is unchanged by the test

    def test_probe_gap_ends_a_probe_window_but_not_a_product_window(self):
        """A one-day probe gap on day 13 splits the probe-selected window (days 10-12 are too short, so it
        starts again on day 14); the product-selected window spans all 20 days, 19 of them valid."""
        w, _, _ = self.build("probe_decline", probe_gap=[13])
        self.assertEqual(list(w.start), [pd.Timestamp("2020-04-15")])
        w, d, _ = self.build("product_decline", probe_gap=[13])
        self.assertEqual(list(w.start), [pd.Timestamp("2020-04-11")])
        self.assertEqual(w.n_days.iat[0], 20)
        self.assertAlmostEqual(w.coverage.iat[0], 0.95)
        self.assertFalse(d[d.t == 3].valid.iat[0])

    def test_flat_product_gives_no_window_even_when_the_probe_dries(self):
        self.assertEqual(len(self.build("probe_decline", flat_product=True)[0]), 1)
        self.assertTrue(self.build("product_decline", flat_product=True)[0].empty)

    def test_detection_rate_follows_the_product_layer_thickness(self):
        """A decline of 0.007 per day is above the 0.5 mm/d rate for NLDAS's 0.10 m layer (0.005/day) but
        below it for the L4 surface's 0.05 m (0.01/day)."""
        self.assertEqual(len(self.build("product_decline", product="nldas", product_rate=0.007)[0]), 1)
        self.assertTrue(self.build("product_decline", product="l4", product_rate=0.007)[0].empty)


class AntecedentRain(unittest.TestCase):
    """window.antecedent_rain (under investigation since 2026-12-09): with min_mm set, a product-selected window
    is kept only if CHIRPS on day -1 or day -2 is >= min_mm. The fixture's window starts on day index 10
    (2020-04-11) after 20 mm of CHIRPS on index 9 (day -1)."""

    def build(self, rain_at=9, mm=20.0, min_mm=20.0, drop_day=None):
        day, sensors, l4, chirps = product_led()
        chirps["precip_mm"] = 0.0
        chirps.loc[rain_at, "precip_mm"] = mm
        if drop_day is not None:
            chirps = chirps.drop(index=drop_day)  # CHIRPS missing that day
        p = small_p(method="product_decline")
        p["window"]["antecedent_rain"]["min_mm"] = min_mm
        return windows.build(windows.probe_series(day, sensors, p), l4, chirps, p, "l4")[0]

    def test_off_in_the_protocol(self):
        self.assertIsNone(P["window"]["antecedent_rain"]["min_mm"])
        self.assertEqual(P["window"]["antecedent_rain"]["days_before"], 2)
        self.assertEqual(len(self.build(mm=0.0, min_mm=None)), 1)  # no rain rule: the window stays

    def test_threshold_is_inclusive_on_day_minus_1(self):
        self.assertEqual(list(self.build(mm=20.0).start), [pd.Timestamp("2020-04-11")])
        self.assertTrue(self.build(mm=19.9).empty)

    def test_day_minus_2_counts_but_day_minus_3_does_not(self):
        self.assertEqual(len(self.build(rain_at=8)), 1)
        self.assertTrue(self.build(rain_at=7).empty)

    def test_missing_chirps_day_does_not_pass(self):
        """With day -1 missing and no rain on day -2 the window is dropped (a missing day is not >= min_mm)."""
        self.assertTrue(self.build(rain_at=20, drop_day=9).empty)


class RainEvent(unittest.TestCase):
    """window.method rain_event (under investigation since 2026-12-10): daily rain alone sets the windows.
    Day 0 is the day after a day with rain >= start_mm (10 mm), if day 0 has rain < end_mm (2 mm); the window
    ends before the next day with rain >= end_mm or a missing day, or after 30 days, and needs >= min_days (5)
    days. The selection rain is CHIRPS or the product's own (build(select_rain=...), rain_table). The v1
    rule (start_mm = end_mm = 20) is the same function with both thresholds at 20."""

    @staticmethod
    def rain(days=(), mm=20.0, n=80, missing=(), base=0.0):
        r = pd.Series(base, index=pd.date_range("2020-04-01", periods=n, freq="D"))
        r.iloc[list(days)] = mm
        r.iloc[list(missing)] = np.nan
        return r

    @staticmethod
    def p(start_mm=10.0, end_mm=2.0):
        p = copy.deepcopy(P)
        p["window"]["rain_event"].update(start_mm=start_mm, end_mm=end_mm)
        return p

    def spans(self, r, p=None):
        w = windows.rain_windows(r, p or self.p())
        return [(r.index.get_loc(s), n) for s, n in zip(w.start, w.n_days)]

    def v1(self, r):
        return self.spans(r, self.p(20.0, 20.0))

    def test_config(self):
        ev = P["window"]["rain_event"]
        self.assertEqual((ev["start_mm"], ev["end_mm"], ev["max_days"], ev["source"]), (10, 2, 30, "chirps"))
        self.assertEqual(P["products"]["l4"]["rain_column"], "l4_precip_mm")
        self.assertEqual(P["products"]["nldas"]["rain_column"], "nldas_rainf_mm")

    def test_start_threshold_is_inclusive(self):
        """Exactly 10 mm starts a window the next day (capped at 30 days); 9.9 mm starts none."""
        self.assertEqual(self.spans(self.rain([9], mm=10.0)), [(10, 30)])
        self.assertEqual(self.spans(self.rain([9], mm=9.9)), [])

    def test_end_threshold_is_inclusive(self):
        """After 15 mm on day 9, a 2 mm day on 20 ends the window after day 19; 1.9 mm days do not end it."""
        r = self.rain([9], mm=15.0)
        r.iloc[20] = 2.0
        self.assertEqual(self.spans(r)[:1], [(10, 10)])
        self.assertEqual(self.spans(self.rain([9], mm=15.0, base=1.9)), [(10, 30)])

    def test_day0_with_light_rain_starts_no_window(self):
        """A >= 2 mm day 0 opens nothing, and a 5 mm day (< start_mm) opens nothing after it either."""
        r = self.rain([9], mm=15.0)
        r.iloc[10] = 5.0
        self.assertEqual(self.spans(r), [])

    def test_consecutive_start_days_open_one_window_after_the_last(self):
        self.assertEqual(self.spans(self.rain([9, 10, 11], mm=12.0)), [(12, 30)])

    def test_end_above_start_is_refused(self):
        with self.assertRaises(ValueError):
            windows.rain_windows(self.rain([9]), self.p(5.0, 10.0))

    def test_v1_thresholds(self):
        """start = end = 20 (v1): 20 mm opens a window, 19.9 mm neither opens nor ends one; the next 20 mm day
        ends the window and opens the next; a run of heavy days opens one window after its last day."""
        self.assertEqual(self.v1(self.rain([9])), [(10, 30)])
        self.assertEqual(self.v1(self.rain([9], mm=19.9)), [])
        self.assertEqual(self.v1(self.rain([9, 20])), [(10, 10), (21, 30)])
        self.assertEqual(self.v1(self.rain([9, 10, 11])), [(12, 30)])

    def test_cap_at_record_end(self):
        """A window cut by the end of the record keeps the days it has."""
        self.assertEqual(self.spans(self.rain([59], n=70)), [(60, 10)])

    def test_missing_rain(self):
        """A missing day ends the window before it; a missing day as the start day opens no window."""
        self.assertEqual(self.spans(self.rain([9], missing=[25])), [(10, 15)])
        self.assertEqual(self.spans(self.rain([], missing=[9])), [])
        self.assertEqual(self.spans(self.rain([9], missing=[10])), [])  # day 0 missing

    def test_min_days(self):
        """Rain on 9 and 14 leaves days 10-13 (4 < 5): dropped; rain on 9 and 15 leaves 5 days: kept."""
        self.assertEqual(self.spans(self.rain([9, 14]))[:1], [(15, 30)])
        self.assertEqual(self.spans(self.rain([9, 15]))[:1], [(10, 5)])

    def test_build_uses_rain_alone(self):
        """Through build(): the synthetic fixture's 20 mm on day 9 opens a window on day 10 that ends before the
        10 mm days from day 30 (>= 2 mm), whatever the probe does; those 10 mm days are start days, but each
        next day is a stop day, so they open nothing."""
        day, sensors, l4, chirps = synthetic()
        p = small_p(method="rain_event")
        w = windows.build(windows.probe_series(day, sensors, p), l4, chirps, p, "l4")[0]
        surf = w[w.layer == "surface"]
        self.assertEqual(list(surf.start), [pd.Timestamp("2020-04-11")])
        self.assertEqual(list(surf.n_days), [20])

    def test_build_with_selection_rain(self):
        """select_rain replaces CHIRPS for choosing windows only: with the product's rain moved to day 14, the
        window opens on day 15 (ending before day 30), and chirps_window_mm still sums CHIRPS. A station
        without selection rain gets no windows and a pairs status saying so."""
        day, sensors, l4, chirps = synthetic()
        p = small_p(method="rain_event")
        l4 = l4.assign(l4_precip_mm=np.where(np.arange(len(l4)) == 14, 30.0, np.where(np.arange(len(l4)) >= 30, 10.0, 0.0)))
        sel = windows.rain_table(p, "l4", l4)
        self.assertEqual(list(sel.columns), ["station_id", "date", "precip_mm"])
        w, _, pairs = windows.build(windows.probe_series(day, sensors, p), l4, chirps, p, "l4", select_rain=sel)
        surf = w[w.layer == "surface"]
        self.assertEqual(list(surf.start), [pd.Timestamp("2020-04-16")])
        self.assertEqual(list(surf.n_days), [15])
        self.assertEqual(surf.chirps_window_mm.iat[0], 0.0)
        w, _, pairs = windows.build(windows.probe_series(day, sensors, p), l4, chirps, p, "l4",
                                    select_rain=sel.assign(station_id="NET/OTHER"))
        self.assertTrue(w.empty)
        self.assertIn("no selection rain at station", set(pairs.status))

    def test_rain_table_from_file(self):
        """NLDAS rain comes from its own extract: rain_table reads products.nldas.rain_column from the file and
        keeps the product table's dates only."""
        import tempfile
        dates = pd.date_range("2020-04-01", periods=5, freq="D")
        prod = pd.DataFrame({"station_id": "NET/A", "date": dates[1:4]})
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/rain.csv"
            pd.DataFrame({"station_id": "NET/A", "date": dates, "nldas_rainf_mm": [1.0, 2, 3, 4, 5]}).to_csv(path, index=False)
            t = windows.rain_table(P, "nldas", prod, path)
        self.assertEqual(list(t.precip_mm), [2.0, 3.0, 4.0])
        with self.assertRaises(ValueError):
            windows.rain_table(P, "nldas", prod)  # no rain column in the product table


class SurfaceSeries(unittest.TestCase):
    """P2: one surface series per station, the mean of the replicates at its shallowest depth <= 0.105 m."""

    def test_replicates_averaged_and_deeper_sensor_left_out(self):
        day, _, _, _ = synthetic()
        days = pd.concat([day.assign(sensor_id="A"), day.assign(sensor_id="B", theta_m3m3=day.theta_m3m3 + 0.02),
                          day.assign(sensor_id="C", theta_m3m3=0.5)])
        sensors = pd.DataFrame({"sensor_id": ["A", "B", "C"], "station_id": "NET/A", "depth_m": [0.05, 0.055, 0.10]})
        s = windows.probe_series(days, sensors, small_p())
        surf = s[s.layer == "surface"]
        self.assertEqual(list(surf.series_id.unique()), ["NET/A:surface"])
        self.assertEqual(surf.sensors.iat[0], "A;B")  # 0.055 is within 0.01 m of 0.05; 0.10 is not
        self.assertAlmostEqual(surf.theta.iat[0], 0.16)  # mean of 0.15 and 0.17
        self.assertAlmostEqual(surf.depth_m.iat[0], 0.05)

    def test_replicate_missing_a_day_still_gives_a_value(self):
        day, _, _, _ = synthetic()
        b = day.assign(sensor_id="B")
        b.loc[b.index[:5], "theta_m3m3"] = np.nan
        sensors = pd.DataFrame({"sensor_id": ["A", "B"], "station_id": "NET/A", "depth_m": [0.05, 0.05]})
        s = windows.probe_series(pd.concat([day.assign(sensor_id="A"), b]), sensors, small_p())
        self.assertTrue(s[s.layer == "surface"].theta.notna().all())

    def test_only_deeper_than_threshold_gives_no_surface_series(self):
        day, _, _, _ = synthetic()
        sensors = pd.DataFrame({"sensor_id": ["S1"], "station_id": ["NET/A"], "depth_m": [0.2]})
        self.assertNotIn("surface", set(windows.probe_series(day, sensors, small_p()).layer))

    def test_excluded_networks_give_no_surface_series(self):
        """COSMOS and PBO_H2O (config pairs.surface.exclude_networks; not buried probes) are no surface
        targets, whatever their depth; another network's station at the same depth is, and an excluded
        station's 0-1 m profile would still count for the root zone."""
        day, _, _, _ = synthetic()
        self.assertEqual(small_p()["pairs"]["surface"]["exclude_networks"], ["COSMOS", "PBO_H2O"])
        ids = ["COSMOS/X", "PBO_H2O/Y", "SCAN/Z"]
        days = pd.concat([day.assign(sensor_id=f"s{i}") for i in range(3)])
        sensors = pd.DataFrame({"sensor_id": ["s0", "s1", "s2"], "station_id": ids, "depth_m": 0.05})
        s = windows.probe_series(days, sensors, small_p())
        self.assertEqual(list(s[s.layer == "surface"].station_id.unique()), ["SCAN/Z"])
        prof = pd.concat([day.assign(sensor_id=f"c{i}") for i in range(3)])
        cos = pd.DataFrame({"sensor_id": ["c0", "c1", "c2"], "station_id": "COSMOS/X", "depth_m": [0.05, 0.2, 0.5]})
        self.assertEqual(set(windows.probe_series(prof, cos, small_p()).layer), {"rootzone"})


def as_nldas(l4, swe_day=None):
    """The synthetic product as an NLDAS table: Noah 0-10 cm and SWE, no forcing rain, no root zone."""
    out = l4.rename(columns={"l4_sm_surface": "nldas_sm_0_10"})[["station_id", "date", "nldas_sm_0_10"]].copy()
    out["nldas_swe"] = 0.0
    if swe_day is not None:
        out.loc[swe_day, "nldas_swe"] = 2.0
    return out


class Products(unittest.TestCase):
    """The products block: NLDAS runs through the same build with its own columns and SWE mask."""

    def test_nldas_windows_match_l4_candidates(self):
        day, sensors, l4, chirps = synthetic()
        p = small_p()
        probe = windows.probe_series(day, sensors, p)
        wl, _, _ = windows.build(probe, l4, chirps, p, "l4")
        wn, dn, pn = windows.build(probe, as_nldas(l4), chirps, p, "nldas")
        self.assertEqual(list(wn.start), list(wl.start))  # windows come from the probe, not the product
        self.assertEqual(set(wn["product"]), {"nldas"})
        self.assertTrue(wn.window_id.str.startswith("nldas|").all())
        self.assertNotIn("product_rain_window_mm", wn)  # CHIRPS is the only rain, for every product
        self.assertTrue(np.allclose(wn.chirps_window_mm, wl.chirps_window_mm))
        self.assertEqual(set(pn.layer), {"surface"})

    def test_nldas_has_no_rootzone_pair(self):
        day, _, l4, chirps = synthetic()
        days = pd.concat([day.assign(sensor_id=s) for s in ("A", "B", "C")])
        sensors = pd.DataFrame({"sensor_id": ["A", "B", "C"], "station_id": "NET/A", "depth_m": [0.05, 0.2, 0.5]})
        p = small_p()
        probe = windows.probe_series(days, sensors, p)
        self.assertIn("rootzone", set(probe.layer))
        _, _, pairs = windows.build(probe, as_nldas(l4), chirps, p, "nldas")
        self.assertNotIn("rootzone", set(pairs.layer))

    def test_nldas_swe_masks_and_l4_snow_does_not(self):
        day, sensors, l4, chirps = synthetic(snow_day=15)  # L4 snow on day 15
        p = small_p()
        probe = windows.probe_series(day, sensors, p)
        _, d, _ = windows.build(probe, as_nldas(l4), chirps, p, "nldas")
        self.assertTrue(d[d.date == pd.Timestamp("2020-04-16")].valid.iat[0])  # L4 snow is not Noah's mask
        _, d, _ = windows.build(probe, as_nldas(l4, swe_day=15), chirps, p, "nldas")
        self.assertFalse(d[d.date == pd.Timestamp("2020-04-16")].valid.iat[0])

    def test_months_of(self):
        self.assertEqual(windows.months_of({"months": "4-10"}), list(range(4, 11)))
        self.assertEqual(windows.months_of({"months": "1-3,11-12"}), [1, 2, 3, 11, 12])
        self.assertEqual(windows.months_of({}), list(range(1, 13)))


class WindowSums(unittest.TestCase):
    """_window_sums: per-window totals of a daily column (used for pet_window_mm)."""

    def test_inclusive_ends_missing_days_and_stations(self):
        dates = pd.date_range("2020-06-01", periods=6)
        daily = pd.DataFrame({"station_id": "A", "date": dates, "pet_mm": [1.0, 2.0, np.nan, 4.0, 5.0, 6.0]})
        w = pd.DataFrame({
            "station_id": ["A", "A", "B", "A"],
            "start": pd.to_datetime(["2020-06-01", "2020-06-02", "2020-06-01", "2020-07-01"]),
            "end": pd.to_datetime(["2020-06-03", "2020-06-06", "2020-06-03", "2020-07-05"])})
        got = windows._window_sums(daily, "pet_mm", w)
        self.assertEqual(got[0], 3.0)        # both ends included; the NaN day on 06-03 is skipped
        self.assertEqual(got[1], 17.0)       # 2 + 4 + 5 + 6
        self.assertTrue(np.isnan(got[2]))    # station with no daily rows
        self.assertEqual(got[3], 0.0)        # window outside the station's dates


class Normalization(unittest.TestCase):
    """normalization(use=...): only the allowed days (e.g. training years) set the percentiles."""

    def test_use_mask_limits_days(self):
        p = {"normalization": {"lo_percentile": 0.0, "hi_percentile": 100.0, "min_common_days": 3}}
        probe = np.array([0.1, 0.2, 0.3, 0.9, np.nan])
        prod = np.array([0.2, 0.3, 0.4, 0.8, 0.5])
        self.assertEqual(windows.normalization(probe, prod, p), (0.1, 0.9, 0.2, 0.8, 4))
        early = np.array([True, True, True, False, False])
        self.assertEqual(windows.normalization(probe, prod, p, early), (0.1, 0.3, 0.2, 0.4, 3))
        self.assertIsNone(windows.normalization(probe, prod, p, np.array([True, True, False, False, False])))

    def test_build_norm_end(self):
        """build(norm_end=...) keeps the same windows but scales with the earlier days only."""
        day, sensors, l4, chirps = synthetic()
        p = small_p()
        probe = windows.probe_series(day, sensors, p)
        w_all, _, pairs_all = windows.build(probe, l4, chirps, p, "l4")
        cut = day.date.sort_values().iloc[len(day) * 3 // 4]
        w_cut, _, pairs_cut = windows.build(probe, l4, chirps, p, "l4", norm_end=cut)
        self.assertEqual(list(w_all.window_id), list(w_cut.window_id))
        ok_all, ok_cut = pairs_all[pairs_all.status == "ok"], pairs_cut[pairs_cut.status == "ok"]
        self.assertTrue((ok_cut.n_common.to_numpy() < ok_all.n_common.to_numpy()).all())


class StationForcing(unittest.TestCase):
    def test_days_from_any_sensor(self):
        """A station's forcing on a day its shallowest sensor has no row comes from its other sensor; on
        shared days the shallowest sensor's row is used; stations stay separate."""
        sensors = pd.DataFrame({"sensor_id": ["a", "b", "c"], "station_id": ["S", "S", "T"], "depth_m": [0.05, 0.5, 0.05]})
        d = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"])
        day = pd.DataFrame({"sensor_id": ["a", "a", "b", "b", "c"], "date": [d[0], d[1], d[1], d[2], d[0]],
                            "precip_mm": [1.0, 2.0, 2.0, 3.0, 9.0], "pet_mm": [4.0, np.nan, 5.0, 6.0, 7.0],
                            "theta_m3m3": [0.1, 0.2, 0.3, 0.4, 0.5]})
        out = windows.station_forcing(day, sensors)
        s = out[out.station_id == "S"].set_index("date")
        self.assertEqual(list(s.precip_mm), [1.0, 2.0, 3.0])
        self.assertEqual(list(s.pet_mm), [4.0, 5.0, 6.0])      # a's missing PET on day 2 filled from b
        self.assertNotIn("theta_m3m3", out)
        self.assertEqual(out[out.station_id == "T"].precip_mm.tolist(), [9.0])


class Cells(unittest.TestCase):
    """sm_drydown.prepare.cells: product cell ids for cell-equal weighting."""

    def test_nldas_nearest_centre(self):
        from sm_drydown.prepare import cells
        self.assertEqual(list(cells.cell_ids([25.0625], [-124.9375], "nldas")), ["nldas:0_0"])  # the first centre
        self.assertEqual(list(cells.cell_ids([40.0], [-100.0], "nldas")), ["nldas:120_200"])   # halfway -> higher index
        with self.assertRaises(ValueError):
            cells.cell_ids([10.0], [-100.0], "nldas")

    def test_l4_matches_ease2_and_shares_cells(self):
        from sm_drydown.ingest import ease2
        from sm_drydown.prepare import cells
        r, c = ease2.containing_cell(38.5, -121.7)
        ids = cells.cell_ids([38.5, 38.5001, 39.5], [-121.7, -121.7001, -121.7], "l4")
        self.assertEqual(ids[0], f"l4:{r}_{c}")
        self.assertEqual(ids[0], ids[1])   # 10 m apart: same 9 km cell
        self.assertNotEqual(ids[0], ids[2])

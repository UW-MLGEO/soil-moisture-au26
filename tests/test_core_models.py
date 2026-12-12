"""End-to-end parametric and sequence models, the exponential filter (SWI) and its baseline, on small
synthetic inputs with known answers.

Modules: sm_drydown.models.{neural,swi,tuning}, sm_drydown.prepare.{swi,features}. No data files (the grid
search's score log is written to a temporary folder).
"""

import pickle
import unittest

import numpy as np
import pandas as pd
import torch

from sm_drydown.models import cv, neural as N
from sm_drydown.models.parametric import trajectory
from sm_drydown.models.swi import SWIBaseline
from sm_drydown.models import tuning as TG
from sm_drydown.prepare import features as F
from sm_drydown.prepare.swi import exponential_filter, normalized_swi
from test_pipeline import day_rows


def rmse(d, yhat):
    keep = (d.t >= 1).to_numpy()
    return float(np.sqrt(np.average((yhat[keep] - d.probe_ds.to_numpy()[keep]) ** 2, weights=d.day_weight[keep])))


def with_forcing(days):
    """Per-day forcing columns (constant rain 0, PET 4 mm/day) as window_forcing would give."""
    f = days[["window_id", "t"]].copy()
    f["day_rain_mm"], f["day_pet_mm"] = 0.0, 4.0
    f["day_rain_cum_mm"], f["day_pet_cum_mm"] = 0.0, 4.0 * (f.t + 1)
    return f


class TorchTrajectory(unittest.TestCase):
    def test_matches_numpy_closed_form(self):
        """The torch trajectory equals parametric.trajectory for q < 1 (including the floor at s_w = 0), q > 1
        and q = 1 (nudged), to 1e-5."""
        t = np.arange(0, 31, dtype=float)
        for s0, k, q, ss in [(0.8, 0.05, 0.5, 0.9), (0.3, 0.2, 0.3, 0.6), (0.7, 0.04, 2.5, 0.8), (0.6, 0.03, 1.0, 0.7)]:
            ref = trajectory(t, s0, k, q, ss)
            got = N.trajectory_torch(torch.tensor(t, dtype=torch.float64), *(torch.tensor(v, dtype=torch.float64)
                                                                             for v in (s0, k, q, ss))).numpy()
            np.testing.assert_allclose(got, ref, atol=1e-5)
        self.assertEqual(trajectory(t, 0.3, 0.2, 0.3, 0.6)[-1], 0.0)  # the q < 1 case reaches the floor


class EndToEnd(unittest.TestCase):
    def setUp(self):
        days, feats = day_rows(n_stations=16, windows_per_station=4)
        self.dt = cv.day_table(days, feats)
        self.cols = ["x_rate", "product_s0", "igbp_class"]
        self.params = {"hidden": 16, "epochs": 150, "lr": 0.01, "batch_size": 32}

    def test_learns_rate_and_is_deterministic(self):
        """The probe dries at half the product rate set by x_rate: the trained model beats persistence by
        far, predicts 0 at t = 0, gives identical predictions for the same seed, and returns positive
        parameters."""
        a = N.EndToEndParametric(self.cols, self.params).fit(self.dt)
        b = N.EndToEndParametric(self.cols, self.params).fit(self.dt)
        pa, pb = a.predict(self.dt), b.predict(self.dt)
        np.testing.assert_array_equal(pa, pb)
        self.assertTrue(np.all(pa[(self.dt.t == 0).to_numpy()] == 0))
        self.assertLess(rmse(self.dt, pa), 0.25 * rmse(self.dt, np.zeros(len(self.dt))))
        prm = a.predict_params(self.dt)
        self.assertTrue((prm[["s0_hat", "k_hat", "q_hat", "sstar_hat"]] > 0).all().all())
        self.assertLess(a.loss_history[-1], a.loss_history[0])

    def test_forbidden_inputs_rejected(self):
        with self.assertRaises(ValueError):
            N.EndToEndParametric(["x_rate", "probe_s0"], {})

    def test_unseen_category_and_missing_values(self):
        """An unseen IGBP level encodes as all zeros and a missing numeric input as 0 plus its indicator."""
        enc = N.Encoder().fit(self.dt.drop_duplicates("window_id").assign(
            x_rate=lambda d: d.x_rate.where(d.index % 5 > 0)), self.cols)
        row = pd.DataFrame({"x_rate": [np.nan], "product_s0": [0.8], "igbp_class": ["WAT"]})
        x = enc.transform(row)
        self.assertEqual(enc.missing, ["x_rate"])
        self.assertEqual(x.shape[1], 2 + 1 + len(enc.levels["igbp_class"]))
        self.assertEqual(x[0, 0], 0.0)
        self.assertEqual(x[0, 2], 1.0)
        self.assertEqual(x[0, 3:].sum(), 0.0)


class Sequence(unittest.TestCase):
    def setUp(self):
        days, feats = day_rows(n_stations=16, windows_per_station=4)
        days = days[~((days.t == 3) & (days.index % 3 == 0))]   # gaps: some windows miss day 3
        self.dt = cv.day_table(days, feats, forcing=with_forcing(days))
        self.cols = ["x_rate", "product_s0", "igbp_class"]
        self.params = {"hidden": 8, "epochs": 60, "lr": 0.01, "batch_size": 32}

    def test_learns_and_zero_at_start(self):
        """The BiLSTM recovers Δs_probe = 0.5 Δs_product well, with exactly 0 at t = 0, on rows with
        gaps, and is deterministic for a fixed seed."""
        m = N.SequenceModel(self.cols, self.params).fit(self.dt)
        p = m.predict(self.dt)
        self.assertEqual(len(p), len(self.dt))
        self.assertTrue(np.all(p[(self.dt.t == 0).to_numpy()] == 0))
        self.assertLess(rmse(self.dt, p), 0.3 * rmse(self.dt, np.zeros(len(self.dt))))
        np.testing.assert_array_equal(p, N.SequenceModel(self.cols, self.params).fit(self.dt).predict(self.dt))

    def test_padding_does_not_leak(self):
        """A window's predictions do not depend on which other (longer) windows share its batch (up to
        float32 rounding: the batch shape changes the summation order)."""
        m = N.SequenceModel(self.cols, {**self.params, "epochs": 2}).fit(self.dt)
        one = self.dt[self.dt.window_id == self.dt.window_id.iat[0]]
        longer = self.dt[self.dt.window_id == self.dt.window_id.iat[0]].assign(window_id="other")
        longer = pd.concat([longer, longer.iloc[[-1]].assign(t=20)])
        np.testing.assert_allclose(m.predict(one), m.predict(pd.concat([one, longer]))[:len(one)], atol=1e-6)

    def test_precision(self):
        """The LSTM trains in float32 and returns float64 predictions; the end-to-end model stays float64
        (its curve divides by 1 - q with q starting at 1)."""
        m = N.SequenceModel(self.cols, {**self.params, "epochs": 1}).fit(self.dt)
        self.assertEqual({p.dtype for p in m.net.parameters()}, {torch.float32})
        self.assertEqual(m.predict(self.dt).dtype, np.float64)
        e = N.EndToEndParametric(["x_rate"], {"hidden": 8, "epochs": 1}).fit(self.dt)
        self.assertEqual({p.dtype for p in e.net.parameters()}, {torch.float64})

    def test_missing_day_inputs_raise(self):
        with self.assertRaises(ValueError):
            N.SequenceModel(self.cols, self.params).fit(self.dt.drop(columns=["day_pet_mm"]))

    def test_unpacked_forward_equals_packed_on_valid_days(self):
        """The forward LSTM run without packing gives the packed outputs on every window's valid days (the
        padded tail cannot reach earlier days), to float32 rounding."""
        torch.manual_seed(0)
        net = N._BiLSTM(5, 8, bidirectional=False)
        x = torch.randn(6, 12, 5)
        lens = torch.tensor([12, 3, 7, 1, 12, 5])
        valid = torch.arange(12)[None, :] < lens[:, None]
        with torch.no_grad():
            a, b = net(x, lens), net(x)
        torch.testing.assert_close(a[valid], b[valid], atol=1e-6, rtol=0)

    @unittest.skipUnless(torch.backends.mps.is_available() or torch.cuda.is_available(), "no GPU device")
    def test_device_loop_matches_cpu(self):
        """params["device"] (GPU loop: tensors on the device, batches cut to their longest window, no packing,
        one sync per epoch) trains the same model as the CPU loop: predictions and loss history equal to 1e-5,
        exactly 0 at t = 0, the trained net back on the CPU; two device runs are identical. Models in float64
        (end-to-end) refuse a device."""
        dev = "mps" if torch.backends.mps.is_available() else "cuda"
        prm = {**self.params, "epochs": 5}
        cpu = N.SequenceModel(self.cols, prm).fit(self.dt)
        gpu = N.SequenceModel(self.cols, {**prm, "device": dev}).fit(self.dt)
        p0, p1 = cpu.predict(self.dt), gpu.predict(self.dt)
        np.testing.assert_allclose(p1, p0, atol=1e-5)
        np.testing.assert_allclose(gpu.loss_history, cpu.loss_history, rtol=1e-5)
        self.assertTrue(np.all(p1[(self.dt.t == 0).to_numpy()] == 0))
        self.assertEqual({q.device.type for q in gpu.net.parameters()}, {"cpu"})
        np.testing.assert_array_equal(p1, N.SequenceModel(self.cols, {**prm, "device": dev}).fit(self.dt).predict(self.dt))
        bi = N.SequenceModel(self.cols, {**prm, "bidirectional": True, "epochs": 2})
        np.testing.assert_allclose(N.SequenceModel(self.cols, {**prm, "bidirectional": True, "epochs": 2, "device": dev})
                                   .fit(self.dt).predict(self.dt), bi.fit(self.dt).predict(self.dt), atol=1e-5)
        with self.assertRaises(ValueError):
            N.EndToEndParametric(["x_rate"], {"hidden": 8, "epochs": 1, "device": dev}).fit(self.dt)

    def test_learning_curve_leaves_the_fit_unchanged(self):
        """fit(train, valid) logs one {epoch, train_loss, valid_loss} per epoch and trains exactly the model that
        fit(train) trains (CPU, both families; and on a GPU when there is one). The last train_loss of the
        forward LSTM is the loss of the final net on all training windows: it matches a direct computation."""
        wins = self.dt.window_id.unique()
        tr, va = self.dt[self.dt.window_id.isin(wins[::2])], self.dt[~self.dt.window_id.isin(wins[::2])]
        prm = {**self.params, "epochs": 3}
        cases = [(N.SequenceModel, self.cols, prm), (N.EndToEndParametric, ["x_rate"], {"hidden": 8, "epochs": 3})]
        if torch.backends.mps.is_available() or torch.cuda.is_available():
            dev = "mps" if torch.backends.mps.is_available() else "cuda"
            cases.append((N.SequenceModel, self.cols, {**prm, "device": dev}))
        for cls, cols, p in cases:
            plain, logged = cls(cols, p).fit(tr), cls(cols, p).fit(tr, va)
            np.testing.assert_array_equal(logged.predict(va), plain.predict(va))
            self.assertEqual([c["epoch"] for c in logged.curve], [1, 2, 3])
            self.assertEqual(plain.curve, [])
            self.assertTrue(all(c["valid_loss"] > 0 and c["train_loss"] > 0 for c in logged.curve))
        m = N.SequenceModel(self.cols, prm).fit(tr, va)
        keep = (tr.t >= 1).to_numpy()
        e = m.predict(tr)[keep] - tr.probe_ds.to_numpy()[keep]
        w = tr.day_weight.to_numpy()[keep]
        self.assertAlmostEqual(m.curve[-1]["train_loss"], float(np.sum(w * e ** 2) / np.sum(w)), places=5)

    def test_ablation_configs(self):
        """The LSTM ablation configs (config/models/sequence_lstm_*.json) differ from sequence_lstm only in their
        inputs: no covariates = the window groups of boosting_no_covariates and the product's daily series only;
        no daily forcing = every window group, product series only; daily forcing only = product window groups
        and every daily series (product, rain and PET). sequence_lstm itself takes the product series only, the
        same inputs as no daily forcing. Other params are sequence_lstm's. Without daily rain/PET inputs the model
        trains on a day table that has no forcing columns."""
        import json
        from pathlib import Path
        cfgdir = Path(__file__).resolve().parents[1] / "config" / "models"
        load = lambda n: json.loads((cfgdir / f"{n}.json").read_text())
        base, nocov = load("sequence_lstm"), load("boosting_no_covariates")
        prod_day = ["product_s", "product_ds"]
        self.assertEqual(base["params"]["day_inputs"], prod_day)
        want = {"sequence_lstm_no_covariates": (nocov["groups"], prod_day),
                "sequence_lstm_no_daily_forcing": (base["groups"], prod_day),
                "sequence_lstm_daily_forcing_only": (nocov["groups"], list(N.DAY_INPUTS))}
        for name, (groups, day) in want.items():
            c = load(name)
            self.assertEqual((c["family"], c["groups"], c["params"]["day_inputs"]), ("sequence", groups, day), name)
            self.assertEqual({k: v for k, v in c["params"].items() if k != "day_inputs"},
                             {k: v for k, v in base["params"].items() if k != "day_inputs"}, name)
            self.assertTrue(set(c["groups"]) <= set(F.GROUPS))
            self.assertTrue(set(c["grid"]) <= set(base["grid"]))
        no_forcing = self.dt.drop(columns=["day_rain_mm", "day_pet_mm", "day_rain_cum_mm", "day_pet_cum_mm"])
        m = N.SequenceModel(["product_s0"], {**self.params, "epochs": 2, "day_inputs": prod_day}).fit(no_forcing)
        self.assertEqual(len(m.predict(no_forcing)), len(no_forcing))


class ExponentialFilter(unittest.TestCase):
    def test_constant_step_and_gaps(self):
        """A constant series stays constant; a step approaches the new level as 1 - exp(-t/T) once the gain
        has converged; a gap enters through the time step (K from the recursive formula by hand)."""
        d = np.arange(10.0)
        np.testing.assert_allclose(exponential_filter(d, np.full(10, 0.3), 5.0), 0.3)
        T = 5.0
        x = np.r_[np.zeros(400), np.ones(30)]
        swi = exponential_filter(np.arange(430.0), x, T)
        k = 1 - np.exp(-1 / T)                                   # converged gain for daily steps
        np.testing.assert_allclose(swi[400:], 1 - (1 - k) ** np.arange(1, 31), atol=1e-9)
        out = exponential_filter([0, 1, 4], [0.0, 1.0, 1.0], 2.0)
        k1 = 1 / (1 + np.exp(-1 / 2))
        k2 = k1 / (k1 + np.exp(-3 / 2))
        s1 = k1 * 1.0
        np.testing.assert_allclose(out, [0.0, s1, s1 + k2 * (1 - s1)])
        self.assertTrue(np.isnan(exponential_filter([0, 1, 2], [0.1, np.nan, 0.2], 2.0)[1]))

    def test_normalized_swi(self):
        """Each station's SWI is scaled to its own 1st-99th percentiles (over days <= norm_end when given);
        a station with too few days gets NaN."""
        dates = pd.date_range("2020-01-01", periods=800)
        a = pd.DataFrame({"station_id": "A", "date": dates, "theta": 0.2 + 0.1 * np.sin(np.arange(800) / 20)})
        b = pd.DataFrame({"station_id": "B", "date": dates[:100], "theta": 0.3})
        s = pd.concat([a, b], ignore_index=True)
        out = normalized_swi(s, "theta", 3.0)
        self.assertAlmostEqual(np.nanpercentile(out[:800], 1), 0.0, places=9)
        self.assertAlmostEqual(np.nanpercentile(out[:800], 99), 1.0, places=9)
        self.assertTrue(out[800:].isna().all())
        cut = normalized_swi(s, "theta", 3.0, norm_end="2021-01-31")
        early = (s.station_id == "A") & (s.date <= "2021-01-31")
        self.assertAlmostEqual(np.nanpercentile(cut[early], 99), 1.0, places=9)


class WindowForcing(unittest.TestCase):
    def test_running_totals_and_swi_columns(self):
        """Running totals add 0 on a missing day; SWI columns exist for root-zone windows only and mask
        snow days of the surface series."""
        dates = pd.date_range("2020-01-01", periods=420)
        windows = pd.DataFrame({"window_id": ["s", "r"], "station_id": "A", "layer": ["surface", "rootzone"]})
        days = pd.DataFrame({"window_id": ["s"] * 3 + ["r"] * 3, "t": [0, 1, 2] * 2,
                             "date": list(dates[410:413]) * 2})
        sd = pd.DataFrame({"station_id": "A", "date": dates, "precip_mm": 1.0, "pet_mm": 3.0})
        sd.loc[411, "precip_mm"] = np.nan
        product = pd.DataFrame({"station_id": "A", "date": dates, "sm_surface": 0.2 + 0.05 * np.cos(np.arange(420) / 9),
                                "sm_rootzone": 0.25, "snow": 0.0})
        product.loc[412, "snow"] = 1.0
        spec = {"layers": {"surface": "sm_surface", "rootzone": "sm_rootzone"}, "snow_column": "snow", "snow_max": 0.5}
        f = F.window_forcing(windows, days, sd, product, spec, swi_T=[5])
        s = f[f.window_id == "s"]
        self.assertEqual(list(s.day_rain_cum_mm), [1.0, 1.0, 2.0])
        self.assertEqual(list(s.day_pet_cum_mm), [3.0, 6.0, 9.0])
        self.assertTrue(s.day_swi_T5.isna().all())
        r = f[f.window_id == "r"].day_swi_T5.to_numpy()
        self.assertTrue(np.isfinite(r[:2]).all() and np.isnan(r[2]))   # day 2 is a snow day
        self.assertNotIn("day_swi_T5", F.window_forcing(windows, days, sd).columns)


class SWI(unittest.TestCase):
    def table(self):
        rng = np.random.default_rng(0)
        rows = []
        for i in range(30):
            dswi = {T: -np.cumsum(rng.uniform(0, 0.05, 8)) for T in (2, 5)}
            for T in dswi:
                dswi[T] = np.r_[0, dswi[T][:-1]]
            for layer in ("rootzone", "surface"):
                rows.append(pd.DataFrame({"window_id": f"w{i}{layer}", "t": np.arange(8), "layer": layer,
                                          "station_id": f"S{i}", "day_weight": 1.0,
                                          "probe_ds": 0.7 * dswi[5], "product_ds": -0.01 * np.arange(8),
                                          "day_swi_T2": 0.4 + dswi[2], "day_swi_T5": 0.5 + dswi[5]}))
        return pd.concat(rows, ignore_index=True)

    def test_picks_T_and_gain_and_falls_back(self):
        """Probe = 0.7 x ΔSWI_5: the baseline picks T = 5 with gain 0.7; surface rows and root-zone rows
        without SWI get Δs_product; with fit_gain false the gain is 1."""
        d = self.table()
        m = SWIBaseline(params={"T_days": [2, 5, 10]}).fit(d)
        self.assertEqual(m.T, 5)
        self.assertAlmostEqual(m.gain, 0.7)
        self.assertEqual(sorted(m.results.T_days), [2, 5])       # T = 10 not in the table
        test = d.copy()
        test.loc[(test.window_id == "w0rootzone") & (test.t == 3), "day_swi_T5"] = np.nan
        p = m.predict(test)
        root = (test.layer == "rootzone").to_numpy()
        np.testing.assert_allclose(p[~root], test.product_ds[~root])
        self.assertEqual(m.n_fallback, 1)
        ok = root & test.day_swi_T5.notna().to_numpy()
        np.testing.assert_allclose(p[ok], test.probe_ds[ok], atol=1e-12)
        self.assertEqual(SWIBaseline(params={"T_days": [5], "fit_gain": False}).fit(d).gain, 1.0)

    def test_needs_swi_columns(self):
        with self.assertRaises(ValueError):
            SWIBaseline().fit(self.table().drop(columns=["day_swi_T2", "day_swi_T5"]))


class GridSearchPickle(unittest.TestCase):
    def test_round_trip(self):
        """A fitted GridSearch (closures for factory and splitter) pickles; the loaded copy predicts the same."""
        days, feats = day_rows()
        dt = cv.day_table(days, feats)
        g = TG.GridSearch(lambda p: N.EndToEndParametric(["x_rate"], p), {"hidden": 8, "epochs": 5},
                          {"lr": [0.01, 0.003]}, TG.block_splits(pd.Series(dtype=str), k=2)).fit(dt)
        back = pickle.loads(pickle.dumps(g))
        np.testing.assert_array_equal(back.predict(dt), g.predict(dt))
        self.assertIn(back.best_params["lr"], (0.01, 0.003))


class GridSearchParallel(unittest.TestCase):
    def test_parallel_matches_serial(self):
        """Inner fits scored in 2 worker processes give the same per-combination scores, choice and refitted
        predictions as serial scoring (float64 end-to-end model; every fit seeds itself), and n_jobs larger
        than the number of fits is fine."""
        days, feats = day_rows()
        dt = cv.day_table(days, feats)
        make = lambda p: N.EndToEndParametric(["x_rate"], p)  # noqa: E731
        fit = lambda n: TG.GridSearch(make, {"hidden": 8, "epochs": 5}, {"lr": [0.01, 0.003]},  # noqa: E731
                                      TG.block_splits(pd.Series(dtype=str), k=2), n_jobs=n).fit(dt)
        serial, par, many = fit(1), fit(2), fit(16)
        self.assertTrue((serial.results.fit_seconds > 0).all())   # wall time: the one column that differs
        for g in (par, many):
            pd.testing.assert_frame_equal(g.results.drop(columns="fit_seconds"),
                                          serial.results.drop(columns="fit_seconds"))
            self.assertEqual(g.best_params, serial.best_params)
            np.testing.assert_array_equal(g.predict(dt), serial.predict(dt))


class GridSearchScoreLog(unittest.TestCase):
    """The score log: one complete row per newly scored combination, written as each finishes; read back as known
    scores so a search stopped part-way resumes."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        days, feats = day_rows()
        self.dt = cv.day_table(days, feats)
        self.make = lambda p: N.EndToEndParametric(["x_rate"], p)  # noqa: E731
        self.split = TG.block_splits(pd.Series(dtype=str), k=2)

    def tearDown(self):
        self.tmp.cleanup()

    def search(self, log, lrs, n_jobs=1, known=None):
        return TG.GridSearch(self.make, {"hidden": 8, "epochs": 5}, {"lr": lrs}, self.split, n_jobs=n_jobs,
                             known=known, score_log=log, tags={"model": "m", "fold": "final_fit"}).fit(self.dt)

    def test_rows_match_the_results_serial_and_parallel(self):
        """Serial and 2-worker searches log every combination once, tags first and complete=1 last, with the
        search's own inner MSE; load_known reads them back under the model and fold."""
        from pathlib import Path
        for n in (1, 2):
            log = Path(self.tmp.name) / f"scores_{n}.csv"
            g = self.search(log, [0.01, 0.003], n)
            got = pd.read_csv(log, float_precision="round_trip")
            self.assertEqual(list(got.columns), ["model", "fold", "lr", "inner_mse", "inner_splits", "cached",
                                                 "fit_seconds", "complete"])
            self.assertEqual(sorted(got.lr), [0.003, 0.01])
            self.assertTrue((got.complete == 1).all() and not got.cached.any())
            want = g.results.set_index("lr").inner_mse
            np.testing.assert_array_equal(got.set_index("lr").inner_mse[want.index], want)
            known = TG.load_known([log, Path(self.tmp.name) / "missing.csv"], "final_fit")
            self.assertEqual(known["m"], {TG.combo_key({"lr": lr}): want[lr] for lr in want.index})
            self.assertEqual(TG.load_known([log], "cv_1"), {})

    def test_resume_after_a_cut_line(self):
        """A log whose last line was cut off by a stop (no newline, no complete flag): load_known drops that row,
        the resumed search refits only that combination (the other is cached) and appends it on its own line;
        the known score equals a fresh one."""
        from pathlib import Path
        log = Path(self.tmp.name) / "scores.csv"
        first = self.search(log, [0.01, 0.003])
        text = log.read_text()
        log.write_text(text[:text.rstrip("\n").rfind(",") - 3])   # the 0.003 row loses its tail
        known = TG.load_known([log], "final_fit")["m"]
        self.assertEqual(len(known), 1)
        again = self.search(log, [0.01, 0.003], known=known)
        self.assertEqual(again.results.set_index("lr").cached.to_dict(), {0.01: True, 0.003: False})
        pd.testing.assert_series_equal(again.results.inner_mse, first.results.inner_mse)
        back = TG.load_known([log], "final_fit")["m"]
        self.assertEqual(len(back), 2)
        self.assertEqual(len(log.read_text().splitlines()), 4)   # header, 0.01, the cut line, the refitted 0.003

    def test_other_columns_refused(self):
        """A log written by a search with other columns (another grid) is not appended to."""
        from pathlib import Path
        log = Path(self.tmp.name) / "scores.csv"
        self.search(log, [0.01])
        with self.assertRaises(ValueError):
            TG.GridSearch(self.make, {"epochs": 5}, {"hidden": [4]}, self.split, score_log=log,
                          tags={"model": "m", "fold": "final_fit"}).fit(self.dt)


class GridSearchGpus(unittest.TestCase):
    def test_inner_fits_are_dealt_to_the_gpus(self):
        """With params device "cuda" and two visible GPUs, the inner fits go to cuda:0, cuda:1, cuda:0, ... in job
        order and the refit keeps "cuda"; on the CPU nothing changes. (No GPU needed: the GPU count is mocked
        and the model only records its device.)"""
        from unittest import mock
        days, feats = day_rows()
        dt = cv.day_table(days, feats)
        seen = []

        class Rec:
            def __init__(self, p):
                self.p = p

            def fit(self, d):
                seen.append(self.p.get("device"))
                return self

            def predict(self, d):
                return np.zeros(len(d))
        split = TG.block_splits(pd.Series(dtype=str), k=2)
        with mock.patch.object(TG, "gpu_devices", return_value=["cuda:0", "cuda:1"]):
            TG.GridSearch(Rec, {"device": "cuda"}, {"lr": [1, 2, 3]}, split).fit(dt)
        self.assertEqual(seen, ["cuda:0", "cuda:1"] * 3 + ["cuda"])
        self.assertIsNone(TG.gpu_devices({"device": "cpu"}))
        self.assertIsNone(TG.gpu_devices({}))


if __name__ == "__main__":
    unittest.main()

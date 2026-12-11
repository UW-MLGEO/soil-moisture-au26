"""Model diagrams (scripts/evaluate/model_diagrams.py) on the repository configs only. No data files."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("model_diagrams", REPO / "scripts" / "evaluate" / "model_diagrams.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


class Diagrams(unittest.TestCase):
    def test_each_diagram_writes_a_png_without_layout_problems(self):
        """Every diagram function writes its named, non-empty PNG; Canvas.save raises if any text overflows its
        box, passes the right edge, or two boxes overlap, so a clean run also checks the layout."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, fn in D.DIAGRAMS.items():
                out = fn(Path(tmp))
                self.assertEqual(out.name, f"{name}.png")
                self.assertGreater(out.stat().st_size, 10_000)
                self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_input_catalog_matches_feature_groups(self):
        """Every listed window input belongs to exactly the group it is drawn under (features.GROUPS, in its
        order); the antecedent rain totals and the fixed span H (days 0..H) come from config/features.json;
        no removed input (window length, summaries to the window's end, antecedent product wetness, ai_60d,
        L4 constants, probe depth, layer) is drawn; categorical inputs are marked."""
        fcfg = D.load("features.json")
        H = int(fcfg["window_span_days"])
        cat = D.input_catalog(fcfg)
        self.assertEqual(list(cat), list(D.F.GROUPS))
        cols = lambda g: [c for _, cs in cat[g] for c in cs]
        self.assertEqual(cols("rain_antecedent"),
                         [f"rain_prior_{d}d_mm" for d in D.days_list(fcfg["antecedent_rain_days"])])
        self.assertEqual(cols("rain_window"), [f"rain_0_{H}d_mm"])
        self.assertIn(f"pet_0_{H}d_mm", cols("pet"))
        self.assertEqual(cols("product"), ["product_s0", "product_ds4", f"product_ds{H}", "product_rate_early",
                                           "product_rate_late"])
        self.assertEqual(cols("aridity"), ["ai_clim"])
        self.assertEqual(cols("window_extent"), ["window_n_days", "window_product_s_end"])
        every = {c for g in cat for c in cols(g)}
        self.assertFalse(every & {"n_days", "product_ds_end", "product_wetting", "ai_60d", "l4_porosity",
                                  "l4_wilting_point", "depth_m", "layer"})
        marked = {d for entries in cat.values() for d, _ in entries if d.endswith("(cat.)")}
        self.assertEqual(marked, {"igbp_class (cat.)"})

    def test_antecedent_rain_days_scalar_or_list(self):
        """Edge case: antecedent_rain_days given as a single number (the planned config) yields one
        rain_prior column, the same as a one-element list."""
        fcfg = D.load("features.json")
        for v in (30, [30]):
            cat = D.input_catalog({**fcfg, "antecedent_rain_days": v})
            self.assertEqual(cat["rain_antecedent"], [("rain_prior_30d_mm", ["rain_prior_30d_mm"])])

    def test_overlap_check_reports_problems(self):
        """Boundary case for the layout check: two overlapping boxes and a line too long for its box are
        reported (and saving raises)."""
        cv = D.Canvas("t", "s")
        cv.box(0.1, -1.0, 2.0, "input", "A", [r"$" + "x+" * 80 + "x$"])
        cv.box(1.0, -1.1, 2.0, "learned", "B", ["b"])
        problems = cv.problems()
        self.assertTrue(any("overlap" in p for p in problems))
        self.assertTrue(any("overflows" in p for p in problems))
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(RuntimeError):
            cv.save(Path(tmp) / "x.png")


if __name__ == "__main__":
    unittest.main()

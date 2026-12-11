"""Schematic diagrams of the learned models' internals for the results report (report.md §3.0).

    pixi run python scripts/evaluate/model_diagrams.py [--out-dir output/reports/2015-2025/figures]

Writes D0_drydown_curve.png (the parametric models' drydown law beside an example curve with s0, k_s, q, s* and
s_w marked on it, drawn with sm_drydown.models.parametric.trajectory; for slides), D1_boosting.png (stacked gradient boosting, src/sm_drydown/models/boosting.py),
D2_parametric_two_stage.png (src/sm_drydown/models/parametric.py), D3_parametric_end_to_end.png and
D4_lstm.png (src/sm_drydown/models/neural.py) into --out-dir. Each diagram shows the inputs (window-level
groups and per-day inputs), the row unit, the learned component, fixed transforms and physics, the loss
and the output Δs_hat(t), with every equation the model uses (matplotlib mathtext) and a gloss of its
symbols and units. Hyperparameters, feature groups, the in-window span H (days 0..H), antecedent windows,
per-day inputs, the LSTM direction, normalization percentiles and fit-validity thresholds are read at run
time from config/models/*.json,
config/features.json, config/drydown_correction.json and the model modules, so the diagrams follow the
code. Colours follow scripts/evaluate/report.py (palette sm_drydown.utils.maps, same series colours).
Prerequisites: none beyond the environment (no data files are read).
"""

import argparse
import json
from pathlib import Path

from matplotlib.patches import FancyBboxPatch
from matplotlib.lines import Line2D

from sm_drydown.evaluate import drydowns as DD
from sm_drydown.models import boosting as B, neural as N, parametric as P
from sm_drydown.prepare import features as F
from sm_drydown.utils import maps as M, paths

plt = M.plt
CONFIG = paths.REPO / "config"
DEFAULT_OUT = paths.REPO / "output" / "reports" / "2015-2025" / "figures"
# series colours of scripts/evaluate/report.py (learned, uncorrected product, oracle, baseline)
C_LEARNED, C_UNCORR, C_ORACLE, C_BASE = "#257de0", "#f47230", "#00b894", "#898781"
KINDS = {  # box colour coding shared by all four diagrams: (edge, fill tint, legend label)
    "input": (C_BASE, 0.16, "Input"),
    "fixed": (C_ORACLE, 0.13, "Fixed transform / physics"),
    "learned": (C_LEARNED, 0.14, "Learned"),
    "loss": (C_UNCORR, 0.14, "Loss"),
    "output": (M.INK, 0.0, "Output"),
}
W = 10.0          # figure width, inches (one data unit = one inch)
FS, FS_TITLE, FS_EQ = 8.0, 9.0, 9.5
PAD = 0.08
GROUP_ORDER = list(F.GROUPS)


def _mix(hex_color: str, frac: float) -> tuple:
    """hex_color blended with the surface colour: frac of the colour, 1 - frac of the surface."""
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    s = [int(M.SURFACE[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(frac * a + (1 - frac) * b for a, b in zip(c, s))


def load(name: str) -> dict:
    return json.loads((CONFIG / name).read_text())


def fmt(v) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def grid_text(grid: dict) -> list[str]:
    return [f"{k} {{{', '.join(fmt(x) for x in v)}}}" for k, v in grid.items()]


def days_list(v) -> list:
    """A config day setting (a single number or a list of them) as a list."""
    return list(v) if isinstance(v, (list, tuple)) else [v]


def span_days(fcfg: dict) -> int:
    """H: in-window summaries cover days 0..H after the window start (config/features.json window_span_days)."""
    return int(fcfg["window_span_days"])


def span_note(fcfg: dict) -> str:
    H = span_days(fcfg)
    return (f"In-window summaries cover the fixed days 0–{H} after the window start for every window, from the "
            "product and forcing series alone, not to the probe window's end (the probe sets it); window length "
            "is not an input.")


def input_catalog(fcfg: dict) -> dict:
    """Window-level input columns by group, as (display text, expanded column names) entries built from
    config/features.json (window_span_days H, antecedent_rain_days, antecedent_pet_days, aridity) as
    sm_drydown.prepare.features.build_features names them, checked against features.GROUPS and check_allowed."""
    H = span_days(fcfg)
    rain, pet = days_list(fcfg["antecedent_rain_days"]), days_list(fcfg["antecedent_pet_days"])
    braces = lambda xs: str(xs[0]) if len(xs) == 1 else "{" + ",".join(map(str, xs)) + "}"
    cat = {
        "product": [("product_s0", ["product_s0"]), ("product_ds4", ["product_ds4"]),
                    (f"product_ds{H}", [f"product_ds{H}"]),
                    ("product_rate_{early,late}", ["product_rate_early", "product_rate_late"])],
        "rain_antecedent": [(f"rain_prior_{braces(rain)}d_mm", [f"rain_prior_{d}d_mm" for d in rain])],
        "rain_window": [(f"rain_0_{H}d_mm", [f"rain_0_{H}d_mm"])],
        "pet": [(f"pet_prior_{braces(pet)}d_mm", [f"pet_prior_{d}d_mm" for d in pet]),
                (f"pet_0_{H}d_mm", [f"pet_0_{H}d_mm"])],
        "aridity": [(a, [a]) for a in fcfg["aridity"]],
        "vegetation": [("lai_m2m2", ["lai_m2m2"]), ("tree_cover_pct", ["tree_cover_pct"]),
                       ("igbp_class", ["igbp_class"])],
        "soil": [("{sand,silt,clay}_frac", ["sand_frac", "silt_frac", "clay_frac"])],
        # product-selected windows only (window.method product_decline): the product sets the window's end
        "window_extent": [("window_{n_days,product_s_end} (product-selected windows)",
                           ["window_n_days", "window_product_s_end"])],
    }
    if list(cat) != GROUP_ORDER:
        raise AssertionError(f"input catalog groups {list(cat)} differ from features.GROUPS {GROUP_ORDER}")
    for g, entries in cat.items():
        # categorical inputs (features.CATEGORICAL) are marked "(cat.)"
        cat[g] = entries = [(d + " (cat.)" if all(c in F.CATEGORICAL for c in cs) else d, cs) for d, cs in entries]
        cols = [c for _, cs in entries for c in cs]
        F.check_allowed(cols)
        for c in cols:
            hits = [h for h in GROUP_ORDER if F.GROUPS[h](c)]
            if hits != [g]:
                raise AssertionError(f"input column {c} listed under {g} but GROUPS assigns {hits}")
    return cat


def group_lines(cat: dict, groups) -> list[str]:
    """One line per enabled group, "group: col, col, ..." (a leading tab: hanging indent when wrapped)."""
    return ["\t" + f"{g}: " + ", ".join(d for d, _ in cat[g]) for g in GROUP_ORDER if g in groups]


# ----------------------------------------------------------------------------- drawing primitives
class Box:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def top(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    @property
    def right(self):
        return self.x + self.w


class Canvas:
    """Figure whose axes span it, in inches from the top-left corner downwards (y negative)."""

    def __init__(self, title: str, subtitle: str):
        self.fig = plt.figure(figsize=(W, 12), dpi=150, facecolor=M.SURFACE)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, W)
        self.ax.set_ylim(-12, 0)
        self.ax.axis("off")
        self.renderer = self.fig.canvas.get_renderer()
        self.boxes, self.texts = [], []    # (Box, [Text]) to check text fit and box overlap
        self.ymin = 0.0
        self.text(0.12, -0.12, title, size=11, weight="bold")
        self.text(0.12, -0.38, subtitle, size=8.5, color=M.INK2)
        self.legend(-0.62)

    def text(self, x, y, s, size=FS, **kw):
        t = self.ax.text(x, y, s, fontsize=size, va="top", ha=kw.pop("ha", "left"), color=kw.pop("color", M.INK),
                         **kw)
        self.texts.append(t)
        self.ymin = min(self.ymin, y - self.height(t))
        return t

    def extent(self, t):
        bb = t.get_window_extent(self.renderer)
        return bb.width / self.fig.dpi, bb.height / self.fig.dpi

    def height(self, t):
        return self.extent(t)[1]

    def fit(self, text: str, size: float, maxw: float, hang: str = "", **kw) -> list[str]:
        """Plain text word-wrapped to maxw inches at the given font size (measured, not estimated);
        continuation lines keep the text's leading spaces plus `hang`."""
        indent = text[:len(text) - len(text.lstrip(" "))]
        probe = self.ax.text(0, 0, "", fontsize=size, **kw)
        lines, cur = [], ""
        for wd in text.split():
            cand = wd if not cur.strip() else cur + " " + wd
            probe.set_text(indent + (hang if lines else "") + cand)
            if cur.strip() and self.extent(probe)[0] > maxw:
                lines.append(indent + (hang if lines else "") + cur)
                cur = wd
            else:
                cur = cand
        lines.append(indent + (hang if lines else "") + cur)
        probe.remove()
        return lines

    def legend(self, y):
        x = 0.12
        for kind, (edge, frac, label) in KINDS.items():
            self.ax.add_patch(FancyBboxPatch((x, y - 0.13), 0.22, 0.13, boxstyle="round,pad=0,rounding_size=0.03",
                                             fc=_mix(edge, frac) if frac else M.SURFACE, ec=edge,
                                             lw=1.6 if kind == "output" else 1.0))
            t = self.text(x + 0.28, y + 0.005, label, size=FS, color=M.INK2)
            x += 0.28 + self.extent(t)[0] + 0.25
        for style, label in (("-", "data flow"), ("--", "training signal")):
            self.ax.add_line(Line2D([x, x + 0.35], [y - 0.065] * 2, color=M.INK2, lw=1.1, ls=style))
            t = self.text(x + 0.42, y + 0.005, label, size=FS, color=M.INK2)
            x += 0.42 + self.extent(t)[0] + 0.25

    def box(self, x, top, w, kind, title, lines=(), h=None) -> Box:
        """Box with a bold title and body lines (plain text or mathtext; a line may be (text, size)),
        its height fitted to the text unless h is given."""
        edge, frac, _ = KINDS[kind]
        texts, y, maxw = [], top - PAD, w - 2 * PAD
        if title:
            for s in self.fit(title, FS_TITLE, maxw, weight="bold"):
                t = self.ax.text(x + PAD, y, s, fontsize=FS_TITLE, weight="bold", va="top", color=M.INK)
                texts.append(t)
                y -= self.height(t) + 0.02
            y -= 0.03
        for ln in lines:
            s0, size = (ln, FS) if isinstance(ln, str) else ln
            if s0 == "":
                y -= 0.06
                continue
            hang = "      " if s0.startswith("\t") else ""
            for s in ([s0] if "$" in s0 else self.fit(s0.lstrip("\t"), size, maxw, hang)):
                t = self.ax.text(x + PAD, y, s, fontsize=size, va="top", color=M.INK2 if size <= FS else M.INK)
                texts.append(t)
                y -= self.height(t) + (0.08 if "$" in s and size > FS else 0.035)
        hh = h if h is not None else top - y + PAD - 0.035
        b = Box(x, top - hh, w, hh)
        self.ax.add_patch(FancyBboxPatch((b.x, b.y), b.w, b.h, boxstyle="round,pad=0,rounding_size=0.06",
                                         fc=_mix(edge, frac) if frac else M.SURFACE, ec=edge,
                                         lw=1.8 if kind == "output" else 1.1, zorder=0.5))
        self.boxes.append((b, texts))
        self.texts += texts
        self.ymin = min(self.ymin, b.y)
        return b

    def arrow(self, xy0, xy1, dashed=False, label=None, label_dy=0.1, color=None):
        self.ax.annotate("", xy=xy1, xytext=xy0, arrowprops=dict(
            arrowstyle="-|>,head_length=0.5,head_width=0.25", color=color or M.INK2, lw=1.2,
            ls="--" if dashed else "-", shrinkA=0, shrinkB=0))
        if label:
            mx, my = (xy0[0] + xy1[0]) / 2, (xy0[1] + xy1[1]) / 2 + label_dy
            self.ax.text(mx, my, label, fontsize=FS, ha="center", va="bottom", color=M.INK2)

    def elbow(self, pts, dashed=False, label=None, label_at=None):
        """Polyline through pts with an arrow head on the last segment."""
        xs, ys = zip(*pts[:-1])
        self.ax.add_line(Line2D(xs, ys, color=M.INK2, lw=1.2, ls="--" if dashed else "-"))
        self.arrow(pts[-2], pts[-1], dashed=dashed)
        if label:
            self.ax.text(*label_at, label, fontsize=FS, ha="left", va="center", color=M.INK2)

    def section(self, y, text):
        t = self.text(0.12, y, text, size=FS_TITLE, weight="bold", color=M.INK2)
        self.ax.add_line(Line2D([0.12, W - 0.12], [y - self.height(t) - 0.05] * 2, color=M.OUTLINE, lw=0.8))
        return y - self.height(t) - 0.12

    def problems(self) -> list[str]:
        """Texts that overflow their box, and boxes that overlap each other."""
        out = []
        for b, texts in self.boxes:
            for t in texts:
                w, h = self.extent(t)
                x0, y0 = t.get_position()
                if x0 + w > b.right + 1e-3 or y0 - h < b.y - 1e-3:
                    out.append(f"text overflows box: {t.get_text()[:50]!r}")
        bs = [b for b, _ in self.boxes]
        for i, a in enumerate(bs):
            for c in bs[i + 1:]:
                if a.x < c.right and c.x < a.right and a.y < c.top and c.y < a.top:
                    out.append(f"boxes overlap at ({a.x:.2f}, {a.y:.2f}) and ({c.x:.2f}, {c.y:.2f})")
        for t in self.texts:
            w, _ = self.extent(t)
            if t.get_position()[0] + w > W - 0.02:
                out.append(f"text past the right edge: {t.get_text()[:50]!r}")
        return out

    def save(self, out: Path) -> Path:
        h = -self.ymin + 0.15
        self.fig.set_size_inches(W, h)
        self.ax.set_ylim(-h, 0)
        problems = self.problems()
        out.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(out, dpi=150, facecolor=M.SURFACE)
        plt.close(self.fig)
        if problems:
            raise RuntimeError(f"{out.name}: " + "; ".join(problems))
        return out


# ----------------------------------------------------------------------------- shared equation cards
LEFT, RIGHT = (0.12, 4.8), (5.1, 4.78)   # (x, width) of the two equation columns


def norm_card(cv: Canvas, x, top, w) -> Box:
    nc = load("drydown_correction.json")["normalization"]
    lo, hi = f"p{nc['lo_percentile']:g}", f"p{nc['hi_percentile']:g}"
    return cv.box(x, top, w, "fixed", "(N) Normalization (all models; prepare/windows.py)", [
        (rf"$s = (\theta - \theta_{{{lo}}})\,/\,(\theta_{{{hi}}} - \theta_{{{lo}}})$,   "
         r"$\Delta s(t) = s(t) - s(0)$", FS_EQ),
        f"θ: volumetric soil moisture (m³ m⁻³); θ_{lo}, θ_{hi}: its {nc['lo_percentile']:g} and "
        f"{nc['hi_percentile']:g} percentiles over the probe–product pair's common valid days. Probe and "
        "product are each normalized by their own percentiles, so s is unitless (about 0–1). t: days since "
        "day 0 (UTC days). Temporal check: percentiles from days up to norm_end only.",
    ])


def loss_card(cv: Canvas, x, top, w, title="(L) Loss: cell-equal, day-weighted squared Δs error") -> Box:
    return cv.box(x, top, w, "loss", title, [
        (r"$\mathcal{L} = \sum_d w_d\,(\Delta\hat{s}_d - \Delta s_{\mathrm{probe},d})^2 \,/\, \sum_d w_d$,   "
         r"$w_d = \dfrac{1}{N_{\mathrm{cell}}}\cdot\dfrac{1}{n_{\mathrm{scored}}}$", FS_EQ),
        "d: scored window day (valid, t ≥ 1); N_cell: windows in the same product, layer and grid cell; "
        "n_scored: scored days of d's window. Every grid cell counts once. Units: s² (unitless).",
    ])


def curve_card(cv: Canvas, x, top, w, qnote: str) -> Box:
    return cv.box(x, top, w, "fixed", "(C) Normalized drydown curve, s_w = 0 (parametric.trajectory)", [
        (r"$\dfrac{ds}{dt} = -k_s\,\left(\dfrac{s}{s^*}\right)^{q}$,      "
         r"$\Delta\hat{s}(t) = s(t) - s(0)$", FS_EQ),
        (r"$q \neq 1:\ s(t) = s^*\left[\max\left(\left(\dfrac{s_0}{s^*}\right)^{1-q}"
         r" - \dfrac{(1-q)\,k_s\,t}{s^*},\ 0\right)\right]^{1/(1-q)}$", FS_EQ),
        (r"$q = 1:\ s(t) = s_0\,e^{-k_s t / s^*}$", FS_EQ),
        "s0: s on day 0 (floored at 0); k_s: loss rate at s = s* (d⁻¹, normalized units); s*: critical s; "
        "q: shape (unitless). q < 1: s reaches s_w = 0 at t = s*(s0/s*)^(1−q) / ((1−q) k_s) and stays 0 "
        "(bracket floored at 0). q > 1: s decays towards 0 without reaching it.",
        qnote,
    ])


# ----------------------------------------------------------------------------- D1 boosting
def d1_boosting(out_dir: Path) -> Path:
    cfg, cfg_nc, fcfg = load("models/boosting.json"), load("models/boosting_no_covariates.json"), load("features.json")
    cat, prm = input_catalog(fcfg), cfg["params"]
    cv = Canvas("D1  Stacked gradient boosting   (config/models/boosting.json, boosting_no_covariates.json)",
                "Row unit: one row per scored window day (t ≥ 1). No physics equation: the trees learn Δs(t) "
                "directly from the inputs.")
    top = -1.0
    a = cv.box(0.12, top, 3.35, "input", "Window inputs (per window), by group",
               group_lines(cat, cfg["groups"]) +
               ["", f"boosting_no_covariates: the {' and '.join(cfg_nc['groups'])} groups only", "",
                span_note(fcfg)])
    d = cv.box(0.12, a.y - 0.25, 3.35, "input", "Per-day inputs (boosting.DAY_INPUTS)",
               [", ".join(B.DAY_INPUTS), "t: days since day 0; product s(t) and Δs(t) in the product's "
                "normalized units (N)"])
    s = cv.box(3.8, top, 2.25, "fixed", "Stack by day", [
        "\t• one row per (window, day t ≥ 1)", "\t• window inputs repeated on each day, plus the day's inputs",
        "\t• target: probe_ds = Δs_probe(t)", "\t• row weight: day_weight w_d (L)",
        "\t• NaN kept: the trees handle missing values natively",
        "\t• igbp_class: native categorical; unseen levels → missing"])
    fixed = {k: v for k, v in prm.items() if k not in cfg["grid"] and k not in
             ("max_iter", "early_stopping", "validation_fraction", "n_iter_no_change")}
    if prm.get("early_stopping") == "grouped":
        es = (f"Grouped early stopping: {prm['validation_fraction']:.0%} of the training spatial blocks (whole "
              f"blocks) held out; stop after {prm['n_iter_no_change']} iterations without improvement of their "
              "day-weighted loss.")
    else:
        es = f"early_stopping {prm.get('early_stopping', 'auto')} (scikit-learn)"
    lr = cv.box(6.4, top, 2.4, "learned", "HistGradientBoostingRegressor", [
        "scikit-learn regression trees, squared error",
        f"max_iter {prm['max_iter']} (a cap); " + "; ".join(f"{k} {fmt(v)}" for k, v in fixed.items()), "", es, "",
        "Grid (tuned inside each training set):", *[f"\t• {g}" for g in grid_text(cfg["grid"])],
        "3 inner spatial-block folds (CV) or the last 2 training years (temporal), scored by (L); the best "
        "combination is refitted."])
    o = cv.box(9.1, top, 0.78, "output", "Output", [r"$\Delta\hat{s}(t)$", "t ≥ 1", "", r"$\Delta\hat{s}(0)$", r"$= 0$ (set)"])
    y_mid = top - 0.45
    cv.arrow((a.right, y_mid), (s.x, y_mid))
    cv.elbow([(d.right, d.cy), (3.64, d.cy), (3.64, y_mid - 0.3), (s.x, y_mid - 0.3)])
    cv.arrow((s.right, y_mid), (lr.x, y_mid))
    cv.arrow((lr.right, y_mid), (o.x, y_mid))
    l = cv.box(3.8, s.y - 0.35, 2.25, "loss", "Loss (L)", ["day-weighted squared Δs(t) error (sample weights w_d)"])
    cv.arrow((l.right, l.cy), (lr.x, l.cy), dashed=True)
    y = cv.section(min(l.y, d.y, lr.y, o.y) - 0.25, "Equations")
    e1 = cv.box(LEFT[0], y, LEFT[1], "learned", "(F) Model output (no physics equation)", [
        (r"$\Delta\hat{s}(t) = f\,(\mathbf{x}_{\mathrm{window}},\ t,\ s_{\mathrm{prod}}(t),\ "
         r"\Delta s_{\mathrm{prod}}(t))$,  $t \geq 1$;   $\Delta\hat{s}(0) = 0$", FS_EQ),
        "f: a constant plus regression trees, each scaled by the learning rate, added until early stopping "
        f"(at most {prm['max_iter']}); x_window: the window inputs; s_prod: product s (N). Unitless (as s).",
    ])
    loss_card(cv, LEFT[0], e1.y - 0.15, LEFT[1])
    norm_card(cv, RIGHT[0], y, RIGHT[1])
    return cv.save(out_dir / "D1_boosting.png")


# ----------------------------------------------------------------------------- D2 two-stage
def d2_two_stage(out_dir: Path) -> Path:
    cfg, cfg_v, fcfg = load("models/parametric_two_stage.json"), load("models/parametric_two_stage_valid.json"), \
        load("features.json")
    cat, prm = input_catalog(fcfg), cfg["params"]
    qf = fmt(P.Q_FLOOR)
    nc = load("drydown_correction.json")["normalization"]
    if (nc["lo_percentile"], nc["hi_percentile"]) != (1, 99):  # (Q), (U) below are written for p1 / p99
        raise ValueError("normalization percentiles changed: update the D2 equation text")
    cv = Canvas("D2  Parametric two-stage   (config/models/parametric_two_stage.json, parametric_two_stage_valid.json)",
                "Row unit: one row per window. Stage 1 fits labels to training probe windows; stage 2 regresses "
                "them on the window inputs.")
    top = -1.0
    cv.text(0.12, top, "Stage 1: labels (training windows only)", size=FS, weight="bold", color=M.INK2)
    t1 = top - 0.24
    p = cv.box(0.12, t1, 2.4, "input", "Probe window", [
        "probe θ(t) on valid days (at least 3), daily gridMET PET, probe depth dz"])
    f = cv.box(2.9, t1, 2.75, "fixed", "drydown-q q_stage2 fit (Q)", [
        "bounded nonlinear least squares (scipy least_squares, TRF), default drydown-q settings, θ_w fixed at θ_p1",
        f"fits '{cfg['fits']}': every converged fit; '{cfg_v['fits']}': fits passing rule (V)"])
    c = cv.box(6.05, t1, 2.4, "fixed", "To normalized units (U)", [
        "labels s0, k_s, q, s* with s_w = 0; no usable fit: k_s, q, s* missing (s0 still set)"])
    y_s1 = t1 - 0.35
    cv.arrow((p.right, y_s1), (f.x, y_s1))
    cv.arrow((f.right, y_s1), (c.x, y_s1))
    t2 = min(p.y, f.y, c.y) - 0.35
    cv.text(0.12, t2, "Stage 2: parameters from the window inputs, then the curve", size=FS, weight="bold",
            color=M.INK2)
    t2 -= 0.24
    a = cv.box(0.12, t2, 2.9, "input", "Window inputs (by group)", group_lines(cat, cfg["groups"]) + [
        "NaN kept (native handling); igbp_class: native categorical", "", span_note(fcfg)])
    fixed = {k: v for k, v in prm.items() if k not in cfg["grid"]}
    lr = cv.box(3.3, t2, 2.75, "learned", "4 × HistGradientBoostingRegressor", [
        f"one per label: s0, log k_s, log max(q, {qf}), s*", "; ".join(f"{k} {fmt(v)}" for k, v in fixed.items()),
        "early stopping: scikit-learn default ('auto': on above 10,000 rows; random 10% of windows, 10 "
        "iterations)", "",
        "Grid, shared by the 4 regressors:", *[f"\t• {g}" for g in grid_text(cfg["grid"])],
        "scored by the Δs(t) loss (L) on inner validation folds; the best is refitted",
        "A window without a label for a parameter is left out of that regressor."])
    tr = cv.box(6.4, t2, 1.85, "fixed", "Back-transform", [r"$\hat{s}_0$: as predicted", r"$\hat{k}_s = \exp(\cdot)$",
                                                          r"$\hat{q} = \exp(\cdot)$",
                                                          r"$\hat{s}^* = \max(\cdot,\ 10^{-3})$"])
    cu = cv.box(6.4, tr.y - 0.35, 1.85, "fixed", "Curve (C)", [
        "closed form (C) from",
        r"$(\hat{s}_0, \hat{k}_s, \hat{q}, \hat{s}^*)$", r"$\Delta\hat{s}(t) = s(t) - s(0)$"])
    o = cv.box(8.6, t2, 1.0, "output", "Output", [r"$\Delta\hat{s}(t)$", "every window day; 0 at t = 0"])
    y2 = t2 - 0.45
    cv.arrow((a.right, y2), (lr.x, y2))
    cv.arrow((lr.right, y2), (tr.x, y2))
    cv.arrow((tr.cx, tr.y), (cu.cx, cu.top))
    cv.elbow([(cu.right, cu.cy), (8.43, cu.cy), (8.43, y2), (o.x, y2)])
    l2 = cv.box(3.3, lr.y - 0.35, 2.75, "loss", "Stage-2 loss on labels (L2)", [
        "weighted squared error of each label"])
    lab_x = 9.78
    cv.elbow([(c.right, c.cy), (lab_x, c.cy), (lab_x, l2.y - 0.2), (l2.cx, l2.y - 0.2), (l2.cx, l2.y)],
             dashed=True)
    cv.ax.text(lab_x - 0.05, (c.cy + o.top) / 2, "labels", fontsize=FS, color=M.INK2, va="center", ha="right")
    cv.arrow((l2.cx, l2.top), (l2.cx, lr.y), dashed=True)
    y = cv.section(min(l2.y - 0.2, cu.y, a.y, o.y) - 0.25, "Equations")
    q = cv.box(LEFT[0], y, LEFT[1], "fixed", "(Q) drydown-q q_stage2 model, fitted to probe θ (stage 1)", [
        (r"$-\dfrac{d\theta}{dt} = k\,\left(\dfrac{\theta - \theta_w}{\theta^* - \theta_w}\right)^{q}$", FS_EQ),
        "θ (m³ m⁻³), t (d). Fixed: θ_w = θ_p1; θ_0 = min(window max θ, θ_p99). Fitted: "
        "k ∈ [0, PET_max / (1000 dz)] (m³ m⁻³ d⁻¹), q ∈ [0, ∞), θ* ∈ [θ_p1, θ_p99] (m³ m⁻³). PET_max: "
        "largest daily gridMET PET in the window (mm d⁻¹; 5 if none); dz: probe centre depth, at least "
        "0.05 m (root-zone profile: 1 m).",
    ])
    u = cv.box(RIGHT[0], y, RIGHT[1], "fixed", "(U) Labels in the probe's normalized units", [
        (r"$s_0 = s_{\mathrm{probe}}(0)$,   $k_s = \dfrac{k}{\theta_{p99} - \theta_{p1}}$,   "
         r"$s^* = \dfrac{\theta^* - \theta_{p1}}{\theta_{p99} - \theta_{p1}}$", FS_EQ),
        "q unchanged, s_w = 0: dividing (Q) by θ_p99 − θ_p1 gives (C) exactly. k_s in d⁻¹ (normalized "
        "units); s0, s* unitless.",
    ])
    v = cv.box(RIGHT[0], u.y - 0.15, RIGHT[1], "fixed", f"(V) Fit-validity rule (fits '{cfg_v['fits']}' only)", [
        (rf"$R^2 \geq {DD.FIT_R2_MIN:g}$,   $q > {DD.Q_MIN:g}$,   "
         rf"$\theta^* - \theta_w \geq {DD.THETA_STAR_MARGIN:g}$ m³ m⁻³", FS_EQ),
        "R² of the q_stage2 fit to θ. Otherwise the k_s, q, s* labels are missing (s0 kept). The τ "
        "rule belongs to the exponential fit and is not used here.",
    ])
    cc = curve_card(cv, LEFT[0], q.y - 0.15, LEFT[1],
                    f"Floor: q label = log max(q, {qf}); prediction q̂ = exp(·) > 0; ŝ* ≥ 10⁻³.")
    norm_card(cv, LEFT[0], cc.y - 0.15, LEFT[1])
    l2c = cv.box(RIGHT[0], v.y - 0.15, RIGHT[1], "loss", "(L2) Stage-2 loss, one regressor per label p", [
        (r"$\mathcal{L}_p = \sum_i w_i\,(\hat{p}_i - p_i)^2 \,/\, \sum_i w_i$,   $w_i = 1/N_{\mathrm{cell}}$",
         FS_EQ),
        f"p ∈ {{s0, log k_s, log max(q, {qf}), s*}}; i: training windows with a label for p (k_s > 0 "
        "for log k_s); N_cell: windows in the same product, layer and grid cell. The Δs(t) loss (L) only "
        "picks the grid combination.",
    ])
    loss_card(cv, RIGHT[0], l2c.y - 0.15, RIGHT[1], "(L) Δs(t) loss, used for tuning only")
    return cv.save(out_dir / "D2_parametric_two_stage.png")


# ----------------------------------------------------------------------------- shared neural pieces
def encoder_box(cv, x, top, w):
    return cv.box(x, top, w, "fixed", "Input encoder", [
        "fitted on the training windows:",
        "\t• numeric: standardized with the training mean and SD",
        "\t• NaN → 0, plus a 0/1 missing indicator per column with any NaN",
        "\t• igbp_class: one-hot over the training levels (unseen: all 0)"])


def train_lines(cfg, prm, precision):
    return [f"Adam, weight_decay {fmt(prm['weight_decay'])}; {prm['epochs']} epochs; batches of "
            f"{prm['batch_size']} windows (shuffled); no early stopping; {precision} on CPU; seed {prm['seed']}", "",
            "Grid (tuned inside each training set):", *[f"\t• {g}" for g in grid_text(cfg["grid"])],
            "scored by (L) on inner validation; best refitted"]


# ----------------------------------------------------------------------------- D3 end-to-end
def d3_end_to_end(out_dir: Path) -> Path:
    cfg, fcfg = load("models/parametric_end_to_end.json"), load("features.json")
    cat = input_catalog(fcfg)
    prm = {**N.EndToEndParametric.defaults, **cfg["params"]}
    init = N.EndToEndParametric.INIT
    h, nl = int(prm["hidden"]), int(prm["layers"])
    cv = Canvas("D3  Parametric end-to-end   (config/models/parametric_end_to_end.json; neural.EndToEndParametric)",
                "Row unit: one row per window (its days 0 … last day are the target). The MLP is trained "
                "through the curve: no labels, no per-window fits.")
    top = -1.0
    a = cv.box(0.12, top, 2.7, "input", "Window inputs (by group)",
               group_lines(cat, cfg["groups"]) + ["", span_note(fcfg)])
    e = encoder_box(cv, 3.1, top, 2.25)
    layers = " → ".join([f"Linear(n_in, {h}) → ReLU"] + [f"Linear({h}, {h}) → ReLU"] * (nl - 1))
    m = cv.box(5.65, top, 2.45, "learned", "MLP", [
        layers + f" → Linear({h}, 4) = (z1, …, z4)",
        f"{nl} hidden ReLU layers, width {h} (base); head initialised (weights × 0.1, bias) so that "
        f"(s0, k_s, q, s*) = ({init['s0']:g}, {init['k']:g}, {init['q']:g}, {init['sstar']:g}) before training",
        "", *train_lines(cfg, prm, "float64")])
    sp = cv.box(8.4, top, 1.48, "fixed", "Bounds (S)", [
        "softplus:", "s0 ≥ 0.001", "k_s > 0", f"{fmt(N.Q_FLOOR)} ≤ q ≤ {N.Q_MAX:g}", "s* ≥ 0.01"])
    cu = cv.box(8.4, sp.y - 0.35, 1.48, "fixed", "Curve (C)", ["closed form (torch)", r"$\Delta\hat{s}(t) =$",
                                                               r"$s(t) - s_0$"])
    o = cv.box(8.4, cu.y - 0.35, 1.48, "output", "Output", [r"$\Delta\hat{s}(t)$, t ≥ 1", r"$\Delta\hat{s}(0) = 0$ (set)"])
    y1 = top - 0.45
    cv.arrow((a.right, y1), (e.x, y1))
    cv.arrow((e.right, y1), (m.x, y1))
    cv.arrow((m.right, y1), (sp.x, y1))
    cv.arrow((sp.cx, sp.y), (sp.cx, cu.top))
    cv.arrow((cu.cx, cu.y), (cu.cx, o.top))
    l = cv.box(3.1, e.y - 0.35, 2.25, "loss", "Loss (L)", ["day-weighted squared Δs(t) error on scored days, "
                                                         "per batch of windows; its gradient flows back "
                                                         "through (C) and (S) to the MLP weights"])
    cv.elbow([(cu.x, cu.cy), (8.25, cu.cy), (8.25, m.y - 0.25), (l.cx, m.y - 0.25), (l.cx, l.y)])
    cv.arrow((l.right, l.cy), (m.x, l.cy), dashed=True)
    y = cv.section(min(m.y - 0.4, o.y, a.y, l.y) - 0.25, "Equations")
    s = cv.box(LEFT[0], y, LEFT[1], "fixed", "(S) Parameter bounds (EndToEndParametric._params)", [
        (r"$s_0 = 10^{-3} + \mathrm{sp}(z_1)$,   $k_s = \mathrm{sp}(z_2) + 10^{-8}$", FS_EQ),
        (rf"$q = \min(\,{fmt(N.Q_FLOOR)} + \mathrm{{sp}}(z_3),\ {N.Q_MAX:g}\,)$,   "
         r"$s^* = 10^{-2} + \mathrm{sp}(z_4)$", FS_EQ),
        "sp(z) = ln(1 + eᶻ) (softplus); z1 … z4: the MLP outputs for the window. Units as in (C).",
    ])
    l_card = loss_card(cv, LEFT[0], s.y - 0.15, LEFT[1])
    c = curve_card(cv, RIGHT[0], y, RIGHT[1], "Torch form: q within 10⁻⁶ of 1 is set to 1 + 10⁻⁶; bracket "
                   "clamped at 10⁻¹²; s0/s* ≥ 10⁻⁶; Δŝ(t) = s(t) − ŝ0.")
    norm_card(cv, LEFT[0], l_card.y - 0.15, LEFT[1])
    return cv.save(out_dir / "D3_parametric_end_to_end.png")


# ----------------------------------------------------------------------------- D4 LSTM
def d4_lstm(out_dir: Path) -> Path:
    cfg, fcfg = load("models/sequence_lstm.json"), load("features.json")
    cat = input_catalog(fcfg)
    prm = {**N.SequenceModel.defaults, **cfg["params"]}
    day, h, bi = list(prm["day_inputs"]), int(prm["hidden"]), bool(prm["bidirectional"])
    kind = "bidirectional LSTM" if bi else "forward (causal) LSTM"
    cv = Canvas(f"D4  Sequence model: {kind}   (config/models/sequence_lstm.json; neural.SequenceModel)",
                "Row unit: one sequence per window (days 0 … last valid day). No physics equation: "
                "Δŝ(t) = y(t) − y(0) by construction.")
    top = -1.0
    a = cv.box(0.12, top, 2.7, "input", "Window inputs (by group)",
               group_lines(cat, cfg["groups"]) + ["", span_note(fcfg)])
    e = encoder_box(cv, 3.1, top, 2.25)
    same = "= neural.DAY_INPUTS" if day == N.DAY_INPUTS else "differs from neural.DAY_INPUTS"
    dd = cv.box(0.12, a.y - 0.25, 2.7, "input", "Per-day inputs (config day_inputs)", [
        ", ".join(day), f"({same}). Product s(t), Δs(t): normalized (N); CHIRPS rain and gridMET PET (mm d⁻¹) "
        "and their running totals from day 0 (mm)"])
    ds = cv.box(3.1, dd.top, 2.25, "fixed", "Day standardizer", ["each day input: training mean and SD; NaN → 0"])
    sq = cv.box(5.65, top, 2.45, "fixed", "Sequence x_t, t = 0 … last day", [
        f"x_t = [encoded window inputs (same every day), standardized day inputs, observed flag, t / {prm['t_scale']:g}]",
        "days missing from the day table: day inputs 0, flag 0",
        "padded within a batch, packed to each window's length"])
    if bi:
        direction = [f"1 layer, {h} units per direction (base); linear read-out Linear({2 * h}, 1) → y(t)",
                     "bidirectional (config bidirectional true): y(t) also sees days after t, up to the "
                     "sequence's last day, i.e. where the probe's window ends"]
    else:
        direction = [f"1 layer, {h} units (base), forward in time; linear read-out Linear({h}, 1) → y(t)",
                     "Causal (config bidirectional false): y(t) sees days 0 … t only. A backward pass would see "
                     "where the probe's window ends (the sequence's last day)."]
    lstm = cv.box(5.65, sq.y - 0.35, 2.45, "learned", kind[0].upper() + kind[1:], [
        *direction, "", *train_lines(cfg, prm, "float32")])
    rd = cv.box(8.4, lstm.top, 1.48, "fixed", "Re-anchor", [r"$\Delta\hat{s}(t)$", r"$= y(t) - y(0)$"])
    o = cv.box(8.4, rd.y - 0.35, 1.48, "output", "Output", [r"$\Delta\hat{s}(t)$, t ≥ 1", r"$\Delta\hat{s}(0) = 0$"])
    l = cv.box(8.4, o.y - 0.35, 1.48, "loss", "Loss (L)", ["day-weighted, per batch of windows; "
                                                          "gradient to the LSTM"])
    y1 = top - 0.45
    cv.arrow((a.right, y1), (e.x, y1))
    cv.arrow((e.right, y1), (sq.x, y1))
    cv.arrow((dd.right, ds.cy), (ds.x, ds.cy))
    cv.elbow([(ds.right, ds.cy), (5.5, ds.cy), (5.5, sq.y + 0.25), (sq.x, sq.y + 0.25)])
    cv.arrow((sq.cx, sq.y), (sq.cx, lstm.top))
    cv.arrow((lstm.right, rd.cy), (rd.x, rd.cy))
    cv.arrow((rd.cx, rd.y), (rd.cx, o.top))
    cv.arrow((o.cx, o.y), (o.cx, l.top))
    if lstm.y + 0.1 < l.cy < lstm.top - 0.1:   # loss beside the LSTM box: straight into its right edge
        cv.arrow((l.x, l.cy), (lstm.right, l.cy), dashed=True)
    else:
        cv.elbow([(l.x, l.cy), (lstm.cx, l.cy), (lstm.cx, lstm.y)], dashed=True)
    y = cv.section(min(lstm.y, l.y, dd.y, ds.y) - 0.25, "Equations")
    f = cv.box(LEFT[0], y, LEFT[1], "learned", "(F) Model output (no physics equation)", [
        (r"$y(t) = \mathbf{w}^{\top}[\,\overrightarrow{h}_t;\ \overleftarrow{h}_t\,] + b$,   "
         r"$\Delta\hat{s}(t) = y(t) - y(0)$", FS_EQ),
        "h_t: forward and backward LSTM hidden states at day t (the backward state sees days t … last day); "
        "w, b: the linear read-out. Unitless (as s).",
    ] if bi else [
        (r"$h_t = \mathrm{LSTM}(x_t,\ h_{t-1})$,   $y(t) = \mathbf{w}^{\top} h_t + b$,   "
         r"$\Delta\hat{s}(t) = y(t) - y(0)$", FS_EQ),
        "h_t: forward LSTM hidden state at day t, a function of x_0 … x_t only (initial state 0); w, b: the "
        "linear read-out. Unitless (as s).",
    ])
    loss_card(cv, LEFT[0], f.y - 0.15, LEFT[1])
    norm_card(cv, RIGHT[0], y, RIGHT[1])
    return cv.save(out_dir / "D4_lstm.png")


def d0_drydown_curve(out_dir: Path) -> Path:
    """The drydown model the parametric models use, drawn beside one example curve with each parameter
    marked on it. The curve is sm_drydown.models.parametric.trajectory, so the picture follows the code.
    Illustrative parameter values (normalized units), not fitted to data."""
    import numpy as np
    s0, sstar, k, q = 0.85, 0.55, 0.05, 2.0
    t = np.linspace(0, 20, 401)
    s = P.trajectory(t, s0, k, q, sstar)
    fig = plt.figure(figsize=(12.5, 5.4), facecolor=M.SURFACE)
    ax = fig.add_axes([0.06, 0.12, 0.50, 0.8])
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(M.OUTLINE)
    ax.tick_params(colors=M.INK2, labelsize=9)
    ax.set_facecolor(M.SURFACE)
    # q: the same s0, k_s and s* with other curvatures (faint)
    for qq, lab in ((1.0, "q = 1 (exponential)"), (4.0, "q = 4")):
        sq = P.trajectory(t, s0, k, qq, sstar)
        ax.plot(t, sq, color=C_BASE, lw=1.3, alpha=0.7, zorder=2)
        ax.text(t[-1] + 0.3, sq[-1], lab, color=M.INK2, fontsize=8.5, va="center")
    ax.plot(t, s, color=C_LEARNED, lw=2.6, zorder=3)
    ax.text(t[-1] + 0.3, s[-1], f"q = {q:g} (example)", color=C_LEARNED, fontsize=9, va="center", fontweight="bold")
    # s_w = 0 and s*
    ax.axhline(0, color=M.INK2, lw=1.1)
    ax.text(0.3, 0.02, r"$s_w = 0$: wilting point (the series' 1st percentile)", color=M.INK2, fontsize=8.5, va="bottom")
    ax.axhline(sstar, color=C_UNCORR, lw=1.4, ls=(0, (5, 3)))
    ax.text(t[-1] + 0.3, sstar + 0.015, r"$s^*$: critical soil moisture", color=C_UNCORR, fontsize=9, va="bottom")
    # s0
    ax.plot([0], [s0], "o", color=C_LEARNED, ms=8, mec=M.SURFACE, mew=1.5, zorder=4)
    ax.annotate(r"$s_0$: starting value (day 0)", (0, s0), xytext=(1.2, s0 + 0.06), color=M.INK, fontsize=9.5,
                arrowprops=dict(arrowstyle="-", color=M.INK2, lw=0.8))
    # k_s: the slope where the curve crosses s*
    i = int(np.argmin(np.abs(s - sstar)))
    tc = t[i]
    tt = np.array([tc - 2.6, tc + 2.6])
    ax.plot(tt, sstar - k * (tt - tc), color=M.INK, lw=1.6, zorder=4)
    ax.plot([tc], [sstar], "o", color=M.INK, ms=5, zorder=5)
    ax.annotate(r"slope $= -k_s$ where $s = s^*$", (tc + 1.3, sstar - k * 1.3),
                xytext=(tc + 2.2, sstar + 0.17), color=M.INK, fontsize=9.5,
                arrowprops=dict(arrowstyle="-", color=M.INK2, lw=0.8))
    # Δs(t): what is predicted and scored
    tb = 15.0
    sb = float(P.trajectory(tb, s0, k, q, sstar))
    ax.plot([tb, tb], [sb, s0], color=M.INK2, lw=1)
    ax.plot([0, tb], [s0, s0], color=M.INK2, lw=0.8, ls=":")
    ax.annotate("", (tb, sb), (tb, s0), arrowprops=dict(arrowstyle="<->", color=M.INK2, lw=1))
    ax.text(tb + 0.3, 0.70, r"$\Delta s(t) = s(t) - s_0$" + "\n(predicted and scored)", color=M.INK,
            fontsize=9.5, va="center")
    ax.text(5.2, 0.12, "q sets the curvature: larger q, steeper early\nand flatter late", color=M.INK2, fontsize=8.5)
    ax.set_xlim(-0.5, 25.5)
    ax.set_ylim(-0.05, 1.0)
    ax.set_xlabel("Days since the window starts, t", color=M.INK2, fontsize=9.5)
    ax.set_ylabel("s (normalized units)", color=M.INK2, fontsize=9.5)
    # the formula and a gloss, beside the curve
    tx = fig.add_axes([0.63, 0.08, 0.36, 0.86])
    tx.set_axis_off()
    lines = [
        (0.97, r"$\dfrac{ds}{dt} = -k_s \left(\dfrac{s}{s^*}\right)^{q}$", 15, M.INK),
        (0.83, r"$s(t) = s^*\left[\left(\dfrac{s_0}{s^*}\right)^{1-q} - \dfrac{(1-q)\,k_s\,t}{s^*}\right]^{\frac{1}{1-q}}$"
               r"$\quad (q \neq 1)$", 11, M.INK),
        (0.71, r"$s(t) = s_0\,\exp(-k_s t / s^*)\quad (q = 1)$", 11, M.INK),
        (0.62, r"$\Delta s(t) = s(t) - s_0$", 11, M.INK),
        (0.545, r"$s = (\theta - \theta_{p1}) \,/\, (\theta_{p99} - \theta_{p1})$:  each series in its own normalized units",
         9.5, M.INK2),
    ]
    for y, txt, fs, c in lines:
        tx.text(0.0, y, txt, fontsize=fs, color=c, va="top")
    gloss = [
        r"$s_0$  starting value. Predicted from the inputs; the probe's own s(0) is never an input.",
        r"$k_s$  drying rate where $s = s^*$ (per day, normalized units), bounded by evaporative demand.",
        r"$s^*$  critical soil moisture: in drydown theory, where drying turns from limited by evaporative demand to "
        r"limited by soil water. Here the rate equals $k_s$ at $s = s^*$ and scales as $(s/s^*)^q$ on both sides.",
        r"$q$  curvature: q = 1 exponential; q > 1 steeper early and flatter late; q < 1 closer to a straight line.",
        r"$s_w = 0$  wilting point (the series' 1st percentile); s stays at 0 once reached.",
    ]
    import textwrap
    y = 0.46
    for g in gloss:
        wrapped = textwrap.fill(g, 70)
        tx.text(0.0, y, wrapped, fontsize=9, color=M.INK2, va="top", linespacing=1.25)
        y -= 0.04 * (wrapped.count("\n") + 1) + 0.018
    out = out_dir / "D0_drydown_curve.png"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, facecolor=M.SURFACE)
    plt.close(fig)
    return out


DIAGRAMS = {"D0_drydown_curve": d0_drydown_curve, "D1_boosting": d1_boosting, "D2_parametric_two_stage": d2_two_stage,
            "D3_parametric_end_to_end": d3_end_to_end, "D4_lstm": d4_lstm}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    for fn in DIAGRAMS.values():
        print(fn(a.out_dir))


if __name__ == "__main__":
    main()

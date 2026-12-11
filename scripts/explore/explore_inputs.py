"""Exploratory look at the input data: SMAP L4 and NLDAS-2 Noah against ISMN probes, daily and over drydown windows.

    pixi run python scripts/explore/explore_inputs.py --points-dir output/gridded_points/2015-2017_apr-oct \
        [--nldas-file output/gridded_points/2015-2025/nldas_daily.csv.gz] \
        [--prepared-dir output/drydown_q_prepared] [--states output/reference/cb_2023_us_state_20m.zip] \
        [--windows-dir <points-dir>/windows] [--skip-fits] \
        [--out-dir output/exploratory/inputs_<points-dir name>] [--min-pairs 60] [--timeseries-stations 6]

    # 2015-2025, all months, both products (an extract without l4_daily.csv.gz runs NLDAS only):
    pixi run python scripts/explore/explore_inputs.py --points-dir output/gridded_points/2015-2025

Prerequisites: an extract from scripts/ingest/extract_gridded_points.py (select.json, plus
l4_daily.csv.gz and/or nldas_daily.csv.gz; layers whose product is missing are left out; --nldas-file can point at another extract's table, which is cut
to this extract's dates and months), drydown-q's prepared sensors/station_day tables, and the Census
state outlines (scripts/ingest/fetch_us_states.py); for the drydown part, the windows of
scripts/prepare/build_windows.py on the same extract (skipped if --windows-dir has none). No network access.

Residual = product - probe in m3/m3 on UTC days, absolute units (not the protocol's normalized
units). Pairs and snow masks: sm_drydown.evaluate.residuals (one surface series per station, the
0-1 m profile for L4 root zone; NLDAS has no root-zone model, so Noah 40-100 cm is not shown).
Station metrics need >= --min-pairs matched days. Summary statistics (summary.csv, depth_profile.png) are
cell-equal: stations (or sensors at one nominal depth) sharing a product grid cell are averaged first
(sm_drydown.prepare.cells), then medians and IQRs are taken across cells. Maps and scatter plots show
individual stations.

Drydowns (sm_drydown.evaluate.drydowns; windows and normalization as in the protocol in docs/project_summary.md,
probe vs each product with windows under --windows-dir, i.e. <windows-dir>/l4 and <windows-dir>/nldas
from build_windows.py --product): per window, absolute (m3/m3) and normalized drops (to the end and at day 4), late
drying rates, exponential decay time tau and drydown shape q (drydown-q fits; --skip-fits leaves them
out, which is much faster). tau and q are reported twice: from every converged fit, and from valid
fits only (R2 >= 0.7, plus q > 0.01 and theta_star - theta_w >= 0.005 for q); windows are never
filtered by fit. Product minus probe, as cell-equal medians with 95% cell-bootstrap intervals and
Wilcoxon p, overall and broken down by season of the window start, network, land cover, 60-day P/PET at
day 0 and CHIRPS rain inside the window (groups with >= 10 cells). Windows are chosen on the probe's own decline, which favours windows
where the probe fell more than the product (regression to the mean), so the differences are upper bounds.

Outputs in --out-dir:
  maps_bias.png        station bias per layer on a CONUS map (diverging scale, clipped at the 95th percentile of |bias|)
  timeseries.png       probe and product series at one station per network (surface and 0-1 m panels)
  depth_profile.png    every sensor at 5/10/20/50/100 cm against each product layer: bias, ubRMSE, r, anomaly r
  covariates.png       station bias against tree cover, P/PET over the extract and clay fraction, per layer
  drydown_<product>_metrics.png     probe vs product station medians of each drydown metric, per layer, with the difference's interval
  drydown_<product>_breakdowns.png  product - probe normalized drop and late rate by season, network, land cover, aridity and CHIRPS rain
  station_metrics.csv, depth_metrics.csv, summary.csv, daily_matched.csv.gz   the tables behind the daily figures
  drydown_<product>_{windows,summary,breakdowns}.csv                          the tables behind the drydown figures
"""

import argparse
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sm_drydown.evaluate import drydowns as D
from sm_drydown.evaluate import residuals as R
from sm_drydown.ingest.l4 import DOI as L4_DOI
from sm_drydown.prepare.windows import load_protocol
from sm_drydown.utils import maps
from sm_drydown.utils.paths import DATA_ROOT, PREPARED

# Reference palette, categorical slots 1-3 in fixed order (validated earlier for CVD and normal vision;
# every series is also named in a legend and every figure has its CSV table).
COLORS = {"L4 surface 0-5 cm": "#257de0", "L4 root zone 0-100 cm": "#f47230", "Noah 0-10 cm": "#00b894"}
TEXT, MUTED, GRID, PROBE = "#191919", "#666666", "#e6e6e6", "#191919"


def style(ax):
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)


def months_of(meta: dict) -> list[int]:
    text = meta.get("months")
    if not text:
        return list(range(1, 13))
    out = []
    for part in str(text).split(","):
        lo, _, hi = part.partition("-")
        out += list(range(int(lo), int(hi or lo) + 1))
    return out


def load(points: Path, nldas_file: Path, prepared: Path):
    meta = json.loads((points / "select.json").read_text())
    start, stop, months = pd.Timestamp(meta["start"]), pd.Timestamp(meta["stop"]), months_of(meta)
    stations = pd.read_csv(points / "stations.csv")
    sensors = pd.read_parquet(prepared / "sensors.parquet")
    sensors = sensors[sensors.station_id.isin(stations.station_id)].copy()
    sensors["depth_m"] = (sensors.depth_top_m + sensors.depth_bottom_m) / 2
    day = pd.read_parquet(prepared / "station_day.parquet",
                          columns=["sensor_id", "date", "theta_m3m3", "precip_mm", "pet_mm", "igbp_class", "tree_cover_pct"],
                          filters=[("date", ">=", start), ("date", "<=", stop), ("sensor_id", "in", list(sensors.sensor_id))])
    day = day[day.date.dt.month.isin(months)].merge(sensors[["sensor_id", "station_id", "depth_m"]], on="sensor_id")
    tables = []
    if (points / "l4_daily.csv.gz").exists():
        l4 = pd.read_csv(points / "l4_daily.csv.gz", parse_dates=["date"])
        tables.append(l4[["station_id", "date", "l4_sm_surface", "l4_sm_rootzone", "l4_snow_mass"]])
    if nldas_file.exists():
        nl = pd.read_csv(nldas_file, parse_dates=["date"])
        nl = nl[(nl.date >= start) & (nl.date <= stop) & nl.date.dt.month.isin(months)]
        tables.append(nl[["station_id", "date", *[c for c in ("nldas_sm_0_10", "nldas_swe") if c in nl]]])
    if not tables:
        raise SystemExit(f"no l4_daily.csv.gz in {points} and no NLDAS file at {nldas_file}")
    products = tables[0]
    for other in tables[1:]:
        products = products.merge(other, on=["station_id", "date"], how="outer")
    covars = day.groupby("station_id").agg(
        igbp=("igbp_class", lambda s: s.mode().iat[0] if s.notna().any() else None),
        tree_cover_pct=("tree_cover_pct", "mean"), precip_mm=("precip_mm", "sum"), pet_mm=("pet_mm", "sum"))
    covars["aridity_p_over_pet"] = covars.precip_mm / covars.pet_mm.where(covars.pet_mm > 0)
    soil = sensors.groupby("station_id")[["sand_frac", "clay_frac"]].first()
    stations = stations.set_index("station_id").join(covars).join(soil).reset_index()
    pet = day.groupby(["station_id", "date"], as_index=False).pet_mm.mean()
    return meta, stations, day[["station_id", "sensor_id", "date", "depth_m", "theta_m3m3"]], products, pet


def fig_maps(sm, states, out):
    layers = [l for l in COLORS if l in set(sm.layer)]
    fig, axes = plt.subplots(1, len(layers), figsize=(6.2 * len(layers), 4.6), squeeze=False)
    lim = float(np.nanquantile(np.abs(sm.bias), 0.95))
    xy = maps.station_xy(sm.drop_duplicates("station_id")[["station_id", "lon_deg", "lat_deg"]]).set_index("station_id")
    for ax, layer in zip(axes[0], layers):
        states.boundary.plot(ax=ax, color="#bdbdbd", lw=0.5)
        g = sm[sm.layer == layer].join(xy, on="station_id")
        sc = ax.scatter(g.x, g.y, c=g.bias.clip(-lim, lim), cmap="RdBu_r", vmin=-lim, vmax=lim, s=20,
                        edgecolors="white", linewidths=0.5)
        ax.set_title(f"{layer}: bias, product − probe (n={len(g)} stations)", fontsize=9.5, color=TEXT, loc="left")
        ax.set_axis_off()
    cb = fig.colorbar(sc, ax=axes[0].tolist(), orientation="horizontal", fraction=0.05, pad=0.04, shrink=0.45)
    cb.set_label("m³/m³ (red: product wetter than probe; blue: drier)", fontsize=8.5, color=TEXT)
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)


def pick_stations(sm, stations, k):
    """One station per network, the one with the most matched days, preferring stations with every layer."""
    n = sm.pivot_table(index="station_id", columns="layer", values="n")
    n["layers"], n["days"] = n.notna().sum(axis=1), n.sum(axis=1)
    n = n.join(stations.set_index("station_id").network)
    best = n.sort_values(["layers", "days"], ascending=False).groupby("network").head(1)
    return best.sort_values(["layers", "days"], ascending=False).index[:k].tolist()


def fig_timeseries(daily, sm, stations, out, k):
    picks = pick_stations(sm, stations, k)
    if not picks:
        return
    rootzone = R.LAYERS["L4 root zone 0-100 cm"][0] in daily  # no L4 extract: surface panels only
    fig, axes = plt.subplots(len(picks), 2 if rootzone else 1, figsize=(14 if rootzone else 9, 2.3 * len(picks)),
                             squeeze=False, sharex=True)
    for row, sid in zip(axes, picks):
        g = daily[daily.station_id == sid].set_index("date").sort_index()
        g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D"))  # NaN gaps break the lines
        depth = g.surface_depth_m.dropna()
        panels = [("Surface", "probe_surface", f"probe {depth.iat[0] * 100:.0f} cm" if len(depth) else "probe",
                   ["L4 surface 0-5 cm", "Noah 0-10 cm"]),
                  ("Root zone", "probe_rootzone", "probe profile 0-100 cm", ["L4 root zone 0-100 cm"])][:len(row)]
        for ax, (title, probe, probe_label, layers) in zip(row, panels):
            style(ax)
            ax.plot(g.index, g[probe], color=PROBE, lw=1.6, label=probe_label)
            for layer in layers:
                column = R.LAYERS[layer][0]
                if column in g and g[column].notna().any():
                    ax.plot(g.index, g[column], color=COLORS[layer], lw=1.5, label=layer)
            ax.set_title(f"{sid} — {title}", fontsize=8.5, color=TEXT, loc="left")
            ax.set_ylabel("m³/m³", fontsize=8, color=MUTED)
            ax.legend(fontsize=7, frameon=False, ncol=3, loc="upper right")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def fig_depth_profile(dm, out):
    panels = [("bias", "Bias, product − probe (m³/m³)"), ("ubrmse", "ubRMSE (m³/m³)"),
              ("r", "Correlation r"), ("anom_r", "Anomaly r (seasonal cycle removed)")]
    fig, axes = plt.subplots(1, 4, figsize=(14, 4.4), sharey=True)
    present = [l for l in COLORS if l in set(dm.layer)]
    for ax, (metric, title) in zip(axes, panels):
        style(ax)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
        if metric == "bias":
            ax.axvline(0, color=MUTED, lw=0.8)
        for layer, color in COLORS.items():
            g = dm[dm.layer == layer].groupby("nominal_depth_m")[metric]
            med = g.median()
            if med.empty:
                continue
            y = med.index * 100
            ax.fill_betweenx(y, g.quantile(0.25), g.quantile(0.75), color=color, alpha=0.12, lw=0)
            ax.plot(med, y, color=color, lw=2, marker="o", ms=5, mec="white", mew=1.5)
        ax.set_title(title, fontsize=9.5, color=TEXT, loc="left")
    axes[0].set_ylabel("Probe depth (cm)", color=TEXT, fontsize=9)
    axes[0].invert_yaxis()
    axes[0].set_yticks(R.NOMINAL_DEPTHS * 100)
    n = dm.groupby(["nominal_depth_m", "layer"]).size().groupby(level=0).max()
    fig.suptitle("Each product layer against every probe depth (median and IQR across product cells, sensors in a cell averaged; "
                 + ", ".join(f"{d * 100:.0f} cm ≤{k} cells" for d, k in n.items()) + ")", fontsize=9, color=MUTED, x=0.01, ha="left")
    handles = [plt.Line2D([], [], color=COLORS[l], lw=2, marker="o", label=l) for l in present]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def fig_covariates(sm, out):
    covs = [("tree_cover_pct", "Tree cover (%)"), ("aridity_p_over_pet", "P / PET over the extract"),
            ("clay_frac", "Clay fraction")]
    layers = [l for l in COLORS if l in set(sm.layer)]
    fig, axes = plt.subplots(len(layers), 3, figsize=(13, 3.3 * len(layers)), squeeze=False)
    for i, layer in enumerate(layers):
        g = sm[sm.layer == layer]
        for j, (col, label) in enumerate(covs):
            ax = axes[i, j]
            style(ax)
            ax.axhline(0, color=MUTED, lw=0.8)
            ok = g[[col, "bias"]].dropna()
            ax.scatter(ok[col], ok.bias, s=11, color=COLORS[layer], alpha=0.55, edgecolors="none")
            rho = ok[col].corr(ok.bias, method="spearman") if len(ok) > 2 else np.nan
            ax.set_title(f"{layer}: Spearman ρ = {rho:.2f}, n = {len(ok)}", fontsize=8.5, color=TEXT, loc="left")
            ax.set_xlabel(label, fontsize=8.5, color=TEXT)
            if j == 0:
                ax.set_ylabel("Bias (m³/m³)", fontsize=8.5, color=TEXT)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


DRYDOWN_PANELS = [("drop_m3", "Drop to window end (m³/m³)"), ("drop_s", "Drop to window end (normalized)"),
                  ("d4_s", "Drop by day 4 (normalized)"), ("rate_late_m3", "Late drying rate (m³/m³ per day)"),
                  ("rate_late_s", "Late drying rate (normalized per day)"),
                  ("tau_days_all", "Decay time τ (days), all converged fits"),
                  ("tau_days_valid", "Decay time τ (days), valid fits only"),
                  ("q_all", "Drydown shape q, all converged fits"), ("q_valid", "Drydown shape q, valid fits only")]
PRODUCT_STYLE = {"l4": ("#257de0", "SMAP L4", "L4"), "nldas": ("#00b894", "NLDAS-2 Noah", "Noah")}


def fig_drydown_metrics(s, out, product="l4"):
    color, name, short = PRODUCT_STYLE[product]
    series = {"probe": ("#191919", "probe"), "product": (color, name)}
    layers = [l for l in ("surface", "rootzone") if l in set(s.layer)]
    fig, axes = plt.subplots(1, len(DRYDOWN_PANELS), figsize=(2.6 * len(DRYDOWN_PANELS), 3.6), squeeze=False)
    for ax, (metric, title) in zip(axes[0], DRYDOWN_PANELS):
        style(ax)
        g = s[s.metric == metric].set_index("layer").reindex(layers)
        y = np.arange(len(layers))
        for side, dy in (("probe", -0.12), ("product", 0.12)):
            ax.plot(g[side], y + dy, "o", color=series[side][0], ms=7, mec="white", mew=1.5, label=series[side][1])
        ax.set_yticks(y, [f"{l}\n({int(n)} cells)" if pd.notna(n) else l for l, n in zip(layers, g.cells)], fontsize=8)
        ax.set_ylim(-0.6, len(layers) - 0.4)
        ax.invert_yaxis()
        ax.set_title(textwrap.fill(title, 24), fontsize=8.5, color=TEXT, loc="left")
        lo, hi = np.nanmin(g[["probe", "product"]].to_numpy()), np.nanmax(g[["probe", "product"]].to_numpy())
        pad = (hi - lo) or abs(hi) or 1.0
        ax.set_xlim(lo - 0.15 * pad, hi + 1.3 * pad)  # room on the right for the Δ labels
        for yi, (_, r) in zip(y, g.iterrows()):
            if pd.notna(r.difference):
                ax.annotate(f"Δ {r.difference:+.3g}\n[{r.ci_lo:+.3g}, {r.ci_hi:+.3g}]", (1.0, yi), xycoords=("axes fraction", "data"),
                            ha="right", va="center", fontsize=6.5, color=MUTED)
        if metric != DRYDOWN_PANELS[0][0]:
            ax.set_yticklabels([])
    axes[0, 0].legend(fontsize=7.5, frameon=False, loc="lower left", bbox_to_anchor=(0, -0.42), ncol=2)
    fig.suptitle(f"Probe vs {name} over drydown windows: cell-equal medians; Δ = {short} − probe with 95% cell-bootstrap interval",
                 fontsize=9, color=MUTED, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.02, 1, 0.93))
    fig.savefig(out, dpi=160)
    plt.close(fig)


SHORT = {"season": "Season", "network": "Network", "landcover": "Land cover", "aridity": "P/PET, 60 d", "chirps_rain": "CHIRPS rain in window"}


def fig_drydown_breakdowns(b, out, product="l4"):
    short = PRODUCT_STYLE[product][2]
    metrics = [("drop_s", f"{short} − probe: normalized drop"), ("rate_late_s", f"{short} − probe: normalized late rate (per day)")]
    groups = [(col, label) for col, label in D.BREAKDOWNS.items() if col in set(b.breakdown)]
    layers = [l for l in ("surface", "rootzone") if l in set(b.layer)]
    colors = {"surface": "#257de0", "rootzone": "#f47230"}
    labels = b[["breakdown", "value"]].drop_duplicates()
    order = [(c, v) for c, _ in groups for v in sorted(labels[labels.breakdown == c].value)]
    fig, axes = plt.subplots(1, 2, figsize=(12, 0.32 * len(order) + 1.6), sharey=True)
    for ax, (metric, title) in zip(axes, metrics):
        style(ax)
        ax.axvline(0, color=MUTED, lw=0.8)
        for k, layer in enumerate(layers):
            g = b[(b.metric == metric) & (b.layer == layer)].set_index(["breakdown", "value"])
            for i, key in enumerate(order):
                if key in g.index:
                    r = g.loc[key]
                    y = i + (k - 0.5) * 0.3
                    ax.plot([r.ci_lo, r.ci_hi], [y, y], color=colors[layer], lw=3, alpha=0.45, solid_capstyle="round")
                    ax.plot(r.difference, y, "o", color=colors[layer], ms=5, mec="white", mew=1)
        ax.set_title(title, fontsize=9, color=TEXT, loc="left")
    axes[0].set_yticks(range(len(order)), [f"{SHORT.get(c, c)}: {v}" for c, v in order], fontsize=7.5)
    axes[0].invert_yaxis()
    handles = [plt.Line2D([], [], color=colors[l], marker="o", lw=3, alpha=0.8, label=f"{l}") for l in layers]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, fontsize=8)
    fig.suptitle("Breakdowns (groups with >= 10 product cells; dot = cell-equal median, bar = 95% cell-bootstrap interval)",
                 fontsize=9, color=MUTED, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def window_dirs(windows_dir):
    """{product: folder} for the windows under windows_dir: one subfolder per product (build_windows
    --product), or an older single L4 folder holding windows.parquet itself."""
    found = {k: windows_dir / k for k in PRODUCT_STYLE if (windows_dir / k / "windows.parquet").exists()}
    if not found and (windows_dir / "windows.parquet").exists():
        found = {"l4": windows_dir}
    return found


def drydowns(windows_dir, pet, out, product="l4", fits=True):
    """The drydown part for one product: per-window metrics, summary and breakdowns, and their figures."""
    w = pd.read_parquet(windows_dir / "windows.parquet")
    d = pd.read_parquet(windows_dir / "window_days.parquet")
    pairs = pd.read_csv(windows_dir / "pairs.csv")
    m = D.window_table(w, d, pairs, pet, fits=fits)
    m.to_csv(out / f"drydown_{product}_windows.csv", index=False)
    metrics = D.METRICS if fits else [k for k in D.METRICS if k not in D.FIT_METRICS]
    s = D.summary(m, metrics).assign(dataset=product)  # summary's own "product" column holds the product medians
    s.to_csv(out / f"drydown_{product}_summary.csv", index=False)
    b = D.breakdowns(m).assign(dataset=product)
    b.to_csv(out / f"drydown_{product}_breakdowns.csv", index=False)
    fig_drydown_metrics(s, out / f"drydown_{product}_metrics.png", product)
    fig_drydown_breakdowns(b, out / f"drydown_{product}_breakdowns.png", product)
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--points-dir", required=True, type=Path)
    p.add_argument("--nldas-file", type=Path, help="default <points-dir>/nldas_daily.csv.gz")
    p.add_argument("--prepared-dir", type=Path, default=PREPARED)
    p.add_argument("--states", type=Path, default=DATA_ROOT / "reference" / "cb_2023_us_state_20m.zip")
    p.add_argument("--out-dir", type=Path)
    p.add_argument("--min-pairs", type=int, default=60)
    p.add_argument("--timeseries-stations", type=int, default=6)
    p.add_argument("--windows-dir", type=Path, help="default <points-dir>/windows (one subfolder per product)")
    p.add_argument("--skip-fits", action="store_true", help="leave out the tau and q fits (much faster)")
    a = p.parse_args()
    out = a.out_dir or DATA_ROOT / "exploratory" / f"inputs_{a.points_dir.name}"
    out.mkdir(parents=True, exist_ok=True)
    proto = load_protocol()

    meta, stations, day, products, pet = load(a.points_dir, a.nldas_file or a.points_dir / "nldas_daily.csv.gz", a.prepared_dir)
    products = R.mask_snow(products, proto)
    probes = R.station_probe_series(day, proto)
    daily = probes.merge(products, on=["station_id", "date"], how="inner")
    daily.to_csv(out / "daily_matched.csv.gz", index=False)
    sm = R.station_metrics(daily, a.min_pairs).merge(stations, on="station_id", how="left")
    sm.to_csv(out / "station_metrics.csv", index=False)
    dm = R.depth_metrics(day, products, a.min_pairs).merge(stations[["station_id", "lat_deg", "lon_deg"]],
                                                             on="station_id", how="left")
    dm.to_csv(out / "depth_metrics.csv", index=False)
    summary = R.summarize(R.cell_means(sm))  # cell-equal: stations sharing a product cell are averaged first
    summary.to_csv(out / "summary.csv")

    fig_maps(sm, maps.conus_states(a.states), out / "maps_bias.png")
    fig_timeseries(daily, sm, stations, out / "timeseries.png", a.timeseries_stations)
    fig_depth_profile(R.cell_means(dm, by=("layer", "nominal_depth_m")), out / "depth_profile.png")
    fig_covariates(sm, out / "covariates.png")
    windows_dir = a.windows_dir or a.points_dir / "windows"
    found = window_dirs(windows_dir)
    dry = (pd.concat([drydowns(folder, pet, out, product, fits=not a.skip_fits) for product, folder in found.items()],
                     ignore_index=True) if found else None)
    (out / "manifest.json").write_text(json.dumps({
        "points_dir": str(a.points_dir), "nldas_file": str(a.nldas_file or a.points_dir / "nldas_daily.csv.gz"),
        "window": [meta["start"], meta["stop"]], "months": meta.get("months"), "min_pairs": a.min_pairs,
        "l4_doi": L4_DOI, "stations_per_layer": sm.groupby("layer").size().to_dict(),
        "windows": {k: str(v) for k, v in found.items()}, "fits": not a.skip_fits}, indent=2))
    print(f"window {meta['start']} to {meta['stop']} (months {meta.get('months') or 'all'})")
    print(summary.to_string())
    if dry is not None:
        print(dry.round(4).to_string(index=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

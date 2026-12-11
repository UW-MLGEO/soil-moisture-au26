"""Spatial autocorrelation range of station-level product errors and drydown gaps (sets the CV buffer
and a lower bound on block size).

Invocation (from the repository root, after 01_station_attributes.py):
    pixi run python scripts/split/02_autocorrelation.py

Prerequisites (read-only):
    output/exploratory/inputs_2015-2017_apr-oct/station_metrics.csv  per-station bias/ubRMSE/r (Apr-Oct 2015-2017)
    output/exploratory/inputs_2015-2017_apr-oct/drydown_windows.csv  per-window probe and L4 drops (old windows)
    output/reference/terraclimate_1991_2020_stations.csv             TerraClimate 1991-2020 climatology
    output/splits/proposal_2026-12-08/station_attributes.csv         from script 01
Runtime about 4 min (bootstrap).

Outputs (output/splits/proposal_2026-12-08/autocorrelation/):
    semivariogram_bins.csv   binned semivariance per variable, version and pair set
    ranges.csv               plateau, empirical range with bootstrap interval, short-range correlations
    semivariograms.png

Method
- Station variables: L4 surface bias, ubRMSE and anomaly r; L4 root-zone bias; Noah 0-10 cm bias
  (all Apr-Oct 2015-2017, product minus probe); surface drydown gap = station mean of (L4 normalized
  drop - probe normalized drop) over the old windows (replicate sensors averaged first; stations with
  >= 3 windows); surface log10(L4 / probe e-folding time), station median over valid fits.
- Each variable is normal-score transformed (rank -> standard normal) to limit outlier leverage.
- Versions: "raw", and "residual" = OLS residual on covariates the model will see (TerraClimate log P,
  P/PET, mean temperature, P seasonality; CHIRPS warm-season P share; gridMET PET Jul/Jan ratio; tree
  cover, sand, clay, IGBP one-hot), re-standardized. The residual range is what matters for leakage,
  because covariates already carry the large-scale climate signal.
- Pair sets: all pairs, and cross-network pairs only (drops same-network pairs, which share
  installation, calibration and processing).
- gamma(h) = mean(0.5 (z_i - z_j)^2) in distance bins (EPSG:5070 Euclidean, km).
  plateau = pair-weighted gamma over 100-1000 km. Empirical range = lower edge of the first bin from
  which gamma >= 0.9 x plateau in every bin up to 300 km. rho(h) = 1 - gamma(h) / plateau.
- Range interval: 200 bootstrap resamples of stations (self-pairs of a duplicated station dropped),
  seed 20261208; 5th-95th percentiles.
"""

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial.distance import pdist, squareform
from scipy.stats import norm, rankdata

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from sm_drydown.utils.maps import station_xy, INK, MUTED, RAMP, SURFACE  # noqa: E402

OUT = REPO / "output/splits/proposal_2026-12-08"
EXPL = REPO / "output/exploratory/inputs_2015-2017_apr-oct"
TC = REPO / "output/reference/terraclimate_1991_2020_stations.csv"
EDGES = np.array([0, 5, 10, 15, 25, 35, 50, 75, 100, 150, 200, 300, 400, 500, 700, 1000, 1500, 2500])
SEED, NBOOT = 20261208, 200
PLATEAU = (100, 1000)
RANGE_MAX = 300


def nscore(x: pd.Series) -> pd.Series:
    r = rankdata(x)
    return pd.Series(norm.ppf((r - 0.5) / len(r)), index=x.index)


def station_variables() -> pd.DataFrame:
    m = pd.read_csv(EXPL / "station_metrics.csv")
    piv = lambda layer, col: m[m.layer == layer].set_index("station_id")[col]  # noqa: E731
    v = pd.DataFrame({
        "l4_surface_bias": piv("L4 surface 0-5 cm", "bias"),
        "l4_surface_ubrmse": piv("L4 surface 0-5 cm", "ubrmse"),
        "l4_surface_anom_r": piv("L4 surface 0-5 cm", "anom_r"),
        "l4_rootzone_bias": piv("L4 root zone 0-100 cm", "bias"),
        "noah_surface_bias": piv("Noah 0-10 cm", "bias"),
    })
    d = pd.read_csv(EXPL / "drydown_windows.csv")
    d = d[d.layer == "surface"]
    d["gap"] = d.product_drop_s - d.probe_drop_s
    d["ltau"] = np.log10(d.product_tau_days_valid / d.probe_tau_days_valid)
    per_series = d.groupby(["station_id", "series_id"]).agg(gap=("gap", "mean"), n=("gap", "size"),
                                                           ltau=("ltau", "median"))
    per_st = per_series.groupby("station_id").agg(gap=("gap", "mean"), n=("n", "max"), ltau=("ltau", "median"))
    v["drydown_gap_surface"] = per_st.gap[per_st.n >= 3]
    v["log_tau_ratio_surface"] = per_st.ltau[per_st.n >= 3]
    return v


def covariates(attrs: pd.DataFrame) -> pd.DataFrame:
    m = pd.read_csv(EXPL / "station_metrics.csv").drop_duplicates("station_id").set_index("station_id")
    a = attrs.set_index("station_id")
    if "tc_ai" not in a:
        a = a.join(pd.read_csv(TC).set_index("station_id"))
    X = pd.DataFrame({"lpr": np.log(a.tc_pr_mm_yr), "ai": a.tc_ai, "tmean": a.tc_tmean_c,
                      "pseas": a.tc_pr_seasonality, "pwarm": a.p_warm_frac, "petr": a.pet_jul_jan_ratio,
                      "tree": m.tree_cover_pct.reindex(a.index), "sand": m.sand_frac.reindex(a.index),
                      "clay": m.clay_frac.reindex(a.index)})
    ig = pd.get_dummies(m.igbp.reindex(a.index).fillna("NA"), prefix="igbp", drop_first=True, dtype=float)
    return X.join(ig)


def residualize(z: pd.Series, X: pd.DataFrame) -> pd.Series:
    df = X.reindex(z.index).assign(z=z).dropna()
    A = np.column_stack([np.ones(len(df)), df.drop(columns="z").to_numpy(float)])
    beta, *_ = np.linalg.lstsq(A, df.z.to_numpy(), rcond=None)
    r = df.z - A @ beta
    return (r - r.mean()) / r.std()


def semivariogram(D, z, net, cross_only, idx=None) -> pd.DataFrame:
    """D: station distance matrix [km]; idx: optional bootstrap resample of station indices."""
    if idx is not None:
        D, z, net = D[np.ix_(idx, idx)], z[idx], net[idx]
    iu = np.triu_indices(len(z), 1)
    d, g = D[iu], 0.5 * (z[iu[0]] - z[iu[1]]) ** 2
    mask = np.ones_like(d, bool)
    if cross_only:
        mask &= net[iu[0]] != net[iu[1]]
    if idx is not None:
        mask &= idx[iu[0]] != idx[iu[1]]
    d, g = d[mask], g[mask]
    b = np.digitize(d, EDGES) - 1
    rows = []
    for k in range(len(EDGES) - 1):
        sel = b == k
        if sel.sum():
            rows.append((EDGES[k], EDGES[k + 1], d[sel].mean(), g[sel].mean(), int(sel.sum())))
    return pd.DataFrame(rows, columns=["h_lo_km", "h_hi_km", "h_mean_km", "gamma", "n_pairs"])


def wmean(b: pd.DataFrame, lo, hi) -> float:
    s = b[(b.h_lo_km >= lo) & (b.h_hi_km <= hi)]
    return float((s.gamma * s.n_pairs).sum() / s.n_pairs.sum()) if s.n_pairs.sum() else np.nan


def empirical_range(b: pd.DataFrame) -> float:
    plateau = wmean(b, *PLATEAU)
    s = b[b.h_hi_km <= RANGE_MAX].reset_index(drop=True)
    below = np.where(s.gamma < 0.9 * plateau)[0]
    return 0.0 if len(below) == 0 else float(s.h_hi_km[below.max()])


def main():
    attrs = pd.read_csv(OUT / "station_attributes.csv")
    st = attrs[["station_id", "network", "lat_deg", "lon_deg"]]
    xy = station_xy(st).set_index("station_id")
    net = st.set_index("station_id").network
    V = station_variables()
    X = covariates(attrs)
    rng = np.random.default_rng(SEED)
    bins_all, rows = [], []
    for var in V.columns:
        z0 = nscore(V[var].dropna())
        for version in ["raw", "residual"]:
            z = z0 if version == "raw" else residualize(z0, X)
            ids = z.index.intersection(xy.index)
            P, Z, N = xy.loc[ids, ["x", "y"]].to_numpy(), z.loc[ids].to_numpy(), net.loc[ids].to_numpy()
            D = squareform(pdist(P)) / 1000.0
            for cross in [False, True]:
                bins = semivariogram(D, Z, N, cross)
                plateau = wmean(bins, *PLATEAU)
                boots = np.array([empirical_range(semivariogram(D, Z, N, cross, rng.integers(0, len(ids), len(ids))))
                                  for _ in range(NBOOT)])
                pairs = "cross_network" if cross else "all"
                bins_all.append(bins.assign(variable=var, version=version, pairs=pairs))
                rows.append({"variable": var, "version": version, "pairs": pairs, "n_stations": len(ids),
                             "plateau": round(plateau, 3), "range_km": empirical_range(bins),
                             "range_p05_km": np.percentile(boots, 5), "range_p50_km": np.percentile(boots, 50),
                             "range_p95_km": np.percentile(boots, 95),
                             **{f"rho_{lo}_{hi}km": round(1 - wmean(bins, lo, hi) / plateau, 3)
                                for lo, hi in [(0, 10), (10, 25), (25, 50), (50, 100), (100, 300)]},
                             "pairs_0_10km": int(bins[bins.h_hi_km <= 10].n_pairs.sum())})
                print({k: rows[-1][k] for k in ["variable", "version", "pairs", "plateau", "range_km",
                                                "range_p05_km", "range_p95_km", "rho_0_10km", "rho_25_50km"]})
    (OUT / "autocorrelation").mkdir(exist_ok=True)
    B = pd.concat(bins_all)
    B.to_csv(OUT / "autocorrelation/semivariogram_bins.csv", index=False)
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "autocorrelation/ranges.csv", index=False)

    # Co-located stations (same or adjacent product cell).
    D = squareform(pdist(xy[["x", "y"]].to_numpy())) / 1000.0
    np.fill_diagonal(D, np.inf)
    nn = D.min(axis=1)
    print(f"stations with another station within 9 km: {(nn < 9).sum()}, within 12.5 km: {(nn < 12.5).sum()}, "
          f"within 50 km: {(nn < 50).sum()} of {len(nn)}")

    vars_ = list(V.columns)
    fig, axes = plt.subplots(2, 4, figsize=(16, 7.5), facecolor=SURFACE, sharey=True)
    styles = {("raw", "all"): (RAMP[1], "-", "raw, all pairs"),
              ("raw", "cross_network"): (RAMP[1], "--", "raw, cross-network pairs"),
              ("residual", "all"): (RAMP[5], "-", "covariate residual, all pairs"),
              ("residual", "cross_network"): (RAMP[5], "--", "covariate residual, cross-network pairs")}
    for ax, var in zip(axes.flat, vars_):
        for (ver, pr), (c, ls, lab) in styles.items():
            b = B[(B.variable == var) & (B.version == ver) & (B.pairs == pr) & (B.n_pairs >= 20)]
            ax.plot(b.h_mean_km, b.gamma, ls, color=c, marker="o", ms=3, label=lab)
        ax.axhline(1, color=MUTED, lw=0.8)
        ax.axvline(50, color=MUTED, lw=0.8, ls=":")
        ax.set_xscale("log")
        ax.set_xlim(2, 2500)
        r = R[(R.variable == var) & (R.version == "residual") & (R.pairs == "all")].iloc[0]
        ax.set_title(f"{var} (n={r.n_stations})\nresidual range {r.range_km:.0f} km "
                     f"[{r.range_p05_km:.0f}-{r.range_p95_km:.0f}]", fontsize=9, color=INK)
        ax.set_xlabel("station separation [km]", fontsize=8)
    for ax in axes.flat[len(vars_):]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("semivariance (normal scores; variance = 1)", fontsize=8)
    axes.flat[len(vars_) - 1].legend(fontsize=7, loc="lower right")
    fig.suptitle("Semivariograms of station-level product errors and drydown gaps (Apr-Oct 2015-2017, EPSG:5070); "
                 "dotted line = 50 km", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "autocorrelation/semivariograms.png", dpi=140, facecolor=SURFACE)


if __name__ == "__main__":
    main()
